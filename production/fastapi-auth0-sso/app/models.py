from sqlalchemy import Column, String, Text, JSON, DateTime, Boolean, Integer
from sqlalchemy.sql import func
from .database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    auth0_sub = Column(String(255), unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    roles = Column(JSON, default=list)
    user_metadata = Column(JSON, default=dict)  # CHANGED: metadata -> user_metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class File(Base):
    __tablename__ = "files"
    
    id = Column(String(36), primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500))
    file_size = Column(Integer)
    mime_type = Column(String(100))
    uploaded_by = Column(String(36), nullable=False)  # Auth0 user ID
    is_public = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())