import pytest
from httpx import AsyncClient


class TestAuthRegister:
    async def test_register_success(self, client: AsyncClient) -> None:
        response = await client.post(
            "/auth/register",
            json={"email": "newuser@example.com", "password": "password123"},
        )

        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_register_duplicate_email(self, client: AsyncClient) -> None:
        await client.post(
            "/auth/register",
            json={"email": "duplicate@example.com", "password": "password123"},
        )

        response = await client.post(
            "/auth/register",
            json={"email": "duplicate@example.com", "password": "password456"},
        )

        assert response.status_code == 409
        data = response.json()
        assert data["error_code"] == "CONFLICT"

    async def test_register_weak_password(self, client: AsyncClient) -> None:
        response = await client.post(
            "/auth/register",
            json={"email": "weak@example.com", "password": "short"},
        )

        assert response.status_code == 422

    async def test_register_invalid_email(self, client: AsyncClient) -> None:
        response = await client.post(
            "/auth/register",
            json={"email": "not-an-email", "password": "password123"},
        )

        assert response.status_code == 422


class TestAuthLogin:
    async def test_login_success(self, client: AsyncClient) -> None:
        await client.post(
            "/auth/register",
            json={"email": "logintest@example.com", "password": "password123"},
        )

        response = await client.post(
            "/auth/login",
            json={"email": "logintest@example.com", "password": "password123"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    async def test_login_wrong_password(self, client: AsyncClient) -> None:
        await client.post(
            "/auth/register",
            json={"email": "wrongpass@example.com", "password": "password123"},
        )

        response = await client.post(
            "/auth/login",
            json={"email": "wrongpass@example.com", "password": "wrongpassword"},
        )

        assert response.status_code == 401
        data = response.json()
        assert data["error_code"] == "AUTHENTICATION_ERROR"

    async def test_login_nonexistent_user(self, client: AsyncClient) -> None:
        response = await client.post(
            "/auth/login",
            json={"email": "nonexistent@example.com", "password": "password123"},
        )

        assert response.status_code == 401


class TestAuthFlow:
    async def test_register_then_access_protected(self, client: AsyncClient) -> None:
        register_response = await client.post(
            "/auth/register",
            json={"email": "fullflow@example.com", "password": "password123"},
        )
        token = register_response.json()["access_token"]

        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main St",
                        "city_locality": "Austin",
                        "state_province": "TX",
                        "postal_code": "78701",
                        "country_code": "US",
                    }
                ]
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
