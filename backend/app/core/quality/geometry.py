"""几何质量判断，不依赖特征匹配器。"""

import cv2
import numpy as np

from app.core.annotation.models import QualityStatus
from app.core.geometry.homography import FloatArray


def evaluate_inlier_quality(
    inlier_count: int,
    correspondence_count: int,
    *,
    min_inlier_count: int,
    min_inlier_ratio: float,
) -> QualityStatus:
    """按最低内点数量和比例判断；不合法计数或阈值抛出 ValueError。"""
    if not 0 <= inlier_count <= correspondence_count:
        raise ValueError("Inlier count must be between zero and the correspondence count")
    if min_inlier_count < 4 or not 0 <= min_inlier_ratio <= 1:
        raise ValueError("Invalid inlier count or ratio threshold")
    if inlier_count >= min_inlier_count and inlier_count / correspondence_count >= min_inlier_ratio:
        return QualityStatus.ACCEPTED
    return QualityStatus.REJECTED


def inlier_coverage(points: FloatArray, image_size: tuple[int, int]) -> float:
    """计算原图中内点凸包占全图的比例，尺寸顺序为 (宽, 高)。"""
    width, height = image_size
    normalized = np.float32(points / (width, height))
    return float(cv2.contourArea(cv2.convexHull(normalized)))


def crosses_projective_horizon(matrix: FloatArray, image_size: tuple[int, int]) -> bool:
    """模板像素范围内齐次分母若经过零，则整图不适合做顶点投影。"""
    width, height = image_size
    corners = np.asarray([(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)])
    denominator = corners @ matrix[2, :2] + matrix[2, 2]
    tolerance = 1e-9 * np.max(np.abs(denominator))
    return bool(denominator.min() <= tolerance and denominator.max() >= -tolerance)
