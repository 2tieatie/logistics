from typing import Any, Literal

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: list[ErrorDetail] = []


class ValidationMessage(BaseModel):
    code: str
    message: str
    type: Literal["info", "warning", "error"]
    detail_code: str | None = None
