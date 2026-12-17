from typing import Annotated

from app.services.auth import AuthService
from app.controllers.auth_controller import AuthController

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from jose import JWTError, jwt

from app.core.config import settings
from app.core.enums import AccountStatus
from app.infrastructure.database.session import SessionLocal
from app.infrastructure.database.models import (
    Author,
)
from app.infrastructure.database.repositories.auth_repository import AuthRepository
from app.infrastructure.database.repositories.post_repository import PostRepository
from app.infrastructure.database.repositories.category_repository import CategoryRepository
from app.infrastructure.database.repositories.author_repository import AuthorRepository

from app.services.posts_service import PostsService
from app.services.categories_service import CategoriesService
from app.services.authors_service import AuthorsService

from app.controllers.posts_controller import PostsController
from app.controllers.authors_controller import AuthorsController
from app.controllers.categories_controller import CategoriesController


# --------------------------------------------------
# Database dependency
# --------------------------------------------------

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------
# Authentication dependency
# --------------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login"
)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> Author:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )

        username: str | None = payload.get("sub")

        if username is None:
            raise credentials_exception

    except JWTError:
        raise credentials_exception

    user = db.scalar(
        select(Author).where(Author.username == username)
    )

    if user is None:
        raise credentials_exception

    if user.status != AccountStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not approved.",
        )

    return user


# --------------------------------------------------
# Controller dependencies
# --------------------------------------------------

def get_posts_controller(
    db: Annotated[Session, Depends(get_db)],
):
    repository = PostRepository(db)

    service = PostsService(
        post_repository=repository,
        author_repository=AuthorRepository(db),
        category_repository=CategoryRepository(db),
    )

    return PostsController(service)

def get_auth_controller(
        db: Annotated[Session, Depends(get_db)],
):
    repository = AuthRepository(db)

    service = AuthService(repository)

    return AuthController(service)

def get_authors_controller(
    db: Annotated[Session, Depends(get_db)],
):
    repository = AuthorRepository(db)

    service = AuthorsService(repository)

    return AuthorsController(service)


def get_categories_controller(
    db: Annotated[Session, Depends(get_db)],
):
    repository = CategoryRepository(db)

    service = CategoriesService(repository)

    return CategoriesController(service)