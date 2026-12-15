from fastapi import APIRouter, Depends

from app.api.dependencies import get_categories_controller
from app.controllers.categories_controller import CategoriesController

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[str])
def list_categories(
    controller: CategoriesController = Depends(get_categories_controller),
) -> list[str]:
    return controller.list_categories()

