"""模板到目标的单应性估计入口，与匹配器实现无关。"""

from dataclasses import dataclass

from app.core.geometry.types import Homography, PixelPoint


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
    """从成对原图像素估计模板到目标的映射；误差阈值用目标原图像素。

    返回矩阵和与输入顺序一致的内点掩码。目前未实现，抛出 NotImplementedError。
    """
    raise NotImplementedError("Homography estimation is not implemented")
