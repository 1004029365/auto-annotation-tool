"""读取和校验算法实验参数。"""

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, PositiveInt, ValidationError

Probability = Annotated[float, Field(gt=0, lt=1)]
InlierRatio = Annotated[float, Field(ge=0, le=1)]
GeometricPointCount = Annotated[int, Field(ge=4)]


class ConfigSection(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class PreprocessingConfig(ConfigSection):
    grayscale: bool
    clahe_enabled: bool
    max_image_size: PositiveInt


class SiftConfig(ConfigSection):
    nfeatures: PositiveInt
    contrast_threshold: PositiveFloat
    edge_threshold: PositiveFloat
    sigma: PositiveFloat


class FlannConfig(ConfigSection):
    trees: PositiveInt
    checks: PositiveInt


class MatchingConfig(ConfigSection):
    ratio_threshold: Probability
    min_good_matches: GeometricPointCount


class RansacConfig(ConfigSection):
    reprojection_threshold: PositiveFloat
    max_iterations: PositiveInt
    confidence: Probability


class QualityConfig(ConfigSection):
    min_inlier_ratio: InlierRatio
    min_inlier_count: GeometricPointCount


class DebugConfig(ConfigSection):
    save_match_image: bool
    save_annotation_preview: bool


class AlgorithmConfig(ConfigSection):
    matcher: Literal["sift"]
    preprocessing: PreprocessingConfig
    sift: SiftConfig
    flann: FlannConfig
    matching: MatchingConfig
    ransac: RansacConfig
    quality: QualityConfig
    debug: DebugConfig


class AlgorithmFile(ConfigSection):
    algorithm: AlgorithmConfig


class AlgorithmConfigError(ValueError):
    """配置无法读取或字段不符合约束。"""


def load_algorithm_config(path: Path) -> AlgorithmConfig:
    """加载 UTF-8 YAML；失败时携带文件路径及解析或校验详情。"""
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        return AlgorithmFile.model_validate(document).algorithm
    except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as error:
        raise AlgorithmConfigError(f"Invalid algorithm configuration ({path}): {error}") from error
