"""Device pairing, challenge-signature verification and session tokens.

Pairing is restricted to private-network (same Wi-Fi/LAN) clients. Verification
works from any network. See services/device_pairing.py for the protocol.
"""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .. import config
from ..database import get_db
from ..models import Device
from ..services import device_pairing

router = APIRouter(prefix='/api/device', tags=['device'])


def _require_lan(request: Request) -> None:
    """Pairing and device management must come from inside the private network."""
    host = request.client.host if request.client else None
    if not device_pairing.client_ip_is_private(host):
        raise HTTPException(
            status_code=403,
            detail='device pairing is only allowed from the local network',
        )


def _get_device(db, device_id: int) -> Device:
    device = db.get(Device, device_id)
    if device is None or device.revoked:
        raise HTTPException(status_code=404, detail='device not found')
    return device


class PairIn(BaseModel):
    name: str = ''


class PairOut(BaseModel):
    device_id: int
    name: str
    private_key_pem: str
    public_key_pem: str
    created_at: str


class ChallengeIn(BaseModel):
    device_id: int


class ChallengeOut(BaseModel):
    nonce: str
    expires_in_seconds: int


class VerifyIn(BaseModel):
    device_id: int
    nonce: str
    signature_b64: str


class VerifyOut(BaseModel):
    device_id: int
    token: str
    expires_at: str


class DeviceOut(BaseModel):
    id: int
    name: str
    created_at: str
    last_used_at: str | None
    revoked: bool


@router.post('/pair', response_model=PairOut)
def pair(payload: PairIn, request: Request, db=Depends(get_db)) -> PairOut:
    """Generate a device key pair; the private key is transferred once, here."""
    _require_lan(request)
    try:
        device, private_pem = device_pairing.create_device(db, payload.name)
    except device_pairing.PairingLimitError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return PairOut(
        device_id=device.id,
        name=device.name,
        private_key_pem=private_pem,
        public_key_pem=device.public_key_pem,
        created_at=device.created_at.isoformat(),
    )


@router.post('/challenge', response_model=ChallengeOut)
def challenge(payload: ChallengeIn, db=Depends(get_db)) -> ChallengeOut:
    _get_device(db, payload.device_id)
    nonce = device_pairing.issue_challenge(payload.device_id)
    return ChallengeOut(nonce=nonce, expires_in_seconds=config.DEVICE_CHALLENGE_TTL_SECONDS)


@router.post('/verify', response_model=VerifyOut)
def verify(payload: VerifyIn, db=Depends(get_db)) -> VerifyOut:
    device = _get_device(db, payload.device_id)
    if not device_pairing.consume_challenge(payload.nonce, payload.device_id):
        raise HTTPException(status_code=400, detail='invalid or expired nonce')
    if not device_pairing.verify_signature(
        device.public_key_pem, payload.nonce, payload.signature_b64
    ):
        raise HTTPException(status_code=401, detail='signature verification failed')
    token, expires_at = device_pairing.issue_session(db, device)
    return VerifyOut(
        device_id=device.id,
        token=token,
        expires_at=expires_at.isoformat(),
    )


@router.get('/devices', response_model=list[DeviceOut])
def list_devices(request: Request, db=Depends(get_db)) -> list[DeviceOut]:
    _require_lan(request)
    devices = list(db.query(Device).order_by(Device.id))
    return [
        DeviceOut(
            id=device.id,
            name=device.name,
            created_at=device.created_at.isoformat(),
            last_used_at=device.last_used_at.isoformat() if device.last_used_at else None,
            revoked=device.revoked,
        )
        for device in devices
    ]


@router.delete('/{device_id}')
def revoke_device(device_id: int, request: Request, db=Depends(get_db)) -> dict:
    """Revoke a paired device; its sessions stop validating immediately."""
    _require_lan(request)
    device = _get_device(db, device_id)
    device.revoked = True
    db.commit()
    return {'revoked': device_id, 'at': dt.datetime.now(dt.timezone.utc).isoformat()}


def device_auth_guard(request: Request, db=Depends(get_db)) -> None:
    """API dependency enforcing device-key authentication for remote clients.

    Inactive unless ``OFFLINE_PLATFORM_DEVICE_AUTH=1``. While
    ``OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST`` is 1 (default), requests from
    loopback/private-network clients pass without a token, so the LAN web UI and
    freshly-installed apps keep working; remote (e.g. cellular) clients must
    present ``Authorization: Device <token>`` from a paired device.
    """
    if not config.DEVICE_AUTH_ENABLED:
        return
    host = request.client.host if request.client else None
    if config.DEVICE_AUTH_LAN_TRUST and device_pairing.client_ip_is_private(host):
        return
    header = request.headers.get('Authorization', '')
    token = header[len('Device '):] if header.startswith('Device ') else ''
    if not token or device_pairing.session_device(db, token) is None:
        raise HTTPException(status_code=401, detail='device authentication required')
