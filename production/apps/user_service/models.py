from sqlalchemy import Column, String, Text, JSON, DateTime, Boolean
from sqlalchemy.sql import func
from shared.database.session import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255))
    auth0_sub = Column(String(255), unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    roles = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class UserProfile(Base):
    __tablename__ = "user_profiles"
    
    id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(36), nullable=False)
    bio = Column(Text)
    avatar_url = Column(String(500))
    preferences = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())