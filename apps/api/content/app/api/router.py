from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.workspaces import router as workspaces_router
from app.api.offers import router as offers_router
from app.api.knowledge import router as knowledge_router
from app.api.assets import router as assets_router
from app.api.topic_plans import router as topic_plans_router
from app.api.ai import router as ai_router
from app.api.strategy_units import router as strategy_units_router
from app.api.strategy_unit_links import router as strategy_unit_links_router
from app.api.setting import router as setting_router, workspace_prediction_router
from app.api.capabilities import router as capabilities_router
from app.api.admin import router as admin_router
from app.api.apps import router as apps_router
from app.api.brandkits import router as brandkits_router
from app.api.creations import router as creations_router
from app.api.feedback import router as feedback_router
from app.api.media_providers import router as media_providers_router
from app.api.videos import (
    creations_videos_router,
    videos_router,
)
from app.api.image_generation import (
    creations_cover_router,
    jobs_router as image_jobs_router,
    templates_router as image_templates_router,
)
from app.api.coverage import router_su as coverage_su_router, router_offer as coverage_offer_router, router_batch as coverage_batch_router
from app.api.feishu_bot import router as feishu_bot_router
from app.api.publish import publishing_jobs_router, router as publish_router
from app.api.platform_accounts import router as platform_accounts_router
from app.api.publishing_executors import router as publishing_executors_router
from app.api.reports import router as reports_router
from app.api.memory import router as memory_router
from app.api.assistant import router as assistant_router
from app.api.strategy_simulations import router as strategy_simulations_router
from app.api.dam_integrations import router as dam_integrations_router
from app.api.dam_proxy import router as dam_proxy_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(workspaces_router)
api_router.include_router(coverage_batch_router)
api_router.include_router(offers_router)
api_router.include_router(knowledge_router)
api_router.include_router(assets_router)
api_router.include_router(topic_plans_router)
api_router.include_router(ai_router)
api_router.include_router(strategy_units_router)
api_router.include_router(strategy_unit_links_router)
api_router.include_router(setting_router)
api_router.include_router(workspace_prediction_router)
api_router.include_router(capabilities_router)
api_router.include_router(admin_router)
api_router.include_router(coverage_su_router)
api_router.include_router(coverage_offer_router)
api_router.include_router(apps_router)
api_router.include_router(brandkits_router)
api_router.include_router(creations_router)
api_router.include_router(feedback_router)
api_router.include_router(media_providers_router)
api_router.include_router(creations_videos_router)
api_router.include_router(videos_router)
api_router.include_router(image_templates_router)
api_router.include_router(image_jobs_router)
api_router.include_router(creations_cover_router)
api_router.include_router(feishu_bot_router)
api_router.include_router(publish_router)
api_router.include_router(publishing_jobs_router)
api_router.include_router(platform_accounts_router)
api_router.include_router(publishing_executors_router)
api_router.include_router(reports_router)
api_router.include_router(memory_router)
# ``/tts/synthesize`` is deliberately NOT registered: the route had no caller in
# any surface (acceptance ``ORPHAN-03``, ``close-content-unwired-surface-gaps``)
# while ``/brandkits/{kit_id}/voice-suggestion-jobs`` is the voice capability the
# product UI actually consumes. The application-layer function in
# ``app/api/tts.py`` stays importable (same treatment as ``content-forms`` /
# ``campaign-types``) — only the HTTP exposure is withdrawn.
api_router.include_router(assistant_router)
api_router.include_router(strategy_simulations_router)
api_router.include_router(dam_integrations_router)
api_router.include_router(dam_proxy_router)
