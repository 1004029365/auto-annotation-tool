"""健康检查和系统探测的公开数据。"""

from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class SystemInfo(BaseModel):
    project_name: str
    project_version: str
    python_version: str
    opencv_version: str
    numpy_version: str
    sift_available: bool
    environment: str
