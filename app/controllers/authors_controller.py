from app.schemas import AuthorRead
from app.services.authors_service import AuthorsService


class AuthorsController:
    def __init__(self, service: AuthorsService) -> None:
        self._service = service

    def list_authors(self) -> list[AuthorRead]:
        return self._service.list_authors()
