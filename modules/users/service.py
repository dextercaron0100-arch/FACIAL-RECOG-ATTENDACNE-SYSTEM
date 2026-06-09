from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from models.face_profile import FaceProfile
from models.user import User
from modules.users.schemas import UserCreate, UserUpdate


def get_users(
    db: Session,
    department_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
) -> List[User]:
    q = db.query(User)
    if department_id:
        q = q.filter(User.department_id == department_id)
    if status:
        q = q.filter(User.status == status)
    if search:
        q = q.filter(
            User.first_name.ilike(f"%{search}%")
            | User.last_name.ilike(f"%{search}%")
            | User.employee_id.ilike(f"%{search}%")
        )
    return q.order_by(User.last_name, User.first_name).limit(limit).all()


def get_user(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, data: UserCreate) -> User:
    user = User(**data.model_dump())
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, data: UserUpdate) -> Optional[User]:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    user.updated_at = datetime.now()
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: int) -> bool:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return False
    db.query(FaceProfile).filter(FaceProfile.user_id == user_id).update({"is_active": False})
    user.status = "inactive"
    db.commit()
    return True


def user_has_face(db: Session, user_id: int) -> bool:
    return (
        db.query(FaceProfile)
        .filter(FaceProfile.user_id == user_id, FaceProfile.is_active == True)
        .first()
        is not None
    )
