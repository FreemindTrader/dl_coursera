"""Device pairing and challenge-signature authentication tests.

The client side of the protocol is simulated with the same ``cryptography``
primitives the Android app uses through ``java.security`` (ECDSA P-256,
``SHA256withECDSA`` DER signatures), so a passing roundtrip proves the wire
format is compatible with the app.
"""
from __future__ import annotations

import base64
import os
import unittest
from unittest import mock

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app import config
from app.main import app, create_app
from app.services import device_pairing


def _sign(private_pem: str, message: str) -> str:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = serialization.load_pem_private_key(private_pem.encode('ascii'), password=None)
    signature = key.sign(message.encode('utf-8'), ec.ECDSA(hashes.SHA256()))
    return base64.b64encode(signature).decode('ascii')


def _authenticate(client: TestClient, private_pem: str, device_id: int) -> str:
    nonce = client.post('/api/device/challenge', json={'device_id': device_id}).json()['nonce']
    signature = _sign(private_pem, nonce)
    response = client.post(
        '/api/device/verify',
        json={'device_id': device_id, 'nonce': nonce, 'signature_b64': signature},
    )
    return response.json()['token']


class DevicePairingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_pairing_requires_lan_client(self):
        response = self.client.post('/api/device/pair', json={'name': 'phone'})
        self.assertEqual(response.status_code, 403)

    def test_pairing_returns_private_key_once(self):
        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True):
            response = self.client.post('/api/device/pair', json={'name': 'phone'})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['private_key_pem'].startswith('-----BEGIN PRIVATE KEY-----'))
        self.assertIn('BEGIN PUBLIC KEY', body['public_key_pem'])
        self.assertEqual(body['name'], 'phone')

        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True):
            listed = self.client.get('/api/device/devices')
        names = [device['id'] for device in listed.json()]
        self.assertIn(body['device_id'], names)

    def test_challenge_verify_roundtrip_issues_working_token(self):
        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True):
            pair = self.client.post('/api/device/pair', json={'name': 'test'}).json()
        token = _authenticate(self.client, pair['private_key_pem'], pair['device_id'])
        self.assertTrue(token)

        # A nonce is single-use: replaying it fails.
        nonce = self.client.post(
            '/api/device/challenge', json={'device_id': pair['device_id']}
        ).json()['nonce']
        signature = _sign(pair['private_key_pem'], nonce)
        first = self.client.post(
            '/api/device/verify',
            json={'device_id': pair['device_id'], 'nonce': nonce, 'signature_b64': signature},
        )
        self.assertEqual(first.status_code, 200)
        replay = self.client.post(
            '/api/device/verify',
            json={'device_id': pair['device_id'], 'nonce': nonce, 'signature_b64': signature},
        )
        self.assertEqual(replay.status_code, 400)

        # A wrong key cannot verify the challenge.
        nonce = self.client.post(
            '/api/device/challenge', json={'device_id': pair['device_id']}
        ).json()['nonce']
        other_private, _ = device_pairing.generate_device_keypair()
        bad = self.client.post(
            '/api/device/verify',
            json={
                'device_id': pair['device_id'],
                'nonce': nonce,
                'signature_b64': _sign(other_private, nonce),
            },
        )
        self.assertEqual(bad.status_code, 401)

    def test_revoked_device_cannot_verify(self):
        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True):
            pair = self.client.post('/api/device/pair', json={'name': 'gone'}).json()
            revoke = self.client.delete('/api/device/%d' % pair['device_id'])
        self.assertEqual(revoke.status_code, 200)
        nonce = self.client.post(
            '/api/device/challenge', json={'device_id': pair['device_id']}
        )
        self.assertEqual(nonce.status_code, 404)


class DeviceAuthEnforcementTests(unittest.TestCase):
    """Behaviour of the API guard with OFFLINE_PLATFORM_DEVICE_AUTH=1."""

    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls._enabled = mock.patch.object(config, 'DEVICE_AUTH_ENABLED', True)
        cls._enabled.start()
        cls.client = TestClient(create_app())
        cls.client.__enter__()
        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True):
            pair = cls.client.post('/api/device/pair', json={'name': 'remote'}).json()
        cls.pair = pair
        cls.token = _authenticate(cls.client, pair['private_key_pem'], pair['device_id'])

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._enabled.stop()

    def test_health_and_device_endpoints_stay_open(self):
        self.assertEqual(self.client.get('/api/health').status_code, 200)
        self.assertEqual(
            self.client.post(
                '/api/device/challenge', json={'device_id': self.pair['device_id']}
            ).status_code,
            200,
        )

    def test_remote_client_without_token_is_rejected(self):
        response = self.client.get('/api/library/courses')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['detail'], 'device authentication required')

    def test_remote_client_with_device_token_passes(self):
        response = self.client.get(
            '/api/library/courses', headers={'Authorization': 'Device %s' % self.token}
        )
        self.assertEqual(response.status_code, 200)

    def test_bogus_token_is_rejected(self):
        response = self.client.get(
            '/api/library/courses', headers={'Authorization': 'Device not-a-token'}
        )
        self.assertEqual(response.status_code, 401)

    def test_lan_client_bypasses_token(self):
        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True):
            response = self.client.get('/api/library/courses')
        self.assertEqual(response.status_code, 200)


class PairingLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_pairing_limit_is_enforced(self):
        with mock.patch.object(device_pairing, 'client_ip_is_private', return_value=True), \
                mock.patch.object(config, 'DEVICE_MAX_PAIRED', 2):
            self.assertEqual(
                self.client.post('/api/device/pair', json={'name': 'a'}).status_code, 200
            )
            self.assertEqual(
                self.client.post('/api/device/pair', json={'name': 'b'}).status_code, 200
            )
            third = self.client.post('/api/device/pair', json={'name': 'c'})
        self.assertEqual(third.status_code, 409)


if __name__ == '__main__':
    unittest.main()
