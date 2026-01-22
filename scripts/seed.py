import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.logging import get_logger, setup_logging
from app.core.redis import RedisCache, RedisRateLimiter, get_redis, close_redis
from app.db.session import get_session, init_db, close_db
from app.repositories.address import AddressRepository
from app.repositories.user import UserRepository
from app.services.address import AddressService
from app.services.auth import AuthService
from app.schemas.address import AddressInput


logger = get_logger(__name__)


SEED_USER_EMAIL = "test@example.com"
SEED_USER_PASSWORD = "password123"

SEED_ADDRESS = AddressInput(
    name="John Doe",
    phone="555-123-4567",
    company_name="Acme Corp",
    address_line1="123 Main Street",
    address_line2="Suite 100",
    city_locality="Austin",
    state_province="TX",
    postal_code="78701",
    country_code="US",
)


async def seed_database() -> None:
    setup_logging()
    init_db()
    redis_client = await get_redis()

    logger.info("Starting database seed")

    async for session in get_session():
        async with session.begin():
            user_repo = UserRepository(session)
            rate_limiter = RedisRateLimiter(redis_client)
            auth_service = AuthService(user_repo, rate_limiter)

            existing = await user_repo.get_by_email(SEED_USER_EMAIL)
            if existing:
                logger.info(f"User {SEED_USER_EMAIL} already exists, skipping user creation")
                user_id = existing.id
            else:
                token_response = await auth_service.register(
                    email=SEED_USER_EMAIL,
                    password=SEED_USER_PASSWORD,
                )
                user = await user_repo.get_by_email(SEED_USER_EMAIL)
                if user is None:
                    raise RuntimeError("Failed to create seed user")
                user_id = user.id
                logger.info(f"Created user: {SEED_USER_EMAIL}")

            address_repo = AddressRepository(session)
            cache = RedisCache(redis_client)
            address_service = AddressService(address_repo, cache)

            results = await address_service.validate_addresses(
                user_id=user_id,
                addresses=[SEED_ADDRESS],
            )

            for result in results:
                logger.info(f"Created address validation: status={result.status}")

    await close_redis()
    await close_db()
    logger.info("Database seed completed")


def main() -> None:
    asyncio.run(seed_database())


if __name__ == "__main__":
    main()
