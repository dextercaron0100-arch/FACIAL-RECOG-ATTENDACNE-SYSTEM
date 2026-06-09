from datetime import timedelta
from sqlalchemy.orm import Session

from app.config import settings
from app.security import verify_password, get_password_hash, create_access_token
from models.admin import Admin
from modules.auth.schemas import AdminCreate


def authenticate_admin(db: Session, username: str, password: str) -> Admin | None:
    admin = db.query(Admin).filter(Admin.username == username, Admin.is_active == True).first()
    if not admin or not verify_password(password, admin.hashed_password):
        return None
    return admin


def create_admin(db: Session, data: AdminCreate) -> Admin:
    admin = Admin(
        username=data.username,
        email=data.email,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
        is_superadmin=data.is_superadmin,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def create_token_for_admin(admin: Admin) -> str:
    return create_access_token(
        data={"sub": admin.username},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
