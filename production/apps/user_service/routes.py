from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from shared.database.session import get_db
from shared.auth.core import get_current_user, require_role, UserProfile as AuthUser
from . import crud, models

router = APIRouter(prefix="/api/users", tags=["users"])

@router.get("/me")
async def get_my_profile(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = crud.get_or_create_user(db, auth_user)
    return {
        "id": user.id,
        "email": user.email,
        "roles": user.roles,
        "is_active": user.is_active
    }

@router.get("")
async def list_users(
    auth_user: AuthUser = Depends(require_role("admin")),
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

@router.get("/{user_id}")
async def get_user(
    user_id: str,
    auth_user: AuthUser = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user