from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_admin_controller, get_current_admin
from app.controllers.admin_controller import AdminController
from app.core.enums import AccountStatus
from app.core.ratelimiter import limiter
from app.schemas import AccountType, ModerationAccountRead, UserRead

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get(
    "/users",
    response_model=list[UserRead],
    dependencies=[Depends(get_current_admin)],
)
@limiter.limit("50/minute")
def list_users(
    request: Request,
    admin_controller: AdminController = Depends(get_admin_controller),
) -> list[UserRead]:
    return admin_controller.list_users()


@router.get(
    "",
    response_model=list[ModerationAccountRead],
    dependencies=[Depends(get_current_admin)],
)
@limiter.limit("50/minute")
def list_accounts(
    request: Request,
    admin_controller: AdminController = Depends(get_admin_controller),
) -> list[ModerationAccountRead]:
    return admin_controller.list_accounts()


@router.post(
    "/{account_type}/{username}/approve",
    status_code=204,
    dependencies=[Depends(get_current_admin)],
    responses={
        404: {"description": "Account not found."},
        409: {"description": "Only pending accounts can be approved."},
    },
)
@limiter.limit("50/minute")
def approve_account(
    request: Request,
    account_type: AccountType,
    username: str,
    admin_controller: AdminController = Depends(get_admin_controller),
) -> None:
    admin_controller.moderate_account(
        account_type,
        username,
        AccountStatus.APPROVED,
    )


@router.post(
    "/{account_type}/{username}/reject",
    status_code=204,
    dependencies=[Depends(get_current_admin)],
    responses={
        404: {"description": "Account not found."},
        409: {"description": "Only pending accounts can be rejected."},
    },
)
@limiter.limit("50/minute")
def reject_account(
    request: Request,
    account_type: AccountType,
    username: str,
    admin_controller: AdminController = Depends(get_admin_controller),
) -> None:
    admin_controller.moderate_account(
        account_type,
        username,
        AccountStatus.REJECTED,
    )


@router.delete(
    "/{account_type}/{username}",
    status_code=204,
    dependencies=[Depends(get_current_admin)],
    responses={
        404: {"description": "Account not found."},
        409: {"description": "Account is already deleted."},
    },
)
@limiter.limit("50/minute")
def delete_account(
    request: Request,
    account_type: AccountType,
    username: str,
    admin_controller: AdminController = Depends(get_admin_controller),
) -> None:
    admin_controller.moderate_account(
        account_type,
        username,
        AccountStatus.DELETED,
    )
