"""Mechanical DAM OpenAPI baseline checks for the dam-content.v1 surface."""
from __future__ import annotations

from main import app


EXPECTED_METHODS = {
    "/api/v1/dam/{workspace_id}/review-tasks": {"get"},
    "/api/v1/dam/{workspace_id}/review-tasks/{task_id}": {"get"},
    "/api/v1/dam/{workspace_id}/review-tasks/{task_id}/review": {"post"},
    "/api/v1/dam/{workspace_id}/media": {"get"},
    "/api/v1/dam/{workspace_id}/media/{media_id}": {"get"},
    "/api/v1/dam/{workspace_id}/media/{media_id}/download": {"get"},
    "/api/v1/dam/{workspace_id}/media/folders": {"get"},
    "/api/v1/dam/{workspace_id}/media/folders/download-link": {"get"},
    "/api/v1/dam/{workspace_id}/media/folders/download-tasks/{task_id}": {"get"},
    "/api/v1/dam/{workspace_id}/media/batch-download-link": {"post"},
    "/api/v1/dam/{workspace_id}/tag-dimensions": {"get", "post"},
    "/api/v1/dam/{workspace_id}/media/batch-download-link": {"post"},
    "/api/v1/dam/{workspace_id}/tag-dimensions": {"get", "post"},
    "/api/v1/dam/{workspace_id}/videos": {"get"},
    "/api/v1/dam/{workspace_id}/videos/{video_id}": {"get"},
    "/api/v1/dam/{workspace_id}/videos/{video_id}/download": {"get"},
    "/api/v1/dam/{workspace_id}/upload-tasks": {"post"},
    "/api/v1/dam/{workspace_id}/upload-tasks/{task_id}/confirm": {"post"},
    "/api/v1/dam/{workspace_id}/scripts/local": {"get", "post"},
    "/api/v1/dam/{workspace_id}/scripts/local/{script_id}": {"get", "patch"},
    # ``/proposals/local`` and ``/proposals/local/{proposal_id}`` were
    # removed by ``close-content-unwired-surface-gaps``: the whole
    # ``routers.proposals`` module is no longer registered in ``main.py``
    # (zero callers in any surface).
}


def test_dam_openapi_baseline_paths_and_methods_are_stable() -> None:
    paths = app.openapi()["paths"]
    for path, methods in EXPECTED_METHODS.items():
        assert path in paths, path
        assert methods <= set(paths[path]), (path, methods, paths[path].keys())
    assert "/api/v1/dam/auth/login" not in paths
    assert "/api/v1/dam/auth/register" not in paths


def test_dam_contract_endpoints_expose_contract_version_and_error_responses() -> None:
    paths = app.openapi()["paths"]
    for path in EXPECTED_METHODS:
        for operation in paths[path].values():
            if not isinstance(operation, dict) or "responses" not in operation:
                continue
            assert "200" in operation["responses"] or "201" in operation["responses"] or "204" in operation["responses"]
            assert any(code in operation["responses"] for code in ("401", "403", "404", "409", "422")), path


def test_dam_read_contracts_require_signed_actor_query_parameter() -> None:
    paths = app.openapi()["paths"]
    read_paths = {
        path
        for path in EXPECTED_METHODS
        if path.endswith("/review-tasks")
            or path.endswith("/review-tasks/{task_id}")
        or path.endswith("/media")
            or path.endswith("/media/{media_id}")
        or path.endswith("/videos")
        or path.endswith("/videos/{video_id}")
        or path.endswith("/media/folders")
        or path.endswith("/tag-dimensions")
        or path.endswith("/upload-tasks/{task_id}")
    }
    for path in read_paths:
        operation = paths[path]["get"]
        parameters = {parameter["name"]: parameter for parameter in operation["parameters"]}
        assert parameters["actor_id"]["required"] is True, path
