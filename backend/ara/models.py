import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


def _enum(enum_cls: type[enum.Enum]) -> Enum:
    return Enum(enum_cls, native_enum=False, length=32, values_callable=lambda items: [i.value for i in items])


class CompanyRole(str, enum.Enum):
    manager = "manager"
    dispatcher = "dispatcher"
    technician = "technician"
    onboarding_specialist = "onboarding_specialist"


class PropertyKind(str, enum.Enum):
    house = "house"
    complex = "complex"
    building = "building"
    unit = "unit"


class PropertyStatus(str, enum.Enum):
    draft = "draft"
    active = "active"


class MembershipRole(str, enum.Enum):
    owner = "owner"
    manager = "manager"
    resident = "resident"


class MembershipStatus(str, enum.Enum):
    invited = "invited"
    active = "active"


class ClaimStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    rejected = "rejected"


class InviteStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"


class ApplianceStatus(str, enum.Enum):
    active = "active"
    retired = "retired"


class DocumentKind(str, enum.Enum):
    user_manual = "user_manual"
    repair_manual = "repair_manual"


class EventType(str, enum.Enum):
    created = "created"
    installed = "installed"
    service_completed = "service_completed"
    note = "note"
    transferred = "transferred"
    removed = "removed"
    retired = "retired"
    correction = "correction"


class EventSource(str, enum.Enum):
    owner = "owner"
    company = "company"


class RequestStatus(str, enum.Enum):
    pending_approval = "pending_approval"
    open = "open"
    assigned = "assigned"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class RequestSource(str, enum.Enum):
    dashboard = "dashboard"
    qr = "qr"


class PaymentStatus(str, enum.Enum):
    unpaid = "unpaid"
    partial = "partial"
    paid = "paid"
    waived = "waived"


class LineKind(str, enum.Enum):
    labor = "labor"
    part = "part"
    fee = "fee"
    discount = "discount"


class TransferStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_support_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    phone: Mapped[str] = mapped_column(String(20), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CompanyMembership(Base):
    __tablename__ = "company_memberships"
    __table_args__ = (Index("uq_company_member_role", "user_id", "company_id", "role", unique=True),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    company_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("companies.id"), index=True)
    role: Mapped[CompanyRole] = mapped_column(_enum(CompanyRole))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Property(Base):
    __tablename__ = "properties"
    __table_args__ = (
        Index(
            "uq_property_root_address",
            "normalized_address",
            unique=True,
            sqlite_where=text("parent_id IS NULL"),
            postgresql_where=text("parent_id IS NULL"),
        ),
        Index(
            "uq_property_child_address",
            "parent_id",
            "normalized_address",
            unique=True,
            sqlite_where=text("parent_id IS NOT NULL"),
            postgresql_where=text("parent_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[PropertyKind] = mapped_column(_enum(PropertyKind))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("properties.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    unit_label: Mapped[str] = mapped_column(String(50), default="")
    line1: Mapped[str] = mapped_column(String(200))
    line2: Mapped[str] = mapped_column(String(200), default="")
    city: Mapped[str] = mapped_column(String(100))
    region: Mapped[str] = mapped_column(String(100))
    postal_code: Mapped[str] = mapped_column(String(20))
    country: Mapped[str] = mapped_column(String(2))
    normalized_address: Mapped[str] = mapped_column(String(500))
    status: Mapped[PropertyStatus] = mapped_column(_enum(PropertyStatus), default=PropertyStatus.active)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    created_by_company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("companies.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PropertyMembership(Base):
    __tablename__ = "property_memberships"
    __table_args__ = (Index("uq_property_member_role", "user_id", "property_id", "role", unique=True),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"), index=True)
    role: Mapped[MembershipRole] = mapped_column(_enum(MembershipRole))
    status: Mapped[MembershipStatus] = mapped_column(_enum(MembershipStatus), default=MembershipStatus.active)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OwnershipClaim(Base):
    __tablename__ = "ownership_claims"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    status: Mapped[ClaimStatus] = mapped_column(_enum(ClaimStatus), default=ClaimStatus.pending)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PropertyCompanyLink(Base):
    __tablename__ = "property_company_links"
    __table_args__ = (Index("uq_property_company", "property_id", "company_id", unique=True),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"), index=True)
    company_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("companies.id"), index=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Invite(Base):
    __tablename__ = "invites"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    token: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"), index=True)
    phone: Mapped[str] = mapped_column(String(20), index=True)
    role: Mapped[MembershipRole] = mapped_column(_enum(MembershipRole))
    status: Mapped[InviteStatus] = mapped_column(_enum(InviteStatus), default=InviteStatus.pending)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApplianceModel(Base):
    __tablename__ = "appliance_models"
    __table_args__ = (Index("uq_catalog_model", "manufacturer", "model_number", unique=True),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    manufacturer: Mapped[str] = mapped_column(String(200))
    model_number: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100))
    specifications: Mapped[dict] = mapped_column(JSON, default=dict)
    average_repair_difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    average_quote_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelDocument(Base):
    __tablename__ = "model_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_model_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliance_models.id"), index=True)
    kind: Mapped[DocumentKind] = mapped_column(_enum(DocumentKind))
    title: Mapped[str] = mapped_column(String(200))
    storage_key: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelPart(Base):
    __tablename__ = "model_parts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_model_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliance_models.id"), index=True)
    part_number: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str] = mapped_column(Text, default="")
    list_price_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelIssue(Base):
    __tablename__ = "model_issues"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_model_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliance_models.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    typical_quote_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Appliance(Base):
    __tablename__ = "appliances"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_model_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("appliance_models.id"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(100))
    make: Mapped[str] = mapped_column(String(200))
    model: Mapped[str] = mapped_column(String(200))
    serial: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[ApplianceStatus] = mapped_column(_enum(ApplianceStatus), default=ApplianceStatus.active)
    qr_token: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)
    replaced_appliance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("appliances.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Installation(Base):
    __tablename__ = "installations"
    __table_args__ = (
        Index(
            "uq_installation_open",
            "appliance_id",
            unique=True,
            sqlite_where=text("removed_at IS NULL"),
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliances.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"), index=True)
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApplianceEvent(Base):
    __tablename__ = "appliance_events"
    __table_args__ = (
        Index(
            "uq_one_service_completed",
            "service_request_id",
            unique=True,
            sqlite_where=text("event_type = 'service_completed' AND service_request_id IS NOT NULL"),
            postgresql_where=text("event_type = 'service_completed' AND service_request_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliances.id"), index=True)
    event_type: Mapped[EventType] = mapped_column(_enum(EventType))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    property_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("properties.id"), nullable=True)
    installation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("installations.id"), nullable=True)
    service_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("service_requests.id"), nullable=True
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("companies.id"), nullable=True)
    source: Mapped[EventSource] = mapped_column(_enum(EventSource))
    supersedes_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("appliance_events.id"), nullable=True
    )
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class ServiceRequest(Base):
    __tablename__ = "service_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"), index=True)
    appliance_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliances.id"), index=True)
    company_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("companies.id"), index=True)
    assigned_technician_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    source: Mapped[RequestSource] = mapped_column(_enum(RequestSource))
    status: Mapped[RequestStatus] = mapped_column(_enum(RequestStatus), default=RequestStatus.open)
    problem: Mapped[str] = mapped_column(Text, default="")
    work_summary: Mapped[str] = mapped_column(Text, default="")
    internal_note: Mapped[str] = mapped_column(Text, default="")
    scheduled_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    tax_cents: Mapped[int] = mapped_column(Integer, default=0)
    total_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payment_status: Mapped[PaymentStatus | None] = mapped_column(_enum(PaymentStatus), nullable=True)
    address_snapshot: Mapped[str] = mapped_column(Text, default="")
    category_snapshot: Mapped[str] = mapped_column(String(100), default="")
    make_snapshot: Mapped[str] = mapped_column(String(200), default="")
    model_snapshot: Mapped[str] = mapped_column(String(200), default="")
    serial_snapshot: Mapped[str] = mapped_column(String(100), default="")
    appliance_model_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ServiceLine(Base):
    __tablename__ = "service_lines"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    service_request_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("service_requests.id"), index=True)
    kind: Mapped[LineKind] = mapped_column(_enum(LineKind))
    description: Mapped[str] = mapped_column(String(300))
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    unit_amount_cents: Mapped[int] = mapped_column(Integer)
    amount_cents: Mapped[int] = mapped_column(Integer)


class Picture(Base):
    __tablename__ = "pictures"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliances.id"), index=True)
    event_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("appliance_events.id"), nullable=True)
    service_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("service_requests.id"), nullable=True
    )
    storage_key: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    byte_size: Mapped[int] = mapped_column(Integer)
    caption: Mapped[str] = mapped_column(String(300), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TransferRequest(Base):
    __tablename__ = "transfer_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    appliance_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("appliances.id"), index=True)
    to_property_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("properties.id"))
    status: Mapped[TransferStatus] = mapped_column(_enum(TransferStatus), default=TransferStatus.pending)
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
