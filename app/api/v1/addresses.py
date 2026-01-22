from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession, get_address_service
from app.schemas.address import (
    AddressValidationResult,
    ParseAddressRequest,
    ParseAddressResponse,
    ValidateAddressesRequest,
    ValidationHistoryResponse,
)
from app.services.address import AddressService


router = APIRouter(prefix="/v1/addresses", tags=["addresses"])


@router.post(
    "/validate",
    response_model=list[AddressValidationResult],
    summary="Validate addresses",
    description="Validate one or more addresses. Results are cached.",
)
async def validate_addresses(
    request: ValidateAddressesRequest,
    session: DbSession,
    current_user: CurrentUser,
    address_service: Annotated[AddressService, Depends(get_address_service)],
) -> list[AddressValidationResult]:
    async with session.begin():
        return await address_service.validate_addresses(
            user_id=current_user.id,
            addresses=request.addresses,
        )


@router.post(
    "/parse",
    response_model=ParseAddressResponse,
    summary="Parse address from raw text",
    description="Parse a freeform address string into structured components.",
)
async def parse_address(
    request: ParseAddressRequest,
    current_user: CurrentUser,
    address_service: Annotated[AddressService, Depends(get_address_service)],
) -> ParseAddressResponse:
    parsed = address_service.parse_address(request.text)
    return ParseAddressResponse(address=parsed)


@router.get(
    "/validations",
    response_model=ValidationHistoryResponse,
    summary="Get validation history",
    description="Retrieve your address validation history with pagination.",
)
async def get_validation_history(
    session: DbSession,
    current_user: CurrentUser,
    address_service: Annotated[AddressService, Depends(get_address_service)],
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> ValidationHistoryResponse:
    async with session.begin():
        validations = await address_service.get_validation_history(
            user_id=current_user.id,
            limit=limit,
            offset=offset,
        )
        return ValidationHistoryResponse(
            validations=validations,
            total=len(validations),
            limit=limit,
            offset=offset,
        )


@router.get(
    "/validations/{validation_id}",
    response_model=AddressValidationResult,
    summary="Get validation by ID",
    description="Retrieve a specific address validation result.",
)
async def get_validation_by_id(
    validation_id: UUID,
    session: DbSession,
    current_user: CurrentUser,
    address_service: Annotated[AddressService, Depends(get_address_service)],
) -> AddressValidationResult:
    async with session.begin():
        result = await address_service.get_validation_by_id(
            user_id=current_user.id,
            validation_id=validation_id,
        )
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Validation not found",
            )
        return result
