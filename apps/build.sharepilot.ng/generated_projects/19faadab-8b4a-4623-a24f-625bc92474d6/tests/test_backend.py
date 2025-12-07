import pytest
from httpx import AsyncClient
from backend.main import app

@pytest.mark.asyncio
async def test_root_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        assert response.json() == {"message": "Calculator API is running! Access /docs for API documentation."}

@pytest.mark.asyncio
async def test_calculate_addition():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "2 + 2"})
        assert response.status_code == 200
        assert response.json() == {"expression": "2 + 2", "result": 4.0}

@pytest.mark.asyncio
async def test_calculate_subtraction():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "5 - 3"})
        assert response.status_code == 200
        assert response.json() == {"expression": "5 - 3", "result": 2.0}

@pytest.mark.asyncio
async def test_calculate_multiplication():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "4 * 3"})
        assert response.status_code == 200
        assert response.json() == {"expression": "4 * 3", "result": 12.0}

@pytest.mark.asyncio
async def test_calculate_division():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "10 / 2"})
        assert response.status_code == 200
        assert response.json() == {"expression": "10 / 2", "result": 5.0}

@pytest.mark.asyncio
async def test_calculate_complex_expression():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "(2 + 3) * 4 - 1"})
        assert response.status_code == 200
        assert response.json() == {"expression": "(2 + 3) * 4 - 1", "result": 19.0}

@pytest.mark.asyncio
async def test_calculate_division_by_zero_error():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "10 / 0"})
        assert response.status_code == 400
        assert response.json() == {"detail": "Division by zero is not allowed."}

@pytest.mark.asyncio
async def test_calculate_invalid_expression_error():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": "2 + + 3"})
        assert response.status_code == 400
        assert response.json() == {"detail": "Invalid mathematical expression."}

@pytest.mark.asyncio
async def test_calculate_missing_expression_field():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={})
        assert response.status_code == 422 # Unprocessable Entity for validation error
        assert "detail" in response.json()
        assert any("field required" in error["msg"] for error in response.json()["detail"])

@pytest.mark.asyncio
async def test_calculate_non_string_expression():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/calculate", json={"expression": 123})
        assert response.status_code == 422 # Unprocessable Entity for validation error
        assert "detail" in response.json()
        assert any("string type expected" in error["msg"] for error in response.json()["detail"])