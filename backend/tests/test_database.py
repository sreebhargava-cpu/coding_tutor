"""Deployment safeguards and connection URL compatibility (no external database)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import database


def test_hosted_deployment_cannot_fall_back_to_ephemeral_sqlite(tmp_path):
    path = tmp_path / "ephemeral.db"
    with pytest.raises(ValueError, match="requires a PostgreSQL"):
        database.create_database_engine(f"sqlite:///{path}", require_external=True)
    assert not path.exists()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_postgres_urls_keep_encoded_credentials_and_enable_tls(monkeypatch, scheme):
    captured = {}

    def create(url, **options):
        captured.update(url=url, options=options)
        return captured

    monkeypatch.setattr(database, "create_engine", create)
    database.create_database_engine(
        f"{scheme}://user:p%40ss%3Aword@db.example/testdb", require_external=True
    )
    assert captured["url"].drivername == "postgresql+psycopg"
    assert captured["url"].password == "p@ss:word"
    assert captured["options"]["connect_args"]["sslmode"] == "require"


def test_stronger_tls_and_channel_binding_are_preserved(monkeypatch):
    captured = {}
    monkeypatch.setattr(database, "create_engine", lambda url, **kw: captured.update(url=url, options=kw))
    database.create_database_engine(
        "postgresql://user:pass@db.example/db?sslmode=verify-full&channel_binding=require",
        require_external=True,
    )
    assert captured["url"].query == {"sslmode": "verify-full", "channel_binding": "require"}
    assert "sslmode" not in captured["options"]["connect_args"]


@pytest.mark.parametrize("mode", ["disable", "allow", "prefer"])
def test_hosted_deployment_rejects_unencrypted_postgres(mode):
    with pytest.raises(ValueError, match="must require TLS"):
        database.create_database_engine(
            f"postgresql://user:pass@db.example/db?sslmode={mode}", require_external=True
        )
