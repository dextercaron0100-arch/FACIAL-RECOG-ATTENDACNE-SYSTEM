from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from models.user import Department
from modules.reports.service import generate_excel

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def reports_page(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    departments = db.query(Department).all()
    return templates.TemplateResponse(
        "reports/index.html",
        {"request": request, "departments": departments, "current_admin": current_admin},
    )


@router.get("/export/excel")
async def export_excel(
    date_from: date = Query(...),
    date_to: date = Query(...),
    department_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    buf = generate_excel(db, date_from, date_to, department_id)
    filename = f"attendance_{date_from}_{date_to}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
