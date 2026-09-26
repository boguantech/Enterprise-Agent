"""统一响应格式、分页结构。"""
import uuid
from typing import Any, Generic, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class Meta(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class DataResponse(BaseModel, Generic[T]):
    data: T
    meta: Meta = Field(default_factory=Meta)


class ListResponse(BaseModel, Generic[T]):
    data: list[T]
    total: int
    page: int
    page_size: int
    meta: Meta = Field(default_factory=Meta)


class ErrorResponse(BaseModel):
    detail: str
    meta: Meta = Field(default_factory=Meta)


def ok(data: Any) -> dict:
    return {"data": data, "meta": {"request_id": str(uuid.uuid4())}}


def paginated(data: list, total: int, page: int, page_size: int) -> dict:
    return {
        "data": data,
        "total": total,
        "page": page,
        "page_size": page_size,
        "meta": {"request_id": str(uuid.uuid4())},
    }
