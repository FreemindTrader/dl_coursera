"""Shared test support: one temp database, fresh schema per test class."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix='offline-platform-test-')
os.environ.setdefault('OFFLINE_PLATFORM_DATA', _TMP)
os.environ.setdefault('OFFLINE_PLATFORM_DB', 'sqlite:///%s/platform.db' % _TMP)
os.environ.setdefault('OFFLINE_PLATFORM_NO_AUTO_IMPORT', '1')

from app import config  # noqa: E402
from app.database import Base, SessionLocal, engine, init_db  # noqa: E402

if config.DATA_DIR != Path(_TMP):
    raise RuntimeError(
        'test isolation failed: app imported before tests.support; '
        'import tests.support before any app module'
    )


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
