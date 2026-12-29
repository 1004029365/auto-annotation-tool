"""API 响应信封。"""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

Payload = TypeVar("Payload")


class ErrorDetail(BaseModel):
    code: str
    message: str


class ApiSuccess(BaseModel, Generic[Payload]):
    success: Literal[True] = True
    data: Payload
    error: None = None


class ApiError(BaseModel):
    success: Literal[False] = False
    data: None = None
    error: ErrorDetail
