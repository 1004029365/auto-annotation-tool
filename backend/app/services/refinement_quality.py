"""保守比较两个已通过相同几何门槛的 SIFT 匹配结果。"""

from dataclasses import dataclass

import numpy as np

from app.core.geometry.homography import reprojection_errors
from app.services.pair_geometry import GeometryPass

MIN_SUPPORT_FRACTION = 0.80
MAX_INLIER_RATIO_LOSS = 0.05
MIN_SUPPORT_GAIN = 1.10
MIN_INLIER_RATIO_GAIN = 0.03
RELATIVE_ERROR_MARGIN = 0.20
ABSOLUTE_ERROR_LOSS_PX = 0.25
ABSOLUTE_ERROR_GAIN_PX = 0.15


@dataclass(frozen=True, slots=True)
class RefinementDecision:
    accept: bool
    reason: str
    max_projection_disagreement_px: float | None


def compare_refinement(
    initial: GeometryPass, refined: GeometryPass, max_projection_shift_px: float
) -> RefinementDecision:
    """检查原图投影一致性与指标变化；仅在无明显退化且至少一项改善时选择 H2。"""
    displacement = _projection_disagreement(initial, refined)
    if not np.isfinite(displacement) or displacement > max_projection_shift_px:
        return RefinementDecision(
            False,
            f"Matrix projections disagree above {max_projection_shift_px:g} target pixels",
            displacement if np.isfinite(displacement) else None,
        )
    regressions, improvements = _compare_metrics(initial, refined)
    if regressions:
        reason = f"Refined quality regressed: {', '.join(regressions)}"
    elif not improvements:
        reason = "Refinement did not materially improve any quality metric"
    else:
        reason = f"Refined quality improved: {', '.join(improvements)}"
    return RefinementDecision(not regressions and bool(improvements), reason, displacement)


def _projection_disagreement(initial: GeometryPass, refined: GeometryPass) -> float:
    first, second = initial.diagnostics, refined.diagnostics
    assert first.template_size and first.homography_matrix and second.homography_matrix
    width, height = first.template_size
    probes = np.array(
        [(x, y) for y in (0, (height - 1) / 2, height - 1) for x in (0, (width - 1) / 2, width - 1)]
    )
    initial_matrix = np.asarray(first.homography_matrix)
    projected = probes @ initial_matrix[:, :2].T + initial_matrix[:, 2]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        initial_points = projected[:, :2] / projected[:, 2, None]
    errors = reprojection_errors(np.asarray(second.homography_matrix), probes, initial_points)
    return float(errors.max())


def _compare_metrics(initial: GeometryPass, refined: GeometryPass) -> tuple[list[str], list[str]]:
    first, second = initial.diagnostics, refined.diagnostics
    assert initial.geometry is not None and refined.geometry is not None
    assert first.ransac_inlier_count is not None and second.ransac_inlier_count is not None
    assert first.inlier_ratio is not None and second.inlier_ratio is not None
    assert first.reprojection_error is not None and second.reprojection_error is not None
    regressions, improvements = [], []
    support_metrics = (
        ("inlier count", first.ransac_inlier_count, second.ransac_inlier_count),
        (
            "template coverage",
            initial.geometry.template_inlier_coverage,
            refined.geometry.template_inlier_coverage,
        ),
        (
            "target coverage",
            initial.geometry.target_inlier_coverage,
            refined.geometry.target_inlier_coverage,
        ),
    )
    for name, before, after in support_metrics:
        if after < before * MIN_SUPPORT_FRACTION:
            regressions.append(name)
        elif after >= before * MIN_SUPPORT_GAIN:
            improvements.append(name)
    ratio_gain = second.inlier_ratio - first.inlier_ratio
    if ratio_gain < -MAX_INLIER_RATIO_LOSS:
        regressions.append("inlier ratio")
    elif ratio_gain >= MIN_INLIER_RATIO_GAIN:
        improvements.append("inlier ratio")
    error_metrics = (
        ("median reprojection error", first.reprojection_error, second.reprojection_error),
        (
            "P95 reprojection error",
            initial.geometry.p95_reprojection_error,
            refined.geometry.p95_reprojection_error,
        ),
    )
    for name, before, after in error_metrics:
        if after - before > max(ABSOLUTE_ERROR_LOSS_PX, before * RELATIVE_ERROR_MARGIN):
            regressions.append(name)
        elif before - after >= max(ABSOLUTE_ERROR_GAIN_PX, before * RELATIVE_ERROR_MARGIN):
            improvements.append(name)
    return regressions, improvements
