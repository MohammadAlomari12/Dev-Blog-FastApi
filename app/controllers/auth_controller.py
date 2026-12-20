from fastapi import HTTPException

from app.core.enums import AccountStatus, UserRole
from app.schemas import AccountType, ModerationAccountRead, UserRead
from app.services.auth import AuthService


class AuthController:
    def __init__(self, auth_service: AuthService) -> None:
        self.auth_service = auth_service

    def login(self, username: str, password: str) -> str:
        try:
            return self.auth_service.login(
                username=username,
                password=password,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password",
            ) from error
        except PermissionError as error:
            raise HTTPException(
                status_code=403,
                detail="Account is not approved",
            ) from error

    def register(
        self,
        username: str,
        password: str,
        name: str,
        role: UserRole,
    ) -> None:
        try:
            self.auth_service.register(
                username=username,
                password=password,
                name=name,
                role=role,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=409,
                detail=str(error),
            ) from error

    def logout(self, token: str | None) -> None:
        self.auth_service.logout(token)

    def list_users(self) -> list[UserRead]:
        return self.auth_service.list_users()

    def list_accounts(self) -> list[ModerationAccountRead]:
        return self.auth_service.list_accounts()

    def approve_user(self, username: str) -> None:
        self.moderate_account("user", username, AccountStatus.APPROVED)

    def reject_user(self, username: str) -> None:
        self.moderate_account("user", username, AccountStatus.REJECTED)

    def delete_user(self, username: str) -> None:
        self.moderate_account("user", username, AccountStatus.DELETED)

    def moderate_account(
        self,
        account_type: AccountType,
        username: str,
        status: AccountStatus,
    ) -> None:
        try:
            self.auth_service.moderate_account(account_type, username, status)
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