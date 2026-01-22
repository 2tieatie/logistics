from collections.abc import AsyncGenerator
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import RedisCache, RedisRateLimiter, get_redis
from app.core.security import decode_access_token
from app.db.session import get_session
from app.models.user import User
from app.repositories.address import AddressRepository
from app.repositories.user import UserRepository
from app.services.address import AddressService
from app.services.auth import AuthService


_bearer_scheme = HTTPBearer()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_session():
        yield session


async def get_redis_client() -> Any:
    return await get_redis()


def get_rate_limiter(
    redis_client: Annotated[Any, Depends(get_redis_client)],
) -> RedisRateLimiter:
    return RedisRateLimiter(redis_client)


def get_cache(
    redis_client: Annotated[Any, Depends(get_redis_client)],
) -> RedisCache:
    return RedisCache(redis_client)


def get_user_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> UserRepository:
    return UserRepository(session)


def get_address_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AddressRepository:
    return AddressRepository(session)


async def get_auth_service(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    rate_limiter: Annotated[RedisRateLimiter, Depends(get_rate_limiter)],
) -> AuthService:
    return AuthService(user_repo, rate_limiter)


def get_address_service(
    address_repo: Annotated[AddressRepository, Depends(get_address_repository)],
    cache: Annotated[RedisCache, Depends(get_cache)],
) -> AddressService:
    return AddressService(address_repo, cache)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer_scheme)],
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> User:
    token = credentials.credentials
    user_id = decode_access_token(token)

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await user_repo.get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]
