#!/usr/bin/env python3
"""Re-encrypt channel/provider secrets with the currently configured key.

`app/application/channel_secrets.py` derives its Fernet key from
`CONTENT_CHANNEL_ENCRYPTION_KEY`, falling back to `SECRET_KEY`. That fallback is
the problem this script exists for: `SECRET_KEY` signs session cookies, so
rotating it for security reasons silently makes every stored provider credential
undecryptable, and the failure appears far away — a 500 from
`GET /api/v1/admin/providers` via `ChannelSecretError("channel endpoint is
unavailable")`, with nothing naming the key.

Run this ONCE, between rotating the key and restarting, passing the key the data
was encrypted with:

    docker compose exec -e OLD_KEY=<previous-key> content-api \\
        python /app/scripts/rotate-channel-encryption.py

or from the host with the same environment variables. Afterwards
`CONTENT_CHANNEL_ENCRYPTION_KEY` should be set to a dedicated value so that the
next `SECRET_KEY` rotation does not touch this data at all.

Rows whose values are not `enc:v1:` envelopes (legacy plaintext) are left alone:
they are already readable and will be enveloped on their next write.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import sys

from cryptography.fernet import Fernet, InvalidToken
import asyncpg

ENCRYPTED_PREFIX = "enc:v1:"
TABLE = "public.media_provider_configs"


def _fernet(material: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(material.encode("utf-8")).digest()))


def _current_material() -> str:
    return (
        (os.environ.get("CONTENT_CHANNEL_ENCRYPTION_KEY") or "").strip()
        or (os.environ.get("SECRET_KEY") or "").strip()
    )


async def main() -> int:
    old_key = (os.environ.get("OLD_KEY") or "").strip()
    if not old_key:
        print("OLD_KEY is required: the key the data was encrypted with", file=sys.stderr)
        return 2
    new_material = _current_material()
    if not new_material:
        print("neither CONTENT_CHANNEL_ENCRYPTION_KEY nor SECRET_KEY is set", file=sys.stderr)
        return 2

    old_fernet = _fernet(old_key)
    new_fernet = _fernet(new_material)

    url = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url)
    try:
        rows = await conn.fetch(f"select id, credentials from {TABLE}")
        rewritten = 0
        skipped = 0
        for row in rows:
            credentials = row["credentials"]
            if isinstance(credentials, str):
                import json

                credentials = json.loads(credentials)
            if not isinstance(credentials, dict):
                continue
            changed = False
            updated = {}
            for key, value in credentials.items():
                text = str(value or "")
                if not text.startswith(ENCRYPTED_PREFIX):
                    updated[key] = value
                    continue
                token = text[len(ENCRYPTED_PREFIX) :]
                try:
                    plain = old_fernet.decrypt(token.encode("ascii")).decode("utf-8")
                except (InvalidToken, UnicodeError, ValueError):
                    # Already under the new key, or under a third key we were
                    # not given. Leave it; report so the operator knows.
                    skipped += 1
                    updated[key] = value
                    continue
                re_token = new_fernet.encrypt(plain.encode("utf-8")).decode("ascii")
                updated[key] = f"{ENCRYPTED_PREFIX}{re_token}"
                changed = True
            if changed:
                import json

                await conn.execute(
                    f"update {TABLE} set credentials = $1::jsonb where id = $2",
                    json.dumps(updated),
                    row["id"],
                )
                rewritten += 1
        print(f"re-encrypted {rewritten} row(s); {skipped} value(s) were not under OLD_KEY")
        return 0
    finally:
        await conn.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
