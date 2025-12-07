# File: backend/tests/unit/test_validation_schemas.py
import pytest
from marshmallow import ValidationError
from src.utils.validation_schemas import CalculateSchema, HistorySchema

# --- CalculateSchema Tests ---

def test_calculate_schema_valid_input():
    """Test CalculateSchema with valid input."""
    schema = CalculateSchema()
    data = {"operand1": 10.5, "operand2": 2.0, "operation": "add"}
    result = schema.load(data)
    assert result == data

def test_calculate_schema_missing_operand1():
    """Test CalculateSchema with missing operand1."""
    schema = CalculateSchema()
    data = {"operand2": 2.0, "operation": "add"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'operand1' is required." in excinfo.value.messages["operand1"]

def test_calculate_schema_invalid_operand2_type():
    """Test CalculateSchema with invalid operand2 type."""
    schema = CalculateSchema()
    data = {"operand1": 10.5, "operand2": "two", "operation": "add"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'operand2' must be a number." in excinfo.value.messages["operand2"]

def test_calculate_schema_invalid_operation():
    """Test CalculateSchema with an invalid operation."""
    schema = CalculateSchema()
    data = {"operand1": 10.5, "operand2": 2.0, "operation": "power"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'operation' must be one of 'add', 'subtract', 'multiply', 'divide'." in excinfo.value.messages["operation"]

def test_calculate_schema_division_by_zero():
    """Test CalculateSchema custom validation for division by zero."""
    schema = CalculateSchema()
    data = {"operand1": 10.0, "operand2": 0.0, "operation": "divide"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "Division by zero is not allowed." in excinfo.value.messages["operand2"]

def test_calculate_schema_division_by_non_zero():
    """Test CalculateSchema division with non-zero operand2."""
    schema = CalculateSchema()
    data = {"operand1": 10.0, "operand2": 2.0, "operation": "divide"}
    result = schema.load(data)
    assert result == data # Should pass without error

# --- HistorySchema Tests ---

def test_history_schema_valid_input_defaults():
    """Test HistorySchema with no input, expecting defaults."""
    schema = HistorySchema()
    data = {}
    result = schema.load(data)
    assert result == {"limit": 10, "offset": 0}

def test_history_schema_valid_input_custom_values():
    """Test HistorySchema with custom valid limit and offset."""
    schema = HistorySchema()
    data = {"limit": 5, "offset": 10}
    result = schema.load(data)
    assert result == data

def test_history_schema_invalid_limit_type():
    """Test HistorySchema with invalid limit type."""
    schema = HistorySchema()
    data = {"limit": "five", "offset": 0}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'limit' must be an integer." in excinfo.value.messages["limit"]

def test_history_schema_limit_less_than_one():
    """Test HistorySchema with limit less than 1."""
    schema = HistorySchema()
    data = {"limit": 0, "offset": 0}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'limit' must be at least 1." in excinfo.value.messages["limit"]

def test_history_schema_offset_less_than_zero():
    """Test HistorySchema with offset less than 0."""
    schema = HistorySchema()
    data = {"limit": 10, "offset": -1}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'offset' must be at least 0." in excinfo.value.messages["offset"]
