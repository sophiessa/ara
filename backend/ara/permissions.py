"""Server-side access checks. Routes and services call these before private reads or writes."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ara.models import (
    CompanyMembership,
    CompanyRole,
    Installation,
    MembershipRole,
    MembershipStatus,
    Property,
    PropertyCompanyLink,
    PropertyMembership,
    RequestStatus,
    ServiceRequest,
    User,
)

OPEN_REQUEST = {RequestStatus.open, RequestStatus.assigned, RequestStatus.in_progress}
MANAGE_ROLES = {MembershipRole.owner, MembershipRole.manager}


def forbid() -> None:
    raise HTTPException(status_code=403, detail="Forbidden")


def company_roles(db: Session, user: User, company_id: uuid.UUID) -> set[CompanyRole]:
    if user.is_support_admin:
        return set(CompanyRole)
    rows = db.scalars(
        select(CompanyMembership.role).where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.company_id == company_id,
        )
    ).all()
    return set(rows)


def require_company_role(db: Session, user: User, company_id: uuid.UUID, roles: set[CompanyRole]) -> None:
    if company_roles(db, user, company_id).isdisjoint(roles):
        forbid()


def _memberships(db: Session, user: User) -> list[PropertyMembership]:
    return list(
        db.scalars(
            select(PropertyMembership).where(
                PropertyMembership.user_id == user.id,
                PropertyMembership.status == MembershipStatus.active,
            )
        ).all()
    )


def _expand(db: Session, root_ids: set[uuid.UUID]) -> set[uuid.UUID]:
    if not root_ids:
        return set()
    covered = set(root_ids)
    children = set(
        db.scalars(select(Property.id).where(Property.parent_id.in_(covered))).all()
    )
    covered |= children
    if children:
        covered |= set(db.scalars(select(Property.id).where(Property.parent_id.in_(children))).all())
    return covered


def managed_property_ids(db: Session, user: User) -> set[uuid.UUID] | None:
    """None means every property (support admin)."""
    if user.is_support_admin:
        return None
    roots = {m.property_id for m in _memberships(db, user) if m.role in MANAGE_ROLES}
    return _expand(db, roots)


def readable_property_ids(db: Session, user: User) -> set[uuid.UUID] | None:
    if user.is_support_admin:
        return None
    managed = managed_property_ids(db, user) or set()
    resident = {m.property_id for m in _memberships(db, user) if m.role == MembershipRole.resident}
    return managed | resident


def can_manage_property(db: Session, user: User, property_id: uuid.UUID) -> bool:
    if user.is_support_admin:
        return True
    managed = managed_property_ids(db, user)
    return managed is not None and property_id in managed


def require_manage_property(db: Session, user: User, property_id: uuid.UUID) -> None:
    if not can_manage_property(db, user, property_id):
        forbid()


def require_read_property(db: Session, user: User, property_id: uuid.UUID) -> None:
    if user.is_support_admin:
        return
    readable = readable_property_ids(db, user)
    if readable is None or property_id not in readable:
        forbid()


def open_installation(db: Session, appliance_id: uuid.UUID) -> Installation | None:
    return db.scalar(
        select(Installation).where(
            Installation.appliance_id == appliance_id,
            Installation.removed_at.is_(None),
        )
    )


def _onboarding_draft(db: Session, user: User, prop: Property) -> bool:
    if prop.status.value != "draft" or prop.created_by_company_id is None:
        return False
    return CompanyRole.onboarding_specialist in company_roles(db, user, prop.created_by_company_id)


def can_edit_appliance(db: Session, user: User, appliance_id: uuid.UUID) -> bool:
    if user.is_support_admin:
        return True
    stay = open_installation(db, appliance_id)
    if stay is None:
        return False
    prop = db.get(Property, stay.property_id)
    if prop is None:
        return False
    if can_manage_property(db, user, prop.id):
        return True
    return _onboarding_draft(db, user, prop)


def require_edit_appliance(db: Session, user: User, appliance_id: uuid.UUID) -> None:
    if not can_edit_appliance(db, user, appliance_id):
        forbid()


def open_request_for_company(
    db: Session, user: User, appliance_id: uuid.UUID
) -> ServiceRequest | None:
    if user.is_support_admin:
        return db.scalar(
            select(ServiceRequest).where(
                ServiceRequest.appliance_id == appliance_id,
                ServiceRequest.status.in_(OPEN_REQUEST),
            )
        )
    company_ids = list(
        db.scalars(select(CompanyMembership.company_id).where(CompanyMembership.user_id == user.id)).all()
    )
    if not company_ids:
        return None
    return db.scalar(
        select(ServiceRequest).where(
            ServiceRequest.appliance_id == appliance_id,
            ServiceRequest.company_id.in_(company_ids),
            ServiceRequest.status.in_(OPEN_REQUEST),
        )
    )


def can_read_appliance(db: Session, user: User, appliance_id: uuid.UUID) -> bool:
    if can_edit_appliance(db, user, appliance_id):
        return True
    stay = open_installation(db, appliance_id)
    if stay is not None:
        readable = readable_property_ids(db, user)
        if readable is None or stay.property_id in readable:
            return True
        prop = db.get(Property, stay.property_id)
        if prop is not None and _onboarding_draft(db, user, prop):
            return True
    return open_request_for_company(db, user, appliance_id) is not None


def require_read_appliance(db: Session, user: User, appliance_id: uuid.UUID) -> None:
    if not can_read_appliance(db, user, appliance_id):
        forbid()


def ancestor_ids(db: Session, property_id: uuid.UUID) -> list[uuid.UUID]:
    ids: list[uuid.UUID] = []
    current = db.get(Property, property_id)
    seen: set[uuid.UUID] = set()
    while current is not None and current.id not in seen:
        seen.add(current.id)
        ids.append(current.id)
        current = db.get(Property, current.parent_id) if current.parent_id else None
    return ids


def company_is_hired(db: Session, company_id: uuid.UUID, property_id: uuid.UUID) -> bool:
    ids = ancestor_ids(db, property_id)
    if not ids:
        return False
    link = db.scalar(
        select(PropertyCompanyLink.id).where(
            PropertyCompanyLink.company_id == company_id,
            PropertyCompanyLink.property_id.in_(ids),
        )
    )
    return link is not None


def can_read_request(db: Session, user: User, request: ServiceRequest) -> bool:
    if user.is_support_admin:
        return True
    if company_roles(db, user, request.company_id):
        return True
    return can_manage_property(db, user, request.property_id)


def require_read_request(db: Session, user: User, request: ServiceRequest) -> None:
    if not can_read_request(db, user, request):
        forbid()


def sees_internal_note(db: Session, user: User, request: ServiceRequest) -> bool:
    if user.is_support_admin:
        return True
    return bool(company_roles(db, user, request.company_id))
