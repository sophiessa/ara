import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ara.config import get_settings
from ara.db import get_db
from ara.models import CompanyRole, DocumentKind, LineKind, MembershipRole, PaymentStatus, RequestSource
from ara.present import appliance_out, event_out, picture_out, property_out, request_out
from ara.security import bearer, current_user, encode_access, issue_refresh, rotate_refresh
from ara.services import (
    accept_invite,
    accept_transfer,
    add_company_member,
    add_model_file,
    add_model_issue,
    add_model_part,
    add_note,
    add_picture,
    appliances_on_property,
    assign_request,
    cancel_request,
    complete_request,
    create_appliance,
    create_catalog_model,
    create_company,
    create_draft_property,
    create_property,
    create_request,
    decide_ownership_claim,
    decline_invite,
    file_ownership_claim,
    get_appliance,
    get_appliance_by_token,
    get_catalog,
    get_company,
    get_property,
    get_request,
    grant_support_admin,
    hire_company,
    list_company_members,
    list_hires,
    invite_manager,
    invite_owner_claim,
    list_catalog,
    list_companies,
    list_company_requests,
    list_events,
    list_ownership_claims,
    list_pictures,
    list_properties,
    picture_file,
    remove_appliance,
    remove_company_member,
    remove_property_member,
    replace_appliance,
    start_otp,
    transfer_appliance,
    unhire_company,
    update_appliance,
    verify_otp,
)

router = APIRouter()


def db_user(credentials=Depends(bearer), db: Session = Depends(get_db)):
    return current_user(db, credentials), db


class OtpStart(BaseModel):
    phone: str


class OtpVerify(BaseModel):
    phone: str
    code: str
    name: str | None = None


class RefreshIn(BaseModel):
    refresh_token: str


class PropertyIn(BaseModel):
    kind: Literal["house", "complex", "building", "unit"]
    parent_id: uuid.UUID | None = None
    name: str = ""
    unit_label: str = ""
    line1: str
    line2: str = ""
    city: str
    region: str
    postal_code: str
    country: str = "US"
    as_role: Literal["owner", "manager"] = "owner"


class PhoneIn(BaseModel):
    phone: str


class CompanyIn(BaseModel):
    name: str


class MemberIn(BaseModel):
    phone: str
    role: Literal["manager", "dispatcher", "technician", "onboarding_specialist"]


class HireIn(BaseModel):
    company_id: uuid.UUID


class CatalogIn(BaseModel):
    manufacturer: str
    model_number: str
    category: str
    specifications: dict = Field(default_factory=dict)
    average_repair_difficulty: int | None = None
    average_quote_cents: int | None = None
    currency: str = "USD"


class PartIn(BaseModel):
    part_number: str
    name: str
    notes: str = ""
    list_price_cents: int | None = None


class IssueIn(BaseModel):
    title: str
    description: str = ""
    difficulty: int | None = None
    typical_quote_cents: int | None = None


class ApplianceIn(BaseModel):
    category: str | None = None
    make: str | None = None
    model: str | None = None
    serial: str = ""
    appliance_model_id: uuid.UUID | None = None
    attributes: dict = Field(default_factory=dict)
    installed_at: datetime | None = None


class AppliancePatch(BaseModel):
    category: str | None = None
    make: str | None = None
    model: str | None = None
    serial: str | None = None
    appliance_model_id: uuid.UUID | None = None
    attributes: dict | None = None


class NoteIn(BaseModel):
    body: str


class TransferIn(BaseModel):
    to_property_id: uuid.UUID


class RequestIn(BaseModel):
    appliance_id: uuid.UUID
    company_id: uuid.UUID
    problem: str = ""
    source: Literal["dashboard", "qr"] = "dashboard"


class AssignIn(BaseModel):
    technician_id: uuid.UUID


class LineIn(BaseModel):
    kind: Literal["labor", "part", "fee", "discount"]
    description: str
    quantity: str
    unit_amount_cents: int


class CompleteIn(BaseModel):
    work_summary: str
    internal_note: str | None = None
    tax_cents: int = 0
    currency: str = "USD"
    payment_status: Literal["unpaid", "partial", "paid", "waived"]
    lines: list[LineIn] = Field(default_factory=list)


def _user_db(pair=Depends(db_user)):
    return pair


@router.post("/auth/otp/start")
def otp_start(body: OtpStart, db: Session = Depends(get_db)):
    start_otp(db, body.phone)
    return {"sent": True}


@router.post("/auth/otp/verify")
def otp_verify(body: OtpVerify, db: Session = Depends(get_db)):
    user = verify_otp(db, body.phone, body.code, body.name)
    return {
        "access_token": encode_access(user.id),
        "refresh_token": issue_refresh(db, user),
        "token_type": "bearer",
        "user_id": str(user.id),
    }


@router.post("/auth/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    user, access, refreshed = rotate_refresh(db, body.refresh_token)
    return {"access_token": access, "refresh_token": refreshed, "token_type": "bearer", "user_id": str(user.id)}


@router.get("/me")
def me(pair=Depends(db_user)):
    user, _db = pair
    return {
        "id": str(user.id),
        "phone": user.phone,
        "name": user.name,
        "is_support_admin": user.is_support_admin,
    }


@router.post("/properties", status_code=201)
def post_property(body: PropertyIn, pair=Depends(db_user)):
    user, db = pair
    prop = create_property(db, user, body.model_dump())
    return property_out(prop)


@router.get("/properties")
def get_properties(pair=Depends(db_user)):
    user, db = pair
    return [property_out(prop) for prop in list_properties(db, user)]


@router.get("/properties/{property_id}")
def get_one_property(property_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return property_out(get_property(db, user, property_id))


@router.post("/properties/{property_id}/invites", status_code=201)
def post_manager_invite(property_id: uuid.UUID, body: PhoneIn, pair=Depends(db_user)):
    user, db = pair
    invite = invite_manager(db, user, property_id, body.phone)
    return {"token": invite.token, "phone": invite.phone, "role": invite.role.value}


@router.post("/properties/{property_id}/claim-invites", status_code=201)
def post_claim_invite(property_id: uuid.UUID, body: PhoneIn, pair=Depends(db_user)):
    user, db = pair
    invite = invite_owner_claim(db, user, property_id, body.phone)
    return {"token": invite.token, "phone": invite.phone, "role": invite.role.value}


@router.post("/invites/{token}/accept")
def post_accept_invite(token: str, pair=Depends(db_user)):
    user, db = pair
    membership = accept_invite(db, user, token)
    return {"property_id": str(membership.property_id), "role": membership.role.value, "status": membership.status.value}


@router.post("/invites/{token}/decline")
def post_decline_invite(token: str, pair=Depends(db_user)):
    user, db = pair
    invite = decline_invite(db, user, token)
    return {"status": invite.status.value}


@router.post("/properties/{property_id}/ownership-claims", status_code=201)
def post_claim(property_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    claim = file_ownership_claim(db, user, property_id)
    return {"id": str(claim.id), "status": claim.status.value, "property_id": str(claim.property_id)}


@router.get("/properties/{property_id}/ownership-claims")
def get_claims(property_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    claims = list_ownership_claims(db, user, property_id)
    return [
        {"id": str(claim.id), "user_id": str(claim.user_id), "status": claim.status.value}
        for claim in claims
    ]


@router.post("/ownership-claims/{claim_id}/confirm")
def post_confirm_claim(claim_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    claim = decide_ownership_claim(db, user, claim_id, True)
    return {"id": str(claim.id), "status": claim.status.value}


@router.post("/ownership-claims/{claim_id}/reject")
def post_reject_claim(claim_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    claim = decide_ownership_claim(db, user, claim_id, False)
    return {"id": str(claim.id), "status": claim.status.value}


@router.delete("/properties/{property_id}/members/{member_user_id}")
def delete_member(property_id: uuid.UUID, member_user_id: uuid.UUID, role: MembershipRole, pair=Depends(db_user)):
    user, db = pair
    remove_property_member(db, user, property_id, member_user_id, role.value)
    return {"removed": True}


@router.post("/companies", status_code=201)
def post_company(body: CompanyIn, pair=Depends(db_user)):
    user, db = pair
    company = create_company(db, user, body.name)
    return {"id": str(company.id), "name": company.name}


@router.get("/companies")
def get_companies(pair=Depends(db_user)):
    user, db = pair
    return [{"id": str(company.id), "name": company.name} for company in list_companies(db, user)]


@router.get("/companies/{company_id}")
def get_one_company(company_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    company = get_company(db, user, company_id)
    return {"id": str(company.id), "name": company.name}


@router.get("/companies/{company_id}/members")
def get_members(company_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return list_company_members(db, user, company_id)


@router.post("/companies/{company_id}/members", status_code=201)
def post_member(company_id: uuid.UUID, body: MemberIn, pair=Depends(db_user)):
    user, db = pair
    row = add_company_member(db, user, company_id, body.phone, body.role)
    return {"user_id": str(row.user_id), "role": row.role.value}


@router.delete("/companies/{company_id}/members/{member_user_id}/{role}")
def delete_company_member(company_id: uuid.UUID, member_user_id: uuid.UUID, role: CompanyRole, pair=Depends(db_user)):
    user, db = pair
    remove_company_member(db, user, company_id, member_user_id, role.value)
    return {"removed": True}


@router.post("/companies/{company_id}/draft-properties", status_code=201)
def post_draft(company_id: uuid.UUID, body: PropertyIn, pair=Depends(db_user)):
    user, db = pair
    prop = create_draft_property(db, user, company_id, body.model_dump())
    return property_out(prop)


@router.get("/properties/{property_id}/hires")
def get_hires(property_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return list_hires(db, user, property_id)


@router.post("/properties/{property_id}/hires", status_code=201)
def post_hire(property_id: uuid.UUID, body: HireIn, pair=Depends(db_user)):
    user, db = pair
    link = hire_company(db, user, property_id, body.company_id)
    return {"property_id": str(link.property_id), "company_id": str(link.company_id)}


@router.delete("/properties/{property_id}/hires/{company_id}")
def delete_hire(property_id: uuid.UUID, company_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    unhire_company(db, user, property_id, company_id)
    return {"removed": True}


@router.post("/catalog/models", status_code=201)
def post_catalog(body: CatalogIn, pair=Depends(db_user)):
    user, db = pair
    row = create_catalog_model(db, user, body.model_dump())
    return {"id": str(row.id), "manufacturer": row.manufacturer, "model_number": row.model_number}


@router.get("/catalog/models")
def get_catalog_list(pair=Depends(db_user)):
    user, db = pair
    return [
        {
            "id": str(row.id),
            "manufacturer": row.manufacturer,
            "model_number": row.model_number,
            "category": row.category,
            "average_repair_difficulty": row.average_repair_difficulty,
            "average_quote_cents": row.average_quote_cents,
            "currency": row.currency,
        }
        for row in list_catalog(db, user)
    ]


@router.get("/catalog/models/{model_id}")
def get_one_catalog(model_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    payload = get_catalog(db, user, model_id)
    row = payload["model"]
    return {
        "id": str(row.id),
        "manufacturer": row.manufacturer,
        "model_number": row.model_number,
        "category": row.category,
        "specifications": row.specifications or {},
        "average_repair_difficulty": row.average_repair_difficulty,
        "average_quote_cents": row.average_quote_cents,
        "currency": row.currency,
        "documents": [
            {"id": str(doc.id), "kind": doc.kind.value, "title": doc.title, "content_type": doc.content_type}
            for doc in payload["documents"]
        ],
        "parts": [
            {
                "id": str(part.id),
                "part_number": part.part_number,
                "name": part.name,
                "notes": part.notes,
                "list_price_cents": part.list_price_cents,
            }
            for part in payload["parts"]
        ],
        "issues": [
            {
                "id": str(issue.id),
                "title": issue.title,
                "description": issue.description,
                "difficulty": issue.difficulty,
                "typical_quote_cents": issue.typical_quote_cents,
            }
            for issue in payload["issues"]
        ],
    }


@router.post("/catalog/models/{model_id}/documents", status_code=201)
async def post_document(
    model_id: uuid.UUID,
    kind: DocumentKind = Form(...),
    title: str = Form(...),
    file: UploadFile = File(...),
    pair=Depends(db_user),
):
    user, db = pair
    content = await file.read()
    doc = add_model_file(db, user, model_id, kind, title, content, file.content_type or "application/octet-stream")
    return {"id": str(doc.id), "title": doc.title, "kind": doc.kind.value}


@router.post("/catalog/models/{model_id}/parts", status_code=201)
def post_part(model_id: uuid.UUID, body: PartIn, pair=Depends(db_user)):
    user, db = pair
    part = add_model_part(db, user, model_id, body.model_dump())
    return {"id": str(part.id), "part_number": part.part_number}


@router.post("/catalog/models/{model_id}/issues", status_code=201)
def post_issue(model_id: uuid.UUID, body: IssueIn, pair=Depends(db_user)):
    user, db = pair
    issue = add_model_issue(db, user, model_id, body.model_dump())
    return {"id": str(issue.id), "title": issue.title}


@router.post("/properties/{property_id}/appliances", status_code=201)
def post_appliance(property_id: uuid.UUID, body: ApplianceIn, pair=Depends(db_user)):
    user, db = pair
    appliance, stay = create_appliance(db, user, property_id, body.model_dump())
    return appliance_out(appliance, stay)


@router.get("/properties/{property_id}/appliances")
def get_appliances(property_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return [appliance_out(appliance, stay) for appliance, stay in appliances_on_property(db, user, property_id)]


@router.get("/appliances/by-token/{token}")
def get_by_token(token: str, pair=Depends(db_user)):
    user, db = pair
    appliance, stay = get_appliance_by_token(db, user, token)
    return appliance_out(appliance, stay)


@router.get("/appliances/{appliance_id}")
def get_one_appliance(appliance_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    appliance, stay = get_appliance(db, user, appliance_id)
    return appliance_out(appliance, stay)


@router.patch("/appliances/{appliance_id}")
def patch_appliance(appliance_id: uuid.UUID, body: AppliancePatch, pair=Depends(db_user)):
    user, db = pair
    appliance = update_appliance(db, user, appliance_id, body.model_dump(exclude_unset=True))
    return appliance_out(appliance, get_appliance(db, user, appliance.id)[1])


@router.post("/appliances/{appliance_id}/notes", status_code=201)
def post_note(appliance_id: uuid.UUID, body: NoteIn, pair=Depends(db_user)):
    user, db = pair
    return event_out(add_note(db, user, appliance_id, body.body))


@router.get("/appliances/{appliance_id}/events")
def get_events(appliance_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return [event_out(event) for event in list_events(db, user, appliance_id)]


@router.post("/appliances/{appliance_id}/transfer")
def post_transfer(appliance_id: uuid.UUID, body: TransferIn, pair=Depends(db_user)):
    user, db = pair
    return transfer_appliance(db, user, appliance_id, body.to_property_id)


@router.post("/transfers/{transfer_id}/accept")
def post_accept_transfer(transfer_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    stay = accept_transfer(db, user, transfer_id)
    return {"installation_id": str(stay.id), "property_id": str(stay.property_id)}


@router.post("/appliances/{appliance_id}/remove")
def post_remove(appliance_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    appliance = remove_appliance(db, user, appliance_id)
    return {"id": str(appliance.id), "status": appliance.status.value}


@router.post("/appliances/{appliance_id}/replace", status_code=201)
def post_replace(appliance_id: uuid.UUID, body: ApplianceIn, pair=Depends(db_user)):
    user, db = pair
    appliance, stay = replace_appliance(db, user, appliance_id, body.model_dump())
    return appliance_out(appliance, stay)


@router.get("/appliances/{appliance_id}/pictures")
def get_pictures(appliance_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return [picture_out(picture) for picture in list_pictures(db, user, appliance_id)]


@router.post("/appliances/{appliance_id}/pictures", status_code=201)
async def post_picture(
    appliance_id: uuid.UUID,
    file: UploadFile = File(...),
    caption: str = Form(""),
    service_request_id: uuid.UUID | None = Form(None),
    pair=Depends(db_user),
):
    user, db = pair
    content = await file.read()
    picture = add_picture(
        db,
        user,
        appliance_id,
        content,
        file.content_type or "application/octet-stream",
        caption,
        service_request_id,
    )
    return picture_out(picture)


@router.get("/pictures/{picture_id}/file")
def get_picture_file(picture_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    picture = picture_file(db, user, picture_id)
    path = get_settings().media_dir / picture.storage_key
    return FileResponse(path, media_type=picture.content_type)


@router.post("/properties/{property_id}/requests", status_code=201)
def post_request(property_id: uuid.UUID, body: RequestIn, pair=Depends(db_user)):
    user, db = pair
    request = create_request(db, user, property_id, body.model_dump())
    return request_out(db, user, request)


@router.get("/companies/{company_id}/requests")
def get_company_requests(company_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return [request_out(db, user, request) for request in list_company_requests(db, user, company_id)]


@router.get("/requests/{request_id}")
def get_one_request(request_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return request_out(db, user, get_request(db, user, request_id))


@router.post("/requests/{request_id}/assign")
def post_assign(request_id: uuid.UUID, body: AssignIn, pair=Depends(db_user)):
    user, db = pair
    return request_out(db, user, assign_request(db, user, request_id, body.technician_id))


@router.post("/requests/{request_id}/complete")
def post_complete(request_id: uuid.UUID, body: CompleteIn, pair=Depends(db_user)):
    user, db = pair
    request, event = complete_request(db, user, request_id, body.model_dump())
    payload = request_out(db, user, request)
    payload["event_id"] = str(event.id) if event else None
    return payload


@router.post("/requests/{request_id}/cancel")
def post_cancel(request_id: uuid.UUID, pair=Depends(db_user)):
    user, db = pair
    return request_out(db, user, cancel_request(db, user, request_id))


@router.post("/admin/support-admins")
def post_support_admin(body: PhoneIn, pair=Depends(db_user)):
    user, db = pair
    target = grant_support_admin(db, user, body.phone)
    return {"id": str(target.id), "is_support_admin": target.is_support_admin}
