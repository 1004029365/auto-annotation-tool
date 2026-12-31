"""使用已经通过几何验证的 H1 迁移 SIFT 掩膜，并选择最终匹配结果。"""

from dataclasses import dataclass, replace
from time import perf_counter
from typing import Literal

import cv2
import numpy as np

from app.core.geometry.types import Homography
from app.core.matchers.base import MatchResult
from app.core.matchers.diagnostics import MatchStage, StageDiagnostics, StageStatus
from app.core.matchers.pipeline import SiftPairInspection, refine_sift_pair
from app.core.matchers.sift import SIFTMatcher, elapsed_ms
from app.core.preprocessing.images import Image
from app.core.preprocessing.mask_propagation import MaskPropagationError, propagate_mask
from app.services.pair_geometry import GeometryPass, validate_pair_geometry
from app.services.refinement_quality import compare_refinement


@dataclass(frozen=True, slots=True, kw_only=True)
class MaskTransfer:
    status: StageStatus
    execution_time_ms: float | None = None
    projected_allowed_ratio: float | None = None
    effective_allowed_ratio: float | None = None
    manual_target_mask_combined: bool = False
    failure_reason: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class PropagationReport:
    enabled: bool
    refinement_requested: bool
    fallback_to_initial: bool
    transfer: MaskTransfer
    initial: GeometryPass
    initial_target_feature_count: int | None = None
    refined: GeometryPass | None = None
    refinement_status: StageStatus = StageStatus.SKIPPED
    refined_target_feature_count: int | None = None
    refined_target_excluded_count: int | None = None
    selected_pass: Literal["initial", "refined"] | None = None
    final_homography_matrix: Homography | None = None
    selection_reason: str
    fallback_used: bool = False
    fallback_reason: str | None = None
    max_projection_disagreement_px: float | None = None


@dataclass(frozen=True, slots=True)
class PropagatedPair:
    final: GeometryPass
    report: PropagationReport
    projected_mask: Image | None = None
    effective_mask: Image | None = None
    refined_match: MatchResult | None = None


def run_mask_propagation(initial: SiftPairInspection, matcher: SIFTMatcher) -> PropagatedPair:
    """执行已启用的迁移流程；H1 无效则不投影、不提取第二次特征。"""
    options = matcher.config.mask_propagation
    if not options.enabled:
        raise ValueError("Mask propagation is disabled")
    first = _verify(initial.result, matcher)
    matrix = first.diagnostics.homography_matrix
    report = PropagationReport(
        enabled=True,
        refinement_requested=options.refine_matching,
        fallback_to_initial=options.fallback_to_initial,
        initial=first,
        initial_target_feature_count=first.diagnostics.feature_count_target,
        transfer=MaskTransfer(
            status=StageStatus.SKIPPED, failure_reason="Initial geometry did not produce a valid H1"
        ),
        selection_reason="Initial geometry did not produce a valid H1",
    )
    if matrix is None:
        return PropagatedPair(first, report)

    if not matcher.config.sift_masks.template_enabled:
        reason = "Template mask is disabled"
        report = replace(
            report, transfer=MaskTransfer(status=StageStatus.SKIPPED, failure_reason=reason)
        )
        return _select(PropagatedPair(first, report), first, "initial", reason)

    transfer, projected, effective = _transfer_mask(initial, first)
    outcome = PropagatedPair(first, replace(report, transfer=transfer), projected, effective)
    if transfer.failure_reason is not None:
        return _reject(outcome, transfer.failure_reason, MatchStage.MASK_PROPAGATION)
    if not options.refine_matching:
        return _select(outcome, first, "initial", "Mask propagated; refinement is disabled")
    assert effective is not None
    return _run_refinement(outcome, initial, matcher, effective)


def _verify(result: MatchResult, matcher: SIFTMatcher) -> GeometryPass:
    config = matcher.config
    return GeometryPass(*validate_pair_geometry(result, config.ransac, config.quality))


def _transfer_mask(
    initial: SiftPairInspection, first: GeometryPass
) -> tuple[MaskTransfer, Image | None, Image | None]:
    if initial.template_mask is None:
        return (
            MaskTransfer(
                status=StageStatus.SKIPPED, failure_reason="No template mask is configured"
            ),
            None,
            None,
        )
    diagnostics = first.diagnostics
    assert diagnostics.homography_matrix and diagnostics.template_size
    assert diagnostics.target_size and diagnostics.target_working_size
    start = perf_counter()
    try:
        projected = propagate_mask(
            initial.template_mask,
            diagnostics.homography_matrix,
            template_original_size=diagnostics.template_size,
            target_original_size=diagnostics.target_size,
            target_working_size=diagnostics.target_working_size,
        )
    except MaskPropagationError as error:
        return (
            MaskTransfer(
                status=StageStatus.FAILED,
                execution_time_ms=elapsed_ms(start),
                failure_reason=str(error),
            ),
            None,
            None,
        )

    manual = initial.target_mask
    effective = cv2.bitwise_and(projected, manual) if manual is not None else projected
    allowed = np.count_nonzero(effective)
    reason = None if allowed else "No allowed target pixels after projection and mask combination"
    return (
        MaskTransfer(
            status=StageStatus.FAILED if reason else StageStatus.SUCCEEDED,
            execution_time_ms=elapsed_ms(start),
            projected_allowed_ratio=np.count_nonzero(projected) / projected.size,
            effective_allowed_ratio=allowed / effective.size,
            manual_target_mask_combined=manual is not None,
            failure_reason=reason,
        ),
        projected,
        effective,
    )


def _run_refinement(
    outcome: PropagatedPair, initial: SiftPairInspection, matcher: SIFTMatcher, mask: Image
) -> PropagatedPair:
    result = refine_sift_pair(initial, matcher, mask)
    second = _verify(result, matcher)
    validated = second.diagnostics.homography_matrix is not None
    report = replace(
        outcome.report,
        refined=second,
        refinement_status=StageStatus.SUCCEEDED if validated else StageStatus.FAILED,
        refined_target_feature_count=result.diagnostics.feature_count_target,
        refined_target_excluded_count=_count_excluded_centers(result, mask),
    )
    outcome = replace(outcome, report=report, refined_match=result)
    if not validated:
        reason = second.diagnostics.failure_reason or "Refined geometry did not produce a valid H2"
        return _reject(outcome, reason, MatchStage.REFINEMENT_SELECTION)
    decision = compare_refinement(
        outcome.report.initial, second, matcher.config.ransac.reprojection_threshold
    )
    outcome = replace(
        outcome,
        report=replace(
            outcome.report, max_projection_disagreement_px=decision.max_projection_disagreement_px
        ),
    )
    if not decision.accept:
        return _reject(outcome, decision.reason, MatchStage.REFINEMENT_SELECTION)
    return _select(outcome, second, "refined", decision.reason)


def _count_excluded_centers(result: MatchResult, mask: Image) -> int | None:
    """将二轮目标原图坐标换回工作图，按 SIFT 的中心像素索引检测排除区。"""
    if result.diagnostics.feature_count_target is None:
        return None
    if not result.target_keypoints:
        return 0
    original_size = result.diagnostics.target_size
    assert original_size is not None
    height, width = mask.shape
    points = np.asarray(result.target_keypoints, dtype=np.float64)
    working = (points + 0.5) * (width, height) / original_size - 0.5
    # OpenCV 的关键点坐标和加半像素运算使用 float32。
    cols, rows = np.floor(np.float32(working) + np.float32(0.5)).astype(np.intp).T
    inside = (cols >= 0) & (cols < width) & (rows >= 0) & (rows < height)
    allowed = np.count_nonzero(mask[rows[inside], cols[inside]])
    return len(points) - allowed


def _select(
    outcome: PropagatedPair,
    chosen: GeometryPass,
    source: Literal["initial", "refined"],
    reason: str,
) -> PropagatedPair:
    return replace(
        outcome,
        final=chosen,
        report=replace(
            outcome.report,
            selected_pass=source,
            final_homography_matrix=chosen.diagnostics.homography_matrix,
            selection_reason=reason,
        ),
    )


def _reject(outcome: PropagatedPair, reason: str, stage: MatchStage) -> PropagatedPair:
    report = outcome.report
    if report.fallback_to_initial:
        outcome = replace(
            outcome, report=replace(report, fallback_used=True, fallback_reason=reason)
        )
        return _select(outcome, report.initial, "initial", "Retained the verified initial matrix")
    chosen = report.refined or report.initial
    diagnostics = chosen.diagnostics
    if diagnostics.failure_reason is None:
        code = f"{stage.upper()}_REJECTED"
        event = StageDiagnostics(
            stage=stage, status=StageStatus.FAILED, failure_code=code, failure_reason=reason
        )
        diagnostics = replace(
            diagnostics,
            homography_matrix=None,
            failed_stage=stage,
            failure_code=code,
            failure_reason=reason,
            stages=(*diagnostics.stages, event),
        )
    return replace(
        outcome,
        final=GeometryPass(diagnostics, chosen.geometry),
        report=replace(report, selection_reason=f"Fallback disabled: {reason}"),
    )
