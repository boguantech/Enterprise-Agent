from pydantic import BaseModel


class PublicCapabilityItem(BaseModel):
    capability: str
    label: str
    icon: str
    description: str
    enabled: bool


class CapabilityStatusResponse(BaseModel):
    capabilities: list[PublicCapabilityItem]
