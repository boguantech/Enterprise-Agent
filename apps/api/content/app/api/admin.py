from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep, get_db, require_admin_user, require_global_admin_user
from app.application import admin_service
from app.schemas.admin import (
    AccountCreateRequest,
    AccountResetPasswordRequest,
    AccountResponse,
    AccountUpdateRequest,
    CapabilityPresetCreate,
    CapabilityPresetResponse,
    CapabilityPresetUpdate,
    ContentAuditRecordResponse,
    ProviderConfigAdminCreate,
    ProviderConfigAdminResponse,
    ProviderConfigAdminUpdate,
    QuotaPolicyCreate,
    QuotaPolicyResponse,
    QuotaPolicyUpdate,
    UsageEventResponse,
)
from app.schemas.common import PaginatedResponse
from app.schemas.workspace import DomainGrantResponse, DomainGrantUpdate
from app.schemas.provider_access import (
    ProviderAuthorizationCreate,
    ProviderAuthorizationResponse,
    ProviderAuthorizationRevoke,
)
from app.schemas.reports import ContentMetricsDiagnosticResponse
from app.models.publishing_job import PublishingJob

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get(
    "/provider-authorizations",
    response_model=list[ProviderAuthorizationResponse],
)
async def list_provider_authorizations(
    provider_kind: str | None = None,
    provider_config_id: uuid.UUID | None = None,
    workspace_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    return await admin_service.list_provider_authorizations(
        db,
        provider_kind=provider_kind,
        provider_config_id=provider_config_id,
        workspace_id=workspace_id,
    )


@router.post(
    "/provider-authorizations",
    response_model=ProviderAuthorizationResponse,
    status_code=201,
)
async def create_provider_authorization(
    data: ProviderAuthorizationCreate,
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_global_admin_user),
):
    return await admin_service.create_provider_authorization(db, data, admin)


@router.post(
    "/provider-authorizations/{authorization_id}/revoke",
    response_model=ProviderAuthorizationResponse,
)
async def revoke_provider_authorization(
    authorization_id: uuid.UUID,
    data: ProviderAuthorizationRevoke,
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_global_admin_user),
):
    return await admin_service.revoke_provider_authorization(
        db, authorization_id, data, admin
    )


@router.get(
    "/diagnostics/content-metrics/{snapshot_id}",
    response_model=ContentMetricsDiagnosticResponse,
)
async def get_content_metrics_diagnostic(
    snapshot_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _actor=Depends(require_global_admin_user),
):
    jobs = (await db.execute(select(PublishingJob))).scalars().all()
    for job in jobs:
        actual_metrics = dict((job.remote_refs or {}).get("actual_metrics") or {})
        manual_snapshot = actual_metrics.get("manual_snapshot")
        if not isinstance(manual_snapshot, dict) or str(manual_snapshot.get("snapshot_id")) != str(snapshot_id):
            continue
        performance = actual_metrics.get("content_performance")
        performance = performance if isinstance(performance, dict) else {}
        context = performance.get("engagement_rate_context")
        context = context if isinstance(context, dict) else {}
        raw_fields = context.get("raw_platform_fields")
        raw_fields = raw_fields if isinstance(raw_fields, dict) else {}
        return ContentMetricsDiagnosticResponse(
            snapshot_id=snapshot_id,
            workspace_id=job.workspace_id,
            publishing_job_id=job.id,
            prediction_snapshot_id=uuid.UUID(str(actual_metrics["prediction_snapshot_id"])),
            platform=str(actual_metrics["platform_key"]),
            content_type=str(actual_metrics["content_type_key"]),
            snapshot_at=manual_snapshot["snapshot_at"],
            matures_at=actual_metrics["matures_at"],
            source=str(actual_metrics["source"]),
            currency=str(actual_metrics["currency"]),
            timezone=str(actual_metrics["timezone"]),
            exchange_rate_to_cny=float(actual_metrics["exchange_rate_to_cny"]),
            attribution_window_days=int(actual_metrics["attribution_window_days"]),
            revenue_attribution=str(actual_metrics["revenue_attribution"]),
            content_engagement_rate=performance.get("content_engagement_rate"),
            engagement_rate_context=context,
            raw_platform_fields=raw_fields,
        )
    raise HTTPException(status_code=404, detail="Content metrics snapshot not found")


@router.post("/accounts", response_model=AccountResponse, status_code=201)
async def create_account(data: AccountCreateRequest, db: AsyncSession = Depends(get_db), actor=Depends(require_admin_user)):
    return await admin_service.create_account(db, data, actor)


@router.get("/accounts", response_model=list[AccountResponse])
async def list_accounts(db: AsyncSession = Depends(get_db), actor=Depends(require_admin_user)):
    return await admin_service.list_accounts(db, actor)


@router.patch("/accounts/{account_id}", response_model=AccountResponse)
async def update_account(
    account_id: uuid.UUID,
    data: AccountUpdateRequest,
    db: AsyncSession = Depends(get_db),
    actor=Depends(require_admin_user),
):
    return await admin_service.update_account(db, account_id, data, actor)


@router.post("/accounts/{account_id}/reset-password", response_model=AccountResponse)
async def reset_account_password(
    account_id: uuid.UUID,
    data: AccountResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    actor=Depends(require_admin_user),
):
    return await admin_service.reset_account_password(db, account_id, data, actor)


@router.delete("/accounts/{account_id}", response_model=AccountResponse)
async def deactivate_account(
    account_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    actor=Depends(require_admin_user),
):
    return await admin_service.deactivate_account(db, account_id, actor)


@router.get(
    "/workspaces/{workspace_id}/domain-grants",
    response_model=list[DomainGrantResponse],
)
async def list_domain_grants(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    return await admin_service.list_domain_grants(db, workspace_id)


@router.put(
    "/workspaces/{workspace_id}/domain-grants/{domain}",
    response_model=DomainGrantResponse,
)
async def set_domain_grant(
    workspace_id: uuid.UUID,
    domain: Literal["content", "dam"],
    data: DomainGrantUpdate,
    db: AsyncSession = Depends(get_db),
    actor=Depends(require_global_admin_user),
):
    """Sell or withdraw one domain for a Workspace.

    Required for the DOMAIN-05 contract: a Workspace that does not sell a domain
    must fail closed for every account in it, including its administrator -- but
    before this route existed there was no product path to change the switch, so
    the boundary could not be exercised or recovered.
    """
    return await admin_service.set_domain_grant(
        db,
        workspace_id=workspace_id,
        domain=domain,
        enabled=data.enabled,
        role_overrides=data.role_overrides,
        actor=actor,
    )


@router.post("/providers", response_model=ProviderConfigAdminResponse, status_code=201)
async def create_provider(data: ProviderConfigAdminCreate, db: AsyncSession = Depends(get_db), _admin=Depends(require_global_admin_user)):
    return await admin_service.create_provider_config(db, data)


@router.get("/providers", response_model=list[ProviderConfigAdminResponse])
async def list_providers(db: AsyncSession = Depends(get_db), _admin=Depends(require_global_admin_user)):
    return await admin_service.list_provider_configs(db)


@router.patch("/providers/{provider_id}", response_model=ProviderConfigAdminResponse)
async def update_provider(
    provider_id: uuid.UUID,
    data: ProviderConfigAdminUpdate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    return await admin_service.update_provider_config(db, provider_id, data)


@router.post("/capability-presets", response_model=CapabilityPresetResponse, status_code=201)
async def create_capability_preset(data: CapabilityPresetCreate, db: AsyncSession = Depends(get_db), _admin=Depends(require_global_admin_user)):
    return await admin_service.create_capability_preset(db, data)


@router.get("/capability-presets", response_model=list[CapabilityPresetResponse])
async def list_capability_presets(db: AsyncSession = Depends(get_db), _admin=Depends(require_global_admin_user)):
    return await admin_service.list_capability_presets(db)


@router.patch("/capability-presets/{preset_id}", response_model=CapabilityPresetResponse)
async def update_capability_preset(
    preset_id: uuid.UUID,
    data: CapabilityPresetUpdate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    return await admin_service.update_capability_preset(db, preset_id, data)


@router.post("/quotas", response_model=QuotaPolicyResponse, status_code=201)
async def create_quota_policy(data: QuotaPolicyCreate, db: AsyncSession = Depends(get_db), _admin=Depends(require_global_admin_user)):
    return await admin_service.create_quota_policy(db, data)


@router.get("/quotas", response_model=list[QuotaPolicyResponse])
async def list_quota_policies(db: AsyncSession = Depends(get_db), _admin=Depends(require_global_admin_user)):
    return await admin_service.list_quota_policies(db)


@router.patch("/quotas/{policy_id}", response_model=QuotaPolicyResponse)
async def update_quota_policy(
    policy_id: uuid.UUID,
    data: QuotaPolicyUpdate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    return await admin_service.update_quota_policy(db, policy_id, data)


@router.get("/usage", response_model=PaginatedResponse[UsageEventResponse])
async def list_usage(
    pagination: PaginationDep,
    account_id: uuid.UUID | None = Query(None),
    workspace_id: uuid.UUID | None = Query(None),
    capability: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    items, total = await admin_service.list_usage_events(
        db, account_id=account_id, workspace_id=workspace_id, capability=capability, **pagination
    )
    return PaginatedResponse(items=items, total=total, **pagination)


@router.get("/content-audit", response_model=PaginatedResponse[ContentAuditRecordResponse])
async def list_content_audit(
    pagination: PaginationDep,
    account_id: uuid.UUID | None = Query(None),
    workspace_id: uuid.UUID | None = Query(None),
    capability: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_global_admin_user),
):
    items, total = await admin_service.list_content_audit_records(
        db, account_id=account_id, workspace_id=workspace_id, capability=capability, **pagination
    )
    return PaginatedResponse(items=items, total=total, **pagination)
