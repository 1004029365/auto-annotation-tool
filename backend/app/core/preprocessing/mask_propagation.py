"""在两侧工作图之间投影二值 SIFT 掩膜。"""

import cv2
import numpy as np
from numpy.typing import ArrayLike

from app.core.geometry.homography import FloatArray
from app.core.preprocessing.images import Image, ImageSize, working_to_original
from app.core.quality.geometry import crosses_projective_horizon


class MaskPropagationError(ValueError):
    """掩膜或单应矩阵不能用于投影。"""


def propagate_mask(
    template_mask: Image,
    homography: ArrayLike,
    *,
    template_original_size: ImageSize,
    target_original_size: ImageSize,
    target_working_size: ImageSize,
) -> Image:
    """将模板工作图的 0/255 uint8 掩膜投影到目标工作图。

    homography 是模板原图→目标原图的像素中心变换，尺寸均为 (宽, 高)。
    不修改输入。无效尺寸、掩膜或单应矩阵抛出 MaskPropagationError。
    """
    if (
        template_mask.ndim != 2
        or template_mask.dtype != np.uint8
        or template_mask.size == 0
        or np.any((template_mask != 0) & (template_mask != 255))
    ):
        raise MaskPropagationError("Expected a non-empty, single-channel uint8 mask with 0/255")
    height, width = template_mask.shape
    if min(*template_original_size, *target_original_size, *target_working_size) <= 0:
        raise MaskPropagationError("Image dimensions must be positive")
    matrix = _validated_homography(homography, template_original_size)
    template_to_original = _to_original_matrix(template_original_size, (width, height))
    target_to_original = _to_original_matrix(target_original_size, target_working_size)
    working_matrix = np.linalg.solve(target_to_original, matrix @ template_to_original)
    try:
        return cv2.warpPerspective(
            template_mask,
            working_matrix,
            target_working_size,
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
    except cv2.error as error:
        raise MaskPropagationError(f"OpenCV could not project the mask: {error}") from error


def _to_original_matrix(original: ImageSize, working: ImageSize) -> FloatArray:
    offset_x, offset_y = working_to_original((0.0, 0.0), original, working)
    return np.array(
        [
            [original[0] / working[0], 0, offset_x],
            [0, original[1] / working[1], offset_y],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )


def _validated_homography(homography: ArrayLike, template_size: ImageSize) -> FloatArray:
    try:
        matrix = np.asarray(homography, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as error:
        raise MaskPropagationError("Expected a numeric 3×3 homography") from error
    if matrix.shape != (3, 3) or not np.isfinite(matrix).all():
        raise MaskPropagationError("Expected a finite 3×3 homography")
    scale = np.max(np.abs(matrix))
    if scale == 0:
        raise MaskPropagationError("Homography is singular")
    matrix = matrix / scale
    if np.linalg.matrix_rank(matrix) != 3:
        raise MaskPropagationError("Homography is singular")
    if crosses_projective_horizon(matrix, template_size):
        raise MaskPropagationError("Homography projection is undefined within the template image")
    return matrix
