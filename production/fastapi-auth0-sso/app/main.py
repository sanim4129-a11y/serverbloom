from fastapi import APIRouter, Depends, HTTPException, Request, FastAPI
from sqlalchemy.orm import Session
from .database import get_db
from .auth import get_current_user, require_role, UserProfile
from . import models
import logging

# Set up logging
logger = logging.getLogger(__name__)

from fastapi.middleware.cors import CORSMiddleware
import os
from fastapi.templating import Jinja2Templates

app = FastAPI(title="FastAPI Auth0 SSO", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

templates = Jinja2Templates(directory="app/frontend")

@app.get("/admin")
async def root():
    return {"message": "FastAPI Auth0 SSO API", "status": "running"}

@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "fastapi-app"
    }

@app.get("/me")
async def get_my_profile(
    auth_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Log what we're receiving from Auth0
    logger.info(f"Auth0 User Profile - Name: '{auth_user.name}', Email: {auth_user.email}, Sub: {auth_user.sub}")
    
    # Find or create user in local database - ONLY WITH FIELDS THAT DEFINITELY EXIST
    user = db.query(models.User).filter(models.User.auth0_sub == auth_user.sub).first()
    if not user:
        # Create user with only the basic fields that we know exist
        user = models.User(
            id=auth_user.sub,
            email=auth_user.email,
            name=auth_user.name,
            auth0_sub=auth_user.sub,
            roles=auth_user.roles
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        logger.info(f"Created new user: {user.email}")
    else:
        # Update existing user with basic fields
        update_needed = False
        
        if user.email != auth_user.email:
            user.email = auth_user.email
            update_needed = True
        
        if user.name != auth_user.name:
            user.name = auth_user.name
            update_needed = True
            
        if user.roles != auth_user.roles:
            user.roles = auth_user.roles
            update_needed = True
            
        if update_needed:
            db.commit()
            db.refresh(user)
            logger.info(f"Updated user profile: {user.email}")
    
    # Build response - include name from Auth0 even if not stored in DB
    response_data = {
        "id": user.id,
        "email": user.email,
        "name": auth_user.name,  # Always include name from Auth0
        "roles": user.roles,
        "service": "user-service"
    }
    
    # Add picture to response if available from Auth0
    if auth_user.picture:
        response_data["picture"] = auth_user.picture
        
    logger.info(f"Returning user profile: {response_data['email']} with name: '{response_data['name']}'")
    return response_data

# Add a debug endpoint to see your actual User model structure
@app.get("/debug/user-model")
async def debug_user_model():
    """Check what fields your User model actually has"""
    import inspect
    fields = []
    for name, value in inspect.getmembers(models.User):
        if not name.startswith('_') and not inspect.ismethod(value) and not inspect.isfunction(value):
            fields.append(name)
    return {"User_model_fields": fields}

# Import and include routes
try:
    from app.routes import router
    # app.include_router(router, prefix="/api/users")
except ImportError as e:
    print(f"Warning: Could not import routes - {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=30000)