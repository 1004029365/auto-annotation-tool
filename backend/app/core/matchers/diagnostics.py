"""匹配诊断与标注业务数据分离；None 表示尚未计算。"""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from app.core.geometry.types import Homography

ImageRole = Literal["template", "target"]


class MatchStage(StrEnum):
    READ = "read"
    PREPROCESS = "preprocess"
    EXTRACT = "extract"
    MATCH = "match"
    RATIO_TEST = "ratio_test"
    RANSAC = "ransac"
    HOMOGRAPHY = "homography"
    MASK_PROPAGATION = "mask_propagation"
    REFINEMENT_SELECTION = "refinement_selection"
    TRANSFORM = "transform"
    QUALITY = "quality"


class StageStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True, kw_only=True)
class StageDiagnostics:
    stage: MatchStage
    status: StageStatus
    image_role: ImageRole | None = None
    input_count: int | None = None
    output_count: int | None = None
    execution_time_ms: float | None = None
    failure_code: str | None = None
    failure_reason: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class MatchDiagnostics:
    """尺寸用 (宽, 高)；重投影误差用目标原图像素。"""

    template_path: Path | None = None
    target_path: Path | None = None
    template_size: tuple[int, int] | None = None
    target_size: tuple[int, int] | None = None
    template_working_size: tuple[int, int] | None = None
    target_working_size: tuple[int, int] | None = None
    feature_count_template: int | None = None
    feature_count_target: int | None = None
    initial_match_count: int | None = None
    ratio_test_match_count: int | None = None
    ransac_inlier_count: int | None = None
    ransac_outlier_count: int | None = None
    inlier_ratio: float | None = None
    reprojection_error: float | None = None
    homography_matrix: Homography | None = None
    execution_time_ms: float | None = None
    failed_stage: MatchStage | None = None
    failure_code: str | None = None
    failure_reason: str | None = None
    stages: tuple[StageDiagnostics, ...] = ()
