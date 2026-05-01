"""
Pytest configuration and shared fixtures for the inventory management system tests.

Provides:
- test_db: SQLite in-memory database session (function scope)
- client: FastAPI TestClient with get_db dependency overridden
- admin_token: JWT token for Admin Central user
- pengadaan_token: JWT token for Pengadaan user
- ruangan_token: JWT token for Ruangan user
- sample_item: A sample Item record in the test DB
- sample_request: A sample Request record in the test DB
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.db.database import Base, get_db
from app.main import app
from app.core.security import hash_password, create_access_token
from app.models.user import User, UserRole
from app.models.item import Item
from app.models.request import Request, RequestStatus

# ---------------------------------------------------------------------------
# Test database setup — SQLite in-memory
# ---------------------------------------------------------------------------

SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///./test.db"

test_engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def test_db() -> Session:
    """Provide a fresh SQLite database session for each test.

    Creates all tables before the test and drops them after, ensuring
    complete isolation between tests.

    Yields:
        Session: An active SQLAlchemy session bound to the test database.
    """
    # Import all models so their metadata is registered before create_all
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(test_db: Session) -> TestClient:
    """Provide a FastAPI TestClient with the test database injected.

    Overrides the ``get_db`` dependency so all requests use the same
    in-memory SQLite session as the test.

    Args:
        test_db: The test database session fixture.

    Yields:
        TestClient: A configured FastAPI test client.
    """

    def override_get_db():
        try:
            yield test_db
        finally:
            pass  # session lifecycle managed by test_db fixture

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helper: create a test user in the DB
# ---------------------------------------------------------------------------


def _create_user(db: Session, name: str, username: str, role: UserRole) -> User:
    """Create and persist a test user with a known password."""
    user = User(
        name=name,
        username=username,
        password_hash=hash_password("password123"),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Token fixtures (session scope — reused across tests in the same session)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def admin_token(test_db: Session) -> str:
    """JWT token for an Admin Central user.

    Creates the user in the test DB and returns a signed JWT.

    Args:
        test_db: The test database session fixture.

    Returns:
        str: A valid JWT Bearer token string.
    """
    user = _create_user(test_db, "Admin Central", "admin_central", UserRole.ADMIN_CENTRAL)
    return create_access_token({"user_id": user.id, "role": user.role.value})


@pytest.fixture(scope="function")
def pengadaan_token(test_db: Session) -> str:
    """JWT token for a Pengadaan user.

    Creates the user in the test DB and returns a signed JWT.

    Args:
        test_db: The test database session fixture.

    Returns:
        str: A valid JWT Bearer token string.
    """
    user = _create_user(test_db, "User Pengadaan", "pengadaan_user", UserRole.PENGADAAN)
    return create_access_token({"user_id": user.id, "role": user.role.value})


@pytest.fixture(scope="function")
def ruangan_token(test_db: Session) -> str:
    """JWT token for a Ruangan user.

    Creates the user in the test DB and returns a signed JWT.

    Args:
        test_db: The test database session fixture.

    Returns:
        str: A valid JWT Bearer token string.
    """
    user = _create_user(test_db, "User Ruangan", "ruangan_user", UserRole.RUANGAN)
    return create_access_token({"user_id": user.id, "role": user.role.value})


# ---------------------------------------------------------------------------
# Sample data fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def sample_item(test_db: Session) -> Item:
    """A sample inventory item persisted in the test database.

    Args:
        test_db: The test database session fixture.

    Returns:
        Item: The created Item ORM instance.
    """
    item = Item(
        name="Kertas A4",
        unit="rim",
        stock=100,
    )
    test_db.add(item)
    test_db.commit()
    test_db.refresh(item)
    return item


@pytest.fixture(scope="function")
def sample_request(test_db: Session, sample_item: Item) -> Request:
    """A sample item request persisted in the test database.

    Depends on ``sample_item`` and a Ruangan user created inline.

    Args:
        test_db: The test database session fixture.
        sample_item: The sample item fixture.

    Returns:
        Request: The created Request ORM instance.
    """
    # Create a Ruangan user to own the request
    ruangan_user = _create_user(
        test_db, "Ruangan Requester", "ruangan_requester", UserRole.RUANGAN
    )

    request = Request(
        user_id=ruangan_user.id,
        item_id=sample_item.id,
        quantity=5,
        reason="Kebutuhan operasional ruangan",
        status=RequestStatus.REQUESTED,
    )
    test_db.add(request)
    test_db.commit()
    test_db.refresh(request)
    return request
