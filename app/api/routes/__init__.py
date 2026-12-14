from fastapi import APIRouter

from app.api.routes import authors, categories, posts, root

router = APIRouter()
router.include_router(root.router)
router.include_router(posts.router)
router.include_router(authors.router)
router.include_router(categories.router)
