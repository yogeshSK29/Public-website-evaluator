import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool
from app.core.config import settings

is_sqlite = settings.DATABASE_URL.startswith("sqlite")
is_vercel = bool(os.environ.get("VERCEL"))

engine_kwargs = {
    "echo": settings.DB_ECHO,
}

if is_sqlite:
    # In SQLite, check_same_thread=False is required for multithreaded web servers
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # PostgreSQL (e.g. Neon Free): pre-ping handles scale-to-zero wakeups cleanly;
    # NullPool avoids exhausting serverless connection limits on Vercel.
    engine_kwargs["pool_pre_ping"] = True
    if is_vercel:
        engine_kwargs["poolclass"] = NullPool

engine = create_engine(settings.DATABASE_URL, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency injection to provide a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
