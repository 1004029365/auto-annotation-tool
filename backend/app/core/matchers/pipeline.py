"""独立 SIFT 图片对验证流程，汇总各阶段实测数据。"""

from dataclasses import dataclass, field, replace
from pathlib import Path
from time import perf_counter

from app.core.matchers.base import FeatureMatch, FeatureSet, MatchResult
from app.core.matchers.diagnostics import (
    ImageRole,
    MatchDiagnostics,
    MatchStage,
    StageDiagnostics,
    StageStatus,
)
from app.core.matchers.sift import FeatureExtractionError, SIFTMatcher, elapsed_ms
from app.core.preprocessing.images import (
    Image,
    ImagePreprocessingError,
    ImageReadError,
    PreparedImage,
    prepare_image,
    read_image,
)
from app.core.preprocessing.masks import build_feature_mask


@dataclass(frozen=True, slots=True)
class SiftPairInspection:
    """诊断结果及可选的绘图输入；原图保留在内存中，不是标注产物。"""

    result: MatchResult
    template_image: Image | None
    target_image: Image | None
    initial_matches: tuple[FeatureMatch, ...] = ()
    template_mask: Image | None = None
    target_mask: Image | None = None
    _refinement_inputs: "_RefinementInputs | None" = field(default=None, repr=False, compare=False)


@dataclass(slots=True)
class _ImageState:
    path: Path
    role: ImageRole
    original: Image | None = None
    prepared: PreparedImage | None = None
    features: FeatureSet | None = None
    mask: Image | None = None

    def pixel_count(self) -> int | None:
        image = self.prepared.pixels if self.prepared is not None else self.original
        return None if image is None else image.shape[0] * image.shape[1]

    def read(self) -> int | None:
        self.original = read_image(self.path)
        return self.pixel_count()

    def preprocess(self, matcher: SIFTMatcher) -> int | None:
        assert self.original is not None
        self.prepared = prepare_image(self.original, matcher.config.preprocessing)
        masks = matcher.config.sift_masks
        if self.role == "template" and not masks.template_enabled:
            return self.pixel_count()
        config = masks.template if self.role == "template" else masks.target
        self.mask = build_feature_mask(config, self.prepared.working_size)
        return self.pixel_count()

    def extract(self, matcher: SIFTMatcher) -> int:
        assert self.prepared is not None
        self.features = (
            matcher.extract_prepared_features(self.prepared)
            if self.mask is None
            else matcher.extract_prepared_features(self.prepared, mask=self.mask)
        )
        return len(self.features.keypoints)


@dataclass(frozen=True, slots=True)
class _RefinementInputs:
    template: _ImageState
    target: _ImageState


def inspect_sift_pair(
    template_path: Path, target_path: Path, matcher: SIFTMatcher
) -> SiftPairInspection:
    """读取并匹配图片；业务输入失败使用带阶段的结果，不生成下游数据。"""
    start = perf_counter()
    template = _ImageState(template_path, "template")
    target = _ImageState(target_path, "target")
    stages = []
    for stage in (MatchStage.READ, MatchStage.PREPROCESS, MatchStage.EXTRACT):
        for image in (template, target):
            stage_report = _run_image_stage(stage, image, matcher)
            stages.append(stage_report)
            if stage_report.status == StageStatus.FAILED:
                return _finish(start, template, target, tuple(stages))

    inspection = _match_pair(start, template, target, matcher, stages)
    propagation = matcher.config.mask_propagation
    if propagation.enabled and propagation.refine_matching and not inspection.result.failure_reason:
        return replace(inspection, _refinement_inputs=_RefinementInputs(template, target))
    return inspection


def refine_sift_pair(
    initial: SiftPairInspection, matcher: SIFTMatcher, target_mask: Image
) -> MatchResult:
    """复用首轮模板特征及目标工作图，用给定的目标工作图掩膜重跑目标 SIFT 和匹配。"""
    inputs = initial._refinement_inputs
    if inputs is None:
        raise ValueError("Refinement requires a successful initial match with refinement enabled")
    start = perf_counter()
    target = replace(inputs.target, mask=target_mask, features=None)
    stage = _run_image_stage(MatchStage.EXTRACT, target, matcher)
    if stage.status == StageStatus.FAILED:
        return _finish(start, inputs.template, target, (stage,)).result
    return _match_pair(start, inputs.template, target, matcher, [stage]).result


def _match_pair(
    start: float,
    template: _ImageState,
    target: _ImageState,
    matcher: SIFTMatcher,
    stages: list[StageDiagnostics],
) -> SiftPairInspection:
    assert template.features is not None and target.features is not None
    details = matcher.match_with_candidates(template.features, target.features)
    stages.extend(details.result.diagnostics.stages)
    return _finish(
        start, template, target, tuple(stages), details.initial_matches, details.result.matches
    )


def _run_image_stage(
    stage: MatchStage, image: _ImageState, matcher: SIFTMatcher
) -> StageDiagnostics:
    start = perf_counter()
    input_count = image.pixel_count()
    output_count = None
    failure_code = failure_reason = None
    role = image.role.upper()
    try:
        if stage == MatchStage.READ:
            output_count = image.read()
        elif stage == MatchStage.PREPROCESS:
            output_count = image.preprocess(matcher)
        else:
            output_count = image.extract(matcher)
        if stage == MatchStage.EXTRACT and output_count == 0:
            failure_code = f"{role}_FEATURES_EMPTY"
            failure_reason = f"No SIFT features in {image.role} image"
            if image.mask is not None:
                failure_reason += " with its configured mask"
    except ImageReadError as error:
        failure_code, failure_reason = f"{role}_IMAGE_UNREADABLE", str(error)
    except ImagePreprocessingError as error:
        failure_code, failure_reason = f"{role}_PREPROCESS_FAILED", str(error)
    except FeatureExtractionError as error:
        failure_code, failure_reason = f"{role}_EXTRACTION_FAILED", str(error)

    return StageDiagnostics(
        stage=stage,
        image_role=image.role,
        status=StageStatus.FAILED if failure_code else StageStatus.SUCCEEDED,
        input_count=input_count,
        output_count=output_count,
        execution_time_ms=elapsed_ms(start),
        failure_code=failure_code,
        failure_reason=failure_reason,
    )


def _finish(
    start: float,
    template: _ImageState,
    target: _ImageState,
    stages: tuple[StageDiagnostics, ...],
    initial_matches: tuple[FeatureMatch, ...] = (),
    good_matches: tuple[FeatureMatch, ...] = (),
) -> SiftPairInspection:
    last = stages[-1]
    elapsed = elapsed_ms(start)
    template_points = template.features.keypoints if template.features is not None else ()
    target_points = target.features.keypoints if target.features is not None else ()
    diagnostics = MatchDiagnostics(
        template_path=template.path,
        target_path=target.path,
        feature_count_template=len(template_points) if template.features is not None else None,
        feature_count_target=len(target_points) if target.features is not None else None,
        initial_match_count=_stage_output(stages, MatchStage.MATCH),
        ratio_test_match_count=_stage_output(stages, MatchStage.RATIO_TEST),
        execution_time_ms=elapsed,
        failed_stage=last.stage if last.failure_code else None,
        failure_code=last.failure_code,
        failure_reason=last.failure_reason,
        stages=stages,
        template_size=_original_size(template),
        target_size=_original_size(target),
        template_working_size=template.prepared.working_size if template.prepared else None,
        target_working_size=target.prepared.working_size if target.prepared else None,
    )
    result = MatchResult(
        algorithm=SIFTMatcher.name,
        template_keypoints=template_points,
        target_keypoints=target_points,
        matches=good_matches,
        execution_time_ms=elapsed,
        diagnostics=diagnostics,
        failure_reason=diagnostics.failure_reason,
    )
    return SiftPairInspection(
        result, template.original, target.original, initial_matches, template.mask, target.mask
    )


def _original_size(image: _ImageState) -> tuple[int, int] | None:
    return None if image.original is None else (image.original.shape[1], image.original.shape[0])


def _stage_output(stages: tuple[StageDiagnostics, ...], stage: MatchStage) -> int | None:
    return next((report.output_count for report in stages if report.stage == stage), None)
