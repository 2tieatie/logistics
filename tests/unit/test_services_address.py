from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.redis import RedisCache
from app.models.address import AddressValidation
from app.schemas.address import AddressInput, AddressValidationResult
from app.services.address import AddressService


@pytest.fixture
def mock_address_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.create.return_value = MagicMock(spec=AddressValidation)
    return repo


@pytest.fixture
def mock_cache() -> AsyncMock:
    cache = AsyncMock(spec=RedisCache)
    cache.get.return_value = None
    return cache


@pytest.fixture
def address_service(mock_address_repo: AsyncMock, mock_cache: AsyncMock) -> AddressService:
    return AddressService(mock_address_repo, mock_cache)


@pytest.fixture
def valid_us_address() -> AddressInput:
    return AddressInput(
        name="John Doe",
        phone="555-123-4567",
        company_name="Acme Corp",
        address_line1="123 Main Street",
        city_locality="Austin",
        state_province="TX",
        postal_code="78701",
        country_code="US",
    )


@pytest.fixture
def invalid_us_address() -> AddressInput:
    return AddressInput(
        name="Jane Doe",
        address_line1="123 Main Street",
        city_locality="Austin",
        state_province="Texas",
        postal_code="INVALID",
        country_code="US",
    )


class TestAddressServiceValidation:
    async def test_validate_valid_address(
        self,
        address_service: AddressService,
        mock_address_repo: AsyncMock,
        mock_cache: AsyncMock,
        valid_us_address: AddressInput,
    ) -> None:
        user_id = uuid4()

        results = await address_service.validate_addresses(user_id, [valid_us_address])

        assert len(results) == 1
        result = results[0]
        assert result.status == "verified"
        assert result.matched_address is not None
        assert result.matched_address.address_line1 == "123 MAIN STREET"
        assert result.matched_address.postal_code == "78701-0001"
        mock_address_repo.create.assert_called_once()
        mock_cache.set.assert_called_once()

    async def test_validate_invalid_postal_code(
        self,
        address_service: AddressService,
        mock_address_repo: AsyncMock,
        invalid_us_address: AddressInput,
    ) -> None:
        user_id = uuid4()

        results = await address_service.validate_addresses(user_id, [invalid_us_address])

        assert len(results) == 1
        result = results[0]
        assert result.status == "error"
        assert len(result.messages) > 0
        assert any(m.code == "a1002" for m in result.messages)

    async def test_validate_multiple_addresses(
        self,
        address_service: AddressService,
        mock_address_repo: AsyncMock,
        valid_us_address: AddressInput,
    ) -> None:
        user_id = uuid4()
        addresses = [valid_us_address, valid_us_address]

        results = await address_service.validate_addresses(user_id, addresses)

        assert len(results) == 2
        assert mock_address_repo.create.call_count == 2

    async def test_address_normalization(
        self,
        address_service: AddressService,
        mock_address_repo: AsyncMock,
        valid_us_address: AddressInput,
    ) -> None:
        user_id = uuid4()

        results = await address_service.validate_addresses(user_id, [valid_us_address])

        result = results[0]
        assert result.matched_address is not None
        assert result.matched_address.name == "JOHN DOE"
        assert result.matched_address.company_name == "ACME CORP"
        assert result.matched_address.city_locality == "AUSTIN"
        assert result.matched_address.state_province == "TX"

    async def test_residential_indicator_business(
        self,
        address_service: AddressService,
        mock_address_repo: AsyncMock,
        valid_us_address: AddressInput,
    ) -> None:
        user_id = uuid4()

        results = await address_service.validate_addresses(user_id, [valid_us_address])

        result = results[0]
        assert result.matched_address is not None
        assert result.matched_address.address_residential_indicator == "no"


class TestAddressCaching:
    async def test_cached_result_returned(
        self,
        mock_address_repo: AsyncMock,
    ) -> None:
        from app.schemas.address import AddressOutput

        mock_cache = AsyncMock(spec=RedisCache)
        original_addr = AddressOutput(
            name="Cached User",
            address_line1="123 Cache St",
            city_locality="Cache City",
            state_province="CA",
            postal_code="12345",
            country_code="US",
            address_residential_indicator="unknown",
        )
        cached_result = AddressValidationResult(
            status="verified",
            original_address=original_addr,
            matched_address=original_addr,
            messages=[],
        )
        mock_cache.get.return_value = cached_result.model_dump_json()
        service = AddressService(mock_address_repo, mock_cache)

        user_id = uuid4()
        address = AddressInput(
            name="Cached",
            address_line1="123 Cache St",
            city_locality="Cache City",
            state_province="CA",
            postal_code="12345",
            country_code="US",
        )

        results = await service.validate_addresses(user_id, [address])

        assert len(results) == 1
        mock_cache.get.assert_called_once()
        mock_cache.set.assert_not_called()


class TestAddressParsing:
    def test_parse_full_address(
        self,
        address_service: AddressService,
    ) -> None:
        raw = "123 Main St, Austin, TX 78701, US"

        result = address_service.parse_address(raw)

        assert result.address_line1 == "123 Main St"
        assert result.city_locality == "Austin"
        assert result.state_province == "TX"
        assert result.postal_code == "78701"
        assert result.country_code == "US"

    def test_parse_minimal_address(
        self,
        address_service: AddressService,
    ) -> None:
        raw = "123 Main St"

        result = address_service.parse_address(raw)

        assert result.address_line1 == "123 Main St"
        assert result.city_locality == ""


class TestAddressPersistence:
    async def test_validation_persisted_with_ownership(
        self,
        address_service: AddressService,
        mock_address_repo: AsyncMock,
        valid_us_address: AddressInput,
    ) -> None:
        user_id = uuid4()

        await address_service.validate_addresses(user_id, [valid_us_address])

        call_args = mock_address_repo.create.call_args
        assert call_args.kwargs["user_id"] == user_id
        assert call_args.kwargs["status"] == "verified"
        assert "address_line1" in call_args.kwargs["original_address"]
