from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.errors import AuthenticationError, ConflictError, RateLimitError
from app.core.security import hash_password
from app.core.redis import RedisRateLimiter
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.services.auth import AuthService


@pytest.fixture
def mock_user_repo() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_rate_limiter() -> AsyncMock:
    limiter = AsyncMock(spec=RedisRateLimiter)
    limiter.check_rate_limit.return_value = (True, 0)
    return limiter


@pytest.fixture
def auth_service(mock_user_repo: AsyncMock, mock_rate_limiter: AsyncMock) -> AuthService:
    return AuthService(mock_user_repo, mock_rate_limiter)


@pytest.fixture
def sample_user() -> User:
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.email = "test@example.com"
    user.password_hash = hash_password("correctpassword")
    return user


class TestAuthServiceRegister:
    async def test_register_success(
        self,
        auth_service: AuthService,
        mock_user_repo: AsyncMock,
    ) -> None:
        mock_user_repo.get_by_email.return_value = None
        new_user = MagicMock()
        new_user.id = uuid4()
        mock_user_repo.create.return_value = new_user

        result = await auth_service.register("new@example.com", "password123")

        assert isinstance(result, TokenResponse)
        assert result.token_type == "bearer"
        assert len(result.access_token) > 0
        mock_user_repo.create.assert_called_once()

    async def test_register_duplicate_email(
        self,
        auth_service: AuthService,
        mock_user_repo: AsyncMock,
        sample_user: User,
    ) -> None:
        mock_user_repo.get_by_email.return_value = sample_user

        with pytest.raises(ConflictError) as exc_info:
            await auth_service.register("test@example.com", "password123")

        assert "already registered" in exc_info.value.message


class TestAuthServiceLogin:
    async def test_login_success(
        self,
        auth_service: AuthService,
        mock_user_repo: AsyncMock,
        sample_user: User,
    ) -> None:
        mock_user_repo.get_by_email.return_value = sample_user

        result = await auth_service.login("test@example.com", "correctpassword")

        assert isinstance(result, TokenResponse)
        assert result.token_type == "bearer"

    async def test_login_user_not_found(
        self,
        auth_service: AuthService,
        mock_user_repo: AsyncMock,
    ) -> None:
        mock_user_repo.get_by_email.return_value = None

        with pytest.raises(AuthenticationError):
            await auth_service.login("nonexistent@example.com", "password")

    async def test_login_wrong_password(
        self,
        auth_service: AuthService,
        mock_user_repo: AsyncMock,
        sample_user: User,
    ) -> None:
        mock_user_repo.get_by_email.return_value = sample_user

        with pytest.raises(AuthenticationError):
            await auth_service.login("test@example.com", "wrongpassword")

    async def test_login_rate_limited(
        self,
        mock_user_repo: AsyncMock,
    ) -> None:
        rate_limiter = AsyncMock(spec=RedisRateLimiter)
        rate_limiter.check_rate_limit.return_value = (False, 300)
        service = AuthService(mock_user_repo, rate_limiter)

        with pytest.raises(RateLimitError) as exc_info:
            await service.login("test@example.com", "password")

        assert exc_info.value.details["retry_after_seconds"] == 300


class TestRedisRateLimiter:
    async def test_rate_limit_check_returns_allowed(self) -> None:
        mock_client = AsyncMock()
        mock_client.get.return_value = None
        limiter = RedisRateLimiter(mock_client)

        allowed, retry_after = await limiter.check_rate_limit("test@example.com")

        assert allowed is True
        assert retry_after == 0

    async def test_rate_limit_check_returns_blocked(self) -> None:
        mock_client = AsyncMock()
        mock_client.get.return_value = "10"
        mock_client.ttl.return_value = 300
        limiter = RedisRateLimiter(mock_client)

        allowed, retry_after = await limiter.check_rate_limit("test@example.com")

        assert allowed is False
        assert retry_after == 300

    async def test_record_failure_increments_counter(self) -> None:
        mock_client = MagicMock()
        mock_pipeline = MagicMock()
        mock_pipeline.execute = AsyncMock()
        mock_client.pipeline.return_value = mock_pipeline
        limiter = RedisRateLimiter(mock_client)

        await limiter.record_failure("test@example.com")

        mock_pipeline.incr.assert_called_once()
        mock_pipeline.expire.assert_called_once()
        mock_pipeline.execute.assert_called_once()

    async def test_reset_deletes_key(self) -> None:
        mock_client = AsyncMock()
        limiter = RedisRateLimiter(mock_client)

        await limiter.reset("test@example.com")

        mock_client.delete.assert_called_once_with("rate_limit:test@example.com")
