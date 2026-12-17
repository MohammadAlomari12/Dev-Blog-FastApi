from datetime import datetime

from pydantic import AliasChoices, BaseModel, Field


class AuthorRead(BaseModel):
    id: int = Field(gt=0)
    name: str
    role: str
    post_count: int




class PostCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=1)
    category: str = Field(min_length=1)
    author_id: int = Field(gt=0, validation_alias=AliasChoices("author_id", "authorId"))
    author_name: str | None = Field(
        default=None,
        validation_alias=AliasChoices("author_name", "authorName"),
        serialization_alias="authorName",
    )
    cover_image: str | None = Field(
        default=None,
        validation_alias=AliasChoices("cover_image", "coverImage"),
    )


class PostRead(PostCreate):
    id: int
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
    role: str
    status: str
    username: str

class TokenRead(BaseModel):
    access_token: str
    token_type: str
class loginRequest(BaseModel):
    username: str
    password: str
