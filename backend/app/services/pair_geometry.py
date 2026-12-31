"""将已有匹配结果接入几何验证，并记录 CLI 所需的诊断。"""

from dataclasses import dataclass, replace
from time import perf_counter

import numpy as np

from app.config.algorithm import QualityConfig, RansacConfig
from app.core.annotation.models import QualityStatus
from app.core.geometry.homography import (
    HomographyError,
    estimate_homography,
    reprojection_errors,
)
from app.core.matchers.base import MatchResult
from app.core.matchers.diagnostics import (
    MatchDiagnostics,
    MatchStage,
    StageDiagnostics,
    StageStatus,
)
from app.core.quality.geometry import (
    crosses_projective_horizon,
    evaluate_inlier_quality,
    inlier_coverage,
)


@dataclass(frozen=True, slots=True)
class GeometryMetrics:
    template_inlier_coverage: float
    target_inlier_coverage: float
    p95_reprojection_error: float


@dataclass(frozen=True, slots=True)
class GeometryPass:
    diagnostics: MatchDiagnostics
    geometry: GeometryMetrics | None


def validate_pair_geometry(
    result: MatchResult, ransac: RansacConfig, quality: QualityConfig
) -> tuple[MatchDiagnostics, GeometryMetrics | None]:
    """使用原图像素点验证图片对，只有通过全部门槛才提供矩阵。"""
    diagnostics = result.diagnostics
    if result.failure_reason is not None:
        return diagnostics, None
    assert diagnostics.template_size is not None and diagnostics.target_size is not None
    started = perf_counter()
    source = tuple(result.template_keypoints[match.template_index] for match in result.matches)
    target = tuple(result.target_keypoints[match.target_index] for match in result.matches)
    try:
        estimate = estimate_homography(
            source,
            target,
            reprojection_threshold=ransac.reprojection_threshold,
            max_iterations=ransac.max_iterations,
            confidence=ransac.confidence,
        )
    except HomographyError as error:
        return _record(
            diagnostics,
            MatchStage.RANSAC,
            started,
            len(source),
            failure=("HOMOGRAPHY_ESTIMATION_FAILED", str(error)),
        ), None

    count = sum(estimate.inlier_mask)
    diagnostics = _record(diagnostics, MatchStage.RANSAC, started, len(source), count)
    started = perf_counter()
    mask = np.asarray(estimate.inlier_mask)
    source_inliers = np.asarray(source)[mask]
    target_inliers = np.asarray(target)[mask]
    matrix = np.asarray(estimate.matrix)
    errors = reprojection_errors(matrix, source_inliers, target_inliers)
    metrics = GeometryMetrics(
        template_inlier_coverage=inlier_coverage(source_inliers, diagnostics.template_size),
        target_inlier_coverage=inlier_coverage(target_inliers, diagnostics.target_size),
        p95_reprojection_error=float(np.percentile(errors, 95)),
    )
    diagnostics = replace(
        diagnostics,
        ransac_inlier_count=count,
        ransac_outlier_count=len(source) - count,
        inlier_ratio=count / len(source),
        reprojection_error=float(np.median(errors)),
    )
    failure = _quality_failure(count, len(source), metrics, quality)
    if failure is None and crosses_projective_horizon(matrix, diagnostics.template_size):
        failure = (
            "HOMOGRAPHY_CROSSES_HORIZON",
            "Projection is undefined within the template image",
        )
    diagnostics = _record(diagnostics, MatchStage.QUALITY, started, count, failure=failure)
    if failure is None:
        diagnostics = replace(diagnostics, homography_matrix=estimate.matrix)
    return diagnostics, metrics


def _quality_failure(
    count: int, candidate_count: int, metrics: GeometryMetrics, quality: QualityConfig
) -> tuple[str, str] | None:
    if (
        evaluate_inlier_quality(
            count,
            candidate_count,
            min_inlier_count=quality.min_inlier_count,
            min_inlier_ratio=quality.min_inlier_ratio,
        )
        == QualityStatus.REJECTED
    ):
        return (
            "HOMOGRAPHY_INLIERS_INSUFFICIENT",
            f"Got {count}/{candidate_count} inliers; need at least {quality.min_inlier_count} "
            f"and ratio {quality.min_inlier_ratio:.1%}",
        )
    if (
        min(metrics.template_inlier_coverage, metrics.target_inlier_coverage)
        < quality.min_inlier_coverage
    ):
        return (
            "HOMOGRAPHY_COVERAGE_INSUFFICIENT",
            f"Inlier coverage: template {metrics.template_inlier_coverage:.1%}, "
            f"target {metrics.target_inlier_coverage:.1%}; "
            f"need at least {quality.min_inlier_coverage:.1%} in each",
        )
    return None


def _record(
    diagnostics: MatchDiagnostics,
    stage: MatchStage,
    started: float,
    input_count: int,
    output_count: int | None = None,
    *,
    failure: tuple[str, str] | None = None,
) -> MatchDiagnostics:
    code, reason = failure if failure is not None else (None, None)
    elapsed_ms = (perf_counter() - started) * 1000
    report = StageDiagnostics(
        stage=stage,
        status=StageStatus.FAILED if failure else StageStatus.SUCCEEDED,
        input_count=input_count,
        output_count=output_count,
        execution_time_ms=elapsed_ms,
        failure_code=code,
        failure_reason=reason,
    )
    return replace(
        diagnostics,
        execution_time_ms=(diagnostics.execution_time_ms or 0) + elapsed_ms,
        failed_stage=stage if failure else None,
        failure_code=code,
        failure_reason=reason,
        stages=(*diagnostics.stages, report),
    )
