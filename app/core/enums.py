from enum import Enum

class UserRole(Enum):
    AUTHOR = "author"
    USER = "user"

class AccountStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DELETED = "deleted"