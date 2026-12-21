from fastapi import APIRouter, Depends, Request, Response
from app.core.ratelimiter import limiter

from app.api.dependencies import (
    get_auth_controller,
    get_current_account,
)
from app.controllers.auth_controller import AuthController
from app.core.config import settings
from app.core.enums import UserRole
from app.core.security import ACCESS_TOKEN_COOKIE_NAME
from app.infrastructure.database.models import Admin, Author, User
from app.schemas import (
    AccountCapabilities,
    LoginRequest,
    RegisterRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    status_code=204,
    responses={
        401: {"description": "Invalid username or password."},
        403: {"description": "The account is not approved."},
    },
)
@limiter.limit("10/minute")
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    token = auth_controller.login(
        username=payload.username,
        password=payload.password,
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


@router.post("/logout", status_code=204)
@limiter.limit("10/minute")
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
@limiter.limit("10/minute")
def register(
    request: Request,
    payload: RegisterRequest,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> None:
    auth_controller.register(
        username=payload.username,
        password=payload.password,
        name=payload.name,
        role=UserRole(payload.role),
    )


@router.get(
    "/capabilities",
    response_model=AccountCapabilities,
    responses={401: {"description": "Authentication is required."}},
)
@limiter.limit("100/minute")
def get_capabilities(
    request: Request,
    account: User | Author | Admin = Depends(get_current_account),
) -> AccountCapabilities:
    return AccountCapabilities(
        authenticated=True,
        can_create_post=isinstance(account, Author),
        can_manage_users=isinstance(account, Admin),
    )
