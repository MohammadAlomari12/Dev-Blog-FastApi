from datetime import datetime, timezone

from app.data.content_repository import ContentRepository
from app.exceptions import (
    AuthorNameMismatchError,
    PostNotFoundError,
    UnknownAuthorError,
    UnknownCategoryError,
)
from app.schemas import PostCreate, PostPage, PostRead


class PostsService:
    def __init__(self, repository: ContentRepository) -> None:
        self._repository = repository

    def get_post(self, post_id: int) -> PostRead:
        content = self._repository.get_content()
        authors_by_id = {author.id: author for author in content.authors}
        post = next(
            (post for post in content.posts if post.id == post_id),
            None,
        )
        if post is None:
            raise PostNotFoundError
        author = authors_by_id.get(post.author_id)
        return post.model_copy(
            update={"author_name": author.name if author is not None else None}
        )

    def list_posts(
        self,
        page: int,
        page_size: int,
        *,
        q: str | None = None,
        category: str | None = None,
        author_id: int | None = None,
    ) -> PostPage:
        authors, posts, total = self._repository.get_posts_page(
            offset=(page - 1) * page_size,
            limit=page_size,
            q=q,
            category=category,
            author_id=author_id,
        )
        authors_by_id = {author.id: author for author in authors}
        if author_id is not None and author_id not in authors_by_id:
            posts = []
            total = 0
        enriched_posts = [
            post.model_copy(
                update={
                    "author_name": (
                        authors_by_id[post.author_id].name
                        if post.author_id in authors_by_id
                        else None
                    )
                }
            )
            for post in posts
        ]
        return PostPage(
            posts=enriched_posts,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size,
        )

    def create_post(self, post: PostCreate) -> PostRead:
        content = self._repository.get_content()
        if post.category not in content.category_names:
            raise UnknownCategoryError

        authors_by_id = {author.id: author for author in content.authors}
        author = authors_by_id.get(post.author_id)
        if author is None:
            raise UnknownAuthorError
        if post.author_name is not None and post.author_name != author.name:
            raise AuthorNameMismatchError

        return self._repository.create_post(
            post=post,
            author=author,
            created_at=datetime.now(timezone.utc),
        )
