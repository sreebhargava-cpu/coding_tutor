from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import settings

def create_database_engine(database_url, *, require_external=False):
    """Keep local SQLite support and use encrypted PostgreSQL for free hosting."""
    url = make_url(database_url)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    backend = url.get_backend_name()
    if require_external and backend != "postgresql":
        raise ValueError("Hosted deployment requires a PostgreSQL DATABASE_URL; local SQLite would lose saved progress.")
    if backend == "sqlite":
        return create_engine(url, connect_args={"check_same_thread": False}, hide_parameters=True)
    if backend != "postgresql":
        raise ValueError("Supported databases are SQLite and PostgreSQL.")
    sslmode = url.query.get("sslmode", "require")
    if require_external and sslmode not in ("require", "verify-ca", "verify-full"):
        raise ValueError("Hosted PostgreSQL connections must require TLS.")
    connect_args = {"connect_timeout": 15}
    if "sslmode" not in url.query:
        connect_args["sslmode"] = sslmode
    if url.drivername == "postgresql+psycopg":
        # Compatible with transaction poolers without per-connection prepared state.
        connect_args["prepare_threshold"] = None
    return create_engine(
        url, connect_args=connect_args, pool_pre_ping=True, pool_recycle=300,
        pool_size=3, max_overflow=2, hide_parameters=True,
    )


engine = create_database_engine(
    settings.DATABASE_URL, require_external=settings.REQUIRE_EXTERNAL_DATABASE
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
