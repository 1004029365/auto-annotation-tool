import numpy as np
import pytest

from app.core.annotation.transform import transform_polygon
from app.core.matchers.base import FeatureSet
from app.core.matchers.diagnostics import MatchStage
from app.core.matchers.sift import SIFTMatcher


def test_no_feature_case_fails_explicitly():
    matcher = SIFTMatcher()
    features = matcher.extract_features(np.zeros((64, 64), dtype=np.uint8))
    assert features.keypoints == ()
    assert features.descriptors is None
    result = matcher.match_features(features, features)
    assert result.diagnostics.failed_stage == MatchStage.MATCH
    assert result.diagnostics.failure_code == "TEMPLATE_FEATURES_EMPTY"
    assert result.diagnostics.initial_match_count is None
    assert result.diagnostics.ratio_test_match_count is None


def test_annotation_transform_remains_unimplemented():
    with pytest.raises(NotImplementedError, match="polygon"):
        transform_polygon((), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))


def test_single_target_neighbor_is_counted_but_not_accepted():
    matcher = SIFTMatcher()
    single = FeatureSet(keypoints=((2, 3),), descriptors=np.zeros((1, 128), dtype=np.float32))
    result = matcher.match_features(single, single)
    assert result.diagnostics.initial_match_count == 1
    assert result.diagnostics.ratio_test_match_count == 0
    assert result.diagnostics.failure_code == "RATIO_MATCHES_INSUFFICIENT"


def test_descriptor_rows_must_align_before_matching():
    matcher = SIFTMatcher()
    invalid = FeatureSet(keypoints=((0, 0), (1, 1)), descriptors=np.zeros((1, 128), np.float32))
    result = matcher.match_features(invalid, invalid)
    assert result.diagnostics.failure_code == "TEMPLATE_DESCRIPTORS_INVALID"
    assert result.diagnostics.initial_match_count is None
