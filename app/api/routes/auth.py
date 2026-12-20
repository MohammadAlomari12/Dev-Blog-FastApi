from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import (
    get_auth_controller,
    get_current_account,
    get_current_author,
)
from app.controllers.auth_controller import AuthController
from app.core.config import settings
from app.core.enums import AccountStatus, UserRole
from app.core.security import ACCESS_TOKEN_COOKIE_NAME
from app.infrastructure.database.models import Author, User
from app.schemas import (
    AccountCapabilities,
    AccountType,
    LoginRequest,
    ModerationAccountRead,
    RegisterRequest,
    UserRead,
)

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_COOKIE_RESPONSE = {
    204: {
        "description": "No response body. Set-Cookie carries the access_token cookie.",
        "headers": {
            "Set-Cookie": {
                "description": (
                    "HttpOnly access_token; Path=/; SameSite=Lax; set Secure in production."
                ),
                "schema": {"type": "string"},
            }
        },
    }
}

LOGOUT_COOKIE_RESPONSE = {
    204: {
        "description": "No response body. Set-Cookie expires the access_token cookie.",
        "headers": {
            "Set-Cookie": {
                "description": (
                    "Clears the HttpOnly access_token with Path=/, SameSite=Lax, "
                    "and the same Secure setting used at login."
                ),
                "schema": {"type": "string"},
            }
        },
    }
}

AUTHOR_MODERATION_RESPONSES = {
    401: {"description": "Authentication is required."},
    403: {"description": "An approved Author account is required."},
}


@router.post(
    "/login",
    status_code=204,
    responses={
        **LOGIN_COOKIE_RESPONSE,
        401: {"description": "Invalid username or password."},
        403: {"description": "The account is not approved."},
    },
)
def login(
    request: LoginRequest,
    response: Response,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    token = auth_controller.login(
        username=request.username,
        password=request.password,
    )
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        value=token,
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/logout", status_code=204, responses=LOGOUT_COOKIE_RESPONSE)
def logout(
    request: Request,
    response: Response,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    authorization = request.headers.get("authorization", "")
    bearer_token = (
        authorization[7:]
        if authorization.lower().startswith("bearer ")
        else None
    )
    token = bearer_token or request.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
    auth_controller.logout(token)
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post(
    "/register",
    responses={
        200: {"description": "Registration created with pending status."},
        409: {"description": "The username is already in use."},
    },
)
def register(
    request: RegisterRequest,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.register(
        username=request.username,
        password=request.password,
        name=request.name,
        role=UserRole(request.role),
    )


@router.get(
    "/capabilities",
    response_model=AccountCapabilities,
    responses={401: {"description": "Authentication is required."}},
)
def get_capabilities(
    account: User | Author = Depends(get_current_account),
) -> AccountCapabilities:
    return AccountCapabilities(can_create_post=isinstance(account, Author))


@router.get(
    "/users",
    response_model=list[UserRead],
    dependencies=[Depends(get_current_author)],
    responses=AUTHOR_MODERATION_RESPONSES,
)
def list_users(
    auth_controller: AuthController = Depends(get_auth_controller),
) -> list[UserRead]:
    return auth_controller.list_users()


@router.get(
    "/accounts",
    response_model=list[ModerationAccountRead],
    dependencies=[Depends(get_current_author)],
    responses=AUTHOR_MODERATION_RESPONSES,
)
def list_accounts(
    auth_controller: AuthController = Depends(get_auth_controller),
) -> list[ModerationAccountRead]:
    return auth_controller.list_accounts()


@router.post(
    "/users/{username}/approve",
    status_code=204,
    dependencies=[Depends(get_current_author)],
    responses={
        **AUTHOR_MODERATION_RESPONSES,
        404: {"description": "User not found."},
        409: {"description": "User status cannot be approved."},
    },
)
def approve_user(
    username: str,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.approve_user(username=username)


@router.post(
    "/users/{username}/reject",
    status_code=204,
    dependencies=[Depends(get_current_author)],
    responses={
        **AUTHOR_MODERATION_RESPONSES,
        404: {"description": "User not found."},
        409: {"description": "User status cannot be rejected."},
    },
)
def reject_user(
    username: str,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.reject_user(username=username)


@router.delete(
    "/users/{username}",
    status_code=204,
    dependencies=[Depends(get_current_author)],
    responses={
        **AUTHOR_MODERATION_RESPONSES,
        404: {"description": "User not found."},
        409: {"description": "User is already deleted."},
    },
)
def delete_user(
    username: str,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.delete_user(username=username)


@router.post(
    "/accounts/{account_type}/{username}/approve",
    status_code=204,
    dependencies=[Depends(get_current_author)],
    responses={
        **AUTHOR_MODERATION_RESPONSES,
        404: {"description": "Account not found."},
        409: {"description": "Only pending accounts can be approved."},
    },
)
def approve_account(
    account_type: AccountType,
    username: str,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.moderate_account(
        account_type,
        username,
        AccountStatus.APPROVED,
    )


@router.post(
    "/accounts/{account_type}/{username}/reject",
    status_code=204,
    dependencies=[Depends(get_current_author)],
    responses={
        **AUTHOR_MODERATION_RESPONSES,
        404: {"description": "Account not found."},
        409: {"description": "Only pending accounts can be rejected."},
    },
)
def reject_account(
    account_type: AccountType,
    username: str,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.moderate_account(
        account_type,
        username,
        AccountStatus.REJECTED,
    )


@router.delete(
    "/accounts/{account_type}/{username}",
    status_code=204,
    dependencies=[Depends(get_current_author)],
    responses={
        **AUTHOR_MODERATION_RESPONSES,
        404: {"description": "Account not found."},
        409: {"description": "Account is already deleted."},
    },
)
def delete_account(
    account_type: AccountType,
    username: str,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.moderate_account(
        account_type,
        username,
        AccountStatus.DELETED,
    )
