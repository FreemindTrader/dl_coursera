from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import SettingsOut, SettingsUpdate
from ..services.settings import get_settings, path_setting, update_settings

router = APIRouter(prefix='/api/settings', tags=['settings'])

# Dump-only fields: never includes cookie contents.
PUBLIC_KEYS = (
    'library_root',
    'media_root',
    'cookies_path',
    'download_dir',
    'downloader_python',
    'subtitle_languages',
    'download_quizzes',
    'download_reading_audio',
    'playback_speed',
)


def _out(values: dict[str, str]) -> SettingsOut:
    import os

    cookies_path = values.get('cookies_path', '')
    payload = {key: values.get(key, '') for key in PUBLIC_KEYS}
    return SettingsOut(**payload, cookies_exists=bool(cookies_path) and os.path.isfile(cookies_path))


@router.get('', response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)) -> SettingsOut:
    return _out(get_settings(db))


@router.put('', response_model=SettingsOut)
def write_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    updates = payload.model_dump(exclude_none=True)
    values = update_settings(db, updates)
    return _out(values)
