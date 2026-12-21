from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Admin


class AdminRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_username(self, username: str) -> Admin | None:
        statement = select(Admin).where(Admin.username == username)
        return self._session.scalar(statement)

    def create(self, admin: Admin) -> Admin:
        self._session.add(admin)
        self._session.commit()
        self._session.refresh(admin)
        return admin