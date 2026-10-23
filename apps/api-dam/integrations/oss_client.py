"""Provider-neutral S3-compatible object storage adapter."""
from __future__ import annotations

import logging
import os
from urllib.parse import quote

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import ClientError

from config import settings
from integrations.contract import redact_log_value

logger = logging.getLogger(__name__)


class StorageProviderError(RuntimeError):
    """Retryable object storage boundary failure."""


def _provider_error(exc: Exception) -> StorageProviderError:
    logger.error(
        "storage provider failure error_type=%s",
        type(exc).__name__,
    )
    return StorageProviderError("STORAGE_PROVIDER_RETRYABLE")


def _enabled() -> bool:
    return settings.STORAGE_BACKEND.strip().lower() in {"s3", "oss"}


def _setting(primary: str, legacy: str = "") -> str:
    return (getattr(settings, primary, "") or (getattr(settings, legacy, "") if legacy else "") or "").strip()


def _endpoint(public: bool = False) -> str:
    value = _setting("STORAGE_PUBLIC_ENDPOINT" if public else "STORAGE_ENDPOINT")
    if not value:
        value = _setting("OSS_PUBLIC_ENDPOINT" if public else "OSS_INTERNAL_ENDPOINT", "OSS_ENDPOINT")
    if not value:
        return ""
    return value if "://" in value else f"https://{value}"


def _bucket_name() -> str:
    return _setting("STORAGE_BUCKET_NAME", "OSS_BUCKET_NAME")


def _client(public: bool = False):
    endpoint = _endpoint(public)
    access_key = _setting("STORAGE_ACCESS_KEY_ID", "OSS_ACCESS_KEY_ID")
    secret_key = _setting("STORAGE_SECRET_ACCESS_KEY", "OSS_ACCESS_KEY_SECRET")
    if not _enabled() or not endpoint or not _bucket_name() or not access_key or not secret_key:
        raise RuntimeError("STORAGE_PROVIDER_UNAVAILABLE")
    return boto3.client(
        "s3", endpoint_url=endpoint, aws_access_key_id=access_key,
        aws_secret_access_key=secret_key, region_name=getattr(settings, "STORAGE_REGION", "us-east-1"),
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": getattr(settings, "STORAGE_ADDRESSING_STYLE", "path")}),
    )


def get_oss_presign_post(storage_key: str, expire_seconds: int = 300, max_size_mb: int = 500) -> dict:
    try:
        # The browser must receive a host-reachable URL; server-side HEAD/read
        # operations use the internal Compose endpoint separately.
        result = _client(public=True).generate_presigned_post(
            Bucket=_bucket_name(), Key=storage_key,
            Conditions=[["content-length-range", 0, max_size_mb * 1024 * 1024], ["eq", "$key", storage_key]],
            ExpiresIn=expire_seconds,
        )
        return {"upload_url": result["url"], "fields": result["fields"]}
    except Exception as exc:
        raise _provider_error(exc) from exc


def head_object(storage_key: str) -> dict | None:
    if not _enabled():
        return None
    try:
        meta = _client().head_object(Bucket=_bucket_name(), Key=storage_key)
        etag = str(meta.get("ETag", "")).strip('"')
        # Preserve the provider's observed object identity. An ETag is opaque;
        # it is not a locally computed digest of either the path or the bytes.
        return {"content_length": meta.get("ContentLength", 0), "content_type": meta.get("ContentType", ""), "etag": etag, "checksum": f"etag:{etag}" if etag else ""}
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
            return None
        raise _provider_error(exc) from exc
    except Exception as exc:
        raise _provider_error(exc) from exc


def put_object_bytes(storage_key: str, content: bytes, content_type: str) -> dict:
    if not _enabled():
        raise RuntimeError("STORAGE_PROVIDER_UNAVAILABLE")
    try:
        result = _client().put_object(Bucket=_bucket_name(), Key=storage_key, Body=content, ContentType=content_type)
    except Exception as exc:
        raise _provider_error(exc) from exc
    etag = str(result.get("ETag", "")).strip('"')
    return {"content_length": len(content), "content_type": content_type, "etag": etag, "checksum": f"etag:{etag}" if etag else ""}


def get_preview_url(storage_key: str, expire_seconds: int = 3600, process: str | None = None) -> str | None:
    try:
        if not _enabled():
            return None
        if process:
            logger.info("provider-neutral storage does not guarantee media processing; serving original object")
        return _client(public=True).generate_presigned_url("get_object", Params={"Bucket": _bucket_name(), "Key": storage_key}, ExpiresIn=expire_seconds)
    except Exception as exc:
        raise _provider_error(exc) from exc


def get_download_url(
    storage_key: str,
    filename: str,
    expire_seconds: int = 3600,
    *,
    public: bool = True,
) -> str | None:
    """Presign a download against the audience that will fetch it.

    SigV4 signs the Host header, so a URL presigned for the browser endpoint
    cannot be re-pointed at the container-internal endpoint. Callers that
    fetch server-side (Content's short-lived-access consumers) must ask for
    ``public=False`` so the signature matches the endpoint they can reach.
    """
    try:
        if not _enabled():
            return None
        encoded = quote(filename, safe="")
        return _client(public=public).generate_presigned_url("get_object", Params={"Bucket": _bucket_name(), "Key": storage_key, "ResponseContentDisposition": f'attachment; filename="{encoded}"; filename*=UTF-8\'\'{encoded}'}, ExpiresIn=expire_seconds)
    except Exception as exc:
        raise _provider_error(exc) from exc


def get_video_snapshot_url(storage_key: str, expire_seconds: int = 3600, timestamp_ms: int = 1000, width: int = 800) -> str | None:
    return None


def get_video_snapshot_urls(storage_key: str, expire_seconds: int = 3600) -> list[str]:
    return []


def delete_file(storage_key: str) -> None:
    if not _enabled():
        return
    try:
        _client().delete_object(Bucket=_bucket_name(), Key=storage_key)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
            return
        raise _provider_error(exc) from exc
    except Exception as exc:
        raise _provider_error(exc) from exc


def open_file_stream(storage_key: str):
    try:
        if not _enabled():
            raise RuntimeError("STORAGE_PROVIDER_UNAVAILABLE")
        return _client().get_object(Bucket=_bucket_name(), Key=storage_key)["Body"]
    except Exception as exc:
        raise _provider_error(exc) from exc


def multipart_upload_file(file_path: str, storage_key: str, part_size: int = 8 * 1024 * 1024, progress_callback=None) -> dict | None:
    if not _enabled():
        return None
    try:
        client = _client()
        upload_id = client.create_multipart_upload(Bucket=_bucket_name(), Key=storage_key)["UploadId"]
    except Exception as exc:
        raise _provider_error(exc) from exc
    parts, uploaded_bytes, total_size = [], 0, os.path.getsize(file_path)
    try:
        with open(file_path, "rb") as fp:
            part_number = 1
            while chunk := fp.read(part_size):
                result = client.upload_part(Bucket=_bucket_name(), Key=storage_key, UploadId=upload_id, PartNumber=part_number, Body=chunk)
                parts.append({"PartNumber": part_number, "ETag": result["ETag"]})
                uploaded_bytes += len(chunk)
                if progress_callback:
                    progress_callback(uploaded_bytes, total_size)
                part_number += 1
        completed = client.complete_multipart_upload(Bucket=_bucket_name(), Key=storage_key, UploadId=upload_id, MultipartUpload={"Parts": parts})
        return {
            "storage_key": storage_key,
            "etag": str(completed.get("ETag", "")).strip('"'),
            "size": total_size,
        }
    except Exception as exc:
        try:
            client.abort_multipart_upload(Bucket=_bucket_name(), Key=storage_key, UploadId=upload_id)
        except Exception:
            logger.warning("abort_multipart_upload failed object_ref=%s", redact_log_value(storage_key))
        raise _provider_error(exc) from exc
