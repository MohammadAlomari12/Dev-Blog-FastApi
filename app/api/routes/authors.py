from fastapi import APIRouter, Depends

from app.api.dependencies import get_authors_controller
from app.controllers.authors_controller import AuthorsController
from app.schemas import AuthorRead

router = APIRouter(prefix="/authors", tags=["authors"])


@router.get("", response_model=list[AuthorRead])
def list_authors(
    controller: AuthorsController = Depends(get_authors_controller),
) -> list[AuthorRead]:
    return controller.list_authors()


