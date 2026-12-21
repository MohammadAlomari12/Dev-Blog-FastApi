from fastapi import HTTPException

from app.core.enums import UserRole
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