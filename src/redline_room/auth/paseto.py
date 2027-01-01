"""PASETO v4.public Ed25519."""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import pyseto
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pyseto import Key

AUD = "redline-room-api"


def generate_keypair() -> tuple[str, str]:
    """Return (public_paserk, secret_paserk)."""
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_pem = priv.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    sk = Key.new(version=4, purpose="public", key=priv_pem)
    pk = Key.new(version=4, purpose="public", key=pub_pem)
    return pk.to_paserk(), sk.to_paserk()


def load_public(paserk: str) -> Any:
    return Key.from_paserk(paserk)


def load_secret(paserk: str) -> Any:
    return Key.from_paserk(paserk)


def issue_token(*, secret_paserk: str, sub: str, ttl_seconds: int, aud: str = AUD) -> str:
    sk = load_secret(secret_paserk)
    now = datetime.now(UTC)
    payload = {
        "sub": sub,
        "aud": aud,
        "iat": now.isoformat().replace("+00:00", "Z"),
        "exp": (now + timedelta(seconds=ttl_seconds)).isoformat().replace("+00:00", "Z"),
        "jti": secrets.token_urlsafe(16),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode()
    token = pyseto.encode(sk, raw)
    if isinstance(token, bytes):
        return token.decode()
    return str(token)


def verify_token(*, public_paserk: str, token: str, aud: str = AUD) -> dict[str, Any]:
    pk = load_public(public_paserk)
    decoded = pyseto.decode(pk, token)
    payload: Any = decoded.payload
    if isinstance(payload, bytes):
        payload = json.loads(payload)
    elif isinstance(payload, str):
        payload = json.loads(payload)
    if not isinstance(payload, dict):
        raise ValueError("bad payload")
    if payload.get("aud") != aud:
        raise ValueError("bad audience")
    exp = payload.get("exp")
    if exp:
        exp_s = exp.replace("Z", "+00:00") if isinstance(exp, str) else str(exp)
        if datetime.fromisoformat(exp_s) < datetime.now(UTC):
            raise ValueError("expired")
    return payload
