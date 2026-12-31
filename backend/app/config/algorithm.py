"""读取和校验算法实验参数。"""

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    ValidationError,
    model_validator,
)

Probability = Annotated[float, Field(gt=0, lt=1)]

InlierRatio = Annotated[float, Field(ge=0, le=1)]
GeometricPointCount = Annotated[int, Field(ge=4)]

# 人工新增的代码,
# Pydantic 中的 gt、ge、lt、le 分别表示大于、大于等于、小于、小于等于
NormalizedSize = Annotated[float, Field(gt=0, le=1)]


# 继承统一的配置校验规则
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


class MaskRectangle(ConfigSection):
    """按原图宽高归一化的矩形边界。"""

    x0: InlierRatio
    y0: InlierRatio
    x1: InlierRatio
    y1: InlierRatio

    @model_validator(mode="after")
    def validate_order(self) -> "MaskRectangle":
        if self.x0 >= self.x1 or self.y0 >= self.y1:
            raise ValueError("Mask rectangle requires x0 < x1 and y0 < y1")
        return self


# 人工新增的代码
# 用于描述一个可以旋转的矩形遮罩区域，ConfigSection是父类，说明继承于它
class MaskRotatedRectangle(ConfigSection):
    """按原图宽高归一化的旋转矩阵"""

    type: Literal["rotated_rect"]
    cx: InlierRatio  # cx 矩形中心的中心坐标，使用归一化坐标
    cy: InlierRatio
    width: NormalizedSize
    height: NormalizedSize
    angle: float = 0.0


# 人工修改过的
# 创建一个专门管理特征遮罩的配置对象
class FeatureMaskConfig(ConfigSection):
    include: list[MaskRectangle | MaskRotatedRectangle] = Field(default_factory=list)
    exclude: list[MaskRectangle | MaskRotatedRectangle] = Field(default_factory=list)


class SiftMasksConfig(ConfigSection):
    template_enabled: bool = True
    template: FeatureMaskConfig | None = None
    target: FeatureMaskConfig | None = None


class MaskPropagationConfig(ConfigSection):
    enabled: bool = False
    refine_matching: bool = False
    fallback_to_initial: bool = True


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
    min_inlier_coverage: InlierRatio = 0.05


class DebugConfig(ConfigSection):
    save_match_image: bool
    save_annotation_preview: bool


class AlgorithmConfig(ConfigSection):
    matcher: Literal["sift"]
    preprocessing: PreprocessingConfig
    sift: SiftConfig
    sift_masks: SiftMasksConfig = Field(default_factory=SiftMasksConfig)
    mask_propagation: MaskPropagationConfig = Field(default_factory=MaskPropagationConfig)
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
