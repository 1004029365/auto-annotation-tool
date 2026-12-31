"""本地图像的 SIFT 输入解码、预处理及坐标恢复。"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from app.config.algorithm import PreprocessingConfig
from app.core.geometry.types import PixelPoint

Image = NDArray[np.uint8]
ImageSize = tuple[int, int]


class ImageReadError(ValueError):
    """文件无法读取，或内容无法解码为图像。"""


class ImagePreprocessingError(ValueError):
    """图像数组或预处理参数无法被 OpenCV 处理。"""


@dataclass(frozen=True, slots=True)
class PreparedImage:
    """保存工作图和原图尺寸；尺寸顺序均为宽、高。"""

    pixels: Image
    original_size: ImageSize
    working_size: ImageSize

    def to_original(self, working_point: PixelPoint) -> PixelPoint:
        """将工作图中的浮点像素中心映射到原图坐标。"""
        return working_to_original(working_point, self.original_size, self.working_size)


def working_to_original(
    point: PixelPoint, original_size: ImageSize, working_size: ImageSize
) -> PixelPoint:
    """将工作图像素中心映射到原图；尺寸按 (宽, 高)，各轴使用实际尺寸。"""
    x, y = point
    original_width, original_height = original_size
    working_width, working_height = working_size
    return (
        (x + 0.5) * original_width / working_width - 0.5,
        (y + 0.5) * original_height / working_height - 0.5,
    )


def read_image(path: Path) -> Image:
    """按文件内容解码到 uint8 BGR (H×W×3)，使用未旋转的存储像素坐标。"""
    try:
        encoded = path.read_bytes()
    except FileNotFoundError as error:
        raise ImageReadError(f"Image file does not exist: {path}") from error
    except OSError as error:
        raise ImageReadError(f"Cannot read image file {path}: {error}") from error

    if not encoded:
        raise ImageReadError(f"Image file is empty: {path}")
    try:
        # 用 pathlib 读取字节，避开 Windows 上 OpenCV 路径编码问题。
        flags = cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION
        image = cv2.imdecode(np.frombuffer(encoded, dtype=np.uint8), flags)
    except cv2.error as error:
        raise ImageReadError(f"Cannot decode image {path}: {error}") from error
    if image is None:
        raise ImageReadError(f"Corrupt or unsupported image content: {path}")
    return image


def _enhance_lightness(image: Image) -> Image:
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    if image.ndim == 2:
        return clahe.apply(image)
    lightness, channel_a, channel_b = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2LAB))
    lab = cv2.merge((clahe.apply(lightness), channel_a, channel_b))
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def prepare_image(image: Image, config: PreprocessingConfig) -> PreparedImage:
    """处理 uint8 灰度或 BGR 图，缩小长边至上限并记录原图像素映射。"""
    if (
        not isinstance(image, np.ndarray)
        or image.dtype != np.uint8
        or image.size == 0
        or not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] == 3))
    ):
        raise ImagePreprocessingError("Expected a non-empty uint8 grayscale or BGR image")
    height, width = image.shape[:2]
    scale = min(1.0, config.max_image_size / max(width, height))
    working_size = (max(1, round(width * scale)), max(1, round(height * scale)))
    try:
        pixels = (
            cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            if (config.grayscale and image.ndim == 3)
            else image
        )
        if working_size != (width, height):
            pixels = cv2.resize(pixels, working_size, interpolation=cv2.INTER_AREA)
        if config.clahe_enabled:
            pixels = _enhance_lightness(pixels)
    except cv2.error as error:
        raise ImagePreprocessingError(f"OpenCV preprocessing failed: {error}") from error
    return PreparedImage(pixels, (width, height), working_size)
