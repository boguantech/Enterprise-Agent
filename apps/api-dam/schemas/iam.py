from datetime import datetime
from pydantic import BaseModel, EmailStr
import uuid
class CreateActorRequest(BaseModel):
    contract_version: str = 'dam-content.v1'
    origin_domain: str = 'content'
    content_user_id: uuid.UUID
    email: EmailStr
    display_name: str | None = None
    workspace_id: uuid.UUID
    content_role: str = 'content_user'
class UpdateActorRequest(BaseModel):
    email: EmailStr | None = None
    display_name: str | None = None
    content_role: str | None = None
class CreateActorResponse(BaseModel):
    data: dict
    meta: dict


class ActorInfo(BaseModel):
    actor_id: uuid.UUID
    workspace_id: uuid.UUID | None = None
    display_name: str
    email: EmailStr
    dam_role: str
    enabled: bool
    created_at: datetime
    updated_at: datetime


class ActorInfoResponse(BaseModel):
    data: ActorInfo
    meta: dict
