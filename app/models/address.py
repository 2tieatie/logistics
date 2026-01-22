from typing import Any, Literal
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


AddressStatus = Literal["verified", "unverified", "warning", "error"]


class AddressValidation(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "address_validations"

    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String(20))
    original_address: Mapped[dict[str, Any]] = mapped_column(JSONB)
    matched_address: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)

    __table_args__ = (
        Index("ix_address_validations_created_by_created_at", "created_by", "created_at"),
    )
