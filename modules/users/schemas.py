from pydantic import BaseModel
from typing import Optional


class UserCreate(BaseModel):
    employee_id: str
    first_name: str
    last_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    shift_id: Optional[int] = None
    position: Optional[str] = None


class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    shift_id: Optional[int] = None
    position: Optional[str] = None
    status: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    employee_id: str
    first_name: str
    last_name: str
    email: Optional[str]
    department_id: Optional[int]
    shift_id: Optional[int]
    position: Optional[str]
    status: str

    class Config:
        from_attributes = True
