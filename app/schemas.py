from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field

AccountType = Literal["user", "author"]
AccountStatusValue = Literal["pending", "approved", "rejected", "deleted"]
RegistrationRole = Literal["user", "author"]


class AuthorRead(BaseModel):
    id: int = Field(gt=0)
    name: str
    role: str
    post_count: int




class PostCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=1)
    category: str = Field(min_length=1)
    cover_image: str | None = Field(
        default=None,
        validation_alias=AliasChoices("cover_image", "coverImage"),
    )


class PostRead(PostCreate):
    id: int
    author_id: int = Field(
        gt=0,
        validation_alias=AliasChoices("author_id", "authorId"),
    )
    author_name: str = Field(
        validation_alias=AliasChoices("author_name", "authorName"),
        serialization_alias="authorName",
    )
    created_at: datetime = Field(
        validation_alias=AliasChoices("created_at", "createdAt")
    )


class PostPage(BaseModel):
    posts: list[PostRead]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class ContentData(BaseModel):
    authors: list[AuthorRead] = Field(validation_alias="Author")
    categories: list[str] | list[list[str]] = Field(validation_alias="Category")
    posts: list[PostRead]

    @property
    def category_names(self) -> list[str]:
        if self.categories and isinstance(self.categories[0], list):
            return self.categories[0]
        return self.categories

class UserRead(BaseModel):
    id: int = Field(gt=0)
    name: str
    role: RegistrationRole
    status: AccountStatusValue
    username: str


class ModerationAccountRead(BaseModel):
    account_type: AccountType
    id: int = Field(gt=0)
    username: str
    display_name: str
    status: AccountStatusValue


class AccountCapabilities(BaseModel):
    authenticated: bool
    can_create_post: bool
    can_manage_users: bool


class RegisterRequest(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=100)
    role: RegistrationRole


class LoginRequest(BaseModel):
    username: str
    password: str
