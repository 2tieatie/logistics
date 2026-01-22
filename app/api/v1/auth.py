from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, get_auth_service
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services.auth import AuthService


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    request: RegisterRequest,
    session: DbSession,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    async with session.begin():
        return await auth_service.register(
            email=request.email,
            password=request.password,
        )


@router.post(
    "/login",
    response_model=TokenResponse,
)
async def login(
    request: LoginRequest,
    session: DbSession,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    async with session.begin():
        return await auth_service.login(
            email=request.email,
            password=request.password,
        )
