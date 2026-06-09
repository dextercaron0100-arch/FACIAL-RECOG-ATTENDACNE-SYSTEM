from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from modules.audit_logs.service import get_audit_logs

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def audit_logs_page(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    admin_filter = None if current_admin.is_superadmin else current_admin.id
    logs = get_audit_logs(db, admin_id=admin_filter)
    return templates.TemplateResponse(
        "audit_logs/list.html",
        {"request": request, "logs": logs, "current_admin": current_admin},
    )
