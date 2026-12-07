# Working on Ara

Ara is a record of appliances in homes. Python in `backend/` owns the rules. Flutter in `frontend/` is a client. It may hide a button. It must not be the only place a permission is checked.

## Before you change behavior

Read [business-rules.md](business-rules.md), [permissions.md](permissions.md), and [data-model.md](data-model.md). If a change breaks one of those rules, change the doc in the same commit and say why.

## Layout

- `backend/ara/` — FastAPI app. Routes call services. Services call `ara.permissions` before they read or write a private row.
- `backend/tests/` — every private route needs a stranger, a person from another property, and, when a company is involved, a person from another company. Those calls must fail and must not change data.
- `backend/alembic/` — schema migrations for PostgreSQL.
- `infra/docker-compose.yml` — local Postgres 16.
- `docs/` — the source of truth for product rules.

## Access control

`POST /auth/otp/start`, `POST /auth/otp/verify`, `POST /auth/refresh`, and `GET /health` are the only routes without a signed-in user.

Every other route depends on the current user. A missing or bad token is 401. A signed-in caller without the property membership, company role, or support-admin flag is 403. Lists are filtered in the query. Do not load a table and drop rows in Python.

New endpoints belong in a service that calls `ara.permissions` first. Add the deny tests in the same change. A route is not done without them.

## Data

Production database is PostgreSQL. Tests run on SQLite so they can run without Docker. Keep columns and constraints portable, and put Postgres triggers in `ara.db.install_event_guards`, which Alembic runs on upgrade.

Appliance events are insert-only. The database trigger rejects UPDATE and DELETE. A correction is a new event.

## Checks

```bash
cd backend && uv run pytest
```

Do not weaken a failing permission test to make a change pass.
