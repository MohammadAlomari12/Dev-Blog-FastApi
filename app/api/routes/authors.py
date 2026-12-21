from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_authors_controller
from app.controllers.authors_controller import AuthorsController
from app.schemas import AuthorRead
from app.core.ratelimiter import limiter
router = APIRouter(prefix="/authors", tags=["authors"])


@router.get("", response_model=list[AuthorRead])
@limiter.limit("100/minute")
def list_authors(
    request: Request,
    controller: AuthorsController = Depends(get_authors_controller),
) -> list[AuthorRead]:
    return controller.list_authors()


