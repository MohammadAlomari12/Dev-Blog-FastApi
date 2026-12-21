
import pytest
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_current_account, get_current_admin, get_db
from app.core.enums import AccountStatus, UserRole
from app.infrastructure.database.base import Base
from app.infrastructure.database.models import Admin, Author, Category
from app.main import app


class TestSettings(BaseSettings):
    test_database_url: str

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


test_settings = TestSettings()
engine = create_engine(test_settings.test_database_url)

TestingSessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    autocommit=False,
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as session:
        session.add(
            Author(
                id=1,
                name="Test Author",
                role=UserRole.AUTHOR,
                username="test.author",
                password_hash="not-a-real-hash",
                status=AccountStatus.APPROVED,
            )
        )
        session.add(
            Admin(
                id=2,
                name="Test Admin",
                role=UserRole.ADMIN,
                username="test.admin",
                password_hash="not-a-real-hash",
                status=AccountStatus.APPROVED,
            )
        )
        session.add(Category(name="Test Category"))
        session.commit()

    yield

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def session():
    connection = engine.connect()
    transaction = connection.begin()
    db = TestingSessionLocal(bind=connection, join_transaction_mode="create_savepoint")

    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(session):
    def get_session_override():
        yield session

    def get_current_author_override():
        author = session.get(Author, 1)
        assert author is not None
        return author

    def get_current_admin_override():
        admin = session.get(Admin, 2)
        assert admin is not None
        return admin

    app.dependency_overrides[get_db] = get_session_override
    app.dependency_overrides[get_current_account] = get_current_author_override
    app.dependency_overrides[get_current_admin] = get_current_admin_override

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
