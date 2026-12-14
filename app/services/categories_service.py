from app.data.content_repository import ContentRepository


class CategoriesService:
    def __init__(self, repository: ContentRepository) -> None:
        self._repository = repository

    def list_categories(self) -> list[str]:
        return self._repository.get_content().category_names
