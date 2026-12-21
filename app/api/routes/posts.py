from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.dependencies import get_current_author, get_posts_controller
from app.controllers.posts_controller import PostsController
from app.infrastructure.database.models import Author
from app.schemas import PostCreate, PostPage, PostRead
from app.core.ratelimiter import limiter
router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("/{post_id}", response_model=PostRead)
@limiter.limit("100/minute")
def get_post(
    request: Request,
    post_id: int,
    controller: PostsController = Depends(get_posts_controller),
) -> PostRead:
    return controller.get_post(post_id)


@router.get("", response_model=PostPage)
@limiter.limit("100/minute")
def list_posts(
    request: Request,
    q: str | None = None,
    category: str | None = None,
    author_id: int | None = Query(None, gt=0),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    page_size: int | None = Query(
        None,
        ge=1,
        le=100,
        deprecated=True,
        description="Deprecated alias for limit.",
    ),
    controller: PostsController = Depends(get_posts_controller),
) -> PostPage:
    if "limit" in request.query_params and "page_size" in request.query_params:
        raise HTTPException(
            status_code=422,
            detail="Specify either limit or page_size, not both",
        )
    if q is not None:
        q = q.strip()
        if not q:
            raise HTTPException(
                status_code=422, detail="Search query must not be blank"
            )
    if category is not None and not category.strip():
        raise HTTPException(status_code=422, detail="Category must not be blank")
    effective_page_size = page_size if page_size is not None else limit
    return controller.list_posts(
        page, effective_page_size, q=q, category=category, author_id=author_id
    )


@router.post(
    "",
    response_model=PostRead,
    status_code=201,
    responses={
        401: {"description": "Authentication is required."},
        403: {"description": "An approved Author account is required."},
    },
)
@limiter.limit("100/minute")
def create_post(
    request: Request,
    post: PostCreate,
    controller: PostsController = Depends(get_posts_controller),
    current_author: Author = Depends(get_current_author),
) -> PostRead:
    return controller.create_post(post, author_id=current_author.id)
