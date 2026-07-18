"""Shared pytest fixtures.

No MERN equivalent — the original app shipped with zero tests. This
sets up a fully isolated test environment: an in-memory SQLite database
(fresh schema per test, via `create_all`/`drop_all`), with `get_db`
overridden so the app under test never touches the real dev/prod
database.
"""

import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app


@pytest_asyncio.fixture
async def test_engine():
    """A fresh in-memory SQLite database per test.

    `StaticPool` is required for in-memory SQLite so the same connection
    (and therefore the same in-memory DB) is reused across the multiple
    async connections a single test may open — without it, each new
    connection would see a brand new, empty in-memory database.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(bind=test_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(test_engine) -> AsyncGenerator[AsyncClient, None]:
    """An httpx AsyncClient wired directly to the FastAPI app (ASGI
    transport, no real network socket), with `get_db` overridden to use
    the isolated in-memory test database.

    A single `AsyncClient` instance persists cookies across requests
    within a test (matching real browser behavior), which is essential
    for testing the cookie-based auth flow (register/login -> cookie set
    -> subsequent authenticated request uses that cookie automatically).
    """
    session_factory = async_sessionmaker(bind=test_engine, expire_on_commit=False)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
def unique_email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.com"


@pytest_asyncio.fixture
async def registered_user(client: AsyncClient, unique_email: str) -> dict:
    """Registers a fresh user and returns their credentials. The
    `client` fixture's cookie jar now holds a valid accessToken cookie
    for this user, so subsequent requests on the SAME `client` in a test
    are already authenticated.
    """
    payload = {"name": "Test User", "email": unique_email, "password": "Password123"}
    response = await client.post("/api/auth/register", json=payload)
    assert response.status_code == 200, response.text
    return payload
