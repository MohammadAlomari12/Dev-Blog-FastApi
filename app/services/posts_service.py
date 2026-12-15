from app.exceptions import (
    AuthorNameMismatchError,
    PostNotFoundError,
    UnknownAuthorError,
    UnknownCategoryError,
)
from app.infrastructure.database.models import Post
from app.infrastructure.database.repositories.author_repository import AuthorRepository
from app.infrastructure.database.repositories.category_repository import (
    CategoryRepository,
)
from app.infrastructure.database.repositories.post_repository import PostRepository
from app.schemas import PostCreate, PostPage, PostRead


class PostsService:
    def __init__(
        self,
        post_repository: PostRepository,
        author_repository: AuthorRepository,
        category_repository: CategoryRepository,
    ) -> None:
        self._post_repository = post_repository
        self._author_repository = author_repository
        self._category_repository = category_repository

    def get_post(self, post_id: int) -> PostRead:
        post = self._post_repository.get_post_by_id(post_id)
        if post is None:
            raise PostNotFoundError
        return self._to_read_model(post)

    def list_posts(
        self,
        page: int,
        page_size: int,
        *,
        q: str | None = None,
        category: str | None = None,
        author_id: int | None = None,
    ) -> PostPage:
        posts = self._post_repository.get_all_posts()

        if q is not None:
            query = q.casefold()
            posts = [
                post
                for post in posts
                if query in post.title.casefold() or query in post.body.casefold()
            ]
        if category is not None:
            posts = [
                post
                for post in posts
                if any(item.name == category for item in post.categories)
            ]
        if author_id is not None:
            posts = [post for post in posts if post.author_id == author_id]

        total = len(posts)
        start = (page - 1) * page_size
        page_posts = posts[start : start + page_size]

        return PostPage(
            posts=[self._to_read_model(post) for post in page_posts],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size,
        )

    def create_post(self, post: PostCreate) -> PostRead:
        category = next(
            (
                item
                for item in self._category_repository.get_all_categories()
                if item.name == post.category
            ),
            None,
        )
        if category is None:
            raise UnknownCategoryError

        author = next(
            (
                item
                for item in self._author_repository.get_all_authors()
                if item.id == post.author_id
            ),
            None,
        )
        if author is None:
            raise UnknownAuthorError
        if post.author_name is not None and post.author_name != author.name:
            raise AuthorNameMismatchError

        created_post = self._post_repository.create_post(
            title=post.title,
            body=post.body,
            author_id=post.author_id,
            category=category,
            cover_image=post.cover_image,
        )
        return self._to_read_model(created_post)

    @staticmethod
    def _to_read_model(post: Post) -> PostRead:
        return PostRead.model_validate(
            {
                "id": post.id,
                "title": post.title,
                "body": post.body,
                "category": post.categories[0].name,
                "authorId": post.author_id,
                "authorName": post.author.name,
                "coverImage": post.cover_image,
                "createdAt": post.created_at,
            }
        )

    