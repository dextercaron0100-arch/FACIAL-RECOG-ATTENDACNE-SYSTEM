from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from modules.auth.service import authenticate_admin, create_token_for_admin
from modules.audit_logs.service import log_action

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    admin = authenticate_admin(db, username, password)
    if not admin:
        return templates.TemplateResponse(
            "login.html", {"request": request, "error": "Invalid username or password"}
        )

    token = create_token_for_admin(admin)
    redirect = RedirectResponse(url="/dashboard", status_code=302)
    redirect.set_cookie(key="access_token", value=token, httponly=True, max_age=28800)

    client_ip = request.client.host if request.client else "unknown"
    log_action(db, admin.id, "LOGIN", "admin", admin.id, f"Admin '{admin.username}' logged in", client_ip)
    return redirect


@router.get("/logout")
async def logout():
    redirect = RedirectResponse(url="/auth/login", status_code=302)
    redirect.delete_cookie("access_token")
    return redirect
