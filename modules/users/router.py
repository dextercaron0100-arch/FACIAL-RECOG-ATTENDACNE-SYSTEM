from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from models.user import Department, Shift
from modules.audit_logs.service import log_action
from modules.users.schemas import UserCreate, UserUpdate
from modules.users.service import (
    create_user, delete_user, get_user, get_users, update_user, user_has_face,
)

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def list_users(
    request: Request,
    search: Optional[str] = Query(default=None),
    department_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    users = get_users(db, department_id=department_id, status=status, search=search)
    departments = db.query(Department).all()
    users_data = [{"user": u, "has_face": user_has_face(db, u.id)} for u in users]
    return templates.TemplateResponse(
        "employees/list.html",
        {
            "request": request,
            "users": users_data,
            "departments": departments,
            "search": search,
            "selected_department": department_id,
            "selected_status": status,
            "current_admin": current_admin,
        },
    )


@router.get("/new", response_class=HTMLResponse)
async def new_user_form(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    return templates.TemplateResponse(
        "employees/form.html",
        {
            "request": request,
            "user": None,
            "departments": db.query(Department).all(),
            "shifts": db.query(Shift).all(),
            "current_admin": current_admin,
        },
    )


@router.post("/new")
async def create_user_post(
    request: Request,
    employee_id: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: Optional[str] = Form(None),
    phone: Optional[str] = Form(None),
    department_id: Optional[int] = Form(None),
    shift_id: Optional[int] = Form(None),
    position: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    try:
        data = UserCreate(
            employee_id=employee_id,
            first_name=first_name,
            last_name=last_name,
            email=email or None,
            phone=phone or None,
            department_id=department_id,
            shift_id=shift_id,
            position=position or None,
        )
        user = create_user(db, data)
        log_action(db, current_admin.id, "CREATE_USER", "user", user.id,
                   f"Created employee {user.employee_id}: {user.first_name} {user.last_name}")
        return RedirectResponse(url=f"/users/{user.id}/enroll", status_code=302)
    except Exception as exc:
        return templates.TemplateResponse(
            "employees/form.html",
            {
                "request": request,
                "user": None,
                "error": str(exc),
                "departments": db.query(Department).all(),
                "shifts": db.query(Shift).all(),
                "current_admin": current_admin,
            },
        )


@router.get("/{user_id}", response_class=HTMLResponse)
async def user_detail(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return templates.TemplateResponse(
        "employees/form.html",
        {
            "request": request,
            "user": user,
            "has_face": user_has_face(db, user_id),
            "departments": db.query(Department).all(),
            "shifts": db.query(Shift).all(),
            "current_admin": current_admin,
        },
    )


@router.post("/{user_id}/update")
async def update_user_post(
    user_id: int,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: Optional[str] = Form(None),
    phone: Optional[str] = Form(None),
    department_id: Optional[int] = Form(None),
    shift_id: Optional[int] = Form(None),
    position: Optional[str] = Form(None),
    status: str = Form("active"),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    data = UserUpdate(
        first_name=first_name, last_name=last_name,
        email=email or None, phone=phone or None,
        department_id=department_id, shift_id=shift_id,
        position=position or None, status=status,
    )
    user = update_user(db, user_id, data)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    log_action(db, current_admin.id, "UPDATE_USER", "user", user_id,
               f"Updated employee {user.employee_id}")
    return RedirectResponse(url=f"/users/{user_id}", status_code=302)


@router.post("/{user_id}/delete")
async def delete_user_post(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    if not delete_user(db, user_id):
        raise HTTPException(status_code=404, detail="User not found")
    log_action(db, current_admin.id, "DELETE_USER", "user", user_id,
               f"Deactivated employee ID {user_id}")
    return RedirectResponse(url="/users", status_code=302)


@router.get("/{user_id}/profile", response_class=HTMLResponse)
async def user_profile(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    from models.attendance import AttendanceLog

    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    history = (
        db.query(AttendanceLog)
        .filter(AttendanceLog.user_id == user_id)
        .order_by(AttendanceLog.date.desc())
        .all()
    )

    total   = len(history)
    present = sum(1 for r in history if r.status == "present")
    late    = sum(1 for r in history if r.status == "late")
    absent  = sum(1 for r in history if r.status == "absent")
    rate    = round((present + late) / total * 100, 1) if total else 0

    return templates.TemplateResponse(
        "employees/profile.html",
        {
            "request": request,
            "current_admin": current_admin,
            "user": user,
            "has_face": user_has_face(db, user_id),
            "history": history,
            "total": total,
            "present": present,
            "late": late,
            "absent": absent,
            "rate": rate,
        },
    )


@router.get("/{user_id}/enroll", response_class=HTMLResponse)
async def enroll_page(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return templates.TemplateResponse(
        "employees/enroll.html",
        {
            "request": request,
            "user": user,
            "has_face": user_has_face(db, user_id),
            "current_admin": current_admin,
        },
    )
