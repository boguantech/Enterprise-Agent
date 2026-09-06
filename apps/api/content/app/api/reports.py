import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.report_service import ReportService
from app.application.account_context_service import enforce_request_workspace_id
from app.database import get_db
from app.schemas.reports import PredictionVsActualReportResponse

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/prediction-vs-actual", response_model=PredictionVsActualReportResponse)
async def get_prediction_vs_actual_report(
    request: Request,
    workspace_id: uuid.UUID = Query(...),
    start_date: date = Query(...),
    end_date: date = Query(...),
    platform: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    selected_workspace_id = await enforce_request_workspace_id(db, request, workspace_id)
    if selected_workspace_id is None:
        selected_workspace_id = workspace_id
    svc = ReportService(db)
    return await svc.generate_weekly_report(
        workspace_id=selected_workspace_id,
        start_date=start_date,
        end_date=end_date,
        platform=platform,
    )
