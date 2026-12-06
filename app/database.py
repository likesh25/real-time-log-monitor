"""SQLAlchemy database setup."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Declarative base shared by all ORM models."""


class Database:
    """Owns the SQLAlchemy engine and session factory."""

    def __init__(self, url: str) -> None:
        self.url = url
        parsed = make_url(url)
        connect_args: dict = {}
        engine_kwargs: dict = {"pool_pre_ping": True}

        if parsed.drivername.startswith("sqlite"):
            connect_args["check_same_thread"] = False
            if parsed.database in (None, "", ":memory:"):
                engine_kwargs["poolclass"] = StaticPool
            else:
                self._ensure_sqlite_directory(parsed.database)

        self.engine = create_engine(
            url,
            connect_args=connect_args,
            **engine_kwargs,
        )

        if parsed.drivername.startswith("sqlite"):
            self._install_sqlite_pragmas()

        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )

    @staticmethod
    def _ensure_sqlite_directory(database_path: str) -> None:
        path = Path(database_path).expanduser()
        if not path.is_absolute():
            path = Path.cwd() / path
        path.parent.mkdir(parents=True, exist_ok=True)

    def _install_sqlite_pragmas(self) -> None:
        @event.listens_for(self.engine, "connect")
        def set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=5000")
            finally:
                cursor.close()

    def create_all(self) -> None:
        # Importing models registers their tables on Base.metadata.
        import app.models  # noqa: F401  (import side effect)

        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def ping(self) -> bool:
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    def dispose(self) -> None:
        self.engine.dispose()
