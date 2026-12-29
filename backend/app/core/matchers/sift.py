"""SIFT 实现入口；当前阶段只建立接口。"""

from numpy import uint8
from numpy.typing import NDArray

from app.core.matchers.base import FeatureMatcher, FeatureSet, MatchResult


class SIFTMatcher(FeatureMatcher):
    name = "sift"

    def extract_features(self, image: NDArray[uint8]) -> FeatureSet:
        """尚不能提取特征；输入约定见 FeatureMatcher。"""
        raise NotImplementedError("SIFT feature extraction is not implemented")

    def match_features(self, template: FeatureSet, target: FeatureSet) -> MatchResult:
        """尚不能执行 FLANN 或 Ratio Test。"""
        raise NotImplementedError("SIFT feature matching is not implemented")
