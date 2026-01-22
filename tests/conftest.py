import os
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, DatabaseSettings, RedisSettings, JWTSettings, RateLimitSettings, SentrySettings, get_settings
from app.core.redis import get_redis
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.models.user import User
from app.repositories.user import UserRepository
from app.repositories.address import AddressRepository


TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://admin:admin@127.0.0.1:5433/postgres",
)


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(
        database=DatabaseSettings(url=TEST_DATABASE_URL),
        jwt=JWTSettings(secret_key="test-secret-key-for-testing-only"),
        redis=RedisSettings(),
        rate_limit=RateLimitSettings(),
        sentry=SentrySettings(enabled=False),
        debug=True,
    )


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def mock_redis() -> AsyncMock:
    mock = AsyncMock()
    mock.get.return_value = None
    mock.set.return_value = None
    mock.delete.return_value = None
    mock.exists.return_value = 0
    mock.ttl.return_value = -1
    mock.incr.return_value = 1
    mock.expire.return_value = True
    mock_pipeline = AsyncMock()
    mock_pipeline.execute = AsyncMock(return_value=[1, True])
    mock.pipeline.return_value = mock_pipeline
    return mock


@pytest_asyncio.fixture(scope="function")
async def client(test_session: AsyncSession, mock_redis: AsyncMock) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield test_session

    async def override_get_redis() -> Any:
        return mock_redis

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_redis] = override_get_redis

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def mock_user() -> User:
    return User(
        id=uuid4(),
        email="mock@example.com",
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$hash",
    )


@pytest.fixture
def user_repo_factory(test_session: AsyncSession):
    def factory() -> UserRepository:
        return UserRepository(test_session)
    return factory


@pytest.fixture
def address_repo_factory(test_session: AsyncSession):
    def factory() -> AddressRepository:
        return AddressRepository(test_session)
    return factory
