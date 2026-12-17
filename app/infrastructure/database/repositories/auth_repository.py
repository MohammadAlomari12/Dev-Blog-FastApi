from sqlalchemy import select
from sqlalchemy.orm import Session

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
