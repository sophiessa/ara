from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from ara.config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@event.listens_for(engine, "connect")
def _sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    if engine.dialect.name == "sqlite":
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def install_event_guards(connection) -> None:
    """Reject UPDATE and DELETE on appliance_events at the database."""
    dialect = connection.dialect.name
    if dialect == "sqlite":
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS appliance_events_no_update")
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS appliance_events_no_delete")
        connection.exec_driver_sql(
            """
            CREATE TRIGGER appliance_events_no_update
            BEFORE UPDATE ON appliance_events
            FOR EACH ROW
            BEGIN
                SELECT RAISE(ABORT, 'appliance events are append-only');
            END
            """
        )
        connection.exec_driver_sql(
            """
            CREATE TRIGGER appliance_events_no_delete
            BEFORE DELETE ON appliance_events
            FOR EACH ROW
            BEGIN
                SELECT RAISE(ABORT, 'appliance events are append-only');
            END
            """
        )
        return
    if dialect == "postgresql":
        connection.exec_driver_sql(
            """
            CREATE OR REPLACE FUNCTION ara_forbid_event_mutation()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION 'appliance events are append-only';
            END;
            $$
            """
        )
        connection.exec_driver_sql(
            "DROP TRIGGER IF EXISTS appliance_events_no_mutation ON appliance_events"
        )
        connection.exec_driver_sql(
            """
            CREATE TRIGGER appliance_events_no_mutation
            BEFORE UPDATE OR DELETE ON appliance_events
            FOR EACH ROW
            EXECUTE FUNCTION ara_forbid_event_mutation()
            """
        )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
