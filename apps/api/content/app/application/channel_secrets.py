"""At-rest protection for channel endpoints.

Publishing channels predate the acceptance replay work and may contain legacy
plaintext values. New writes use an explicit versioned Fernet envelope while
reads retain legacy compatibility until a channel is intentionally updated.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings


ENCRYPTED_PREFIX = "enc:v1:"


class ChannelSecretError(ValueError):
    """Raised when a channel endpoint cannot be safely decrypted."""


def _fernet() -> Fernet:
    material = (
        str(getattr(settings, "CONTENT_CHANNEL_ENCRYPTION_KEY", "") or "").strip()
        or str(getattr(settings, "SECRET_KEY", "") or "").strip()
    )
    if not material:
        raise ChannelSecretError("channel endpoint encryption is not configured")
    key = base64.urlsafe_b64encode(hashlib.sha256(material.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_channel_endpoint(value: str | None) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.startswith(ENCRYPTED_PREFIX):
        return text
    token = _fernet().encrypt(text.encode("utf-8")).decode("ascii")
    return f"{ENCRYPTED_PREFIX}{token}"


def decrypt_channel_endpoint(value: str | None) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if not text.startswith(ENCRYPTED_PREFIX):
        return text
    token = text[len(ENCRYPTED_PREFIX) :]
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8").strip()
    except (InvalidToken, UnicodeError, ValueError) as exc:
        raise ChannelSecretError("channel endpoint is unavailable") from exc


def channel_endpoint_configured(value: str | None) -> bool:
    try:
        return bool(decrypt_channel_endpoint(value))
    except ChannelSecretError:
        return False


def encrypt_secret(value: str | None) -> str | None:
    """Encrypt a provider secret using the existing versioned envelope."""
    return encrypt_channel_endpoint(value)


def decrypt_secret(value: str | None) -> str:
    """Decrypt a provider secret while retaining legacy plaintext compatibility."""
    return decrypt_channel_endpoint(value)


def encrypt_secret_map(values: dict[str, object] | None) -> dict[str, str]:
    return {
        str(key): encrypted
        for key, value in (values or {}).items()
        if (encrypted := encrypt_secret(str(value or "")))
    }


def decrypt_secret_map(values: dict[str, object] | None) -> dict[str, str]:
    return {
        str(key): decrypt_secret(str(value or ""))
        for key, value in (values or {}).items()
        if str(value or "").strip()
    }
