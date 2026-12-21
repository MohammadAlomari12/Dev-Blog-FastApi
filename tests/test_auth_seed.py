from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import (
    get_admin_controller,
    get_auth_controller,
    get_current_author,
    get_db,
    get_posts_controller,
)
from app.api.routes.accounts import router as accounts_router
from app.api.routes.auth import router as auth_router
from app.api.routes.authors import router as authors_router
from app.api.routes.posts import router as posts_router
from app.core.config import settings
from app.core.enums import AccountStatus, UserRole
from app.core.security import (
    ACCESS_TOKEN_COOKIE_NAME,
    create_access_token,
    hash_password,
)
from app.infrastructure.database.base import Base
from app.infrastructure.database.models import Admin, Author, Category, Post, User
from app.infrastructure.database.seed import seed_database
from app.main import create_app
from app.schemas import PostCreate, PostRead, UserRead
from app.services.accounts_service import AccountsService
from app.services.auth import AuthService


def test_cors_allows_next_origin_with_credentials() -> None:
    with TestClient(create_app()) as client:
        response = client.options(
            "/auth/login",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["access-control-allow-credentials"] == "true"


class StubAuthController:
    registered: tuple[str, str, str, UserRole] | None = None
    logged_out_token: str | None = None

    def login(self, username: str, password: str) -> str:
        return "signed-token"

    def register(
        self,
        username: str,
        password: str,
        name: str,
        role: UserRole,
    ) -> None:
        self.registered = (username, password, name, role)

    def logout(self, token: str | None) -> None:
        self.logged_out_token = token


def test_login_sets_cookie_without_returning_token_body(monkeypatch) -> None:
    monkeypatch.setattr(settings, "cookie_secure", True)
    application = FastAPI()
    application.include_router(auth_router)
    application.dependency_overrides[get_auth_controller] = StubAuthController

    with TestClient(application) as client:
        response = client.post(
            "/auth/login",
            json={"username": "approved.author", "password": "password"},
        )

    assert response.status_code == 204
    assert response.content == b""
    cookie = response.headers["set-cookie"].lower()
    assert f"{ACCESS_TOKEN_COOKIE_NAME}=signed-token" in cookie
    assert "httponly" in cookie
    assert "path=/" in cookie
    assert "samesite=lax" in cookie
    assert "secure" in cookie


def test_logout_clears_access_token_cookie() -> None:
    auth_controller = StubAuthController()
    application = FastAPI()
    application.include_router(auth_router)
    application.dependency_overrides[get_auth_controller] = lambda: auth_controller

    with TestClient(application) as client:
        response = client.post(
            "/auth/logout",
            headers={"Authorization": "Bearer token-to-revoke"},
        )

    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 204
    assert f"{ACCESS_TOKEN_COOKIE_NAME}=" in cookie
    assert "max-age=0" in cookie
    assert "path=/" in cookie
    assert "samesite=lax" in cookie
    assert auth_controller.logged_out_token == "token-to-revoke"


def test_current_author_accepts_cookie_or_bearer_token() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, expire_on_commit=False)
    with test_session() as session:
        session.add(
            Author(
                name="Cookie Author",
                role=UserRole.AUTHOR,
                username="cookie.author",
                password_hash="not-used",
                status=AccountStatus.APPROVED,
            )
        )
        session.commit()

    def override_get_db():
        with test_session() as session:
            yield session

    application = FastAPI()

    @application.get("/protected")
    def protected(author: Author = Depends(get_current_author)) -> dict[str, str]:
        return {"username": author.username}

    application.dependency_overrides[get_db] = override_get_db
    token = create_access_token("cookie.author")

    with TestClient(application) as client:
        client.cookies.set(ACCESS_TOKEN_COOKIE_NAME, token)
        cookie_response = client.get("/protected")
        client.cookies.clear()
        bearer_response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )
        missing_token_response = client.get("/protected")

    assert cookie_response.status_code == 200
    assert bearer_response.status_code == 200
    assert missing_token_response.status_code == 401
    engine.dispose()


def test_registration_accepts_json_body() -> None:
    auth_controller = StubAuthController()
    application = FastAPI()
    application.include_router(auth_router)
    application.dependency_overrides[get_auth_controller] = lambda: auth_controller

    with TestClient(application) as client:
        response = client.post(
            "/auth/register",
            json={
                "username": "new.user",
                "password": "password",
                "name": "New User",
                "role": "user",
            },
        )

    assert response.status_code == 200
    assert auth_controller.registered == (
        "new.user",
        "password",
        "New User",
        UserRole.USER,
    )


def test_registration_moderation_post_authorization_and_logout() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, expire_on_commit=False)
    with test_session() as session:
        session.add(
            Author(
                name="Existing Author",
                role=UserRole.AUTHOR,
                username="existing.author",
                password_hash=hash_password("admin-password"),
                status=AccountStatus.APPROVED,
            )
        )
        session.add(
            Admin(
                name="Existing Admin",
                role=UserRole.ADMIN,
                username="existing.admin",
                password_hash=hash_password("admin-password"),
                status=AccountStatus.APPROVED,
            )
        )
        session.add(Category(name="Testing"))
        session.commit()

    def override_get_db():
        with test_session() as session:
            yield session

    application = FastAPI()
    application.include_router(auth_router)
    application.include_router(accounts_router)
    application.include_router(authors_router)
    application.include_router(posts_router)
    application.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(application) as client:
            existing_author_login = client.post(
                "/auth/login",
                json={
                    "username": "existing.author",
                    "password": "admin-password",
                },
            )
            assert existing_author_login.status_code == 204
            admin_login = client.post(
                "/auth/login",
                json={
                    "username": "existing.admin",
                    "password": "admin-password",
                },
            )
            assert admin_login.status_code == 204
            admin_token = admin_login.cookies[ACCESS_TOKEN_COOKIE_NAME]
            assert client.get("/auth/capabilities").json() == {
                "authenticated": True,
                "can_create_post": False,
                "can_manage_users": True,
            }

            author_registration = client.post(
                "/auth/register",
                json={
                    "username": "pending.author",
                    "password": "author-password",
                    "name": "Pending Author",
                    "role": "author",
                },
            )
            user_registration = client.post(
                "/auth/register",
                json={
                    "username": "pending.user",
                    "password": "user-password",
                    "name": "Pending User",
                    "role": "user",
                },
            )
            rejected_author_registration = client.post(
                "/auth/register",
                json={
                    "username": "rejected.author",
                    "password": "rejected-password",
                    "name": "Rejected Author",
                    "role": "author",
                },
            )
            assert author_registration.status_code == 200
            assert user_registration.status_code == 200
            assert rejected_author_registration.status_code == 200
            assert client.post(
                "/auth/register",
                json={
                    "username": "pending.user",
                    "password": "other-password",
                    "name": "Duplicate Across Account Types",
                    "role": "author",
                },
            ).status_code == 409
            assert [
                author["name"] for author in client.get("/authors").json()
            ] == ["Existing Author"]

            accounts_response = client.get(
                "/accounts",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            accounts = accounts_response.json()
            assert accounts_response.status_code == 200
            assert all("password_hash" not in account for account in accounts)
            pending_author = next(
                account
                for account in accounts
                if account["username"] == "pending.author"
            )
            pending_user = next(
                account
                for account in accounts
                if account["username"] == "pending.user"
            )
            assert (
                pending_author["account_type"],
                pending_author["display_name"],
                pending_author["status"],
            ) == ("author", "Pending Author", "pending")
            assert (
                pending_user["account_type"],
                pending_user["display_name"],
                pending_user["status"],
            ) == ("user", "Pending User", "pending")

            assert client.post(
                "/auth/login",
                json={
                    "username": "pending.author",
                    "password": "author-password",
                },
            ).status_code == 403
            assert client.post(
                "/auth/login",
                json={
                    "username": "pending.user",
                    "password": "user-password",
                },
            ).status_code == 403
            assert client.post(
                "/accounts/author/rejected.author/reject",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code == 204
            assert client.post(
                "/auth/login",
                json={
                    "username": "rejected.author",
                    "password": "rejected-password",
                },
            ).status_code == 403

            approve_response = client.post(
                "/accounts/author/pending.author/approve",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert approve_response.status_code == 204
            assert {
                author["name"] for author in client.get("/authors").json()
            } == {"Existing Author", "Pending Author"}
            author_login = client.post(
                "/auth/login",
                json={
                    "username": "pending.author",
                    "password": "author-password",
                },
            )
            assert author_login.status_code == 204
            author_token = author_login.cookies[ACCESS_TOKEN_COOKIE_NAME]
            assert client.get("/auth/capabilities").json() == {
                "authenticated": True,
                "can_create_post": True,
                "can_manage_users": False,
            }

            post_response = client.post(
                "/posts",
                json={
                    "title": "Created by approved author",
                    "body": "Post body",
                    "category": "Testing",
                },
            )
            assert post_response.status_code == 201
            assert post_response.json()["author_id"] == 2
            assert client.get("/accounts").status_code == 403
            assert client.get("/accounts/users").status_code == 403
            assert client.post(
                "/accounts/user/pending.user/approve",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code == 204

            logout_response = client.post("/auth/logout")
            assert logout_response.status_code == 204
            client.cookies.clear()
            assert client.get(
                "/accounts",
                headers={"Authorization": f"Bearer {author_token}"},
            ).status_code == 401

            user_login = client.post(
                "/auth/login",
                json={
                    "username": "pending.user",
                    "password": "user-password",
                },
            )
            assert user_login.status_code == 204
            assert client.get("/auth/capabilities").json() == {
                "authenticated": True,
                "can_create_post": False,
                "can_manage_users": False,
            }
            assert client.get("/accounts").status_code == 403
            assert client.get("/accounts/users").status_code == 403
            assert client.post(
                "/accounts/user/pending.user/approve",
            ).status_code == 403
            assert client.post(
                "/posts",
                json={
                    "title": "Normal users cannot post",
                    "body": "Post body",
                    "category": "Testing",
                },
            ).status_code == 403

            assert client.post(
                "/accounts/user/pending.user/reject",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code == 409
            assert client.delete(
                "/accounts/user/pending.user",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code == 204

        with test_session() as session:
            user = session.scalar(
                select(User).where(User.username == "pending.user")
            )
            author = session.scalar(
                select(Author).where(Author.username == "pending.author")
            )
            assert user is not None
            assert user.status == AccountStatus.DELETED
            assert user.role == UserRole.USER
            assert author is not None
            assert author.status == AccountStatus.APPROVED
            assert author.role == UserRole.AUTHOR
            assert session.scalar(
                select(User).where(User.username == "pending.author")
            ) is None
    finally:
        engine.dispose()


def test_auth_openapi_documents_registration_and_cookie_contract() -> None:
    openapi = create_app().openapi()
    register_schema = openapi["paths"]["/auth/register"]["post"]["requestBody"]
    register_ref = register_schema["content"]["application/json"]["schema"]["$ref"]
    register_name = register_ref.rsplit("/", 1)[-1]
    registration = openapi["components"]["schemas"][register_name]
    assert registration["properties"]["role"]["enum"] == ["user", "author"]
    assert "role" in registration["required"]

    login_operation = openapi["paths"]["/auth/login"]["post"]
    assert "204" in login_operation["responses"]
    assert openapi["components"]["securitySchemes"]["AccessTokenCookie"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": ACCESS_TOKEN_COOKIE_NAME,
        "description": "HttpOnly access_token cookie set by POST /auth/login.",
    }
    assert openapi["components"]["securitySchemes"]["HTTPBearer"] == {
        "type": "http",
        "scheme": "bearer",
    }
    capabilities_schema_ref = openapi["paths"]["/auth/capabilities"]["get"][
        "responses"
    ]["200"]["content"]["application/json"]["schema"]["$ref"]
    capabilities_schema_name = capabilities_schema_ref.rsplit("/", 1)[-1]
    assert (
        openapi["components"]["schemas"][capabilities_schema_name]["properties"][
            "can_create_post"
        ]["type"]
        == "boolean"
    )
    assert openapi["components"]["schemas"][capabilities_schema_name]["properties"][
        "authenticated"
    ]["type"] == "boolean"
    assert openapi["components"]["schemas"][capabilities_schema_name]["properties"][
        "can_manage_users"
    ]["type"] == "boolean"


def test_user_moderation_routes_require_authentication() -> None:
    application = FastAPI()
    application.include_router(auth_router)
    application.include_router(accounts_router)
    application.dependency_overrides[get_auth_controller] = lambda: None
    application.dependency_overrides[get_admin_controller] = lambda: None

    with TestClient(application) as client:
        responses = [
            client.get("/auth/capabilities"),
            client.get("/accounts/users"),
            client.post("/accounts/user/pending.user/approve"),
            client.post("/accounts/user/pending.user/reject"),
            client.delete("/accounts/user/pending.user"),
        ]

    assert [response.status_code for response in responses] == [401] * 5


class UserRepositoryStub:
    def __init__(self, status: AccountStatus) -> None:
        self.user = User(
            id=1,
            name="Existing User",
            username="existing.user",
            password_hash="not-used",
            role=UserRole.USER,
            status=status,
        )
        self.updated_status: AccountStatus | None = None

    def get_user_by_username(self, username: str) -> User:
        return self.user

    def get_users(self) -> list[User]:
        return [self.user]

    def update_user_status(self, user: User, status: AccountStatus) -> User:
        user.status = status
        self.updated_status = status
        return user


def test_get_approved_author_uses_repository_and_rejects_unapproved_author() -> None:
    class AuthorRepositoryStub:
        def __init__(self, status: AccountStatus) -> None:
            self.author = Author(
                id=1,
                name="Existing Author",
                username="existing.author",
                password_hash="not-used",
                role=UserRole.AUTHOR,
                status=status,
            )

        def get_author_by_username(self, username: str) -> Author:
            return self.author

    approved_repository = AuthorRepositoryStub(AccountStatus.APPROVED)
    approved_author = AuthService(approved_repository).get_approved_author(
        "existing.author"
    )
    assert approved_author is approved_repository.author

    pending_repository = AuthorRepositoryStub(AccountStatus.PENDING)
    with pytest.raises(PermissionError, match="not approved"):
        AuthService(pending_repository).get_approved_author("existing.author")


@pytest.mark.parametrize(
    "status",
    [AccountStatus.APPROVED, AccountStatus.REJECTED, AccountStatus.DELETED],
)
def test_only_pending_users_can_be_approved(status: AccountStatus) -> None:
    repository = UserRepositoryStub(status)

    with pytest.raises(PermissionError, match="Only pending accounts"):
        AccountsService(repository).approve_user("existing.user")

    assert repository.updated_status is None


def test_pending_user_can_be_approved() -> None:
    repository = UserRepositoryStub(AccountStatus.PENDING)

    AccountsService(repository).approve_user("existing.user")

    assert repository.user.status == AccountStatus.APPROVED
    assert repository.updated_status == AccountStatus.APPROVED


def test_list_users_returns_safe_read_models() -> None:
    repository = UserRepositoryStub(AccountStatus.PENDING)

    users = AccountsService(repository).list_users()

    assert users == [
        UserRead(
            id=1,
            name="Existing User",
            role=UserRole.USER.value,
            status=AccountStatus.PENDING.value,
            username="existing.user",
        )
    ]
    assert "password_hash" not in users[0].model_dump()


@pytest.mark.parametrize(
    ("operation", "expected_status"),
    [
        ("reject_user", AccountStatus.REJECTED),
        ("delete_user", AccountStatus.DELETED),
    ],
)
def test_user_moderation_changes_status(
    operation: str,
    expected_status: AccountStatus,
) -> None:
    repository = UserRepositoryStub(AccountStatus.PENDING)

    getattr(AccountsService(repository), operation)("existing.user")

    assert repository.user.status == expected_status
    assert repository.updated_status == expected_status


def test_create_post_route_requires_authentication() -> None:
    application = FastAPI()
    application.include_router(posts_router)
    application.dependency_overrides[get_posts_controller] = lambda: None

    with TestClient(application) as client:
        response = client.post(
            "/posts",
            json={
                "title": "A test post",
                "body": "Post body",
                "category": "Testing",
                "authorId": 1,
            },
        )

    assert response.status_code == 401


def test_create_post_uses_authenticated_author() -> None:
    author = Author(
        id=1,
        name="Approved Author",
        role=UserRole.AUTHOR,
        username="approved.author",
        password_hash="not-used",
        status=AccountStatus.APPROVED,
    )

    class StubPostsController:
        received_post: PostCreate | None = None
        received_author_id: int | None = None

        def create_post(self, post: PostCreate, author_id: int) -> PostRead:
            self.received_post = post
            self.received_author_id = author_id
            return PostRead(
                id=1,
                title=post.title,
                body=post.body,
                category=post.category,
                author_id=author_id,
                author_name=author.name,
                cover_image=post.cover_image,
                created_at=datetime.now(timezone.utc),
            )

    controller = StubPostsController()
    application = FastAPI()
    application.include_router(posts_router)
    application.dependency_overrides[get_current_author] = lambda: author
    application.dependency_overrides[get_posts_controller] = lambda: controller

    with TestClient(application) as client:
        response = client.post(
            "/posts",
            json={
                "title": "A test post",
                "body": "Post body",
                "category": "Testing",
                "authorId": 999,
                "authorName": "Spoofed Author",
            },
        )

    assert response.status_code == 201
    assert controller.received_post is not None
    assert controller.received_author_id == author.id


def test_database_seed_contains_requested_records() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, expire_on_commit=False)

    with patch(
        "app.infrastructure.database.seed.SessionLocal",
        side_effect=test_session,
    ):
        seed_database()
        seed_database()

    with test_session() as session:
        assert session.scalar(select(func.count()).select_from(Author)) == 4
        assert session.scalar(select(func.count()).select_from(Post)) == 10
        assert session.scalar(select(func.count()).select_from(Category)) == 4
        assert all(
            author.status == AccountStatus.APPROVED
            for author in session.scalars(select(Author)).all()
        )

    engine.dispose()
