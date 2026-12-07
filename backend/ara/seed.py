"""Load the Austin demo world. Safe to run more than once."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ara.db import SessionLocal
from ara.models import Company, Property, PropertyMembership, User
from ara.services import (
    add_company_member,
    add_model_issue,
    add_model_part,
    assign_request,
    complete_request,
    create_appliance,
    create_catalog_model,
    create_company,
    create_draft_property,
    create_property,
    create_request,
    find_user_by_phone,
    hire_company,
    invite_owner_claim,
)


def _user(db: Session, phone: str, name: str, support: bool = False) -> User:
    found = find_user_by_phone(db, phone)
    if found is not None:
        return found
    found = User(
        phone=phone,
        name=name,
        phone_verified_at=datetime.now(timezone.utc),
        is_support_admin=support,
    )
    db.add(found)
    db.flush()
    return found


def _property(db: Session, line1: str) -> Property | None:
    return db.scalar(select(Property).where(Property.line1 == line1))


def seed(db: Session) -> None:
    avery = _user(db, "+15125550100", "Avery Cole", support=True)
    jordan = _user(db, "+15125550101", "Jordan Hale")
    priya = _user(db, "+15125550102", "Priya Shah")
    sam = _user(db, "+15125550103", "Sam Ortiz")
    riley = _user(db, "+15125550104", "Riley Nguyen")
    morgan = _user(db, "+15125550105", "Morgan Ellis")
    casey = _user(db, "+15125550106", "Casey Brooks")
    _user(db, "+15125550107", "Elena Voss")

    hill = db.scalar(select(Company).where(Company.name == "Hill Country Home Service"))
    if hill is None:
        hill = create_company(db, sam, "Hill Country Home Service")
        add_company_member(db, sam, hill.id, riley.phone, "technician")
        add_company_member(db, sam, hill.id, morgan.phone, "onboarding_specialist")
        add_company_member(db, sam, hill.id, sam.phone, "dispatcher")

    lone = db.scalar(select(Company).where(Company.name == "Lone Star HVAC"))
    if lone is None:
        create_company(db, casey, "Lone Star HVAC")

    if _property(db, "1842 Maple Street") is None:
        catalog = create_catalog_model(
            db,
            avery,
            {
                "manufacturer": "Whirlpool",
                "model_number": "WED7120HC",
                "category": "dryer",
                "specifications": {"capacity_cu_ft": "7.4", "fuel": "electric"},
                "average_repair_difficulty": 2,
                "average_quote_cents": 22000,
                "currency": "USD",
            },
        )
        add_model_part(
            db,
            avery,
            catalog.id,
            {
                "part_number": "279838",
                "name": "Heating element",
                "notes": "Common no-heat replacement for this dryer.",
                "list_price_cents": 7400,
            },
        )
        add_model_issue(
            db,
            avery,
            catalog.id,
            {
                "title": "No heat",
                "description": "Clothes tumble but stay damp. Often the heating element or thermal fuse.",
                "difficulty": 3,
                "typical_quote_cents": 26500,
            },
        )
        maple = create_property(
            db,
            jordan,
            {
                "kind": "house",
                "name": "Hale residence",
                "line1": "1842 Maple Street",
                "city": "Austin",
                "region": "TX",
                "postal_code": "78702",
                "country": "US",
                "as_role": "owner",
            },
        )
        dryer, _stay = create_appliance(
            db,
            jordan,
            maple.id,
            {
                "appliance_model_id": catalog.id,
                "serial": "M1842-7741",
                "installed_at": datetime(2022, 4, 18, tzinfo=timezone.utc),
                "attributes": {"location": "laundry closet"},
            },
        )
        hire_company(db, jordan, maple.id, hill.id)
        done = create_request(
            db,
            jordan,
            maple.id,
            {
                "appliance_id": dryer.id,
                "company_id": hill.id,
                "problem": "The dryer runs but the clothes stay cold.",
                "source": "dashboard",
            },
        )
        assign_request(db, sam, done.id, riley.id)
        complete_request(
            db,
            riley,
            done.id,
            {
                "work_summary": "Replaced the heating element and checked the vent.",
                "internal_note": "Customer mentioned a previous scorch mark. Not on the new element.",
                "tax_cents": 2100,
                "currency": "USD",
                "payment_status": "paid",
                "lines": [
                    {
                        "kind": "labor",
                        "description": "Diagnosis and heating element replacement",
                        "quantity": "1.50",
                        "unit_amount_cents": 12000,
                    },
                    {
                        "kind": "part",
                        "description": "Whirlpool heating element 279838",
                        "quantity": "1.00",
                        "unit_amount_cents": 7400,
                    },
                ],
            },
        )
        open_job = create_request(
            db,
            jordan,
            maple.id,
            {
                "appliance_id": dryer.id,
                "company_id": hill.id,
                "problem": "A rumbling noise started after the last repair.",
                "source": "qr",
            },
        )
        assign_request(db, sam, open_job.id, riley.id)

        building = create_property(
            db,
            priya,
            {
                "kind": "building",
                "name": "Barton Flats",
                "line1": "900 South 1st Street",
                "city": "Austin",
                "region": "TX",
                "postal_code": "78704",
                "country": "US",
                "as_role": "manager",
            },
        )
        create_property(
            db,
            priya,
            {
                "kind": "unit",
                "parent_id": building.id,
                "name": "Barton Flats 2",
                "unit_label": "2",
                "line1": "900 South 1st Street",
                "city": "Austin",
                "region": "TX",
                "postal_code": "78704",
                "country": "US",
            },
        )
        draft = create_draft_property(
            db,
            morgan,
            hill.id,
            {
                "kind": "house",
                "name": "Rainey rental",
                "line1": "15 Rainey Street",
                "city": "Austin",
                "region": "TX",
                "postal_code": "78701",
                "country": "US",
            },
        )
        create_appliance(
            db,
            morgan,
            draft.id,
            {"category": "refrigerator", "make": "LG", "model": "LRMVS3006S", "serial": "R15-2208"},
        )
        invite_owner_claim(db, morgan, draft.id, jordan.phone)


def main() -> None:
    db = SessionLocal()
    try:
        seed(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    print("Demo world is loaded. Dev OTP code is the value of ARA_OTP_CODE (424242 by default).")


if __name__ == "__main__":
    main()
