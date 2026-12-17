from app.services.auth import AuthService
from fastapi import HTTPException
class AuthController:
    def __init__(self, auth_service: AuthService):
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