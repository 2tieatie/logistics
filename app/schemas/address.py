from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ValidationMessage


AddressResidentialIndicator = Literal["yes", "no", "unknown"]
AddressValidationStatus = Literal["verified", "unverified", "warning", "error"]


class AddressInput(BaseModel):
    name: str | None = None
    phone: str | None = None
    company_name: str | None = None
    address_line1: str = Field(min_length=1, max_length=500)
    address_line2: str | None = None
    address_line3: str | None = None
    city_locality: str = Field(min_length=1, max_length=100)
    state_province: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=1, max_length=20)
    country_code: str = Field(min_length=2, max_length=2)
    address_residential_indicator: AddressResidentialIndicator | None = None


class AddressOutput(BaseModel):
    name: str | None = None
    phone: str | None = None
    company_name: str | None = None
    address_line1: str
    address_line2: str | None = None
    address_line3: str | None = None
    city_locality: str
    state_province: str
    postal_code: str
    country_code: str
    address_residential_indicator: AddressResidentialIndicator


class AddressValidationResult(BaseModel):
    status: AddressValidationStatus
    original_address: AddressOutput
    matched_address: AddressOutput | None = None
    messages: list[ValidationMessage] = []


class ValidateAddressesRequest(BaseModel):
    addresses: list[AddressInput] = Field(min_length=1, max_length=100)


class ValidateAddressesResponse(BaseModel):
    results: list[AddressValidationResult]


class ParsedAddress(BaseModel):
    address_line1: str = ""
    address_line2: str | None = None
    city_locality: str = ""
    state_province: str = ""
    postal_code: str = ""
    country_code: str = "US"


class ParseAddressRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ParseAddressResponse(BaseModel):
    address: ParsedAddress


class ValidationHistoryResponse(BaseModel):
    validations: list[AddressValidationResult]
    total: int
    limit: int
    offset: int
