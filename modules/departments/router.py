from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from models.user import Department, User

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def list_departments(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    departments = db.query(Department).all()
    dept_data = []
    for dept in departments:
        count = db.query(User).filter(
            User.department_id == dept.id, User.status == "active"
        ).count()
        dept_data.append({"dept": dept, "count": count})
    return templates.TemplateResponse(
        "departments/index.html",
        {"request": request, "current_admin": current_admin, "departments": dept_data},
    )


@router.post("/add")
async def add_department(
    name: str = Form(...),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    name = name.strip()
    if name and not db.query(Department).filter(Department.name == name).first():
        db.add(Department(name=name))
        db.commit()
    return RedirectResponse(url="/departments", status_code=302)


@router.post("/{dept_id}/delete")
async def delete_department(
    dept_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if dept:
        db.delete(dept)
        db.commit()
    return RedirectResponse(url="/departments", status_code=302)
