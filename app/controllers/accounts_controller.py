from fastapi import HTTPException

from app.core.enums import AccountStatus
from app.schemas import AccountType, ModerationAccountRead, UserRead
from app.services.accounts_service import AccountsService


class AccountsController:
    def __init__(self, accounts_service: AccountsService) -> None:
        self.accounts_service = accounts_service

    def list_users(self) -> list[UserRead]:
        return self.accounts_service.list_users()

    def list_accounts(self) -> list[ModerationAccountRead]:
        return self.accounts_service.list_accounts()

    def moderate_account(
        self,
        account_type: AccountType,
        username: str,
        status: AccountStatus,
    ) -> None:
        try:
            self.accounts_service.moderate_account(
                account_type,
                username,
                status,
            )
        except PermissionError as error:
            raise HTTPException(
                status_code=409,
                detail=str(error),
            ) from error
        except ValueError as error:
            raise HTTPException(
                status_code=404,
                detail=str(error),
            ) from error
