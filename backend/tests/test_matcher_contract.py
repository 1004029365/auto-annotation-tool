import numpy as np
import pytest

from app.core.matchers.base import FeatureSet
from app.core.matchers.sift import SIFTMatcher


def test_unimplemented_matcher_fails_explicitly():
    matcher = SIFTMatcher()
    with pytest.raises(NotImplementedError, match="feature extraction"):
        matcher.extract_features(np.zeros((8, 8), dtype=np.uint8))
    with pytest.raises(NotImplementedError, match="feature matching"):
        matcher.match_features(FeatureSet(keypoints=()), FeatureSet(keypoints=()))
