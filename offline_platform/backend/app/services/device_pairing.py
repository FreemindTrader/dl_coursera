"""Device pairing and challenge-signature authentication.

SSH-like flow without any username/password:

1. While the client is on the same private network (same Wi-Fi/LAN), it calls
   ``POST /api/device/pair``. The server generates an ECDSA P-256 key pair per
   device, stores ONLY the public key, and transfers the private key to the
   client exactly once.
2. From any network later, the client requests a nonce
   (``POST /api/device/challenge``), signs it with the private key, and sends
   the signature to ``POST /api/device/verify``. A successful verification
   issues a bearer session token (``Authorization: Device <token>``).

Only ``cryptography``-format keys are used; the Android client signs with
``java.security`` (``SHA256withECDSA``), which produces the same DER signature
encoding that ``cryptography`` verifies.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import ipaddress
import secrets
import threading
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select

from .. import config
from ..database import SessionLocal
from ..models import Device, DeviceSession


class PairingLimitError(RuntimeError):
    pass


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def client_ip_is_private(host: str | None) -> bool:
    """True when the client address is loopback or a private (RFC 1918/ULA) range.

    Non-IP hostnames (test clients, proxied hops) are never considered private.
    """
    if not host:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private


def generate_device_keypair() -> tuple[str, str]:
    """Return (private_key_pem, public_key_pem) for a new ECDSA P-256 device key."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode('ascii')
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode('ascii')
    return private_pem, public_pem


def create_device(db, name: str) -> tuple[Device, str]:
    """Register a device and return (device_row, private_key_pem).

    The private key is returned exactly once and is never persisted server-side.
    """
    count = len(
        list(db.scalars(select(Device).where(Device.revoked == False)))  # noqa: E712
    )
    if count >= config.DEVICE_MAX_PAIRED:
        raise PairingLimitError(
            'pairing limit reached (%d devices); revoke one first' % config.DEVICE_MAX_PAIRED
        )
    private_pem, public_pem = generate_device_keypair()
    device = Device(name=(name or '')[:120], public_key_pem=public_pem)
    db.add(device)
    db.commit()
    db.refresh(device)
    return device, private_pem


def issue_challenge(device_id: int) -> str:
    """Create a single-use nonce for the device (valid for a short window)."""
    nonce = secrets.token_hex(32)
    with _challenge_lock:
        _challenges[nonce] = (device_id, time.monotonic() + config.DEVICE_CHALLENGE_TTL_SECONDS)
    return nonce


def consume_challenge(nonce: str, device_id: int) -> bool:
    """Single-use check: the nonce must exist, match the device and be unexpired."""
    with _challenge_lock:
        entry = _challenges.pop(nonce, None)
    if entry is None:
        return False
    expected_device, expires_at = entry
    if expected_device != device_id or time.monotonic() > expires_at:
        return False
    return True


def verify_signature(public_key_pem: str, message: str, signature_b64: str) -> bool:
    """Verify an ECDSA/SHA-256 signature (base64 DER) over ``message`` (UTF-8)."""
    try:
        public_key = serialization.load_pem_public_key(public_key_pem.encode('ascii'))
        signature = base64.b64decode(signature_b64)
        public_key.verify(signature, message.encode('utf-8'), ec.ECDSA(hashes.SHA256()))
        return True
    except Exception:
        return False


def issue_session(db, device: Device) -> tuple[str, dt.datetime]:
    """Create a new bearer session token for the device; returns (token, expires_at)."""
    token = secrets.token_urlsafe(32)
    expires_at = _utcnow() + dt.timedelta(hours=config.DEVICE_SESSION_TTL_HOURS)
    db.add(
        DeviceSession(
            device_id=device.id,
            token_hash=hashlib.sha256(token.encode('ascii')).hexdigest(),
            expires_at=expires_at,
        )
    )
    device.last_used_at = _utcnow()
    db.commit()
    return token, expires_at


def session_device(db, token: str) -> Device | None:
    """Return the device for a valid, unexpired, non-revoked session token."""
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode('ascii')).hexdigest()
    session = db.scalar(select(DeviceSession).where(DeviceSession.token_hash == token_hash))
    if session is None:
        return None
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        # SQLite returns naive datetimes; they were written as UTC.
        expires_at = expires_at.replace(tzinfo=dt.timezone.utc)
    if expires_at <= _utcnow():
        return None
    device = db.get(Device, session.device_id)
    if device is None or device.revoked:
        return None
    return device


_challenges: dict[str, tuple[int, float]] = {}
_challenge_lock = threading.Lock()
