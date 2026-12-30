"""OpenCV SIFT 和 FLANN，输出原始图像像素坐标的特征对应。"""

from dataclasses import dataclass
from time import perf_counter

import cv2
import numpy as np

from app.config.algorithm import AlgorithmConfig, load_algorithm_config
from app.config.settings import PROJECT_ROOT
from app.core.matchers.base import FeatureMatch, FeatureMatcher, FeatureSet, MatchResult
from app.core.matchers.diagnostics import (
    MatchDiagnostics,
    MatchStage,
    StageDiagnostics,
    StageStatus,
)
from app.core.preprocessing.images import Image, PreparedImage, prepare_image

FLANN_KDTREE = 1  # OpenCV FLANN 的 KD-tree 索引类型，适用于 SIFT 浮点描述子。
SIFT_DESCRIPTOR_SIZE = 128


class FeatureExtractionError(ValueError):
    """OpenCV 无法提取 SIFT 特征。"""


@dataclass(frozen=True, slots=True)
class SiftMatchDetails:
    """额外保留每个有候选的模板点的最近邻，用于绘制筛选前连线。"""

    result: MatchResult
    initial_matches: tuple[FeatureMatch, ...] = ()


def elapsed_ms(start: float) -> float:
    """根据 perf_counter 起点计算毫秒。"""
    return (perf_counter() - start) * 1000


def _descriptor_error(features: FeatureSet, role: str) -> tuple[str, str] | None:
    descriptors = features.descriptors
    if not features.keypoints:
        return f"{role.upper()}_FEATURES_EMPTY", f"No SIFT features in {role} image"
    if (
        not isinstance(descriptors, np.ndarray)
        or descriptors.shape != (len(features.keypoints), SIFT_DESCRIPTOR_SIZE)
        or descriptors.dtype != np.float32
        or not np.isfinite(descriptors).all()
    ):
        return f"{role.upper()}_DESCRIPTORS_INVALID", (
            f"{role.capitalize()} descriptors must contain one finite float32 SIFT row per point"
        )
    return None


def _feature_match(candidate: cv2.DMatch) -> FeatureMatch:
    # FLANN 的 queryIdx 指向模板描述子行，trainIdx 指向目标描述子行。
    return FeatureMatch(template_index=candidate.queryIdx, target_index=candidate.trainIdx)


def _stage(
    stage: MatchStage,
    start: float,
    input_count: int,
    output_count: int | None = None,
    failure: tuple[str, str] | None = None,
) -> StageDiagnostics:
    code, reason = failure or (None, None)
    return StageDiagnostics(
        stage=stage,
        status=StageStatus.FAILED if failure else StageStatus.SUCCEEDED,
        input_count=input_count,
        output_count=output_count,
        execution_time_ms=elapsed_ms(start),
        failure_code=code,
        failure_reason=reason,
    )


class SIFTMatcher(FeatureMatcher):
    name = "sift"

    def __init__(self, config: AlgorithmConfig | None = None) -> None:
        self.config = config or load_algorithm_config(PROJECT_ROOT / "config" / "algorithm.yaml")

    def extract_features(self, image: Image) -> FeatureSet:
        """从原始 uint8 灰度或 BGR 图提取 SIFT；坐标为原图像素，空图案返回空集。"""
        return self.extract_prepared_features(prepare_image(image, self.config.preprocessing))

    def extract_prepared_features(
        self, image: PreparedImage, *, mask: Image | None = None
    ) -> FeatureSet:
        """在工作图运行 SIFT；mask 为同尺寸 uint8 单通道，非零像素允许点中心。

        输出原图坐标并保留描述子行顺序；掩膜尺寸或类型错误抛出 FeatureExtractionError。
        """
        if mask is not None and (mask.dtype != np.uint8 or mask.shape != image.pixels.shape[:2]):
            raise FeatureExtractionError(
                "Expected a uint8 single-channel mask at working image size"
            )
        parameters = self.config.sift
        try:
            detector = cv2.SIFT_create(
                nfeatures=parameters.nfeatures,
                contrastThreshold=parameters.contrast_threshold,
                edgeThreshold=parameters.edge_threshold,
                sigma=parameters.sigma,
            )
            keypoints, descriptors = detector.detectAndCompute(image.pixels, mask)
        except cv2.error as error:
            raise FeatureExtractionError(f"OpenCV SIFT extraction failed: {error}") from error
        if not keypoints and descriptors is None:
            return FeatureSet(keypoints=())
        if descriptors is None or len(keypoints) != len(descriptors):
            raise FeatureExtractionError("SIFT keypoints and descriptor rows do not align")
        return FeatureSet(
            keypoints=tuple(image.to_original(point.pt) for point in keypoints),
            descriptors=descriptors,
        )

    def match_features(self, template: FeatureSet, target: FeatureSet) -> MatchResult:
        """执行模板→目标的 FLANN KNN 和 Ratio Test；低于阈值时返回失败。"""
        return self.match_with_candidates(template, target).result

    def match_with_candidates(self, template: FeatureSet, target: FeatureSet) -> SiftMatchDetails:
        """执行匹配，并保留实际取得的最近邻供独立调试模块使用。"""
        match_start = perf_counter()
        template_count = len(template.keypoints)
        failure = _descriptor_error(template, "template") or _descriptor_error(target, "target")
        if failure:
            stage = _stage(MatchStage.MATCH, match_start, template_count, failure=failure)
            return _match_details(template, target, match_start, (stage,))

        try:
            neighbors = self._nearest_neighbors(template, target)
        except cv2.error as error:
            failure = ("FLANN_MATCH_FAILED", f"OpenCV FLANN matching failed: {error}")
            stage = _stage(MatchStage.MATCH, match_start, template_count, failure=failure)
            return _match_details(template, target, match_start, (stage,))

        initial_matches = tuple(_feature_match(row[0]) for row in neighbors if row)
        match_stage = _stage(MatchStage.MATCH, match_start, template_count, len(initial_matches))
        ratio_start = perf_counter()
        good_matches = self._ratio_test(neighbors)
        minimum_count = self.config.matching.min_good_matches
        failure = None
        if len(good_matches) < minimum_count:
            failure = (
                "RATIO_MATCHES_INSUFFICIENT",
                f"Lowe Ratio Test retained {len(good_matches)} matches; need at least "
                f"{minimum_count} for a usable candidate set",
            )
        ratio_stage = _stage(
            MatchStage.RATIO_TEST, ratio_start, len(initial_matches), len(good_matches), failure
        )
        return _match_details(
            template, target, match_start, (match_stage, ratio_stage), initial_matches, good_matches
        )

    def _nearest_neighbors(
        self, template: FeatureSet, target: FeatureSet
    ) -> tuple[tuple[cv2.DMatch, ...], ...]:
        assert template.descriptors is not None and target.descriptors is not None
        matcher = cv2.FlannBasedMatcher(
            dict(algorithm=FLANN_KDTREE, trees=self.config.flann.trees),
            dict(checks=self.config.flann.checks),
        )
        return matcher.knnMatch(
            np.ascontiguousarray(template.descriptors),
            np.ascontiguousarray(target.descriptors),
            k=min(2, len(target.keypoints)),
        )

    def _ratio_test(
        self, neighbors: tuple[tuple[cv2.DMatch, ...], ...]
    ) -> tuple[FeatureMatch, ...]:
        accepted = []
        for candidates in neighbors:
            if len(candidates) < 2:
                continue
            best, runner_up = candidates[:2]
            # 乘法避免次近距离为零时除零；等距候选也不会被接受。
            if best.distance < self.config.matching.ratio_threshold * runner_up.distance:
                accepted.append(_feature_match(best))
        return tuple(accepted)


def _match_details(
    template: FeatureSet,
    target: FeatureSet,
    start: float,
    stages: tuple[StageDiagnostics, ...],
    initial_matches: tuple[FeatureMatch, ...] = (),
    good_matches: tuple[FeatureMatch, ...] = (),
) -> SiftMatchDetails:
    final_stage = stages[-1]
    elapsed = elapsed_ms(start)
    diagnostics = MatchDiagnostics(
        feature_count_template=len(template.keypoints),
        feature_count_target=len(target.keypoints),
        initial_match_count=stages[0].output_count,
        ratio_test_match_count=final_stage.output_count if len(stages) == 2 else None,
        execution_time_ms=elapsed,
        failed_stage=final_stage.stage if final_stage.failure_code else None,
        failure_code=final_stage.failure_code,
        failure_reason=final_stage.failure_reason,
        stages=stages,
    )
    return SiftMatchDetails(
        result=MatchResult(
            algorithm=SIFTMatcher.name,
            template_keypoints=template.keypoints,
            target_keypoints=target.keypoints,
            matches=good_matches,
            execution_time_ms=elapsed,
            diagnostics=diagnostics,
            failure_reason=diagnostics.failure_reason,
        ),
        initial_matches=initial_matches,
    )
