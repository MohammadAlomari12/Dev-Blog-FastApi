from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_categories_controller
from app.controllers.categories_controller import CategoriesController
from app.core.ratelimiter import limiter
router = APIRouter(prefix="/categories", tags=["categories"])

@router.get("", response_model=list[str])
@limiter.limit("100/minute")
def list_categories(
    request: Request,
    controller: CategoriesController = Depends(get_categories_controller),
) -> list[str]:
    return controller.list_categories()

