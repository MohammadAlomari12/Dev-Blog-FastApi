from app.services.categories_service import CategoriesService


class CategoriesController:
    def __init__(self, service: CategoriesService) -> None:
        self._service = service

    def list_categories(self) -> list[str]:
        return self._service.list_categories()
