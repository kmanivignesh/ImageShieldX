from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.app.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_schema_migrations():
    """Safely adds new columns to existing SQLite tables without destroying data."""
    if "sqlite" not in DATABASE_URL:
        return

    migrations = {
        "protected_packages": {
            "key_mode": "ALTER TABLE protected_packages ADD COLUMN key_mode VARCHAR DEFAULT 'x25519'"
        },
        "audit_events": {
            "prev_event_hash": "ALTER TABLE audit_events ADD COLUMN prev_event_hash VARCHAR",
            "event_hash": "ALTER TABLE audit_events ADD COLUMN event_hash VARCHAR",
        },
    }

    with engine.begin() as conn:
        for table_name, columns in migrations.items():
            existing = {
                row[1]
                for row in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            }
            if not existing:
                continue
            for col_name, alter_sql in columns.items():
                if col_name not in existing:
                    conn.execute(text(alter_sql))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
