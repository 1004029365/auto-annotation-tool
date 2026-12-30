"""独立估计模板到目标的单应矩阵。"""

from dataclasses import dataclass
from math import isfinite

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.geometry.types import Homography, PixelPoint

FloatArray = NDArray[np.float64]


class HomographyError(ValueError):
    """点对或拟合结果无法确定有效的单应矩阵。"""


@dataclass(frozen=True, slots=True, kw_only=True)
class HomographyEstimate:
    matrix: Homography
    inlier_mask: tuple[bool, ...]


def estimate_homography(
    template_points: tuple[PixelPoint, ...],
    target_points: tuple[PixelPoint, ...],
    *,
    reprojection_threshold: float,
    max_iterations: int,
    confidence: float,
) -> HomographyEstimate:
    """用 RANSAC 拟合原图像素点对，误差阈值用目标原图像素。

    掩码与输入顺序一致；重复端点按输入顺序保留首个可用点对。
    点对不足、退化或无法拟合时抛出 HomographyError。
    """
    if not isfinite(reprojection_threshold) or reprojection_threshold <= 0:
        raise ValueError("Reprojection threshold must be positive and finite")
    if max_iterations < 1 or not 0 < confidence < 1:
        raise ValueError("RANSAC needs positive iterations and confidence in (0, 1)")
    source, target = _point_arrays(template_points, target_points)
    indices = _unique_correspondence_indices(source, target)
    unique_source, unique_target = source[indices], target[indices]
    if not (_spans_plane(unique_source) and _spans_plane(unique_target)):
        raise HomographyError("Need at least four distinct, non-collinear point pairs")

    matrix, mask = _fit(
        unique_source, unique_target, reprojection_threshold, max_iterations, confidence
    )
    # OpenCV 拟合后再按最终矩阵复核，避免掩码与实际像素误差不一致。
    errors = reprojection_errors(matrix, unique_source, unique_target)
    inliers = indices[(mask.ravel() != 0) & (errors <= reprojection_threshold)]
    if not (_spans_plane(source[inliers]) and _spans_plane(target[inliers])):
        raise HomographyError("RANSAC did not find four non-collinear inliers")
    aligned_mask = np.zeros(len(source), dtype=bool)
    aligned_mask[inliers] = True
    rows = tuple(tuple(map(float, row)) for row in matrix)
    return HomographyEstimate(
        matrix=(rows[0], rows[1], rows[2]), inlier_mask=tuple(aligned_mask.tolist())
    )


def _point_arrays(
    template_points: tuple[PixelPoint, ...], target_points: tuple[PixelPoint, ...]
) -> tuple[FloatArray, FloatArray]:
    if len(template_points) != len(target_points) or len(template_points) < 4:
        raise HomographyError("Need equal numbers of template and target points, at least four")
    source, target = (
        np.asarray(template_points, dtype=np.float64),
        np.asarray(target_points, dtype=np.float64),
    )
    for points in (source, target):
        if points.shape != (len(template_points), 2) or not np.isfinite(points).all():
            raise HomographyError("Point pairs must contain finite (x, y) coordinates")
    return source, target


def _unique_correspondence_indices(source: FloatArray, target: FloatArray) -> NDArray[np.intp]:
    seen_source: set[PixelPoint] = set()
    seen_target: set[PixelPoint] = set()
    indices = []
    for index, (source_row, target_row) in enumerate(zip(source, target, strict=True)):
        source_point = (float(source_row[0]), float(source_row[1]))
        target_point = (float(target_row[0]), float(target_row[1]))
        if source_point not in seen_source and target_point not in seen_target:
            seen_source.add(source_point)
            seen_target.add(target_point)
            indices.append(index)
    return np.asarray(indices, dtype=np.intp)


def _spans_plane(points: FloatArray) -> bool:
    if len(points) < 4:
        return False
    centered = points - points.mean(axis=0)
    singular_values = np.linalg.svd(centered, compute_uv=False)
    return bool(singular_values[1] > 1e-4 * singular_values[0])


def _fit(
    source: FloatArray, target: FloatArray, threshold: float, iterations: int, confidence: float
) -> tuple[FloatArray, NDArray[np.uint8]]:
    try:
        matrix, mask = cv2.findHomography(
            source, target, cv2.RANSAC, threshold, maxIters=iterations, confidence=confidence
        )
    except cv2.error as error:
        raise HomographyError("OpenCV could not fit a homography") from error
    if matrix is None or mask is None:
        raise HomographyError("RANSAC did not find a homography")
    if not np.isfinite(matrix).all() or np.linalg.matrix_rank(matrix) != 3:
        raise HomographyError("RANSAC returned a non-finite or singular homography")
    return matrix, mask


def reprojection_errors(matrix: FloatArray, source: FloatArray, target: FloatArray) -> FloatArray:
    """计算目标原图中的欧氏误差（像素）；无法投影的点误差为无穷大。"""
    homogeneous = source @ matrix[:, :2].T + matrix[:, 2]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        projected = homogeneous[:, :2] / homogeneous[:, 2, None]
        errors = np.linalg.norm(projected - target, axis=1)
    return np.where(np.isfinite(errors), errors, np.inf)
