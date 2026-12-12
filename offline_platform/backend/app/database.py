"""SQLite engine, session factory and schema bootstrap."""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config


class Base(DeclarativeBase):
    pass


config.ensure_data_dir()

engine = create_engine(
    config.DATABASE_URL,
    connect_args={'check_same_thread': False, 'timeout': 20},
    future=True,
)


@event.listens_for(engine, 'connect')
def _sqlite_pragmas(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON')
    cursor.execute('PRAGMA journal_mode=WAL')
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _migrate_schema() -> None:
    """Add columns introduced after the first release without dropping user data."""
    with engine.begin() as connection:
        columns = {
            row[1] for row in connection.exec_driver_sql('PRAGMA table_info(lessons)')
        }
        if 'group_title' not in columns:
            connection.exec_driver_sql(
                "ALTER TABLE lessons ADD COLUMN group_title VARCHAR(700) "
                "NOT NULL DEFAULT ''"
            )


def init_db() -> None:
    from . import models  # noqa: F401  (register mappings before create_all)

    Base.metadata.create_all(bind=engine)
    _migrate_schema()
    with SessionLocal() as session:
        from .services.settings import seed_defaults

        seed_defaults(session)


def get_db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
