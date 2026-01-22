from uuid import UUID

from app.core.errors import AuthenticationError, ConflictError, RateLimitError
from app.core.redis import RedisRateLimiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user import UserRepositoryProtocol
from app.schemas.auth import TokenResponse


class AuthService:
    def __init__(
        self,
        user_repo: UserRepositoryProtocol,
        rate_limiter: RedisRateLimiter,
    ) -> None:
        self._user_repo = user_repo
        self._rate_limiter = rate_limiter

    async def register(self, email: str, password: str) -> TokenResponse:
        existing = await self._user_repo.get_by_email(email)
        if existing is not None:
            raise ConflictError(
                message="Email already registered",
                details={"email": email},
            )

        password_hash = hash_password(password)
        user = await self._user_repo.create(email=email, password_hash=password_hash)
        token = create_access_token(user.id)
        return TokenResponse(access_token=token)

    async def login(self, email: str, password: str) -> TokenResponse:
        allowed, retry_after = await self._rate_limiter.check_rate_limit(email)
        if not allowed:
            raise RateLimitError(retry_after_seconds=retry_after)

        user = await self._user_repo.get_by_email(email)
        if user is None:
            await self._rate_limiter.record_failure(email)
            raise AuthenticationError()

        if not verify_password(password, user.password_hash):
            await self._rate_limiter.record_failure(email)
            raise AuthenticationError()

        await self._rate_limiter.reset(email)
        token = create_access_token(user.id)
        return TokenResponse(access_token=token)

    async def get_user_by_id(self, user_id: UUID) -> User | None:
        return await self._user_repo.get_by_id(user_id)
