from pydantic import BaseModel, Field


class TTSSynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    voice_id: str | None = None


class TTSSynthesizeResponse(BaseModel):
    audio_url: str
