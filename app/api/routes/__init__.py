from fastapi import APIRouter

from app.api.routes import accounts, auth, authors, categories, posts, root

router = APIRouter()
router.include_router(root.router)
router.include_router(posts.router)
router.include_router(authors.router)
router.include_router(categories.router)
router.include_router(auth.router)
router.include_router(accounts.router)
