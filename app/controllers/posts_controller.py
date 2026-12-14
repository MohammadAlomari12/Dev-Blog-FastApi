from fastapi import HTTPException

from app.exceptions import (
    AuthorNameMismatchError,
    PostNotFoundError,
    UnknownAuthorError,
    UnknownCategoryError,
)
from app.schemas import PostCreate, PostPage, PostRead
from app.services.posts_service import PostsService


class PostsController:
    def __init__(self, service: PostsService) -> None:
        self._service = service

    def get_post(self, post_id: int) -> PostRead:
        try:
            return self._service.get_post(post_id)
        except PostNotFoundError as error:
            raise HTTPException(
                status_code=404,
                detail="Post not found",
            ) from error

    def list_posts(
        self,
        page: int,
        page_size: int,
        *,
        q: str | None = None,
        category: str | None = None,
        author_id: int | None = None,
    ) -> PostPage:
        return self._service.list_posts(
            page, page_size, q=q, category=category, author_id=author_id
        )

    def create_post(self, post: PostCreate) -> PostRead:
        try:
            return self._service.create_post(post)
        except UnknownCategoryError as error:
            raise HTTPException(
                status_code=422,
                detail="Unknown category",
            ) from error
        except UnknownAuthorError as error:
            raise HTTPException(
                status_code=422,
                detail="Unknown author ID",
            ) from error
        except AuthorNameMismatchError as error:
            raise HTTPException(
                status_code=422,
                detail="authorName does not match authorId",
            ) from error
