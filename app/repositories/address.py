from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.address import AddressValidation


class AddressRepositoryProtocol(Protocol):
    async def create(
        self,
        user_id: UUID,
        status: str,
        original_address: dict[str, Any],
        matched_address: dict[str, Any] | None,
        messages: list[dict[str, Any]],
    ) -> AddressValidation: ...

    async def get_by_id(self, validation_id: UUID, user_id: UUID) -> AddressValidation | None: ...

    async def get_by_user(
        self,
        user_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AddressValidation]: ...


class AddressRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        user_id: UUID,
        status: str,
        original_address: dict[str, Any],
        matched_address: dict[str, Any] | None,
        messages: list[dict[str, Any]],
    ) -> AddressValidation:
        validation = AddressValidation(
            created_by=user_id,
            status=status,
            original_address=original_address,
            matched_address=matched_address,
            messages=messages,
        )
        self._session.add(validation)
        await self._session.flush()
        await self._session.refresh(validation)
        return validation

    async def get_by_id(self, validation_id: UUID, user_id: UUID) -> AddressValidation | None:
        stmt = select(AddressValidation).where(
            AddressValidation.id == validation_id,
            AddressValidation.created_by == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user(
        self,
        user_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AddressValidation]:
        stmt = (
            select(AddressValidation)
            .where(AddressValidation.created_by == user_id)
            .order_by(AddressValidation.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
