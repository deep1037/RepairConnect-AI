from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.models import AuditLog, User
from app.db.postgres import get_db
from app.schemas.api import LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not user.is_active or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(
        subject=user.email,
        role=user.role,
        extra_claims={"name": user.full_name, "uid": user.id},
    )
    db.add(
        AuditLog(
            actor_email=user.email,
            actor_role=user.role,
            action="USER_LOGIN",
            resource_type="user",
            resource_id=str(user.id),
            details={"email": user.email},
        )
    )
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email is already registered")
    # Prevent self-escalation to admin on public registration
    role = "operator" if payload.role not in ("operator", "viewer") else payload.role
    user = User(
        email=email,
        full_name=payload.full_name,
        role=role,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(subject=user.email, role=user.role, extra_claims={"name": user.full_name, "uid": user.id})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {
        "email": user.get("sub"),
        "role": user.get("role"),
        "name": user.get("name"),
    }


@router.get("/demo-hint")
def demo_hint():
    """Returns non-secret development mode info."""
    settings = get_settings()
    return {
        "env": settings.APP_ENV,
        "offline_mode": settings.effective_llm_mode == "offline",
        "demo_email_hint": settings.DEMO_ADMIN_EMAIL if settings.APP_ENV == "development" else None,
    }
