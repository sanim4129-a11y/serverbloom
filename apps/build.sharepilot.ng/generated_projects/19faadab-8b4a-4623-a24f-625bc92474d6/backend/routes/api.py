from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Union
from sqlalchemy.orm import Session
from backend.models.database import get_db # Not strictly used for calculator logic, but included as per prompt

router = APIRouter()

class CalculatorRequest(BaseModel):
    "
    Request model for calculator operations.