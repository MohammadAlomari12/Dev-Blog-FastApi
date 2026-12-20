from app.core.enums import AccountStatus, UserRole
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.infrastructure.database.models import Author, User
from app.infrastructure.database.repositories.auth_repository import AuthRepository
from app.schemas import AccountType, ModerationAccountRead, UserRead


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
    ) -> User | Author:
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

    def _find_account(self, username: str) -> User | Author | None:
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

    def list_users(self) -> list[UserRead]:
        return [
            self._to_user_read(user)
            for user in self.auth_repository.get_users()
        ]

    def list_accounts(self) -> list[ModerationAccountRead]:
        user_accounts = [
            self._to_moderation_read("user", user)
            for user in self.auth_repository.get_users()
        ]
        author_accounts = [
            self._to_moderation_read("author", author)
            for author in self.auth_repository.get_authors()
        ]
        return user_accounts + author_accounts

    def approve_user(self, username: str) -> None:
        self._moderate_account("user", username, AccountStatus.APPROVED)

    def reject_user(self, username: str) -> None:
        self._moderate_account("user", username, AccountStatus.REJECTED)

    def delete_user(self, username: str) -> None:
        self._moderate_account("user", username, AccountStatus.DELETED)

    def moderate_account(
        self,
        account_type: AccountType,
        username: str,
        status: AccountStatus,
    ) -> None:
        self._moderate_account(account_type, username, status)

    def _moderate_account(
        self,
        account_type: AccountType,
        username: str,
        status: AccountStatus,
    ) -> None:
        if account_type == "user":
            account = self.auth_repository.get_user_by_username(username)
        else:
            account = self.auth_repository.get_author_by_username(username)

        if account is None:
            raise ValueError(f"{account_type.title()} not found")
        if status in {AccountStatus.APPROVED, AccountStatus.REJECTED}:
            if account.status != AccountStatus.PENDING:
                raise PermissionError("Only pending accounts can be moderated")
        elif account.status == AccountStatus.DELETED:
            raise PermissionError("Account is already deleted")

        if isinstance(account, User):
            self.auth_repository.update_user_status(account, status)
        else:
            self.auth_repository.update_author_status(account, status)

    @staticmethod
    def _to_user_read(user: User) -> UserRead:
        return UserRead(
            id=user.id,
            name=user.name,
            role=user.role.value,
            status=user.status.value,
            username=user.username,
        )

    @staticmethod
    def _to_moderation_read(
        account_type: AccountType,
        account: User | Author,
    ) -> ModerationAccountRead:
        return ModerationAccountRead(
            account_type=account_type,
            id=account.id,
            username=account.username,
            display_name=account.name,
            status=account.status.value,
        )