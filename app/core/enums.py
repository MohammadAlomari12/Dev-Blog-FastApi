from enum import Enum

class UserRole(Enum):
    AUTHOR = "author"
    USER = "user"
    ADMIN = "admin"

class AccountStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DELETED = "deleted"