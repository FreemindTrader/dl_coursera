"""Shared test support: one temp database, fresh schema per test class."""
from __future__ import annotations

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix='offline-platform-test-')
os.environ.setdefault('OFFLINE_PLATFORM_DATA', _TMP)
os.environ.setdefault('OFFLINE_PLATFORM_DB', 'sqlite:///%s/platform.db' % _TMP)

from app.database import Base, SessionLocal, engine, init_db  # noqa: E402


def reset_database() -> None:
    Base.metadata.drop_all(bind=engine)
    init_db()


def session():
    return SessionLocal()


def set_setting(*, library_root: str, media_root: str | None = None) -> None:
    from app.services.settings import update_settings

    with session() as db:
        update_settings(
            db,
            {
                'library_root': library_root,
                'media_root': media_root or library_root,
            },
        )
