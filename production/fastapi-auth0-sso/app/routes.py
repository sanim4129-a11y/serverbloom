from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .database import get_db
from .auth import get_current_user, require_role, UserProfile
from . import models

router = APIRouter(prefix="/api/users", tags=["users"])

@router.get("/me")
async def get_my_profile(
    auth_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find or create user in local database
    user = db.query(models.User).filter(models.User.auth0_sub == auth_user.sub).first()
    if not user:
        user = models.User(
            id=auth_user.sub,
            email=auth_user.email,
            auth0_sub=auth_user.sub,
            roles=auth_user.roles
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    
    return {
        "id": user.id,
        "email": user.email,
        "roles": user.roles,
        "service": "user-service"
    }

@router.get("")
async def list_users(
    auth_user: UserProfile = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    users = db.query(models.User).filter(models.User.is_active == True).all()
    return {
        "users": [
            {"id": u.id, "email": u.email, "roles": u.roles}
            for u in users
        ],
        "total": len(users)
    }