from pydantic import BaseModel, EmailStr
from typing import Optional


class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class AdminCreate(BaseModel):
    username: str
    email: str
    password: str
    full_name: Optional[str] = None
    is_superadmin: bool = False


class AdminResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: Optional[str]
    is_active: bool
    is_superadmin: bool

    class Config:
        from_attributes = True
