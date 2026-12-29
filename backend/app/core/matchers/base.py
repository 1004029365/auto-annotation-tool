"""算法入口，不依赖 Web、数据库或外部标注 JSON。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from numpy import float32, uint8
from numpy.typing import NDArray

from app.core.geometry.types import PixelPoint
from app.core.matchers.diagnostics import MatchDiagnostics


@dataclass(frozen=True, slots=True, kw_only=True)
class FeatureSet:
    """特征点均对应原始输入图像；描述子行与特征点索引一一对应。"""

    keypoints: tuple[PixelPoint, ...]
    descriptors: NDArray[float32] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class FeatureMatch:
    template_index: int
    target_index: int
    confidence: float | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class MatchResult:
    """失败时必须提供具体原因；索引分别指向模板与目标特征点。"""

    algorithm: str
    template_keypoints: tuple[PixelPoint, ...]
    target_keypoints: tuple[PixelPoint, ...]
    matches: tuple[FeatureMatch, ...]
    execution_time_ms: float
    diagnostics: MatchDiagnostics
    failure_reason: str | None = None

    @property
    def match_count(self) -> int:
        return len(self.matches)


class FeatureMatcher(ABC):
    name: str

    @abstractmethod
    def extract_features(self, image: NDArray[uint8]) -> FeatureSet:
        """从原始 uint8 灰度 (H×W) 或 BGR (H×W×3) 图像提取特征。

        返回原始图片像素位置；提取失败应抛出具体异常。
        """

    @abstractmethod
    def match_features(self, template: FeatureSet, target: FeatureSet) -> MatchResult:
        """匹配模板和目标描述子，返回索引、耗时及诊断；失败给出明确原因。"""
