# Ara

A record for the appliances in a home. The appliance keeps its history when it moves. The house keeps a timeline of what was installed and removed.

| Path | What it is |
|---|---|
| `backend/` | FastAPI and PostgreSQL. This is the permission boundary. |
| `frontend/` | Flutter app for iPhone, Android, and the web. |
| `docs/` | Business rules, permissions, and the database. Read this before changing behavior. |
| `infra/` | Local PostgreSQL. |

## Run the API

```bash
cd backend
uv sync
uv run uvicorn ara.main:app --reload
```

Dev phone codes are fixed. The code is `424242` unless `ARA_OTP_CODE` is set. Nothing is sent by SMS.

Postgres, when Docker is available:

```bash
docker compose -f infra/docker-compose.yml up -d
cd backend && uv run alembic upgrade head
uv run python -m ara.seed
```

Tests use SQLite and do not need Postgres:

```bash
cd backend && uv run pytest
```

The demo world from `python -m ara.seed` is described in [docs/seed-data.md](docs/seed-data.md).

## Run the app

```bash
cd frontend
flutter pub get
flutter test
flutter run -d chrome --dart-define=API_BASE=http://127.0.0.1:8000
```
