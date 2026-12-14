import logging
from datetime import datetime

from pydantic import ValidationError

from app.data.json_file import JsonFile
from app.exceptions import DataStoreError
from app.schemas import AuthorRead, ContentData, PostCreate, PostRead

logger = logging.getLogger(__name__)


class ContentRepository:
    def __init__(self, json_file: JsonFile) -> None:
        self._json_file = json_file

    def get_content(self) -> ContentData:
        return self._validate_content(self._json_file.read())

    def get_posts_page(
        self,
        *,
        offset: int,
        limit: int,
        q: str | None = None,
        category: str | None = None,
        author_id: int | None = None,
    ) -> tuple[list[AuthorRead], list[PostRead], int]:
        seen_categories: set[str] = set()
        search = q.casefold() if q is not None else None

        def parse_post(value: object) -> PostRead:
            post = PostRead.model_validate(value)
            seen_categories.add(post.category)
            return post

        def matches_post(post: PostRead) -> bool:
            return (
                (
                    search is None
                    or search in post.title.casefold()
                    or search in post.body.casefold()
                )
                and (category is None or post.category == category)
                and (author_id is None or post.author_id == author_id)
            )

        try:
            fields, posts, total = self._json_file.read_array_page(
                array_field="posts",
                retained_fields={"Author", "Category"},
                offset=offset,
                limit=limit,
                parse_item=parse_post,
                matches=matches_post,
            )
        except ValidationError as error:
            logger.error("Stored post does not match the expected schema.")
            raise DataStoreError("Data store unavailable.") from error

        content = self._validate_content(
            {
                "Author": fields["Author"],
                "Category": fields["Category"],
                "posts": posts,
            }
        )
        self._validate_post_categories(seen_categories, content.category_names)
        return content.authors, content.posts, total

    def create_post(
        self,
        post: PostCreate,
        author: AuthorRead,
        created_at: datetime,
    ) -> PostRead:
        def append_post(
            document: dict[str, object],
        ) -> tuple[dict[str, object], PostRead]:
            content = self._validate_content(document)
            post_id = max(
                (existing_post.id for existing_post in content.posts),
                default=0,
            ) + 1
            created_post = PostRead(
                **post.model_dump(exclude={"author_name"}),
                id=post_id,
                created_at=created_at,
                author_name=author.name,
            )
            posts = document["posts"]
            if not isinstance(posts, list):
                logger.error("Stored posts data must be a list.")
                raise DataStoreError("Data store unavailable.")
            posts.append(
                {
                    "id": created_post.id,
                    "title": created_post.title,
                    "body": created_post.body,
                    "category": created_post.category,
                    "authorId": created_post.author_id,
                    "coverImage": created_post.cover_image,
                    "createdAt": created_post.created_at.isoformat(),
                }
            )
            return document, created_post

        return self._json_file.update(append_post)

    @staticmethod
    def _validate_content(document: dict[str, object]) -> ContentData:
        try:
            content = ContentData.model_validate(document)
        except ValidationError as error:
            logger.error("Configured JSON data does not match the expected schema.")
            raise DataStoreError("Data store unavailable.") from error
        ContentRepository._validate_post_categories(
            {post.category for post in content.posts},
            content.category_names,
        )
        return content

    @staticmethod
    def _validate_post_categories(
        post_categories: set[str],
        categories: list[str],
    ) -> None:
        if not post_categories.issubset(categories):
            logger.error("Stored post references a category not in the catalog.")
            raise DataStoreError("Data store unavailable.")
