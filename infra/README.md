# Local Postgres

```bash
docker compose -f infra/docker-compose.yml up -d
```

The API reads `ARA_DATABASE_URL`. The default is:

```text
postgresql+psycopg://ara:ara@localhost:5432/ara
```

Then:

```bash
cd backend
uv run alembic upgrade head
uv run python -m ara.seed
```

Tests do not use this database. They run on SQLite.
