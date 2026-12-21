from app.core.enums import AccountStatus, UserRole
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.infrastructure.database.models import Admin, Author, User
from app.infrastructure.database.repositories.auth_repository import AuthRepository


class AuthService:
    def __init__(self, auth_repository: AuthRepository) -> None:
        self.auth_repository = auth_repository

    def get_approved_author(self, username: str) -> Author:
        author = self.auth_repository.get_author_by_username(username)

        if author is None:
            raise ValueError("Author not found")
        if author.status != AccountStatus.APPROVED:
            raise PermissionError("Your account is not approved.")

        return author

    def get_approved_account(
        self,
        username: str,
        session_version: int,
    ) -> User | Author | Admin:
        account = self.auth_repository.get_account_by_username(username)
        if account is None:
            raise ValueError("Account not found")
        if account.status != AccountStatus.APPROVED:
            raise PermissionError("Account is not approved")
        if account.session_version != session_version:
            raise ValueError("Session is no longer valid")
        return account

    def login(self, username: str, password: str) -> str:
        account = self._find_account(username)

        if account is None or not verify_password(
            password,
            account.password_hash,
        ):
            raise ValueError("Invalid username or password")

        if account.status != AccountStatus.APPROVED:
            raise PermissionError("Account is not approved")

        return create_access_token(
            subject=username,
            session_version=account.session_version,
        )

    def _find_account(self, username: str) -> User | Author | Admin | None:
        return self.auth_repository.get_account_by_username(username)

    def register(
        self,
        username: str,
        password: str,
        name: str,
        role: UserRole,
    ) -> None:
        if self.auth_repository.username_exists(username):
            raise ValueError("Username already exists")
        password_hash = hash_password(password)
        if role == UserRole.AUTHOR:
            self.auth_repository.create_author(
                username=username,
                password=password_hash,
                name=name,
            )
        else:
            self.auth_repository.create_user(
                username=username,
                password=password_hash,
                name=name,
                role=role,
            )

    def logout(self, token: str | None) -> None:
        if token is None:
            return

        try:
            payload = decode_access_token(token)
        except ValueError:
            return

        username = payload.get("sub")
        session_version = payload.get("session_version", 0)
        if not isinstance(username, str) or not isinstance(session_version, int):
            return

        account = self._find_account(username)
        if account is not None and account.session_version == session_version:
            self.auth_repository.increment_session_version(account)
