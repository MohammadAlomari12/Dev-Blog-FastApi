from typing import TYPE_CHECKING

from sqlalchemy import String, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AccountStatus, UserRole
from app.infrastructure.database.base import Base

if TYPE_CHECKING:
    from app.infrastructure.database.models.post import Post


class Author(Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    role: Mapped[UserRole] = mapped_column(
        SQLEnum(
            UserRole,
            name="user_role",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=UserRole.AUTHOR,
    )
    username: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)  # Store hashed password
    status: Mapped[AccountStatus] = mapped_column(
        SQLEnum(
            AccountStatus,
            name="account_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=AccountStatus.PENDING,
    )
    session_version: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
        server_default="0",
    )
    posts: Mapped[list["Post"]] = relationship(
        "Post",
        back_populates="author",
        lazy="select",
    )
