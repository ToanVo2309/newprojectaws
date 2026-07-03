"""Verify JWT của Amazon Cognito (verify-only).

Backend không làm trung gian login — frontend đăng nhập trực tiếp với Cognito
rồi gửi access token qua header. Ở đây ta chỉ xác thực token đó:
- tải JWKS (public keys) từ Cognito, cache theo `kid`
- verify chữ ký RS256
- kiểm issuer, token_use, client_id, exp

Dùng python-jose (đã có sẵn) — không cần thêm dependency.
"""

import time

import requests
from jose import jwt
from jose.exceptions import JWTError
from jose.utils import base64url_decode  # noqa: F401  (đảm bảo backend crypto sẵn sàng)

from app.core.config import settings


class CognitoError(Exception):
    """Lỗi cấu hình hoặc xác thực Cognito."""


_JWKS_CACHE: dict = {"keys_by_kid": {}, "fetched_at": 0.0}
_JWKS_TTL = 3600  # cache 1 giờ


def _issuer() -> str:
    if not settings.cognito_user_pool_id:
        raise CognitoError("COGNITO_USER_POOL_ID is required when AUTH_PROVIDER=cognito")
    return (
        f"https://cognito-idp.{settings.aws_region}.amazonaws.com/"
        f"{settings.cognito_user_pool_id}"
    )


def _get_signing_key(kid: str) -> dict:
    """Trả JWK khớp kid, tải lại JWKS nếu cache miss hoặc hết hạn."""
    now = time.time()
    cache = _JWKS_CACHE
    if kid in cache["keys_by_kid"] and (now - cache["fetched_at"]) < _JWKS_TTL:
        return cache["keys_by_kid"][kid]

    resp = requests.get(f"{_issuer()}/.well-known/jwks.json", timeout=10)
    resp.raise_for_status()
    keys_by_kid = {key["kid"]: key for key in resp.json()["keys"]}
    cache["keys_by_kid"] = keys_by_kid
    cache["fetched_at"] = now

    if kid not in keys_by_kid:
        raise CognitoError("Signing key not found for token kid")
    return keys_by_kid[kid]


def verify_token(token: str) -> dict:
    """Verify Cognito access token, trả claims. Ném JWTError/CognitoError nếu không hợp lệ."""
    try:
        headers = jwt.get_unverified_headers(token)
    except JWTError as exc:
        raise JWTError(f"Malformed token: {exc}")

    kid = headers.get("kid")
    if not kid:
        raise JWTError("Token missing kid")

    key = _get_signing_key(kid)

    # Access token của Cognito có aud nằm trong claim client_id, không phải aud.
    claims = jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        issuer=_issuer(),
        options={"verify_aud": False},
    )

    if claims.get("token_use") != "access":
        raise JWTError("Not an access token")

    if settings.cognito_client_id and claims.get("client_id") != settings.cognito_client_id:
        raise JWTError("Token client_id mismatch")

    return claims
