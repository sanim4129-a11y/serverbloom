from pydantic import BaseModel, Field

# For this specific "product of two numbers" calculation, a traditional database
# connection and ORM setup are not strictly necessary to store the calculation itself.
# However, as 'backend/models/database.py' was requested, we'll use this file
# to define the Pydantic models (schemas) for our API requests and responses,
# which are often found within a 'models' directory.

class ProductRequest(BaseModel):
    """
    Schema for the product calculation request.
    """
    number1: float = Field(..., description="The first number for multiplication.")
    number2: float = Field(..., description="The second number for multiplication.")

class ProductResponse(BaseModel):
    """
    Schema for the product calculation response.
    """
    number1: float = Field(..., description="The first number used in the calculation.")
    number2: float = Field(..., description="The second number used in the calculation.")
    product: float = Field(..., description="The calculated product of the two numbers.")

# Placeholder for actual database connection/session if needed in the future.
# For example, using SQLAlchemy:
# from sqlalchemy import create_engine
# from sqlalchemy.ext.declarative import declarative_base
# from sqlalchemy.orm import sessionmaker
# from backend.config.settings import settings

# SQLALCHEMY_DATABASE_URL = settings.DATABASE_URL
# engine = create_engine(SQLALCHEMY_DATABASE_URL)
# SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
# Base = declarative_base()

# def get_db():
#     db = SessionLocal()
#     try:
#         yield db
#     finally:
#         db.close()