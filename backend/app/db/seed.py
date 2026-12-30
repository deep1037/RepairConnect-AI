"""Idempotent seed script for RepairConnect AI 2.0.

Implements the exact Shramii AI/ML Intern Assignment scenario:
- 3 skilled technicians
- 10 appliance repair visits booked for tomorrow
- 4 waiting list customers
- Fictional demo admin & operator auth accounts
- Initial FinalSchedule rows & sample MongoDB RAG docs
"""

from datetime import date, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    AuditLog,
    Customer,
    FinalSchedule,
    Technician,
    User,
    Visit,
    WaitingListEntry,
)
from app.db.mongo import ensure_mongo_indexes


def get_tomorrow() -> date:
    return date.today() + timedelta(days=1)


TECHNICIANS_DATA = [
    {
        "tech_code": "TECH-01",
        "name": "Rajesh Kumar",
        "phone": "+91-98765-10001",
        "skills": ["ac", "refrigerator", "geyser", "microwave"],
        "zones": ["Indiranagar", "Koramangala", "Domlur"],
        "home_lat": 12.9719,
        "home_lng": 77.6412,
        "rating": 4.9,
        "max_daily_visits": 5,
    },
    {
        "tech_code": "TECH-02",
        "name": "Imran Sheikh",
        "phone": "+91-98765-10002",
        "skills": ["washing_machine", "refrigerator", "water_purifier", "chimney"],
        "zones": ["HSR Layout", "Koramangala", "BTM Layout"],
        "home_lat": 12.9116,
        "home_lng": 77.6474,
        "rating": 4.8,
        "max_daily_visits": 5,
    },
    {
        "tech_code": "TECH-03",
        "name": "Suresh Nair",
        "phone": "+91-98765-10003",
        "skills": ["ac", "washing_machine", "microwave", "geyser", "chimney", "water_purifier"],
        "zones": ["Whitefield", "Marathahalli", "Jayanagar", "Indiranagar"],
        "home_lat": 12.9698,
        "home_lng": 77.7499,
        "rating": 4.7,
        "max_daily_visits": 5,
    },
]

# 10 booked customers + 4 waiting list customers (100% fictional data)
CUSTOMERS_DATA = [
    {"customer_code": "CUST-001", "name": "Aarav Mehta", "phone": "+91-98111-20001", "preferred_language": "en", "zone": "Indiranagar", "address": "12th Main Road, HAL 2nd Stage", "landmark": "Near Metro Gate 2", "latitude": 12.9784, "longitude": 77.6408},
    {"customer_code": "CUST-002", "name": "Priya Sharma", "phone": "+91-98111-20002", "preferred_language": "hi", "zone": "Koramangala", "address": "80 Feet Road, 4th Block", "landmark": "HDFC Bank ke samne", "latitude": 12.9352, "longitude": 77.6245},
    {"customer_code": "CUST-003", "name": "Vikram Reddy", "phone": "+91-98111-20003", "preferred_language": "en", "zone": "HSR Layout", "address": "Sector 2, 27th Main", "landmark": "Opposite Agara Lake Park", "latitude": 12.9121, "longitude": 77.6446},
    {"customer_code": "CUST-004", "name": "Neha Verma", "phone": "+91-98111-20004", "preferred_language": "hinglish", "zone": "Indiranagar", "address": "CMH Road, Flat 304", "landmark": "Above Apollo Pharmacy", "latitude": 12.9789, "longitude": 77.6387},
    {"customer_code": "CUST-005", "name": "Rohan Iyer", "phone": "+91-98111-20005", "preferred_language": "en", "zone": "Koramangala", "address": "6th Block, 18th Cross", "landmark": "Near Bethany School", "latitude": 12.9388, "longitude": 77.6203},
    {"customer_code": "CUST-006", "name": "Ananya Joshi", "phone": "+91-98111-20006", "preferred_language": "hi", "zone": "Jayanagar", "address": "4th Block, 11th Main", "landmark": "Shiv Mandir ke paas", "latitude": 12.9250, "longitude": 77.5938},
    {"customer_code": "CUST-007", "name": "Karthik Rao", "phone": "+91-98111-20007", "preferred_language": "en", "zone": "Whitefield", "address": "ITPL Main Road, Tower B", "landmark": "Next to Forum Mall", "latitude": 12.9854, "longitude": 77.7361},
    {"customer_code": "CUST-008", "name": "Meera Kulkarni", "phone": "+91-98111-20008", "preferred_language": "hinglish", "zone": "BTM Layout", "address": "2nd Stage, 7th Cross", "landmark": "Udupi Garden Signal ke paas", "latitude": 12.9166, "longitude": 77.6101},
    {"customer_code": "CUST-009", "name": "Siddharth Gupta", "phone": "+91-98111-20009", "preferred_language": "en", "zone": "Marathahalli", "address": "Outer Ring Road, Villa 12", "landmark": "Behind Innovative Multiplex", "latitude": 12.9569, "longitude": 77.7011},
    {"customer_code": "CUST-010", "name": "Kavita Deshmukh", "phone": "+91-98111-20010", "preferred_language": "hi", "zone": "Domlur", "address": "1st Stage, 4th Cross", "landmark": "Domlur Bus Stop ke peeche", "latitude": 12.9609, "longitude": 77.6387},
    # Waiting list customers (4)
    {"customer_code": "CUST-011", "name": "Arjun Malhotra", "phone": "+91-98111-20011", "preferred_language": "en", "zone": "Indiranagar", "address": "100 Feet Road, Apt 5A", "landmark": "Near Toit Brewery", "latitude": 12.9791, "longitude": 77.6407},
    {"customer_code": "CUST-012", "name": "Sunita Patel", "phone": "+91-98111-20012", "preferred_language": "hi", "zone": "HSR Layout", "address": "Sector 1, 14th Main", "landmark": "Banshankari Temple ke paas", "latitude": 12.9140, "longitude": 77.6410},
    {"customer_code": "CUST-013", "name": "Deepak Tiwari", "phone": "+91-98111-20013", "preferred_language": "hinglish", "zone": "Whitefield", "address": "Varthur Road, Block C", "landmark": "Opposite D-Mart", "latitude": 12.9620, "longitude": 77.7420},
    {"customer_code": "CUST-014", "name": "Ritika Bansal", "phone": "+91-98111-20014", "preferred_language": "en", "zone": "Koramangala", "address": "3rd Block, 1st A Main", "landmark": "Near Sony World Signal", "latitude": 12.9310, "longitude": 77.6285},
]

# Exact 10 visits for tomorrow across 3 technicians (zero overlapping slots!)
VISITS_DATA = [
    {"visit_code": "VIS-1001", "customer_code": "CUST-001", "tech_code": "TECH-01", "slot_start": "08:00", "slot_end": "10:00", "appliance_type": "ac", "appliance_brand": "Samsung", "appliance_problem": "Split AC not cooling properly", "priority": "normal"},
    {"visit_code": "VIS-1002", "customer_code": "CUST-002", "tech_code": "TECH-01", "slot_start": "10:00", "slot_end": "12:00", "appliance_type": "refrigerator", "appliance_brand": "LG", "appliance_problem": "Refrigerator ice buildup and weak cooling", "priority": "normal"},
    {"visit_code": "VIS-1003", "customer_code": "CUST-003", "tech_code": "TECH-02", "slot_start": "08:00", "slot_end": "10:00", "appliance_type": "washing_machine", "appliance_brand": "Bosch", "appliance_problem": "Front-load washer drum not spinning", "priority": "normal"},
    {"visit_code": "VIS-1004", "customer_code": "CUST-004", "tech_code": "TECH-01", "slot_start": "14:00", "slot_end": "16:00", "appliance_type": "microwave", "appliance_brand": "IFB", "appliance_problem": "Microwave turntable stops mid-cycle", "priority": "normal"},
    {"visit_code": "VIS-1005", "customer_code": "CUST-005", "tech_code": "TECH-02", "slot_start": "10:00", "slot_end": "12:00", "appliance_type": "water_purifier", "appliance_brand": "Kent", "appliance_problem": "RO purifier low water flow and bitter taste", "priority": "normal"},
    {"visit_code": "VIS-1006", "customer_code": "CUST-006", "tech_code": "TECH-03", "slot_start": "10:00", "slot_end": "12:00", "appliance_type": "geyser", "appliance_brand": "Racold", "appliance_problem": "Water heater takes too long to warm", "priority": "normal"},
    {"visit_code": "VIS-1007", "customer_code": "CUST-007", "tech_code": "TECH-03", "slot_start": "12:00", "slot_end": "14:00", "appliance_type": "ac", "appliance_brand": "Daikin", "appliance_problem": "Indoor AC unit dripping water", "priority": "high"},
    {"visit_code": "VIS-1008", "customer_code": "CUST-008", "tech_code": "TECH-02", "slot_start": "14:00", "slot_end": "16:00", "appliance_type": "chimney", "appliance_brand": "Faber", "appliance_problem": "Kitchen chimney suction weak and loud hum", "priority": "normal"},
    {"visit_code": "VIS-1009", "customer_code": "CUST-009", "tech_code": "TECH-03", "slot_start": "16:00", "slot_end": "18:00", "appliance_type": "washing_machine", "appliance_brand": "Whirlpool", "appliance_problem": "Water drain error E03", "priority": "normal"},
    {"visit_code": "VIS-1010", "customer_code": "CUST-010", "tech_code": "TECH-01", "slot_start": "16:00", "slot_end": "18:00", "appliance_type": "geyser", "appliance_brand": "Havells", "appliance_problem": "Thermostat indicator blinking intermittently", "priority": "normal"},
]

WAITLIST_DATA = [
    {"waitlist_code": "WL-2001", "customer_code": "CUST-011", "appliance_type": "ac", "appliance_brand": "Voltas", "appliance_problem": "AC blowing warm air, gas check needed", "zone": "Indiranagar", "preferred_slot_start": "08:00", "preferred_slot_end": "10:00", "priority": "high"},
    {"waitlist_code": "WL-2002", "customer_code": "CUST-012", "appliance_type": "washing_machine", "appliance_brand": "Samsung", "appliance_problem": "Washing machine door latch stuck", "zone": "HSR Layout", "preferred_slot_start": "10:00", "preferred_slot_end": "12:00", "priority": "normal"},
    {"waitlist_code": "WL-2003", "customer_code": "CUST-013", "appliance_type": "microwave", "appliance_brand": "LG", "appliance_problem": "Microwave display panel dim", "zone": "Whitefield", "preferred_slot_start": "14:00", "preferred_slot_end": "16:00", "priority": "normal"},
    {"waitlist_code": "WL-2004", "customer_code": "CUST-014", "appliance_type": "refrigerator", "appliance_brand": "Godrej", "appliance_problem": "Freezer frost build-up every 2 days", "zone": "Koramangala", "preferred_slot_start": "10:00", "preferred_slot_end": "12:00", "priority": "high"},
]


def seed_database(db: Session) -> dict:
    settings = get_settings()
    tomorrow = get_tomorrow()
    created = {"users": 0, "technicians": 0, "customers": 0, "visits": 0, "waitlist": 0}

    # Users (demo accounts)
    demo_users = [
        (settings.DEMO_ADMIN_EMAIL, "Deepak Admin", "admin", settings.DEMO_ADMIN_PASSWORD),
        (settings.DEMO_OPERATOR_EMAIL, "Operations Specialist", "operator", settings.DEMO_OPERATOR_PASSWORD),
    ]
    for email, full_name, role, pw in demo_users:
        if not db.scalar(select(User).where(User.email == email)):
            db.add(User(email=email, full_name=full_name, role=role, hashed_password=hash_password(pw)))
            created["users"] += 1

    # Technicians
    tech_map: dict[str, Technician] = {}
    for t in TECHNICIANS_DATA:
        existing = db.scalar(select(Technician).where(Technician.tech_code == t["tech_code"]))
        if not existing:
            existing = Technician(**t)
            db.add(existing)
            db.flush()
            created["technicians"] += 1
        tech_map[t["tech_code"]] = existing

    # Customers
    cust_map: dict[str, Customer] = {}
    for c in CUSTOMERS_DATA:
        existing = db.scalar(select(Customer).where(Customer.customer_code == c["customer_code"]))
        if not existing:
            existing = Customer(**c)
            db.add(existing)
            db.flush()
            created["customers"] += 1
        cust_map[c["customer_code"]] = existing

    # Visits (10 booked for tomorrow)
    for v in VISITS_DATA:
        existing = db.scalar(select(Visit).where(Visit.visit_code == v["visit_code"]))
        if not existing:
            cust = cust_map[v["customer_code"]]
            tech = tech_map[v["tech_code"]]
            visit = Visit(
                visit_code=v["visit_code"],
                customer_id=cust.id,
                technician_id=tech.id,
                scheduled_date=tomorrow,
                slot_start=v["slot_start"],
                slot_end=v["slot_end"],
                appliance_type=v["appliance_type"],
                appliance_brand=v["appliance_brand"],
                appliance_problem=v["appliance_problem"],
                address_landmark=cust.landmark,
                status="pending_confirmation",
                confirmation_status="pending",
                priority=v["priority"],
                source="scheduled",
                decision_reason=f"Initial booking assigned to {tech.name} (skill match: {v['appliance_type']}, zone: {cust.zone}).",
            )
            db.add(visit)
            db.flush()
            db.add(
                FinalSchedule(
                    scheduled_date=tomorrow,
                    technician_id=tech.id,
                    visit_id=visit.id,
                    customer_id=cust.id,
                    slot_start=v["slot_start"],
                    slot_end=v["slot_end"],
                    appliance_type=v["appliance_type"],
                    address_landmark=cust.landmark,
                    assignment_source="initial",
                    allocation_score=0.92,
                    one_line_reason=f"Initial slot assigned to {tech.name} based on {v['appliance_type']} skill & {cust.zone} coverage.",
                )
            )
            created["visits"] += 1

    # Waiting list (4 customers)
    for w in WAITLIST_DATA:
        existing = db.scalar(
            select(WaitingListEntry).where(WaitingListEntry.waitlist_code == w["waitlist_code"])
        )
        if not existing:
            cust = cust_map[w["customer_code"]]
            db.add(
                WaitingListEntry(
                    waitlist_code=w["waitlist_code"],
                    customer_id=cust.id,
                    appliance_type=w["appliance_type"],
                    appliance_brand=w["appliance_brand"],
                    appliance_problem=w["appliance_problem"],
                    address_landmark=cust.landmark,
                    zone=w["zone"],
                    preferred_date=tomorrow,
                    preferred_slot_start=w["preferred_slot_start"],
                    preferred_slot_end=w["preferred_slot_end"],
                    priority=w["priority"],
                    status="waiting",
                )
            )
            created["waitlist"] += 1

    if any(created.values()):
        db.add(
            AuditLog(
                actor_email="system",
                actor_role="system",
                action="SEED_INITIALIZED",
                resource_type="database",
                resource_id="bootstrap",
                details={"tomorrow": tomorrow.isoformat(), **created},
            )
        )

    db.commit()

    # Best-effort MongoDB index creation
    try:
        ensure_mongo_indexes()
    except Exception:
        pass

    return {"tomorrow": tomorrow.isoformat(), "created": created}
