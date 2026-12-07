import re
import secrets
import uuid
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ara.config import get_settings
from ara.models import (
    Appliance,
    ApplianceEvent,
    ApplianceModel,
    ApplianceStatus,
    Company,
    CompanyMembership,
    CompanyRole,
    EventSource,
    EventType,
    Installation,
    Invite,
    InviteStatus,
    MembershipRole,
    MembershipStatus,
    ModelDocument,
    ModelIssue,
    ModelPart,
    OwnershipClaim,
    ClaimStatus,
    Picture,
    Property,
    PropertyCompanyLink,
    PropertyKind,
    PropertyMembership,
    PropertyStatus,
    RequestSource,
    RequestStatus,
    ServiceLine,
    ServiceRequest,
    TransferRequest,
    TransferStatus,
    User,
    utcnow,
)
from ara.permissions import (
    _expand,
    _onboarding_draft,
    can_edit_appliance,
    can_manage_property,
    can_read_request,
    company_is_hired,
    company_roles,
    forbid,
    open_installation,
    require_company_role,
    require_edit_appliance,
    require_manage_property,
    require_read_appliance,
    require_read_property,
    require_read_request,
)
from ara.security import hash_token

PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def clean_phone(phone: str) -> str:
    compact = phone.strip().replace(" ", "").replace("-", "")
    if not PHONE_RE.match(compact):
        raise HTTPException(status_code=422, detail="Phone must be E.164, like +15125550100")
    return compact


def normalize_address(line1, line2, unit_label, city, region, postal_code, country) -> str:
    raw = " ".join(part for part in [line1, line2, unit_label, city, region, postal_code, country] if part)
    cleaned = re.sub(r"[^A-Za-z0-9]+", " ", raw).upper()
    return re.sub(r"\s+", " ", cleaned).strip()


def format_address(prop: Property) -> str:
    unit = f", {prop.unit_label}" if prop.unit_label else ""
    extra = f", {prop.line2}" if prop.line2 else ""
    return f"{prop.line1}{extra}{unit}, {prop.city}, {prop.region} {prop.postal_code}"


def _duplicate(db: Session, parent_id: uuid.UUID | None, normalized: str) -> Property | None:
    stmt = select(Property).where(Property.normalized_address == normalized)
    if parent_id is None:
        stmt = stmt.where(Property.parent_id.is_(None))
    else:
        stmt = stmt.where(Property.parent_id == parent_id)
    return db.scalar(stmt)


def _require_parent_shape(kind: PropertyKind, parent: Property | None) -> None:
    if kind in {PropertyKind.house, PropertyKind.complex}:
        if parent is not None:
            raise HTTPException(status_code=422, detail="A house or complex has no parent")
        return
    if kind == PropertyKind.building:
        if parent is not None and parent.kind != PropertyKind.complex:
            raise HTTPException(status_code=422, detail="A building's parent is a complex")
        return
    if kind == PropertyKind.unit:
        if parent is None or parent.kind != PropertyKind.building:
            raise HTTPException(status_code=422, detail="A unit's parent is a building")
        return
    raise HTTPException(status_code=422, detail="Unknown property kind")


def _can_populate(db: Session, user: User, prop: Property) -> bool:
    return user.is_support_admin or can_manage_property(db, user, prop.id) or _onboarding_draft(db, user, prop)


def require_populate(db: Session, user: User, prop: Property) -> None:
    if not _can_populate(db, user, prop):
        forbid()


def _source(db: Session, user: User, prop: Property) -> EventSource:
    if can_manage_property(db, user, prop.id) or user.is_support_admin:
        return EventSource.owner
    return EventSource.company


def _add_event(db: Session, **kwargs) -> ApplianceEvent:
    event = ApplianceEvent(payload=kwargs.pop("payload", {}), **kwargs)
    db.add(event)
    db.flush()
    return event


def find_user_by_phone(db: Session, phone: str) -> User | None:
    return db.scalar(select(User).where(User.phone == phone))


def create_property(db: Session, user: User, data: dict) -> Property:
    parent = db.get(Property, data["parent_id"]) if data.get("parent_id") else None
    if data.get("parent_id") and parent is None:
        raise HTTPException(status_code=404, detail="Parent property not found")
    kind = PropertyKind(data["kind"])
    _require_parent_shape(kind, parent)
    if parent is None:
        if not user.is_support_admin and data["as_role"] not in {MembershipRole.owner, MembershipRole.manager}:
            raise HTTPException(status_code=422, detail="Role must be owner or manager")
    else:
        require_manage_property(db, user, parent.id)
    normalized = normalize_address(
        data["line1"], data.get("line2") or "", data.get("unit_label") or "",
        data["city"], data["region"], data["postal_code"], data["country"],
    )
    existing = _duplicate(db, parent.id if parent else None, normalized)
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail={"message": "That address already exists", "property_id": str(existing.id)},
        )
    prop = Property(
        kind=kind,
        parent_id=parent.id if parent else None,
        name=data.get("name") or "",
        unit_label=data.get("unit_label") or "",
        line1=data["line1"],
        line2=data.get("line2") or "",
        city=data["city"],
        region=data["region"],
        postal_code=data["postal_code"],
        country=data["country"],
        normalized_address=normalized,
        status=PropertyStatus.active,
        created_by_user_id=user.id,
    )
    db.add(prop)
    db.flush()
    if parent is None:
        role = MembershipRole(data.get("as_role") or MembershipRole.owner)
        db.add(PropertyMembership(user_id=user.id, property_id=prop.id, role=role, status=MembershipStatus.active))
        db.flush()
    return prop


def create_draft_property(db: Session, user: User, company_id: uuid.UUID, data: dict) -> Property:
    require_company_role(db, user, company_id, {CompanyRole.onboarding_specialist})
    parent = db.get(Property, data["parent_id"]) if data.get("parent_id") else None
    if data.get("parent_id") and parent is None:
        raise HTTPException(status_code=404, detail="Parent property not found")
    if parent is not None and not _onboarding_draft(db, user, parent):
        forbid()
    kind = PropertyKind(data["kind"])
    _require_parent_shape(kind, parent)
    normalized = normalize_address(
        data["line1"], data.get("line2") or "", data.get("unit_label") or "",
        data["city"], data["region"], data["postal_code"], data["country"],
    )
    existing = _duplicate(db, parent.id if parent else None, normalized)
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail={"message": "That address already exists", "property_id": str(existing.id)},
        )
    prop = Property(
        kind=kind,
        parent_id=parent.id if parent else None,
        name=data.get("name") or "",
        unit_label=data.get("unit_label") or "",
        line1=data["line1"],
        line2=data.get("line2") or "",
        city=data["city"],
        region=data["region"],
        postal_code=data["postal_code"],
        country=data["country"],
        normalized_address=normalized,
        status=PropertyStatus.draft,
        created_by_user_id=user.id,
        created_by_company_id=company_id,
    )
    db.add(prop)
    db.flush()
    db.add(PropertyCompanyLink(property_id=prop.id, company_id=company_id, created_by_user_id=user.id))
    db.flush()
    return prop


def list_properties(db: Session, user: User) -> list[Property]:
    from ara.permissions import readable_property_ids

    readable = readable_property_ids(db, user)
    stmt = select(Property).order_by(Property.name)
    if readable is not None:
        if not readable:
            return []
        stmt = stmt.where(Property.id.in_(readable))
    return list(db.scalars(stmt).all())


def get_property(db: Session, user: User, property_id: uuid.UUID) -> Property:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_property(db, user, prop.id)
    return prop


def invite_manager(db: Session, user: User, property_id: uuid.UUID, phone: str) -> Invite:
    require_manage_property(db, user, property_id)
    invite = Invite(
        token=secrets.token_urlsafe(24),
        property_id=property_id,
        phone=clean_phone(phone),
        role=MembershipRole.manager,
        created_by_user_id=user.id,
    )
    db.add(invite)
    db.flush()
    return invite


def invite_owner_claim(db: Session, user: User, property_id: uuid.UUID, phone: str) -> Invite:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    if not _onboarding_draft(db, user, prop):
        forbid()
    pending = db.scalar(
        select(Invite).where(
            Invite.property_id == property_id,
            Invite.role == MembershipRole.owner,
            Invite.status == InviteStatus.pending,
        )
    )
    if pending is not None:
        raise HTTPException(status_code=409, detail="An owner invite is already pending")
    invite = Invite(
        token=secrets.token_urlsafe(24),
        property_id=property_id,
        phone=clean_phone(phone),
        role=MembershipRole.owner,
        created_by_user_id=user.id,
    )
    db.add(invite)
    db.flush()
    return invite


def _invite_for_user(db: Session, user: User, token: str) -> Invite:
    invite = db.scalar(select(Invite).where(Invite.token == token))
    if invite is None:
        raise HTTPException(status_code=404, detail="Not found")
    if invite.phone != user.phone:
        forbid()
    if invite.status != InviteStatus.pending:
        raise HTTPException(status_code=409, detail="Invite is no longer pending")
    return invite


def accept_invite(db: Session, user: User, token: str) -> PropertyMembership:
    invite = _invite_for_user(db, user, token)
    prop = db.get(Property, invite.property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    if invite.role == MembershipRole.owner:
        if prop.status != PropertyStatus.draft:
            raise HTTPException(status_code=409, detail="This draft is no longer open")
        if _active_owner(db, prop.id) is not None:
            raise HTTPException(status_code=409, detail="This property already has an owner")
        prop.status = PropertyStatus.active
    existing = db.scalar(
        select(PropertyMembership).where(
            PropertyMembership.user_id == user.id,
            PropertyMembership.property_id == prop.id,
            PropertyMembership.role == invite.role,
        )
    )
    if existing is None:
        existing = PropertyMembership(
            user_id=user.id,
            property_id=prop.id,
            role=invite.role,
            status=MembershipStatus.active,
        )
        db.add(existing)
    else:
        existing.status = MembershipStatus.active
    invite.status = InviteStatus.accepted
    db.flush()
    return existing


def decline_invite(db: Session, user: User, token: str) -> Invite:
    invite = _invite_for_user(db, user, token)
    invite.status = InviteStatus.declined
    db.flush()
    return invite


def _active_owner(db: Session, property_id: uuid.UUID) -> PropertyMembership | None:
    return db.scalar(
        select(PropertyMembership).where(
            PropertyMembership.property_id == property_id,
            PropertyMembership.role == MembershipRole.owner,
            PropertyMembership.status == MembershipStatus.active,
        )
    )


def file_ownership_claim(db: Session, user: User, property_id: uuid.UUID) -> OwnershipClaim:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    if prop.status != PropertyStatus.active:
        raise HTTPException(status_code=409, detail="Ownership claims are for active properties")
    if _active_owner(db, property_id) is not None:
        raise HTTPException(status_code=409, detail="This property already has an owner")
    existing = db.scalar(
        select(OwnershipClaim).where(
            OwnershipClaim.property_id == property_id,
            OwnershipClaim.user_id == user.id,
            OwnershipClaim.status == ClaimStatus.pending,
        )
    )
    if existing is not None:
        return existing
    claim = OwnershipClaim(property_id=property_id, user_id=user.id)
    db.add(claim)
    db.flush()
    return claim


def list_ownership_claims(db: Session, user: User, property_id: uuid.UUID) -> list[OwnershipClaim]:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_manage_property(db, user, property_id)
    return list(
        db.scalars(
            select(OwnershipClaim).where(OwnershipClaim.property_id == property_id)
        ).all()
    )


def decide_ownership_claim(db: Session, user: User, claim_id: uuid.UUID, confirm: bool) -> OwnershipClaim:
    if not user.is_support_admin:
        forbid()
    claim = db.get(OwnershipClaim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Not found")
    if claim.status != ClaimStatus.pending:
        raise HTTPException(status_code=409, detail="Claim is already decided")
    if confirm:
        if _active_owner(db, claim.property_id) is not None:
            raise HTTPException(status_code=409, detail="This property already has an owner")
        db.add(
            PropertyMembership(
                user_id=claim.user_id,
                property_id=claim.property_id,
                role=MembershipRole.owner,
                status=MembershipStatus.active,
            )
        )
        claim.status = ClaimStatus.confirmed
    else:
        claim.status = ClaimStatus.rejected
    claim.decided_at = utcnow()
    db.flush()
    return claim


def remove_property_member(db: Session, user: User, property_id: uuid.UUID, member_user_id: uuid.UUID, role: str) -> None:
    membership = db.scalar(
        select(PropertyMembership).where(
            PropertyMembership.property_id == property_id,
            PropertyMembership.user_id == member_user_id,
            PropertyMembership.role == MembershipRole(role),
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Not found")
    if membership.role == MembershipRole.owner and not user.is_support_admin:
        forbid()
    if not user.is_support_admin:
        require_manage_property(db, user, property_id)
    db.delete(membership)
    db.flush()


def create_company(db: Session, user: User, name: str) -> Company:
    company = Company(name=name, created_by_user_id=user.id)
    db.add(company)
    db.flush()
    db.add(CompanyMembership(user_id=user.id, company_id=company.id, role=CompanyRole.manager))
    db.flush()
    return company


def list_companies(db: Session, user: User) -> list[Company]:
    if user.is_support_admin:
        return list(db.scalars(select(Company).order_by(Company.name)).all())
    ids = db.scalars(
        select(CompanyMembership.company_id).where(CompanyMembership.user_id == user.id)
    ).all()
    if not ids:
        return []
    return list(db.scalars(select(Company).where(Company.id.in_(ids)).order_by(Company.name)).all())


def get_company(db: Session, user: User, company_id: uuid.UUID) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Not found")
    if not user.is_support_admin and not company_roles(db, user, company_id):
        forbid()
    return company


def add_company_member(db: Session, user: User, company_id: uuid.UUID, phone: str, role: str) -> CompanyMembership:
    require_company_role(db, user, company_id, {CompanyRole.manager})
    member = find_user_by_phone(db, clean_phone(phone))
    if member is None:
        raise HTTPException(status_code=404, detail="That person has not created an account")
    company_role = CompanyRole(role)
    existing = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == member.id,
            CompanyMembership.company_id == company_id,
            CompanyMembership.role == company_role,
        )
    )
    if existing is not None:
        return existing
    row = CompanyMembership(user_id=member.id, company_id=company_id, role=company_role)
    db.add(row)
    db.flush()
    return row


def remove_company_member(db: Session, user: User, company_id: uuid.UUID, member_user_id: uuid.UUID, role: str) -> None:
    require_company_role(db, user, company_id, {CompanyRole.manager})
    company_role = CompanyRole(role)
    row = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.user_id == member_user_id,
            CompanyMembership.company_id == company_id,
            CompanyMembership.role == company_role,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    if company_role == CompanyRole.manager:
        managers = db.scalars(
            select(CompanyMembership).where(
                CompanyMembership.company_id == company_id,
                CompanyMembership.role == CompanyRole.manager,
            )
        ).all()
        if len(managers) <= 1:
            raise HTTPException(status_code=409, detail="A company needs a manager")
    db.delete(row)
    db.flush()


def hire_company(db: Session, user: User, property_id: uuid.UUID, company_id: uuid.UUID) -> PropertyCompanyLink:
    require_manage_property(db, user, property_id)
    if db.get(Company, company_id) is None:
        raise HTTPException(status_code=404, detail="Company not found")
    existing = db.scalar(
        select(PropertyCompanyLink).where(
            PropertyCompanyLink.property_id == property_id,
            PropertyCompanyLink.company_id == company_id,
        )
    )
    if existing is not None:
        return existing
    link = PropertyCompanyLink(property_id=property_id, company_id=company_id, created_by_user_id=user.id)
    db.add(link)
    db.flush()
    return link


def list_hires(db: Session, user: User, property_id: uuid.UUID) -> list[dict]:
    if db.get(Property, property_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_property(db, user, property_id)
    links = db.scalars(
        select(PropertyCompanyLink).where(PropertyCompanyLink.property_id == property_id)
    ).all()
    rows = []
    for link in links:
        company = db.get(Company, link.company_id)
        if company is not None:
            rows.append({"company_id": str(company.id), "name": company.name})
    return rows


def list_company_members(db: Session, user: User, company_id: uuid.UUID) -> list[dict]:
    if db.get(Company, company_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    if not user.is_support_admin and not company_roles(db, user, company_id):
        forbid()
    memberships = db.scalars(
        select(CompanyMembership).where(CompanyMembership.company_id == company_id)
    ).all()
    rows = []
    for membership in memberships:
        member = db.get(User, membership.user_id)
        if member is None:
            continue
        rows.append(
            {
                "user_id": str(member.id),
                "name": member.name,
                "phone": member.phone,
                "role": membership.role.value,
            }
        )
    return rows


def unhire_company(db: Session, user: User, property_id: uuid.UUID, company_id: uuid.UUID) -> None:
    require_manage_property(db, user, property_id)
    link = db.scalar(
        select(PropertyCompanyLink).where(
            PropertyCompanyLink.property_id == property_id,
            PropertyCompanyLink.company_id == company_id,
        )
    )
    if link is None:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(link)
    db.flush()


def create_catalog_model(db: Session, user: User, data: dict) -> ApplianceModel:
    if not user.is_support_admin:
        forbid()
    row = ApplianceModel(
        manufacturer=data["manufacturer"],
        model_number=data["model_number"],
        category=data["category"],
        specifications=data.get("specifications") or {},
        average_repair_difficulty=data.get("average_repair_difficulty"),
        average_quote_cents=data.get("average_quote_cents"),
        currency=data.get("currency") or "USD",
    )
    db.add(row)
    db.flush()
    return row


def list_catalog(db: Session, _user: User) -> list[ApplianceModel]:
    return list(db.scalars(select(ApplianceModel).order_by(ApplianceModel.manufacturer)).all())


def get_catalog(db: Session, _user: User, model_id: uuid.UUID) -> dict:
    row = db.get(ApplianceModel, model_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    documents = db.scalars(select(ModelDocument).where(ModelDocument.appliance_model_id == row.id)).all()
    parts = db.scalars(select(ModelPart).where(ModelPart.appliance_model_id == row.id)).all()
    issues = db.scalars(select(ModelIssue).where(ModelIssue.appliance_model_id == row.id)).all()
    return {"model": row, "documents": list(documents), "parts": list(parts), "issues": list(issues)}


def add_model_file(db: Session, user: User, model_id: uuid.UUID, kind: str, title: str, content: bytes, content_type: str) -> ModelDocument:
    if not user.is_support_admin:
        forbid()
    if db.get(ApplianceModel, model_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    key = _store(content, ".bin")
    doc = ModelDocument(
        appliance_model_id=model_id,
        kind=kind,
        title=title,
        storage_key=key,
        content_type=content_type or "application/octet-stream",
    )
    db.add(doc)
    db.flush()
    return doc


def add_model_part(db: Session, user: User, model_id: uuid.UUID, data: dict) -> ModelPart:
    if not user.is_support_admin:
        forbid()
    if db.get(ApplianceModel, model_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    part = ModelPart(appliance_model_id=model_id, **data)
    db.add(part)
    db.flush()
    return part


def add_model_issue(db: Session, user: User, model_id: uuid.UUID, data: dict) -> ModelIssue:
    if not user.is_support_admin:
        forbid()
    if db.get(ApplianceModel, model_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    issue = ModelIssue(appliance_model_id=model_id, **data)
    db.add(issue)
    db.flush()
    return issue


def _store(content: bytes, suffix: str) -> str:
    settings = get_settings()
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    key = f"{uuid.uuid4().hex}{suffix}"
    (settings.media_dir / key).write_bytes(content)
    return key


def create_appliance(db: Session, user: User, property_id: uuid.UUID, data: dict) -> tuple[Appliance, Installation]:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_populate(db, user, prop)
    catalog = None
    if data.get("appliance_model_id"):
        catalog = db.get(ApplianceModel, data["appliance_model_id"])
        if catalog is None:
            raise HTTPException(status_code=404, detail="Catalog model not found")
    category = data.get("category") or (catalog.category if catalog else None)
    make = data.get("make") or (catalog.manufacturer if catalog else None)
    model = data.get("model") or (catalog.model_number if catalog else None)
    if not category or not make or not model:
        raise HTTPException(status_code=422, detail="Category, make, and model are required")
    installed_at = data.get("installed_at") or utcnow()
    appliance = Appliance(
        appliance_model_id=catalog.id if catalog else None,
        category=category,
        make=make,
        model=model,
        serial=data.get("serial") or "",
        qr_token=secrets.token_urlsafe(24),
        attributes=data.get("attributes") or {},
    )
    db.add(appliance)
    db.flush()
    stay = Installation(appliance_id=appliance.id, property_id=prop.id, installed_at=installed_at)
    db.add(stay)
    db.flush()
    source = _source(db, user, prop)
    _add_event(
        db,
        appliance_id=appliance.id,
        event_type=EventType.created,
        occurred_at=installed_at,
        actor_user_id=user.id,
        property_id=prop.id,
        installation_id=stay.id,
        source=source,
    )
    _add_event(
        db,
        appliance_id=appliance.id,
        event_type=EventType.installed,
        occurred_at=installed_at,
        actor_user_id=user.id,
        property_id=prop.id,
        installation_id=stay.id,
        source=source,
    )
    return appliance, stay


def appliances_on_property(db: Session, user: User, property_id: uuid.UUID) -> list[tuple[Appliance, Installation]]:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_property(db, user, prop.id)
    ids = _expand(db, {prop.id})
    stays = db.scalars(
        select(Installation).where(
            Installation.property_id.in_(ids),
            Installation.removed_at.is_(None),
        )
    ).all()
    rows = []
    for stay in stays:
        appliance = db.get(Appliance, stay.appliance_id)
        if appliance is not None:
            rows.append((appliance, stay))
    return rows


def get_appliance(db: Session, user: User, appliance_id: uuid.UUID) -> tuple[Appliance, Installation | None]:
    appliance = db.get(Appliance, appliance_id)
    if appliance is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_appliance(db, user, appliance.id)
    return appliance, open_installation(db, appliance.id)


def get_appliance_by_token(db: Session, user: User, token: str) -> tuple[Appliance, Installation | None]:
    appliance = db.scalar(select(Appliance).where(Appliance.qr_token == token))
    if appliance is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_appliance(db, user, appliance.id)
    return appliance, open_installation(db, appliance.id)


def update_appliance(db: Session, user: User, appliance_id: uuid.UUID, data: dict) -> Appliance:
    require_edit_appliance(db, user, appliance_id)
    appliance = db.get(Appliance, appliance_id)
    if appliance is None:
        raise HTTPException(status_code=404, detail="Not found")
    for field in ("category", "make", "model", "serial"):
        if data.get(field) is not None:
            setattr(appliance, field, data[field])
    if data.get("attributes") is not None:
        appliance.attributes = data["attributes"]
    if data.get("appliance_model_id"):
        if db.get(ApplianceModel, data["appliance_model_id"]) is None:
            raise HTTPException(status_code=404, detail="Catalog model not found")
        appliance.appliance_model_id = data["appliance_model_id"]
    db.flush()
    return appliance


def add_note(db: Session, user: User, appliance_id: uuid.UUID, body: str) -> ApplianceEvent:
    require_edit_appliance(db, user, appliance_id)
    stay = open_installation(db, appliance_id)
    prop = db.get(Property, stay.property_id) if stay else None
    return _add_event(
        db,
        appliance_id=appliance_id,
        event_type=EventType.note,
        occurred_at=utcnow(),
        actor_user_id=user.id,
        property_id=stay.property_id if stay else None,
        installation_id=stay.id if stay else None,
        source=_source(db, user, prop) if prop else EventSource.owner,
        payload={"body": body},
    )


def list_events(db: Session, user: User, appliance_id: uuid.UUID) -> list[ApplianceEvent]:
    if db.get(Appliance, appliance_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_appliance(db, user, appliance_id)
    return list(
        db.scalars(
            select(ApplianceEvent)
            .where(ApplianceEvent.appliance_id == appliance_id)
            .order_by(ApplianceEvent.occurred_at, ApplianceEvent.recorded_at)
        ).all()
    )


def _move(db: Session, user: User, appliance: Appliance, to_property: Property, when: datetime) -> Installation:
    stay = open_installation(db, appliance.id)
    if stay is None:
        raise HTTPException(status_code=409, detail="Appliance is not installed")
    if stay.property_id == to_property.id:
        raise HTTPException(status_code=409, detail="Appliance is already at that property")
    stay.removed_at = when
    db.flush()
    opened = Installation(appliance_id=appliance.id, property_id=to_property.id, installed_at=when)
    db.add(opened)
    db.flush()
    _add_event(
        db,
        appliance_id=appliance.id,
        event_type=EventType.transferred,
        occurred_at=when,
        actor_user_id=user.id,
        property_id=to_property.id,
        installation_id=opened.id,
        source=_source(db, user, to_property),
        payload={"from_property_id": str(stay.property_id)},
    )
    return opened


def transfer_appliance(db: Session, user: User, appliance_id: uuid.UUID, to_property_id: uuid.UUID) -> dict:
    require_edit_appliance(db, user, appliance_id)
    appliance = db.get(Appliance, appliance_id)
    destination = db.get(Property, to_property_id)
    if appliance is None or destination is None:
        raise HTTPException(status_code=404, detail="Not found")
    if user.is_support_admin or can_manage_property(db, user, destination.id) or _onboarding_draft(db, user, destination):
        stay = _move(db, user, appliance, destination, utcnow())
        return {"status": "moved", "installation_id": str(stay.id)}
    pending = TransferRequest(
        appliance_id=appliance.id,
        to_property_id=destination.id,
        requested_by_user_id=user.id,
    )
    db.add(pending)
    db.flush()
    return {"status": "pending", "transfer_id": str(pending.id)}


def accept_transfer(db: Session, user: User, transfer_id: uuid.UUID) -> Installation:
    transfer = db.get(TransferRequest, transfer_id)
    if transfer is None:
        raise HTTPException(status_code=404, detail="Not found")
    if transfer.status != TransferStatus.pending:
        raise HTTPException(status_code=409, detail="Transfer is already decided")
    require_manage_property(db, user, transfer.to_property_id)
    appliance = db.get(Appliance, transfer.appliance_id)
    destination = db.get(Property, transfer.to_property_id)
    stay = _move(db, user, appliance, destination, utcnow())
    transfer.status = TransferStatus.accepted
    db.flush()
    return stay


def remove_appliance(db: Session, user: User, appliance_id: uuid.UUID) -> Appliance:
    require_edit_appliance(db, user, appliance_id)
    appliance = db.get(Appliance, appliance_id)
    stay = open_installation(db, appliance_id)
    if appliance is None or stay is None:
        raise HTTPException(status_code=404, detail="Not found")
    when = utcnow()
    stay.removed_at = when
    appliance.status = ApplianceStatus.retired
    prop = db.get(Property, stay.property_id)
    _add_event(
        db,
        appliance_id=appliance.id,
        event_type=EventType.removed,
        occurred_at=when,
        actor_user_id=user.id,
        property_id=stay.property_id,
        installation_id=stay.id,
        source=_source(db, user, prop),
    )
    db.flush()
    return appliance


def replace_appliance(db: Session, user: User, appliance_id: uuid.UUID, data: dict) -> tuple[Appliance, Installation]:
    require_edit_appliance(db, user, appliance_id)
    old = db.get(Appliance, appliance_id)
    stay = open_installation(db, appliance_id)
    if old is None or stay is None:
        raise HTTPException(status_code=404, detail="Not found")
    prop = db.get(Property, stay.property_id)
    when = utcnow()
    stay.removed_at = when
    old.status = ApplianceStatus.retired
    _add_event(
        db,
        appliance_id=old.id,
        event_type=EventType.retired,
        occurred_at=when,
        actor_user_id=user.id,
        property_id=prop.id,
        installation_id=stay.id,
        source=_source(db, user, prop),
    )
    data = dict(data)
    data["installed_at"] = when
    created, opened = create_appliance(db, user, prop.id, data)
    created.replaced_appliance_id = old.id
    db.flush()
    return created, opened


def add_picture(
    db: Session,
    user: User,
    appliance_id: uuid.UUID,
    content: bytes,
    content_type: str,
    caption: str,
    service_request_id: uuid.UUID | None,
) -> Picture:
    if db.get(Appliance, appliance_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    if len(content) > 10_000_000:
        raise HTTPException(status_code=422, detail="File is too large")
    request = None
    if service_request_id is not None:
        request = db.get(ServiceRequest, service_request_id)
        if request is None or request.appliance_id != appliance_id:
            raise HTTPException(status_code=404, detail="Request not found")
        if request.status not in {RequestStatus.open, RequestStatus.assigned, RequestStatus.in_progress}:
            raise HTTPException(status_code=409, detail="Pictures can be added to an open request")
        if not can_read_request(db, user, request):
            forbid()
    elif not can_edit_appliance(db, user, appliance_id):
        forbid()
    key = _store(content, ".bin")
    picture = Picture(
        appliance_id=appliance_id,
        service_request_id=request.id if request else None,
        storage_key=key,
        content_type=content_type or "application/octet-stream",
        byte_size=len(content),
        caption=caption,
        created_by_user_id=user.id,
    )
    db.add(picture)
    db.flush()
    return picture


def list_pictures(db: Session, user: User, appliance_id: uuid.UUID) -> list[Picture]:
    if db.get(Appliance, appliance_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_appliance(db, user, appliance_id)
    return list(db.scalars(select(Picture).where(Picture.appliance_id == appliance_id)).all())


def picture_file(db: Session, user: User, picture_id: uuid.UUID) -> Picture:
    picture = db.get(Picture, picture_id)
    if picture is None:
        raise HTTPException(status_code=404, detail="Not found")
    from ara.permissions import can_read_appliance

    if can_read_appliance(db, user, picture.appliance_id):
        return picture
    if picture.service_request_id is not None:
        request = db.get(ServiceRequest, picture.service_request_id)
        if request is not None and can_read_request(db, user, request):
            return picture
    forbid()
    return picture


def create_request(db: Session, user: User, property_id: uuid.UUID, data: dict) -> ServiceRequest:
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_manage_property(db, user, prop.id)
    appliance = db.get(Appliance, data["appliance_id"])
    if appliance is None:
        raise HTTPException(status_code=404, detail="Appliance not found")
    stay = open_installation(db, appliance.id)
    if stay is None or stay.property_id != prop.id:
        raise HTTPException(status_code=409, detail="That appliance is not installed at this property")
    if not company_is_hired(db, data["company_id"], prop.id):
        raise HTTPException(status_code=403, detail="That company is not hired for this property")
    request = ServiceRequest(
        property_id=prop.id,
        appliance_id=appliance.id,
        company_id=data["company_id"],
        created_by_user_id=user.id,
        source=RequestSource(data.get("source") or RequestSource.dashboard),
        status=RequestStatus.open,
        problem=data.get("problem") or "",
        address_snapshot=format_address(prop),
        category_snapshot=appliance.category,
        make_snapshot=appliance.make,
        model_snapshot=appliance.model,
        serial_snapshot=appliance.serial,
        appliance_model_snapshot_id=appliance.appliance_model_id,
    )
    db.add(request)
    db.flush()
    return request


def list_company_requests(db: Session, user: User, company_id: uuid.UUID) -> list[ServiceRequest]:
    roles = company_roles(db, user, company_id)
    if not roles:
        forbid()
    stmt = select(ServiceRequest).where(
        ServiceRequest.company_id == company_id,
        ServiceRequest.status != RequestStatus.pending_approval,
    )
    if not user.is_support_admin and roles.isdisjoint({CompanyRole.manager, CompanyRole.dispatcher}):
        stmt = stmt.where(ServiceRequest.assigned_technician_id == user.id)
    return list(db.scalars(stmt.order_by(ServiceRequest.created_at)).all())


def get_request(db: Session, user: User, request_id: uuid.UUID) -> ServiceRequest:
    request = db.get(ServiceRequest, request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_read_request(db, user, request)
    return request


def assign_request(db: Session, user: User, request_id: uuid.UUID, technician_id: uuid.UUID) -> ServiceRequest:
    request = db.get(ServiceRequest, request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_company_role(db, user, request.company_id, {CompanyRole.manager, CompanyRole.dispatcher})
    if request.status not in {RequestStatus.open, RequestStatus.assigned}:
        raise HTTPException(status_code=409, detail="This request cannot be assigned")
    technician = db.get(User, technician_id)
    if technician is None:
        raise HTTPException(status_code=404, detail="Technician not found")
    tech_roles = company_roles(db, technician, request.company_id)
    if CompanyRole.technician not in tech_roles:
        raise HTTPException(status_code=422, detail="That person is not a technician at this company")
    request.assigned_technician_id = technician_id
    request.status = RequestStatus.assigned
    db.flush()
    return request


def _line_amount(quantity: Decimal, unit_amount_cents: int) -> int:
    return int((quantity * Decimal(unit_amount_cents)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def complete_request(db: Session, user: User, request_id: uuid.UUID, data: dict) -> tuple[ServiceRequest, ApplianceEvent | None]:
    request = db.get(ServiceRequest, request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Not found")
    if request.status == RequestStatus.completed:
        require_read_request(db, user, request)
        existing = db.scalar(
            select(ApplianceEvent).where(
                ApplianceEvent.service_request_id == request.id,
                ApplianceEvent.event_type == EventType.service_completed,
            )
        )
        return request, existing
    if not user.is_support_admin and request.assigned_technician_id != user.id:
        forbid()
    if request.status not in {RequestStatus.assigned, RequestStatus.in_progress}:
        raise HTTPException(status_code=409, detail="Assign a technician before completing the request")
    when = utcnow()
    total = 0
    for line in data["lines"]:
        amount = _line_amount(Decimal(line["quantity"]), int(line["unit_amount_cents"]))
        total += amount
        db.add(
            ServiceLine(
                service_request_id=request.id,
                kind=line["kind"],
                description=line["description"],
                quantity=Decimal(line["quantity"]),
                unit_amount_cents=int(line["unit_amount_cents"]),
                amount_cents=amount,
            )
        )
    tax = int(data.get("tax_cents") or 0)
    request.work_summary = data["work_summary"]
    request.internal_note = data.get("internal_note") or ""
    request.tax_cents = tax
    request.total_cents = total + tax
    request.currency = data.get("currency") or "USD"
    request.payment_status = data["payment_status"]
    request.completed_at = when
    request.status = RequestStatus.completed
    stay = open_installation(db, request.appliance_id)
    event = _add_event(
        db,
        appliance_id=request.appliance_id,
        event_type=EventType.service_completed,
        occurred_at=when,
        actor_user_id=user.id,
        property_id=request.property_id,
        installation_id=stay.id if stay else None,
        service_request_id=request.id,
        company_id=request.company_id,
        source=EventSource.company,
    )
    db.flush()
    return request, event


def cancel_request(db: Session, user: User, request_id: uuid.UUID) -> ServiceRequest:
    request = db.get(ServiceRequest, request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Not found")
    require_manage_property(db, user, request.property_id)
    if request.status not in {RequestStatus.open, RequestStatus.assigned}:
        raise HTTPException(status_code=409, detail="This request cannot be cancelled")
    request.status = RequestStatus.cancelled
    db.flush()
    return request


def grant_support_admin(db: Session, user: User, phone: str) -> User:
    if not user.is_support_admin:
        forbid()
    target = find_user_by_phone(db, clean_phone(phone))
    if target is None:
        raise HTTPException(status_code=404, detail="That person has not created an account")
    target.is_support_admin = True
    db.flush()
    return target


def start_otp(db: Session, phone: str) -> None:
    from ara.models import OtpChallenge

    phone = clean_phone(phone)
    settings = get_settings()
    now = utcnow()
    for old in db.scalars(
        select(OtpChallenge).where(OtpChallenge.phone == phone, OtpChallenge.consumed_at.is_(None))
    ).all():
        old.consumed_at = now
    db.add(
        OtpChallenge(
            phone=phone,
            code_hash=hash_token(settings.otp_code),
            expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
        )
    )
    db.flush()


def verify_otp(db: Session, phone: str, code: str, name: str | None) -> User:
    from ara.models import OtpChallenge

    phone = clean_phone(phone)
    now = utcnow()
    challenge = db.scalar(
        select(OtpChallenge)
        .where(
            OtpChallenge.phone == phone,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.code_hash == hash_token(code),
            OtpChallenge.expires_at > now,
        )
        .order_by(OtpChallenge.created_at.desc())
    )
    if challenge is None:
        raise HTTPException(status_code=401, detail="Invalid code")
    challenge.consumed_at = now
    user = find_user_by_phone(db, phone)
    if user is None:
        user = User(phone=phone, name=name or "", phone_verified_at=now)
        db.add(user)
    else:
        user.phone_verified_at = now
        if name and not user.name:
            user.name = name
    db.flush()
    return user
