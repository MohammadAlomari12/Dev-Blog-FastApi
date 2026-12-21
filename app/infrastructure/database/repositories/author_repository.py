from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import AccountStatus
from app.infrastructure.database.models import Author, Post


class AuthorRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_all_authors(self) -> list[tuple[Author, int]]:
        stmt = (
            select(Author, func.count(Post.id).label("post_count"))
            .outerjoin(Post, Post.author_id == Author.id)
            .where(Author.status == AccountStatus.APPROVED)
            .group_by(Author.id)
        )
        return list(self.session.execute(stmt).tuples().all())

    def get_author_by_id(self, author_id: int) -> tuple[Author, int] | None:
        stmt = (
            select(Author, func.count(Post.id).label("post_count"))
            .outerjoin(Post, Post.author_id == Author.id)
            .where(Author.id == author_id)
            .group_by(Author.id)
        )
        return self.session.execute(stmt).tuples().first()