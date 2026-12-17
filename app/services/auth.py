from app.core.enums import AccountStatus
from app.core.security import create_access_token, verify_password
from app.infrastructure.database.models import Author, User
from app.infrastructure.database.repositories.auth_repository import AuthRepository


class AuthService:
    def __init__(self, auth_repository: AuthRepository) -> None:
        self.auth_repository = auth_repository

    def login(self, username: str, password: str) -> str:
        account = self._find_account(username)

        if account is None or not verify_password(
            password,
            account.password_hash,
        ):
            raise ValueError("Invalid username or password")

        if account.status != AccountStatus.APPROVED:
            raise PermissionError("Account is not approved")

        return create_access_token(subject=username)

    def _find_account(self, username: str) -> User | Author | None:
        user = self.auth_repository.get_user_by_username(username)
        author = self.auth_repository.get_author_by_username(username)

        if (user is None) == (author is None):
            return None

        return user if user is not None else author