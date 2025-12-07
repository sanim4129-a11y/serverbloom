from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Union

from backend.models.database import add_to_history, get_history, CalculationResult

router = APIRouter()

class CalculationRequest(BaseModel):
    expression: str = Field(..., example="2 + 2", description="Arithmetic expression to evaluate")

class CalculationResponse(BaseModel):
    operation: str = Field(..., example="2 + 2")
    result: float = Field(..., example=4.0)

@router.post("/calculate", response_model=CalculationResponse, summary="Perform a calculation")
async def calculate(request: CalculationRequest):
    """
    Performs an arithmetic calculation based on the provided expression.
    Supports addition, subtraction, multiplication, and division.
    """
    try:
        # Basic parsing and evaluation. For a production system, a more robust
        # and secure expression parser (e.g., using `ast.literal_eval` or a dedicated library)
        # would be preferred over `eval()` due to security risks.
        # For this simple calculator, we'll use a controlled `eval` with basic checks.
        
        # Sanitize input to only allow numbers, operators, and spaces
        allowed_chars = "0123456789.+-*/() "
        if not all(c in allowed_chars for c in request.expression):
            raise ValueError("Expression contains disallowed characters.")

        # Replace common math operators for eval
        expression_to_eval = request.expression.replace(' ', '')

        # Check for division by zero explicitly before eval
        if '/0' in expression_to_eval:
            raise ZeroDivisionError("Division by zero is not allowed.")

        result = eval(expression_to_eval) # nosec: B307 - eval is used with controlled input
        
        if not isinstance(result, (int, float)):
            raise TypeError("Calculation did not result in a number.")

        history_entry = add_to_history(request.expression, float(result))
        return CalculationResponse(operation=history_entry.operation, result=history_entry.result)
    except ZeroDivisionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except (SyntaxError, TypeError, ValueError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid expression: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {e}")

@router.get("/history", response_model=List[CalculationResult], summary="Retrieve calculation history")
async def get_calculation_history():
    """
    Retrieves the list of all previously performed calculations and their results.
    """
    return get_history()
