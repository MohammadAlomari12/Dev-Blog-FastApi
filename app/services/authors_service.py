from app.data.content_repository import ContentRepository
from app.schemas import AuthorRead


class AuthorsService:
    def __init__(self, repository: ContentRepository) -> None:
        self._repository = repository

    def list_authors(self) -> list[AuthorRead]:
        return self._repository.get_content().authors
