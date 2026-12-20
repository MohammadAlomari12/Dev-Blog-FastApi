from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import AccountStatus, UserRole
from app.infrastructure.database.models import Author, User


class AuthRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_author_by_username(self, username: str) -> Author | None:
        statement = select(Author).where(Author.username == username)
        return self._session.scalar(statement)

    def get_user_by_username(self, username: str) -> User | None:
        statement = select(User).where(User.username == username)
        return self._session.scalar(statement)

    def get_account_by_username(self, username: str) -> User | Author | None:
        user = self.get_user_by_username(username)
        author = self.get_author_by_username(username)
        if (user is None) == (author is None):
            return None
        return user if user is not None else author

    def username_exists(self, username: str) -> bool:
        return (
            self.get_user_by_username(username) is not None
            or self.get_author_by_username(username) is not None
        )

    def get_users(self) -> list[User]:
        statement = select(User).order_by(User.id)
        return list(self._session.scalars(statement).all())

    def get_authors(self) -> list[Author]:
        statement = select(Author).order_by(Author.id)
        return list(self._session.scalars(statement).all())

    def create_user(
        self,
        username: str,
        password: str,
        name: str,
        role: UserRole,
    ) -> User:
        user = User(
            username=username,
            password_hash=password,
            name=name,
            role=role,
        )
        self._session.add(user)
        self._session.commit()
        return user

    def create_author(self, username: str, password: str, name: str) -> Author:
        author = Author(
            username=username,
            password_hash=password,
            name=name,
            role=UserRole.AUTHOR,
            status=AccountStatus.PENDING,
        )
        self._session.add(author)
        self._session.commit()
        return author

    def update_user_status(self, user: User, status: AccountStatus) -> User:
        user.status = status
        self._session.commit()
        return user

    def update_author_status(
        self,
        author: Author,
        status: AccountStatus,
    ) -> Author:
        author.status = status
        self._session.commit()
        return author

    def increment_session_version(self, account: User | Author) -> None:
        account.session_version += 1
        self._session.commit()
