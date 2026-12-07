import uuid

from sqlalchemy import select, text

from ara.models import ApplianceEvent, User
from ara.seed import seed

MAPLE = {
    "kind": "house",
    "name": "Hale residence",
    "line1": "1842 Maple Street",
    "city": "Austin",
    "region": "TX",
    "postal_code": "78702",
    "country": "US",
    "as_role": "owner",
}

BARTON = {
    "kind": "building",
    "name": "Barton Flats",
    "line1": "900 South 1st Street",
    "city": "Austin",
    "region": "TX",
    "postal_code": "78704",
    "country": "US",
    "as_role": "manager",
}


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(client, phone: str, name: str) -> str:
    started = client.post("/auth/otp/start", json={"phone": phone})
    assert started.status_code == 200
    verified = client.post("/auth/otp/verify", json={"phone": phone, "code": "424242", "name": name})
    assert verified.status_code == 200, verified.text
    return verified.json()["access_token"]


def create_house(client, token: str, body: dict) -> dict:
    response = client.post("/properties", json=body, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_missing_token(client):
    assert client.get("/health").status_code == 200
    assert client.get("/properties").status_code == 401
    assert client.post("/auth/otp/verify", json={"phone": "+15125550199", "code": "000000"}).status_code == 401


def test_property_isolation_manager_without_owner_and_claims(client, db):
    jordan = login(client, "+15125550101", "Jordan Hale")
    priya = login(client, "+15125550102", "Priya Shah")
    elena = login(client, "+15125550107", "Elena Voss")
    avery = login(client, "+15125550100", "Avery Cole")
    maple = create_house(client, jordan, MAPLE)
    barton = create_house(client, priya, BARTON)
    unit = client.post(
        "/properties",
        json={
            "kind": "unit",
            "parent_id": barton["id"],
            "name": "Barton Flats 2",
            "unit_label": "2",
            "line1": "900 South 1st Street",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78704",
            "country": "US",
        },
        headers=auth(priya),
    )
    assert unit.status_code == 201, unit.text

    jordan_list = client.get("/properties", headers=auth(jordan)).json()
    assert {row["id"] for row in jordan_list} == {maple["id"]}
    assert client.get(f"/properties/{barton['id']}", headers=auth(jordan)).status_code == 403

    priya_list = {row["id"] for row in client.get("/properties", headers=auth(priya)).json()}
    assert barton["id"] in priya_list
    assert unit.json()["id"] in priya_list
    assert maple["id"] not in priya_list

    company = client.post("/companies", json={"name": "Hill Country Home Service"}, headers=auth(priya))
    assert company.status_code == 201
    company_id = company.json()["id"]
    hired = client.post(f"/properties/{barton['id']}/hires", json={"company_id": company_id}, headers=auth(priya))
    assert hired.status_code == 201
    assert client.delete(f"/properties/{barton['id']}/hires/{company_id}", headers=auth(jordan)).status_code == 403
    assert client.delete(f"/properties/{barton['id']}/hires/{company_id}", headers=auth(priya)).status_code == 200

    claim = client.post(f"/properties/{barton['id']}/ownership-claims", headers=auth(elena))
    assert claim.status_code == 201
    claim_id = claim.json()["id"]
    assert client.post(f"/ownership-claims/{claim_id}/confirm", headers=auth(priya)).status_code == 403
    assert client.get(f"/properties/{barton['id']}/ownership-claims", headers=auth(priya)).status_code == 200

    user = db.scalar(select(User).where(User.phone == "+15125550100"))
    user.is_support_admin = True
    db.commit()
    assert client.post(f"/ownership-claims/{claim_id}/confirm", headers=auth(avery)).status_code == 200
    elena_id = client.get("/me", headers=auth(elena)).json()["id"]
    removed = client.delete(
        f"/properties/{barton['id']}/members/{elena_id}",
        params={"role": "owner"},
        headers=auth(priya),
    )
    assert removed.status_code == 403


def test_company_job_scope_catalog_and_completion(client, db):
    jordan = login(client, "+15125550101", "Jordan Hale")
    sam = login(client, "+15125550103", "Sam Ortiz")
    riley = login(client, "+15125550104", "Riley Nguyen")
    morgan = login(client, "+15125550105", "Morgan Ellis")
    casey = login(client, "+15125550106", "Casey Brooks")
    avery = login(client, "+15125550100", "Avery Cole")
    admin = db.scalar(select(User).where(User.phone == "+15125550100"))
    admin.is_support_admin = True
    db.commit()

    catalog = client.post(
        "/catalog/models",
        json={
            "manufacturer": "Whirlpool",
            "model_number": "WED7120HC",
            "category": "dryer",
            "specifications": {"capacity_cu_ft": "7.4"},
            "average_repair_difficulty": 2,
            "average_quote_cents": 22000,
        },
        headers=auth(avery),
    )
    assert catalog.status_code == 201, catalog.text
    catalog_id = catalog.json()["id"]
    assert client.post(
        "/catalog/models",
        json={"manufacturer": "LG", "model_number": "LRMVS3006S", "category": "refrigerator"},
        headers=auth(jordan),
    ).status_code == 403

    maple = create_house(client, jordan, MAPLE)
    other = create_house(
        client,
        casey,
        {
            "kind": "house",
            "name": "Brooks house",
            "line1": "40 East Avenue",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78702",
            "country": "US",
            "as_role": "owner",
        },
    )
    dryer = client.post(
        f"/properties/{maple['id']}/appliances",
        json={"appliance_model_id": catalog_id, "serial": "M1842-7741", "attributes": {"location": "closet"}},
        headers=auth(jordan),
    )
    assert dryer.status_code == 201, dryer.text
    dryer_id = dryer.json()["id"]
    second = client.post(
        f"/properties/{other['id']}/appliances",
        json={"appliance_model_id": catalog_id, "make": "Whirlpool", "model": "WED7120HC", "category": "dryer"},
        headers=auth(casey),
    )
    assert second.status_code == 201
    assert second.json()["appliance_model_id"] == catalog_id

    hill = client.post("/companies", json={"name": "Hill Country Home Service"}, headers=auth(sam)).json()
    client.post(
        f"/companies/{hill['id']}/members",
        json={"phone": "+15125550104", "role": "technician"},
        headers=auth(sam),
    )
    client.post(
        f"/companies/{hill['id']}/members",
        json={"phone": "+15125550105", "role": "onboarding_specialist"},
        headers=auth(sam),
    )
    client.post(
        f"/companies/{hill['id']}/members",
        json={"phone": "+15125550103", "role": "dispatcher"},
        headers=auth(sam),
    )
    lone = client.post("/companies", json={"name": "Lone Star HVAC"}, headers=auth(casey)).json()
    assert client.post(
        f"/properties/{maple['id']}/hires",
        json={"company_id": hill["id"]},
        headers=auth(sam),
    ).status_code == 403
    assert client.post(
        f"/properties/{maple['id']}/hires",
        json={"company_id": hill["id"]},
        headers=auth(jordan),
    ).status_code == 201
    hires = client.get(f"/properties/{maple['id']}/hires", headers=auth(jordan))
    assert hires.status_code == 200
    assert hires.json()[0]["company_id"] == hill["id"]
    assert client.get(f"/properties/{maple['id']}/hires", headers=auth(riley)).status_code == 403
    assert client.get(f"/properties/{maple['id']}/hires", headers=auth(casey)).status_code == 403
    members = client.get(f"/companies/{hill['id']}/members", headers=auth(sam))
    assert members.status_code == 200
    assert any(row["role"] == "technician" for row in members.json())
    assert client.get(f"/companies/{hill['id']}/members", headers=auth(jordan)).status_code == 403

    assert client.get(f"/properties/{maple['id']}/appliances", headers=auth(riley)).status_code == 403
    assert client.patch(
        f"/appliances/{dryer_id}",
        json={"serial": "CHANGED"},
        headers=auth(riley),
    ).status_code == 403

    request = client.post(
        f"/properties/{maple['id']}/requests",
        json={"appliance_id": dryer_id, "company_id": hill["id"], "problem": "No heat", "source": "dashboard"},
        headers=auth(jordan),
    )
    assert request.status_code == 201, request.text
    request_id = request.json()["id"]
    assert client.get(f"/requests/{request_id}", headers=auth(casey)).status_code == 403
    assert client.get(f"/companies/{hill['id']}/requests", headers=auth(casey)).status_code == 403

    riley_id = client.get("/me", headers=auth(riley)).json()["id"]
    assigned = client.post(
        f"/requests/{request_id}/assign",
        json={"technician_id": riley_id},
        headers=auth(sam),
    )
    assert assigned.status_code == 200, assigned.text
    assert client.get(f"/appliances/{dryer_id}", headers=auth(riley)).status_code == 200
    assert client.get(f"/appliances/{second.json()['id']}", headers=auth(riley)).status_code == 403
    assert client.get(f"/appliances/{dryer_id}/events", headers=auth(riley)).status_code == 200

    finished = client.post(
        f"/requests/{request_id}/complete",
        json={
            "work_summary": "Replaced the heating element.",
            "internal_note": "Scorch mark was old.",
            "tax_cents": 2100,
            "payment_status": "paid",
            "lines": [
                {
                    "kind": "labor",
                    "description": "Diagnosis and replacement",
                    "quantity": "1.50",
                    "unit_amount_cents": 12000,
                },
                {
                    "kind": "part",
                    "description": "Heating element",
                    "quantity": "1.00",
                    "unit_amount_cents": 7400,
                },
            ],
        },
        headers=auth(riley),
    )
    assert finished.status_code == 200, finished.text
    assert finished.json()["total_cents"] == 18000 + 7400 + 2100
    assert finished.json()["internal_note"] == "Scorch mark was old."
    event_id = finished.json()["event_id"]

    again = client.post(
        f"/requests/{request_id}/complete",
        json={
            "work_summary": "Different write-up that must not stick",
            "internal_note": "nope",
            "tax_cents": 1,
            "payment_status": "unpaid",
            "lines": [
                {"kind": "labor", "description": "Extra", "quantity": "9.00", "unit_amount_cents": 99999}
            ],
        },
        headers=auth(riley),
    )
    assert again.status_code == 200
    assert again.json()["event_id"] == event_id
    assert again.json()["work_summary"] == "Replaced the heating element."
    assert again.json()["total_cents"] == 18000 + 7400 + 2100
    events = client.get(f"/appliances/{dryer_id}/events", headers=auth(jordan)).json()
    assert len([event for event in events if event["event_type"] == "service_completed"]) == 1

    owner_view = client.get(f"/requests/{request_id}", headers=auth(jordan)).json()
    assert owner_view["internal_note"] is None
    assert owner_view["total_cents"] == finished.json()["total_cents"]
    assert client.get(f"/appliances/{dryer_id}", headers=auth(riley)).status_code == 403
    assert client.get(f"/appliances/{dryer_id}/events", headers=auth(riley)).status_code == 403
    assert client.get(f"/requests/{request_id}", headers=auth(riley)).status_code == 200
    assert client.get(f"/catalog/models/{catalog_id}", headers=auth(riley)).status_code == 200

    draft = client.post(
        f"/companies/{hill['id']}/draft-properties",
        json={
            "kind": "house",
            "name": "Rainey rental",
            "line1": "15 Rainey Street",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78701",
            "country": "US",
        },
        headers=auth(morgan),
    )
    assert draft.status_code == 201, draft.text
    fridge = client.post(
        f"/properties/{draft.json()['id']}/appliances",
        json={"category": "refrigerator", "make": "LG", "model": "LRMVS3006S"},
        headers=auth(morgan),
    )
    assert fridge.status_code == 201, fridge.text
    assert client.post(
        f"/properties/{draft.json()['id']}/appliances",
        json={"category": "dishwasher", "make": "Bosch", "model": "SHPM88Z75N"},
        headers=auth(riley),
    ).status_code == 403
    claim = client.post(
        f"/properties/{draft.json()['id']}/claim-invites",
        json={"phone": "+15125550101"},
        headers=auth(morgan),
    )
    assert claim.status_code == 201, claim.text
    accepted = client.post(f"/invites/{claim.json()['token']}/accept", headers=auth(jordan))
    assert accepted.status_code == 200, accepted.text
    assert client.patch(
        f"/appliances/{fridge.json()['id']}",
        json={"serial": "AFTER"},
        headers=auth(morgan),
    ).status_code == 403
    assert client.patch(
        f"/appliances/{fridge.json()['id']}",
        json={"serial": "OWNER"},
        headers=auth(jordan),
    ).status_code == 200


def test_events_are_append_only_and_seed_loads(client, db):
    seed(db)
    db.commit()
    with pytest_raises_db():
        db.execute(text("UPDATE appliance_events SET payload = '{}'"))
        db.commit()
    db.rollback()
    assert db.scalar(select(ApplianceEvent).limit(1)) is not None


def pytest_raises_db():
    import pytest
    from sqlalchemy.exc import IntegrityError, OperationalError

    return pytest.raises((IntegrityError, OperationalError))


def test_refresh_and_bad_code(client):
    assert client.post("/auth/otp/start", json={"phone": "+15125550108"}).status_code == 200
    bad = client.post("/auth/otp/verify", json={"phone": "+15125550108", "code": "111111", "name": "No One"})
    assert bad.status_code == 401
    good = client.post("/auth/otp/verify", json={"phone": "+15125550108", "code": "424242", "name": "No One"})
    refreshed = client.post("/auth/refresh", json={"refresh_token": good.json()["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]


def test_sibling_units_and_complex_manager(client):
    manager = login(client, "+15125550110", "Complex Manager")
    unit_owner = login(client, "+15125550111", "Unit Owner")
    complex_row = create_house(
        client,
        manager,
        {
            "kind": "complex",
            "name": "Riverside",
            "line1": "100 Riverside Drive",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78741",
            "country": "US",
            "as_role": "manager",
        },
    )
    building = client.post(
        "/properties",
        json={
            "kind": "building",
            "parent_id": complex_row["id"],
            "name": "Building A",
            "line1": "100 Riverside Drive",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78741",
            "country": "US",
        },
        headers=auth(manager),
    ).json()
    unit_a = client.post(
        "/properties",
        json={
            "kind": "unit",
            "parent_id": building["id"],
            "unit_label": "4B",
            "line1": "100 Riverside Drive",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78741",
            "country": "US",
        },
        headers=auth(manager),
    )
    assert unit_a.status_code == 201, unit_a.text
    unit_b = client.post(
        "/properties",
        json={
            "kind": "unit",
            "parent_id": building["id"],
            "unit_label": "4C",
            "line1": "100 Riverside Drive",
            "city": "Austin",
            "region": "TX",
            "postal_code": "78741",
            "country": "US",
        },
        headers=auth(manager),
    ).json()
    invite = client.post(
        f"/properties/{unit_a.json()['id']}/invites",
        json={"phone": "+15125550111"},
        headers=auth(manager),
    )
    assert invite.status_code == 201, invite.text
    assert client.post(f"/invites/{invite.json()['token']}/accept", headers=auth(unit_owner)).status_code == 200
    assert client.get(f"/properties/{unit_b['id']}", headers=auth(unit_owner)).status_code == 403
    assert client.get(f"/properties/{unit_a.json()['id']}", headers=auth(manager)).status_code == 200
    stranger = login(client, "+15125550112", "Stranger")
    assert client.get(f"/properties/{unit_b['id']}", headers=auth(stranger)).status_code == 403
    assert uuid.UUID(unit_b["id"])
