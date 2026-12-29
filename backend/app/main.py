"""FastAPI 应用入口。"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app import PROJECT_NAME, __version__
from app.api.errors import register_exception_handlers
from app.api.v1.system import router
from app.config.algorithm import load_algorithm_config
from app.config.settings import Settings
from app.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """创建应用，启动时校验配置；开发环境允许明确列出的前端来源。"""
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level)
        application.state.algorithm_config = load_algorithm_config(settings.algorithm_path)
        logger.info("Application started (%s)", settings.environment)
        try:
            yield
        finally:
            logger.info("Application stopped")

    application = FastAPI(title=PROJECT_NAME, version=__version__, lifespan=lifespan)
    application.state.settings = settings
    register_exception_handlers(application)
    application.include_router(router, prefix="/api/v1")
    if settings.environment == "development":
        application.add_middleware(
            CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["GET"]
        )
    return application


app = create_app()
