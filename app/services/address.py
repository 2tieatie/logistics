import hashlib
import json
from typing import Any, Literal, cast
from uuid import UUID

from app.core.redis import RedisCache
from app.repositories.address import AddressRepositoryProtocol
from app.schemas.address import (
    AddressInput,
    AddressOutput,
    AddressValidationResult,
    AddressValidationStatus,
    ParsedAddress,
)
from app.schemas.common import ValidationMessage

MessageType = Literal["info", "warning", "error"]


class AddressService:
    def __init__(
        self,
        address_repo: AddressRepositoryProtocol,
        cache: RedisCache,
    ) -> None:
        self._address_repo = address_repo
        self._cache = cache

    def _make_cache_key(self, prefix: str, data: str) -> str:
        hash_val = hashlib.md5(data.encode()).hexdigest()
        return f"{prefix}:{hash_val}"

    async def validate_addresses(
        self,
        user_id: UUID,
        addresses: list[AddressInput],
    ) -> list[AddressValidationResult]:
        results: list[AddressValidationResult] = []

        for address in addresses:
            result = await self._validate_single_address(user_id, address)
            results.append(result)

        return results

    async def _validate_single_address(
        self,
        user_id: UUID,
        address: AddressInput,
    ) -> AddressValidationResult:
        cache_key = self._make_cache_key("validate", address.model_dump_json())
        cached = await self._cache.get(cache_key)

        if cached:
            cached_result = AddressValidationResult.model_validate_json(cached)
            await self._address_repo.create(
                user_id=user_id,
                status=cached_result.status,
                original_address=cached_result.original_address.model_dump(),
                matched_address=cached_result.matched_address.model_dump() if cached_result.matched_address else None,
                messages=[m.model_dump() for m in cached_result.messages],
            )
            return cached_result

        original = self._to_output(address)
        status: AddressValidationStatus
        matched: AddressOutput | None = None
        messages: list[ValidationMessage] = []

        validation_issues = self._check_address(address)

        if not validation_issues:
            status = "verified"
            matched = self._normalize_address(address)
        elif any(issue["type"] == "error" for issue in validation_issues):
            status = "error"
            messages = [
                ValidationMessage(
                    code=issue["code"],
                    message=issue["message"],
                    type=cast(MessageType, issue["type"]),
                )
                for issue in validation_issues
            ]
        else:
            status = "warning"
            matched = self._normalize_address(address)
            messages = [
                ValidationMessage(
                    code=issue["code"],
                    message=issue["message"],
                    type=cast(MessageType, issue["type"]),
                )
                for issue in validation_issues
            ]

        await self._address_repo.create(
            user_id=user_id,
            status=status,
            original_address=original.model_dump(),
            matched_address=matched.model_dump() if matched else None,
            messages=[m.model_dump() for m in messages],
        )

        result = AddressValidationResult(
            status=status,
            original_address=original,
            matched_address=matched,
            messages=messages,
        )

        await self._cache.set(cache_key, result.model_dump_json())

        return result

    async def get_validation_history(
        self,
        user_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AddressValidationResult]:
        validations = await self._address_repo.get_by_user(user_id, limit, offset)
        return [
            AddressValidationResult(
                status=cast(AddressValidationStatus, v.status),
                original_address=AddressOutput.model_validate(v.original_address),
                matched_address=AddressOutput.model_validate(v.matched_address) if v.matched_address else None,
                messages=[ValidationMessage.model_validate(m) for m in v.messages],
            )
            for v in validations
        ]

    async def get_validation_by_id(
        self,
        user_id: UUID,
        validation_id: UUID,
    ) -> AddressValidationResult | None:
        validation = await self._address_repo.get_by_id(validation_id, user_id)
        if validation is None:
            return None

        return AddressValidationResult(
            status=cast(AddressValidationStatus, validation.status),
            original_address=AddressOutput.model_validate(validation.original_address),
            matched_address=AddressOutput.model_validate(validation.matched_address) if validation.matched_address else None,
            messages=[ValidationMessage.model_validate(m) for m in validation.messages],
        )

    def parse_address(self, raw_text: str) -> ParsedAddress:
        parts = [p.strip() for p in raw_text.split(",")]

        result = ParsedAddress(
            address_line1="",
            city_locality="",
            state_province="",
            postal_code="",
            country_code="US",
        )

        if len(parts) >= 1:
            result.address_line1 = parts[0]
        if len(parts) >= 2:
            result.city_locality = parts[1]
        if len(parts) >= 3:
            state_zip = parts[2].strip().split()
            if len(state_zip) >= 1:
                result.state_province = state_zip[0]
            if len(state_zip) >= 2:
                result.postal_code = state_zip[1]
        if len(parts) >= 4:
            result.country_code = parts[3].strip().upper()[:2]

        return result

    def _to_output(self, address: AddressInput) -> AddressOutput:
        return AddressOutput(
            name=address.name,
            phone=address.phone,
            company_name=address.company_name,
            address_line1=address.address_line1,
            address_line2=address.address_line2,
            address_line3=address.address_line3,
            city_locality=address.city_locality,
            state_province=address.state_province,
            postal_code=address.postal_code,
            country_code=address.country_code,
            address_residential_indicator=address.address_residential_indicator or "unknown",
        )

    def _normalize_address(self, address: AddressInput) -> AddressOutput:
        normalized_postal = address.postal_code.upper().replace(" ", "")
        if address.country_code.upper() == "US" and len(normalized_postal) == 5:
            normalized_postal = f"{normalized_postal}-0001"

        return AddressOutput(
            name=address.name.upper() if address.name else None,
            phone=address.phone,
            company_name=address.company_name.upper() if address.company_name else None,
            address_line1=address.address_line1.upper(),
            address_line2=address.address_line2.upper() if address.address_line2 else None,
            address_line3=address.address_line3.upper() if address.address_line3 else None,
            city_locality=address.city_locality.upper(),
            state_province=address.state_province.upper(),
            postal_code=normalized_postal,
            country_code=address.country_code.upper(),
            address_residential_indicator="no" if address.company_name else "unknown",
        )

    def _check_address(
        self,
        address: AddressInput,
    ) -> list[dict[str, str]]:
        issues: list[dict[str, str]] = []

        if address.country_code.upper() == "US":
            if len(address.state_province) != 2:
                issues.append({
                    "code": "a1001",
                    "message": "US addresses require 2-letter state abbreviation",
                    "type": "warning",
                })

            postal = address.postal_code.replace("-", "").replace(" ", "")
            if not postal.isdigit() or len(postal) not in (5, 9):
                issues.append({
                    "code": "a1002",
                    "message": "Invalid US postal code format",
                    "type": "error",
                })

        if len(address.address_line1) < 5:
            issues.append({
                "code": "a1003",
                "message": "Address line 1 appears too short",
                "type": "warning",
            })

        return issues
