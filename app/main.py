import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import Settings
from app.controllers.authors_controller import AuthorsController
from app.controllers.categories_controller import CategoriesController
from app.controllers.posts_controller import PostsController
from app.data.content_repository import ContentRepository
from app.data.json_file import JsonFile
from app.exceptions import DataStoreError
from app.services.authors_service import AuthorsService
from app.services.categories_service import CategoriesService
from app.services.posts_service import PostsService

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    configured_settings = settings or Settings.from_environment()
    application = FastAPI()
    repository = ContentRepository(JsonFile(configured_settings.data_file))
    application.state.posts_controller = PostsController(PostsService(repository))
    application.state.authors_controller = AuthorsController(
        AuthorsService(repository)
    )
    application.state.categories_controller = CategoriesController(
        CategoriesService(repository)
    )
    application.include_router(router)

    @application.exception_handler(DataStoreError)
    async def handle_data_store_error(
        _request: Request,
        _error: DataStoreError,
    ) -> JSONResponse:
        logger.error("A request could not access the configured data store.")
        return JSONResponse(
            status_code=500,
            content={"detail": "Data store unavailable"},
        )

    return application


app = create_app()
