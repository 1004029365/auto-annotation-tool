"""基础健康检查和运行环境接口。"""

from fastapi import APIRouter, Request

from app.schemas.api import ApiError, ApiSuccess
from app.schemas.system import Health, SystemInfo
from app.services.system import get_system_info

router = APIRouter(tags=["system"], responses={500: {"model": ApiError}})


@router.get("/health")
def health() -> ApiSuccess[Health]:
    return ApiSuccess(data=Health())


@router.get("/system/info")
def system_info(request: Request) -> ApiSuccess[SystemInfo]:
    return ApiSuccess(data=get_system_info(request.app.state.settings.environment))
