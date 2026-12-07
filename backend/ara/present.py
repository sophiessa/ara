import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ara.models import Picture, ServiceLine, ServiceRequest
from ara.permissions import sees_internal_note


def _val(value):
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    return value


def property_out(prop) -> dict:
    return {
        "id": str(prop.id),
        "kind": _val(prop.kind),
        "parent_id": str(prop.parent_id) if prop.parent_id else None,
        "name": prop.name,
        "unit_label": prop.unit_label,
        "line1": prop.line1,
        "line2": prop.line2,
        "city": prop.city,
        "region": prop.region,
        "postal_code": prop.postal_code,
        "country": prop.country,
        "status": _val(prop.status),
        "created_by_company_id": str(prop.created_by_company_id) if prop.created_by_company_id else None,
    }


def appliance_out(appliance, installation) -> dict:
    return {
        "id": str(appliance.id),
        "appliance_model_id": str(appliance.appliance_model_id) if appliance.appliance_model_id else None,
        "category": appliance.category,
        "make": appliance.make,
        "model": appliance.model,
        "serial": appliance.serial,
        "status": _val(appliance.status),
        "qr_token": appliance.qr_token,
        "attributes": appliance.attributes or {},
        "replaced_appliance_id": str(appliance.replaced_appliance_id) if appliance.replaced_appliance_id else None,
        "current_property_id": str(installation.property_id) if installation else None,
        "installed_at": installation.installed_at.isoformat() if installation else None,
    }


def event_out(event) -> dict:
    return {
        "id": str(event.id),
        "appliance_id": str(event.appliance_id),
        "event_type": _val(event.event_type),
        "occurred_at": event.occurred_at.isoformat(),
        "actor_user_id": str(event.actor_user_id),
        "property_id": str(event.property_id) if event.property_id else None,
        "installation_id": str(event.installation_id) if event.installation_id else None,
        "service_request_id": str(event.service_request_id) if event.service_request_id else None,
        "company_id": str(event.company_id) if event.company_id else None,
        "source": _val(event.source),
        "supersedes_event_id": str(event.supersedes_event_id) if event.supersedes_event_id else None,
        "payload": event.payload or {},
    }


def picture_out(picture: Picture) -> dict:
    return {
        "id": str(picture.id),
        "appliance_id": str(picture.appliance_id),
        "event_id": str(picture.event_id) if picture.event_id else None,
        "service_request_id": str(picture.service_request_id) if picture.service_request_id else None,
        "content_type": picture.content_type,
        "byte_size": picture.byte_size,
        "caption": picture.caption,
        "sort_order": picture.sort_order,
    }


def request_out(db: Session, user, request: ServiceRequest) -> dict:
    lines = db.scalars(
        select(ServiceLine).where(ServiceLine.service_request_id == request.id)
    ).all()
    pictures = db.scalars(
        select(Picture).where(Picture.service_request_id == request.id)
    ).all()
    note = request.internal_note if sees_internal_note(db, user, request) else None
    return {
        "id": str(request.id),
        "property_id": str(request.property_id),
        "appliance_id": str(request.appliance_id),
        "company_id": str(request.company_id),
        "assigned_technician_id": str(request.assigned_technician_id) if request.assigned_technician_id else None,
        "source": _val(request.source),
        "status": _val(request.status),
        "problem": request.problem,
        "work_summary": request.work_summary,
        "internal_note": note,
        "currency": request.currency,
        "tax_cents": request.tax_cents,
        "total_cents": request.total_cents,
        "payment_status": _val(request.payment_status) if request.payment_status else None,
        "address_snapshot": request.address_snapshot,
        "category_snapshot": request.category_snapshot,
        "make_snapshot": request.make_snapshot,
        "model_snapshot": request.model_snapshot,
        "serial_snapshot": request.serial_snapshot,
        "appliance_model_snapshot_id": str(request.appliance_model_snapshot_id)
        if request.appliance_model_snapshot_id
        else None,
        "completed_at": request.completed_at.isoformat() if request.completed_at else None,
        "lines": [
            {
                "id": str(line.id),
                "kind": _val(line.kind),
                "description": line.description,
                "quantity": format(line.quantity, "f"),
                "unit_amount_cents": line.unit_amount_cents,
                "amount_cents": line.amount_cents,
            }
            for line in lines
        ],
        "pictures": [picture_out(picture) for picture in pictures],
    }
