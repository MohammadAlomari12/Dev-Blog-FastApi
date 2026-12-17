from app.infrastructure.database.repositories.author_repository import AuthorRepository
from app.schemas import AuthorRead


class AuthorsService:
    def __init__(self, repository: AuthorRepository) -> None:
        self._repository = repository

    def list_authors(self) -> list[AuthorRead]:
        authors = self._repository.get_all_authors()
        return [
            AuthorRead(
                id=author.id,
                name=author.name,
                role=author.role.value,
                post_count=post_count,
            )
            for author, post_count in authors
        ]
    def get_author_by_id(self, author_id: int) -> AuthorRead | None:
        author = self._repository.get_author_by_id(author_id)
        if author is None:
            return None
        author, post_count = author
        return AuthorRead(
            id=author.id,
            name=author.name,
            role=author.role.value,
            post_count=post_count,
        )
