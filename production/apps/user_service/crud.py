from sqlalchemy.orm import Session
from . import models
from shared.auth.core import UserProfile as AuthUser

def get_user_by_auth0_sub(db: Session, auth0_sub: str):
    return db.query(models.User).filter(models.User.auth0_sub == auth0_sub).first()

def create_user(db: Session, auth_user: AuthUser):
    db_user = models.User(
        id=auth_user.sub,  # Use Auth0 sub as ID
        email=auth_user.email,
        auth0_sub=auth_user.sub,
        roles=auth_user.roles
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_or_create_user(db: Session, auth_user: AuthUser):
    user = get_user_by_auth0_sub(db, auth_user.sub)
    if not user:
        user = create_user(db, auth_user)
    return user
    