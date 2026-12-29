"""几何质量判断入口，不依赖特征匹配器。"""

from app.core.annotation.models import QualityStatus


def evaluate_inlier_quality(
    inlier_count: int,
    correspondence_count: int,
    *,
    min_inlier_count: int,
    min_inlier_ratio: float,
) -> QualityStatus:
    """根据无单位计数及比例验证几何质量；目前抛出 NotImplementedError。"""
    raise NotImplementedError("Inlier quality evaluation is not implemented")
