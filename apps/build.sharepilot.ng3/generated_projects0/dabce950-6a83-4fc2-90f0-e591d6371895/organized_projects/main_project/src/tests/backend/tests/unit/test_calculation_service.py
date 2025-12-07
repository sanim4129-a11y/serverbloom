# File: backend/tests/unit/test_calculation_service.py
import pytest
from decimal import Decimal
from unittest.mock import Mock
from src.services.calculation_service import CalculationService
from src.models.calculation_model import Calculation
from src.utils.error_handler import ValidationError, APIError

# Initialize the service
service = CalculationService()

@pytest.fixture
def mock_db_session():
    """Fixture for a mock SQLAlchemy session."""
    mock_session = Mock()
    mock_session.add.return_value = None
    mock_session.commit.return_value = None
    mock_session.refresh.side_effect = lambda obj: None # Simulate refresh
    mock_session.query.return_value.order_by.return_value.limit.return_value.offset.return_value.all.return_value = []
    return mock_session

def test_perform_calculation_add(mock_db_session):
    """Test addition operation."""
    operand1, operand2, operation = 10.5, 5.2, "add"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)

    assert isinstance(result_calc, Calculation)
    assert result_calc.operand1 == Decimal(str(operand1))
    assert result_calc.operand2 == Decimal(str(operand2))
    assert result_calc.operation == operation
    assert result_calc.result == Decimal("15.7")
    mock_db_session.add.assert_called_once()
    mock_db_session.commit.assert_called_once()
    mock_db_session.refresh.assert_called_once_with(result_calc)

def test_perform_calculation_subtract(mock_db_session):
    """Test subtraction operation."""
    operand1, operand2, operation = 20, 7, "subtract"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)
    assert result_calc.result == Decimal("13")

def test_perform_calculation_multiply(mock_db_session):
    """Test multiplication operation."""
    operand1, operand2, operation = 4.5, 2, "multiply"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)
    assert result_calc.result == Decimal("9.0")

def test_perform_calculation_divide(mock_db_session):
    """Test division operation."""
    operand1, operand2, operation = 10, 2.5, "divide"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)
    assert result_calc.result == Decimal("4.0")

def test_perform_calculation_divide_by_zero(mock_db_session):
    """Test division by zero raises ValidationError."""
    with pytest.raises(ValidationError) as excinfo:
        service.perform_calculation(mock_db_session, 10, 0, "divide")
    assert "Division by zero is not allowed." in excinfo.value.details

def test_perform_calculation_invalid_operation(mock_db_session):
    """Test invalid operation raises ValidationError."""
    with pytest.raises(ValidationError) as excinfo:
        service.perform_calculation(mock_db_session, 10, 5, "power")
    assert "Invalid operation specified." in excinfo.value.details

def test_perform_calculation_db_error(mock_db_session):
    """Test database error during storage raises APIError."""
    mock_db_session.commit.side_effect = Exception("DB connection lost")
    with pytest.raises(APIError) as excinfo:
        service.perform_calculation(mock_db_session, 10, 5, "add")
    assert "Database error during calculation storage" in excinfo.value.description
    mock_db_session.rollback.assert_called_once()

def test_get_history_empty(mock_db_session):
    """Test retrieving empty history."""
    history = service.get_history(mock_db_session)
    assert history == []
    mock_db_session.query.assert_called_once_with(Calculation)

def test_get_history_with_data(mock_db_session):
    """Test retrieving history with existing data."""
    mock_calc1 = Mock(spec=Calculation)
    mock_calc1.to_dict.return_value = {"id": "1", "operand1": 1, "operand2": 2, "operation": "add", "result": 3, "timestamp": "ts1"}
    mock_calc2 = Mock(spec=Calculation)
    mock_calc2.to_dict.return_value = {"id": "2", "operand1": 3, "operand2": 4, "operation": "multiply", "result": 12, "timestamp": "ts2"}

    mock_db_session.query.return_value.order_by.return_value.limit.return_value.offset.return_value.all.return_value = [mock_calc1, mock_calc2]

    history = service.get_history(mock_db_session, limit=2, offset=0)
    assert len(history) == 2
    assert history[0]["id"] == "1"
    assert history[1]["id"] == "2"
    mock_db_session.query.return_value.order_by.assert_called_once_with(Calculation.timestamp.desc())
    mock_db_session.query.return_value.order_by.return_value.limit.assert_called_once_with(2)
    mock_db_session.query.return_value.order_by.return_value.limit.return_value.offset.assert_called_once_with(0)

def test_get_history_db_error(mock_db_session):
    """Test database error during history retrieval raises APIError."""
    mock_db_session.query.side_effect = Exception("DB connection error")
    with pytest.raises(APIError) as excinfo:
        service.get_history(mock_db_session)
    assert "Database error retrieving history" in excinfo.value.description
