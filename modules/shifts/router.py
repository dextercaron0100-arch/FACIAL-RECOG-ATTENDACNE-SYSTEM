from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from models.user import Shift, User

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def list_shifts(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    shifts = db.query(Shift).all()
    shift_data = []
    for shift in shifts:
        count = db.query(User).filter(
            User.shift_id == shift.id, User.status == "active"
        ).count()
        shift_data.append({"shift": shift, "count": count})
    return templates.TemplateResponse(
        "shifts/index.html",
        {"request": request, "current_admin": current_admin, "shifts": shift_data},
    )


@router.post("/add")
async def add_shift(
    name: str = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    grace_period_minutes: int = Form(15),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    db.add(Shift(
        name=name.strip(),
        start_time=start_time,
        end_time=end_time,
        grace_period_minutes=grace_period_minutes,
    ))
    db.commit()
    return RedirectResponse(url="/shifts", status_code=302)


@router.post("/{shift_id}/edit")
async def edit_shift(
    shift_id: int,
    name: str = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    grace_period_minutes: int = Form(15),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    shift = db.query(Shift).filter(Shift.id == shift_id).first()
    if shift:
        shift.name = name.strip()
        shift.start_time = start_time
        shift.end_time = end_time
        shift.grace_period_minutes = grace_period_minutes
        db.commit()
    return RedirectResponse(url="/shifts", status_code=302)


@router.post("/{shift_id}/delete")
async def delete_shift(
    shift_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    shift = db.query(Shift).filter(Shift.id == shift_id).first()
    if shift:
        db.delete(shift)
        db.commit()
    return RedirectResponse(url="/shifts", status_code=302)
