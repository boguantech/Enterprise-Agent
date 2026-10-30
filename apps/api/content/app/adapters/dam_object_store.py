"""Write a returned creation's bytes onto the object its DAM upload task owns.

The browser upload posts to a presigned form. A return from the publishing
center already holds the bytes, so it writes the same object directly and the
ordinary confirm then checks that object and lands the media row. Both paths
share that confirm, so there is no second way into the media table.

The object store is the one DAM already uses, so the endpoint, bucket and
credentials are DAM's. Content reads them from the same environment names.
"""
from __future__ import annotations

import os

import boto3
from botocore.config import Config as BotoConfig


def _env(*names: str) -> str:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def put_returned_object(storage_key: str, content: bytes, content_type: str) -> None:
    endpoint = _env("STORAGE_ENDPOINT", "OSS_INTERNAL_ENDPOINT", "OSS_ENDPOINT")
    bucket = _env("STORAGE_BUCKET_NAME", "OSS_BUCKET_NAME")
    access_key = _env("STORAGE_ACCESS_KEY_ID", "OSS_ACCESS_KEY_ID")
    secret_key = _env("STORAGE_SECRET_ACCESS_KEY", "OSS_ACCESS_KEY_SECRET")
    if not endpoint or not bucket or not access_key or not secret_key:
        raise RuntimeError("STORAGE_PROVIDER_UNAVAILABLE")
    if "://" not in endpoint:
        endpoint = f"https://{endpoint}"
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=_env("STORAGE_REGION") or "us-east-1",
        config=BotoConfig(
            signature_version="s3v4",
            s3={"addressing_style": _env("STORAGE_ADDRESSING_STYLE") or "path"},
        ),
    )
    client.put_object(
        Bucket=bucket,
        Key=storage_key,
        Body=content,
        ContentType=content_type or "application/octet-stream",
    )
