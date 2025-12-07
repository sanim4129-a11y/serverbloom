# File: backend/tests/integration/test_api_endpoints.py
import pytest
import json
from src.models.calculation_model import Calculation
from src.config.db import Base, engine

@pytest.fixture(autouse=True)
def setup_and_teardown_db_for_integration_tests(db_session):
    """
    Ensures a clean database state for each integration test.
    `db_session` fixture handles rollback and table cleanup.
    """
    yield # Run the test
    # Cleanup is handled by db_session fixture's finally block

def test_health_check_endpoint(client):
    """Test the root health check endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert json.loads(response.data) == {"status": "Backend is running!"}

def test_perform_calculation_success(client, db_session):
    """Test POST /api/calculate with valid data."""
    data = {"operand1": 10.5, "operand2": 2.5, "operation": "add"}
    response = client.post("/api/calculate", json=data)
    assert response.status_code == 201
    response_data = json.loads(response.data)
    assert response_data["operand1"] == 10.5
    assert response_data["operand2"] == 2.5
    assert response_data["operation"] == "add"
    assert response_data["result"] == 13.0
    assert "id" in response_data
    assert "timestamp" in response_data

    # Verify it's saved in the database
    calc = db_session.query(Calculation).filter_by(id=response_data["id"]).first()
    assert calc is not None
    assert float(calc.result) == 13.0

def test_perform_calculation_invalid_input(client):
    """Test POST /api/calculate with invalid data (missing field)."""
    data = {"operand2": 5, "operation": "subtract"} # Missing operand1
    response = client.post("/api/calculate", json=data)
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "'operand1' is required." in response_data["details"][0]

def test_perform_calculation_division_by_zero(client):
    """Test POST /api/calculate with division by zero."""
    data = {"operand1": 10, "operand2": 0, "operation": "divide"}
    response = client.post("/api/calculate", json=data)
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "Division by zero is not allowed." in response_data["details"][0]

def test_get_history_empty(client):
    """Test GET /api/history when no calculations exist."""
    response = client.get("/api/history")
    assert response.status_code == 200
    assert json.loads(response.data) == []

def test_get_history_with_data(client, db_session):
    """Test GET /api/history with existing calculations."""
    # Add some calculations directly to the database
    calc1 = Calculation(operand1=1, operand2=1, operation="add", result=2)
    calc2 = Calculation(operand1=2, operand2=2, operation="multiply", result=4)
    db_session.add_all([calc1, calc2])
    db_session.commit()
    db_session.refresh(calc1)
    db_session.refresh(calc2)

    response = client.get("/api/history")
    assert response.status_code == 200
    history = json.loads(response.data)
    assert len(history) == 2
    # History should be ordered by timestamp descending, so calc2 first
    assert history[0]["result"] == 4.0
    assert history[1]["result"] == 2.0

def test_get_history_with_limit_and_offset(client, db_session):
    """Test GET /api/history with limit and offset parameters."""
    # Add 5 calculations
    for i in range(5):
        calc = Calculation(operand1=i, operand2=1, operation="add", result=i+1)
        db_session.add(calc)
        db_session.commit()
        db_session.refresh(calc)

    # Get 2 items, skipping the first 2 (should get 3rd and 4th)
    response = client.get("/api/history?limit=2&offset=2")
    assert response.status_code == 200
    history = json.loads(response.data)
    assert len(history) == 2
    # Assuming the order is descending by timestamp, and we added 0,1,2,3,4
    # The history would be [4,3,2,1,0] by result.
    # Offset 2 means skip 4 and 3. Limit 2 means get 2 and 1.
    assert history[0]["result"] == 3.0 # Original calc with operand1=2
    assert history[1]["result"] == 2.0 # Original calc with operand1=1

def test_get_history_invalid_limit(client):
    """Test GET /api/history with invalid limit parameter."""
    response = client.get("/api/history?limit=0")
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "'limit' must be at least 1." in response_data["details"][0]

def test_get_history_invalid_offset(client):
    """Test GET /api/history with invalid offset parameter."""
    response = client.get("/api/history?offset=-1")
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "'offset' must be at least 0." in response_data["details"][0]
