"""Persistent platform settings.

Only non-secret values are stored. The cookies file is referenced by path; its contents are
never read, logged or returned.
"""
from __future__ import annotations

import os

from sqlalchemy import select

from .. import config
from ..models import Setting


def seed_defaults(session) -> None:
    existing = {row.key for row in session.scalars(select(Setting))}
    for key, value in config.DEFAULT_SETTINGS.items():
        if key not in existing:
            session.add(Setting(key=key, value=value))
    session.commit()


def get_settings(session) -> dict[str, str]:
    values = dict(config.DEFAULT_SETTINGS)
    for row in session.scalars(select(Setting)):
        values[row.key] = row.value
    return values


def update_settings(session, updates: dict[str, str | None]) -> dict[str, str]:
    allowed = set(config.DEFAULT_SETTINGS)
    for key, value in updates.items():
        if key not in allowed or value is None:
            continue
        row = session.get(Setting, key)
        if row is None:
            session.add(Setting(key=key, value=str(value)))
        else:
            row.value = str(value)
    session.commit()
    return get_settings(session)


def path_setting(settings: dict[str, str], key: str) -> str:
    value = settings.get(key) or ''
    return os.path.expanduser(value)
