"""Cognito verify_token kiểm bằng cặp khóa RS256 tự tạo + mock JWKS (không gọi AWS thật)."""

import time

import pytest
from jose import jwk, jwt
from jose.exceptions import JWTError

POOL_ID = "us-east-1_test123"
CLIENT_ID = "test-client-id"
REGION = "us-east-1"
KID = "test-kid-1"

# Cặp RSA cố định cho test (2048-bit).
_PRIVATE_KEY = None


def _get_keypair():
    global _PRIVATE_KEY
    if _PRIVATE_KEY is None:
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        _PRIVATE_KEY = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()
    return _PRIVATE_KEY


def _jwks():
    public = jwk.construct(_get_keypair(), "RS256").public_key().to_dict()
    public["kid"] = KID
    public["use"] = "sig"
    return {"keys": [public]}


def _make_token(claims: dict) -> str:
    return jwt.encode(claims, _get_keypair(), algorithm="RS256", headers={"kid": KID})


@pytest.fixture
def cognito_env(monkeypatch):
    from app.core.config import settings
    from app.auth import cognito

    monkeypatch.setattr(settings, "cognito_user_pool_id", POOL_ID)
    monkeypatch.setattr(settings, "cognito_client_id", CLIENT_ID)
    monkeypatch.setattr(settings, "aws_region", REGION)

    # Nạp sẵn JWKS cache để không gọi network.
    cognito._JWKS_CACHE["keys_by_kid"] = {KID: _jwks()["keys"][0]}
    cognito._JWKS_CACHE["fetched_at"] = time.time()

    yield cognito

    cognito._JWKS_CACHE["keys_by_kid"] = {}
    cognito._JWKS_CACHE["fetched_at"] = 0.0


def _base_claims():
    now = int(time.time())
    return {
        "sub": "cognito-user-uuid",
        "token_use": "access",
        "client_id": CLIENT_ID,
        "iss": f"https://cognito-idp.{REGION}.amazonaws.com/{POOL_ID}",
        "exp": now + 3600,
        "iat": now,
        "username": "alice",
    }


def test_valid_token(cognito_env):
    token = _make_token(_base_claims())
    claims = cognito_env.verify_token(token)
    assert claims["sub"] == "cognito-user-uuid"


def test_rejects_wrong_client_id(cognito_env):
    c = _base_claims()
    c["client_id"] = "attacker-client"
    with pytest.raises(JWTError):
        cognito_env.verify_token(_make_token(c))


def test_rejects_id_token(cognito_env):
    c = _base_claims()
    c["token_use"] = "id"
    with pytest.raises(JWTError):
        cognito_env.verify_token(_make_token(c))


def test_rejects_expired_token(cognito_env):
    c = _base_claims()
    c["exp"] = int(time.time()) - 10
    with pytest.raises(JWTError):
        cognito_env.verify_token(_make_token(c))
