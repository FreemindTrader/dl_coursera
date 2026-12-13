"""Interactive Coursera authentication endpoints.

Cookie values are never logged or returned; only connection status and metadata are exposed.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import config
from ..database import SessionLocal
from ..schemas import CourseraSessionOut
from ..services import auth_manager
from ..services.settings import get_settings, path_setting

router = APIRouter(prefix='/api/auth', tags=['auth'])


class AuthStatusOut(CourseraSessionOut):
    login_in_progress: bool = False
    phase: str = 'idle'
    login_error: str | None = None
    validated_at: str | None = None
    expires_at: float | None = None


@router.post('/login', response_model=AuthStatusOut)
def start_login() -> AuthStatusOut:
    with SessionLocal() as db:
        cookies_path = path_setting(get_settings(db), 'cookies_path')
    try:
        auth_manager.start_login(config.DATA_DIR, cookies_path)
    except auth_manager.LoginConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _status_response(validate=False)


@router.post('/cancel', response_model=AuthStatusOut)
def cancel_login() -> AuthStatusOut:
    auth_manager.cancel_login()
    return _status_response(validate=False)


@router.post('/logout', response_model=AuthStatusOut)
def logout() -> AuthStatusOut:
    with SessionLocal() as db:
        cookies_path = path_setting(get_settings(db), 'cookies_path')
    auth_manager.delete_session(config.DATA_DIR, cookies_path)
    return _status_response(validate=False)


@router.get('/validate', response_model=AuthStatusOut)
def validate_now() -> AuthStatusOut:
    return _status_response(validate=True)


@router.get('/status', response_model=AuthStatusOut)
def auth_status(validate: bool = True) -> AuthStatusOut:
    return _status_response(validate=validate)


def _status_response(validate: bool) -> AuthStatusOut:
    if validate:
        with SessionLocal() as db:
            settings = get_settings(db)
        status = auth_manager.stored_session_status(settings, config.DATA_DIR, validate=True)
    else:
        with SessionLocal() as db:
            cookies_path = path_setting(get_settings(db), 'cookies_path')
        cookie_file = Path(cookies_path).expanduser()
        metadata = auth_manager.read_metadata(config.DATA_DIR) or {}
        login = auth_manager.login_status()
        status = {
            'cookies_path': cookies_path,
            'cookies_exists': cookie_file.is_file(),
            'authenticated': False,
            'user_id': metadata.get('user_id'),
            'validated_at': metadata.get('validated_at'),
            'expires_at': metadata.get('expires_at'),
            'error': None if cookie_file.is_file() else 'Not connected. Log in to Coursera to enable downloads.',
            'login_in_progress': login['login_in_progress'],
            'phase': login['phase'],
            'login_error': login['error'] if login['phase'] == 'failed' else None,
        }
    return AuthStatusOut(
        cookies_path=status['cookies_path'],
        cookies_exists=status['cookies_exists'],
        authenticated=status['authenticated'],
        user_id=status.get('user_id'),
        error=status.get('error'),
        login_in_progress=status.get('login_in_progress', False),
        phase=status.get('phase', 'idle'),
        login_error=status.get('login_error'),
        validated_at=status.get('validated_at'),
        expires_at=status.get('expires_at'),
    )
