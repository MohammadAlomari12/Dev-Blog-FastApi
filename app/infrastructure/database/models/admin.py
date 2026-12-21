from sqlalchemy import String, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import AccountStatus, UserRole
from app.infrastructure.database.base import Base

class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    role: Mapped[UserRole] = mapped_column(
        SQLEnum(
            UserRole,
            name="user_role",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=UserRole.ADMIN,
    )
    username: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        unique=True,
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[AccountStatus] = mapped_column(
        SQLEnum(
            AccountStatus,
            name="account_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=AccountStatus.APPROVED,
    )
    session_version: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
        server_default="0",
    )
