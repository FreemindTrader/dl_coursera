"""Runtime configuration for the offline Coursera platform.

Paths are resolved once at import time. Environment variables allow tests and packaging to
relocate data without editing the repository.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_VERSION = '0.1.0'

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
PLATFORM_DIR = BACKEND_DIR.parent
REPO_ROOT = PLATFORM_DIR.parent

DATA_DIR = Path(os.environ.get('OFFLINE_PLATFORM_DATA') or BACKEND_DIR / 'data')
FRONTEND_DIST = PLATFORM_DIR / 'frontend' / 'dist'
DOWNLOADER_SCRIPT = REPO_ROOT / 'dl_coursera_run.py'

_DATABASE = os.environ.get('OFFLINE_PLATFORM_DB')
DATABASE_URL = _DATABASE or 'sqlite:///%s' % (DATA_DIR / 'platform.db').as_posix()

DEFAULT_LIBRARY_ROOT = Path(
    os.environ.get('COURSERA_LIBRARY_ROOT') or r'C:\Coursera'
)
DEFAULT_MEDIA_ROOT = Path(
    os.environ.get('COURSERA_MEDIA_ROOT') or r'C:\Coursera\Jellyfin'
)
DEFAULT_COOKIES_PATH = Path(
    os.environ.get('COURSERA_COOKIES_PATH') or r'C:\Coursera\CourseraCookies.txt'
)
DEFAULT_DOWNLOAD_DIR = DEFAULT_LIBRARY_ROOT / 'Archive'

DEFAULT_SETTINGS = {
    'library_root': str(DEFAULT_LIBRARY_ROOT),
    'media_root': str(DEFAULT_MEDIA_ROOT),
    'cookies_path': str(DEFAULT_COOKIES_PATH),
    'download_dir': str(DEFAULT_DOWNLOAD_DIR),
    'downloader_python': os.environ.get('DL_COURSERA_PYTHON') or sys.executable,
    'subtitle_languages': 'en',
    'download_quizzes': 'false',
    'download_reading_audio': 'false',
    'playback_speed': '1.0',
}

DEV_ORIGINS = [
    'http://127.0.0.1:5173',
    'http://localhost:5173',
    'http://127.0.0.1:8000',
    'http://localhost:8000',
]

# Device key authentication (SSH-like pairing without username/password).
# OFFLINE_PLATFORM_DEVICE_AUTH=1 makes API requests from non-LAN clients require a
# valid device session token (Authorization: Device <token>); LAN clients bypass it
# while OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST is 1. Pairing itself is always
# restricted to private-network clients.
DEVICE_AUTH_ENABLED = os.environ.get('OFFLINE_PLATFORM_DEVICE_AUTH', '0') == '1'
DEVICE_AUTH_LAN_TRUST = os.environ.get('OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST', '1') == '1'
DEVICE_SESSION_TTL_HOURS = int(os.environ.get('OFFLINE_PLATFORM_DEVICE_SESSION_TTL_HOURS', '720'))
DEVICE_CHALLENGE_TTL_SECONDS = 120
DEVICE_MAX_PAIRED = int(os.environ.get('OFFLINE_PLATFORM_DEVICE_MAX_PAIRED', '10'))


def ensure_data_dir() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR
