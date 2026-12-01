"""Idempotent SQLite migration. Keep legacy records isolated, never assign them to new accounts."""

from sqlalchemy import inspect, text


def migrate(engine):
    if engine.dialect.name != "sqlite":
        return
    additions = {
        "problems": {
            "owner_id": "VARCHAR(64)",
            "is_preset": "BOOLEAN DEFAULT 1",
            "hints": "TEXT",
        },
        "attempts": {
            "user_id": "VARCHAR(64) NOT NULL DEFAULT 'legacy'",
            "reflection": "TEXT DEFAULT ''",
        },
        "tutor_interactions": {"user_id": "VARCHAR(64) NOT NULL DEFAULT 'legacy'"},
    }
    with engine.begin() as conn:
        for table, columns in additions.items():
            existing = {c["name"] for c in inspect(conn).get_columns(table)}
            for name, definition in columns.items():
                if name not in existing:
                    conn.execute(
                        text(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                    )
        # Old weakness table had a global UNIQUE(category), incompatible with per-user records.
        columns = {c["name"] for c in inspect(conn).get_columns("weaknesses")}
        if "user_id" not in columns:
            conn.execute(text("ALTER TABLE weaknesses RENAME TO legacy_weaknesses"))
            conn.execute(text("DROP INDEX IF EXISTS ix_weaknesses_category"))
            conn.execute(text("DROP INDEX IF EXISTS ix_weaknesses_id"))
            from .models import Weakness

            Weakness.__table__.create(conn)
            conn.execute(
                text(
                    "INSERT INTO weaknesses (id,user_id,category,display_name,mistake_count,last_occurred) SELECT id,'legacy',category,display_name,mistake_count,last_occurred FROM legacy_weaknesses"
                )
            )
            conn.execute(text("DROP TABLE legacy_weaknesses"))
