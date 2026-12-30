from datetime import date
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="operator")


class CallSimulateRequest(BaseModel):
    visit_id: Optional[int] = None
    call_session_id: Optional[str] = None
    dtmf_key: Optional[str] = None
    previous_dtmf: Optional[str] = None
    user_message: str = Field(default="", max_length=2000)
    conversation_history: list[dict[str, str]] = Field(default_factory=list)
    retry_count: int = Field(default=0, ge=0, le=5)
    dry_run: bool = False


class VisitCreateRequest(BaseModel):
    customer_id: int
    technician_id: int
    scheduled_date: date
    slot_start: str = Field(pattern=r"^(08|10|12|14|16|18):00$")
    appliance_type: str = Field(min_length=2, max_length=64)
    appliance_problem: str = Field(min_length=3, max_length=500)
    priority: str = Field(default="normal")
    address_landmark: Optional[str] = None


class VisitRescheduleRequest(BaseModel):
    new_slot_start: str = Field(pattern=r"^(08|10|12|14|16|18):00$")
    new_date: Optional[date] = None
    reason: Optional[str] = None


class VisitCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by operator", max_length=300)
    auto_promote_waitlist: bool = True


class TechnicianCreateRequest(BaseModel):
    tech_code: str = Field(min_length=3, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=32)
    skills: list[str]
    zones: list[str]
    home_lat: float = 12.9716
    home_lng: float = 77.5946
    rating: float = Field(default=4.7, ge=1.0, le=5.0)
    max_daily_visits: int = Field(default=6, ge=1, le=12)


class CustomerCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=32)
    preferred_language: str = Field(default="en")
    zone: str = Field(min_length=2, max_length=80)
    address: str = Field(min_length=4, max_length=400)
    landmark: Optional[str] = None


class CustomerDndRequest(BaseModel):
    dnd_enabled: bool
    reason: str = Field(default="Updated by operator", max_length=300)


class WaitlistCreateRequest(BaseModel):
    customer_id: int
    appliance_type: str
    appliance_problem: str
    zone: str
    preferred_date: date
    preferred_slot_start: str = Field(pattern=r"^(08|10|12|14|16|18):00$")
    priority: str = Field(default="normal")


class ReviewUpdateRequest(BaseModel):
    status: str = Field(pattern=r"^(open|in_progress|resolved|dismissed)$")
    assigned_to: Optional[str] = None
    resolution_note: Optional[str] = None


class RagSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=10)
    conversation_context: str = Field(default="", max_length=2000)


class RagIngestRequest(BaseModel):
    doc_id: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=10, max_length=50000)
    category: str = Field(default="general")


class WebhookEventPayload(BaseModel):
    event_id: str
    visit_code: Optional[str] = None
    dtmf_key: Optional[str] = None
    transcript: str = ""
    from_number: Optional[str] = None
