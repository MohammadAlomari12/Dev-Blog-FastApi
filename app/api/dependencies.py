from typing import Annotated

from app.services.auth import AuthService
from app.services.accounts_service import AccountsService
from app.services.admin_service import AdminService
from app.controllers.admin_controller import AdminController
from app.controllers.auth_controller import AuthController

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from jose import JWTError, jwt

from app.core.config import settings
from app.core.security import ACCESS_TOKEN_COOKIE_NAME
from app.infrastructure.database.session import SessionLocal
from app.infrastructure.database.models import Admin, Author, User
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


def get_auth_service(
    db: Annotated[Session, Depends(get_db)],
) -> AuthService:
    return AuthService(AuthRepository(db))


def get_accounts_service(
    db: Annotated[Session, Depends(get_db)],
) -> AccountsService:
    return AccountsService(AuthRepository(db))


def get_admin_service(
    accounts_service: Annotated[
        AccountsService,
        Depends(get_accounts_service),
    ],
) -> AdminService:
    return AdminService(accounts_service)


# --------------------------------------------------
# Authentication dependency
# --------------------------------------------------

bearer_scheme = HTTPBearer(auto_error=False)
cookie_scheme = APIKeyCookie(
    name=ACCESS_TOKEN_COOKIE_NAME,
    scheme_name="AccessTokenCookie",
    description="HttpOnly access_token cookie set by POST /auth/login.",
    auto_error=False,
)


def get_current_account(
    token: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    cookie_token: Annotated[str | None, Depends(cookie_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User | Author | Admin:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    credential = token.credentials if token is not None else cookie_token
    if credential is None:
        raise credentials_exception

    try:
        payload = jwt.decode(
            credential,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )

        username = payload.get("sub")
        session_version = payload.get("session_version", 0)

        if not isinstance(username, str) or not isinstance(session_version, int):
            raise credentials_exception

    except JWTError:
        raise credentials_exception

    try:
        return auth_service.get_approved_account(username, session_version)
    except ValueError:
        raise credentials_exception
    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error


def get_current_author(
    account: Annotated[User | Author | Admin, Depends(get_current_account)],
) -> Author:
    if not isinstance(account, Author):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An approved Author account is required",
        )
    return account


def get_current_admin(
    account: Annotated[User | Author | Admin, Depends(get_current_account)],
) -> Admin:
    if not isinstance(account, Admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An approved Admin account is required",
        )
    return account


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
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthController:
    return AuthController(auth_service)


def get_admin_controller(
    admin_service: Annotated[
        AdminService,
        Depends(get_admin_service),
    ],
) -> AdminController:
    return AdminController(admin_service)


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