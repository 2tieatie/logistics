import pytest
from httpx import AsyncClient


@pytest.fixture
async def auth_token(client: AsyncClient) -> str:
    response = await client.post(
        "/auth/register",
        json={"email": "addresstest@example.com", "password": "password123"},
    )
    return response.json()["access_token"]


@pytest.fixture
async def other_auth_token(client: AsyncClient) -> str:
    response = await client.post(
        "/auth/register",
        json={"email": "otheruser@example.com", "password": "password123"},
    )
    return response.json()["access_token"]


class TestAddressValidation:
    async def test_validate_address_success(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "name": "John Doe",
                        "company_name": "Acme Corp",
                        "address_line1": "500 South Buena Vista Street",
                        "city_locality": "Burbank",
                        "state_province": "CA",
                        "postal_code": "91521",
                        "country_code": "US",
                    }
                ]
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["status"] == "verified"
        assert data[0]["matched_address"] is not None
        assert data[0]["matched_address"]["address_line1"] == "500 SOUTH BUENA VISTA STREET"

    async def test_validate_address_with_warnings(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main Street",
                        "city_locality": "Austin",
                        "state_province": "Texas",
                        "postal_code": "78701",
                        "country_code": "US",
                    }
                ]
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data[0]["status"] == "warning"
        assert len(data[0]["messages"]) > 0

    async def test_validate_address_with_error(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main Street",
                        "city_locality": "Austin",
                        "state_province": "TX",
                        "postal_code": "INVALID",
                        "country_code": "US",
                    }
                ]
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data[0]["status"] == "error"
        assert any(m["code"] == "a1002" for m in data[0]["messages"])

    async def test_validate_multiple_addresses(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 First Street",
                        "city_locality": "Austin",
                        "state_province": "TX",
                        "postal_code": "78701",
                        "country_code": "US",
                    },
                    {
                        "address_line1": "456 Second Street",
                        "city_locality": "Dallas",
                        "state_province": "TX",
                        "postal_code": "75201",
                        "country_code": "US",
                    },
                ]
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2


class TestAddressAuthorization:
    async def test_validate_without_auth(self, client: AsyncClient) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main Street",
                        "city_locality": "Austin",
                        "state_province": "TX",
                        "postal_code": "78701",
                        "country_code": "US",
                    }
                ]
            },
        )

        assert response.status_code == 403

    async def test_validate_with_invalid_token(self, client: AsyncClient) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main Street",
                        "city_locality": "Austin",
                        "state_province": "TX",
                        "postal_code": "78701",
                        "country_code": "US",
                    }
                ]
            },
            headers={"Authorization": "Bearer invalid-token"},
        )

        assert response.status_code == 401

    async def test_validate_with_expired_token(self, client: AsyncClient) -> None:
        expired_token = (
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIiwiZXhwIjoxfQ."
            "Gfx4w2Z9W4oJxD0N5YqF0BxU8fE4rVx1K0A3L8M2N4Q"
        )
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main Street",
                        "city_locality": "Austin",
                        "state_province": "TX",
                        "postal_code": "78701",
                        "country_code": "US",
                    }
                ]
            },
            headers={"Authorization": f"Bearer {expired_token}"},
        )

        assert response.status_code == 401


class TestAddressValidationInput:
    async def test_empty_addresses_list(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={"addresses": []},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 422

    async def test_missing_required_fields(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        response = await client.post(
            "/v1/addresses/validate",
            json={
                "addresses": [
                    {
                        "address_line1": "123 Main Street",
                    }
                ]
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 422
