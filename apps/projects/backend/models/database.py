from typing import List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

class CalculationResult(BaseModel):
    operation: str = Field(..., example="2 + 2")
    result: float = Field(..., example=4.0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# In-memory "database" for calculation history
# In a real application, this would be replaced with a proper database (SQL, NoSQL, etc.)
# For a simple calculator, an in-memory list suffices to demonstrate data storage.
calculation_history: List[CalculationResult] = []

def add_to_history(operation: str, result: float) -> CalculationResult:
    """Adds a calculation to the in-memory history."""
    entry = CalculationResult(operation=operation, result=result)
    calculation_history.append(entry)
    return entry

def get_history() -> List[CalculationResult]:
    """Retrieves the entire calculation history."""
    return calculation_history

