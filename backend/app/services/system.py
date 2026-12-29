"""运行时能力探测，供 API 和 CLI 共用。"""

import logging
from platform import python_version

import cv2
import numpy as np

from app import PROJECT_NAME, __version__
from app.schemas.system import SystemInfo

logger = logging.getLogger(__name__)


def is_sift_available() -> bool:
    """实际创建 SIFT 对象；OpenCV 不支持时记录原因。"""
    try:
        return cv2.SIFT_create() is not None
    except (AttributeError, cv2.error) as error:
        logger.warning("SIFT creation failed: %s", error)
        return False


def get_system_info(environment: str) -> SystemInfo:
    return SystemInfo(
        project_name=PROJECT_NAME,
        project_version=__version__,
        python_version=python_version(),
        opencv_version=cv2.__version__,
        numpy_version=np.__version__,
        sift_available=is_sift_available(),
        environment=environment,
    )
