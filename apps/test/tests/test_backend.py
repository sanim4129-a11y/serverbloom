import pytest
from httpx import AsyncClient
from backend.main import app

@pytest.mark.asyncio
async def test_root_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/")
    assert response.status_code == 200
    assert "CalculatorApp v1.0.0 is running!" in response.json()["message"]

@pytest.mark.asyncio
async def test_add_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 5, "num2": 3, "operation": "add"})
    assert response.status_code == 200
    assert response.json() == {"result": 8.0}

@pytest.mark.asyncio
async def test_subtract_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 10, "num2": 4, "operation": "subtract"})
    assert response.status_code == 200
    assert response.json() == {"result": 6.0}

@pytest.mark.asyncio
async def test_multiply_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 6, "num2": 7, "operation": "multiply"})
    assert response.status_code == 200
    assert response.json() == {"result": 42.0}

@pytest.mark.asyncio
async def test_divide_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 10, "num2": 2, "operation": "divide"})
    assert response.status_code == 200
    assert response.json() == {"result": 5.0}

@pytest.mark.asyncio
async def test_divide_by_zero_error():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 10, "num2": 0, "operation": "divide"})
    assert response.status_code == 400
    assert response.json() == {"message": "Division by zero is not allowed"}

@pytest.mark.asyncio
async def test_invalid_operation_error():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 10, "num2": 2, "operation": "power"})
    assert response.status_code == 400
    assert response.json() == {"message": "Invalid operation. Supported operations are: add, subtract, multiply, divide"}

@pytest.mark.asyncio
async def test_missing_parameters_error():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 10, "operation": "add"})
    assert response.status_code == 422 # Unprocessable Entity for Pydantic validation error

@pytest.mark.asyncio
async def test_add_with_floats():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 0.1, "num2": 0.2, "operation": "add"})
    assert response.status_code == 200
    assert response.json() == {"result": pytest.approx(0.3)}

@pytest.mark.asyncio
async def test_subtract_with_negative_numbers():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": -5, "num2": -3, "operation": "subtract"})
    assert response.status_code == 200
    assert response.json() == {"result": -2.0}

@pytest.mark.asyncio
async def test_multiply_with_zero():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post("/api/v1/calculate", json={"num1": 100, "num2": 0, "operation": "multiply"})
    assert response.status_code == 200
    assert response.json() == {"result": 0.0}
