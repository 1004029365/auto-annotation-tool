import cv2
import numpy as np
import pytest
from sift_synthetic import (
    correspondence_errors,
    make_repeated_texture,
    make_target,
    make_texture,
    make_unrelated_texture,
)

from app.core.matchers.sift import SIFTMatcher
from app.core.preprocessing.images import ImagePreprocessingError, prepare_image


@pytest.fixture(autouse=True)
def seed_flann():
    cv2.setRNGSeed(32)


@pytest.fixture(scope="module")
def matcher():
    return SIFTMatcher()


@pytest.fixture(scope="module")
def texture():
    return make_texture()


@pytest.mark.parametrize(
    ("scenario", "minimum_matches", "minimum_correct"),
    [
        ("same", 100, 0.99),
        ("rotation_22", 65, 0.91),
        ("rotation_-52", 65, 0.90),
        ("scale_0.65", 50, 0.88),
        ("scale_1.35", 65, 0.89),
        ("perspective", 65, 0.91),
        ("brightness", 85, 0.91),
        ("blur", 40, 0.73),
        ("occlusion", 65, 0.91),
    ],
)
def test_correspondences_against_known_geometry(
    matcher, texture, scenario, minimum_matches, minimum_correct
):
    target, matrix = make_target(texture, scenario)
    result = matcher.match_features(
        matcher.extract_features(texture), matcher.extract_features(target)
    )
    errors = correspondence_errors(result, matrix)
    assert result.failure_reason is None
    assert errors.size >= minimum_matches
    assert np.mean(errors <= 3.0) >= minimum_correct
    assert np.median(errors) <= 1.0
    diagnostics = result.diagnostics
    assert diagnostics.initial_match_count >= diagnostics.ratio_test_match_count == len(errors)
    assert diagnostics.ransac_inlier_count is None
    assert diagnostics.homography_matrix is None


def test_coordinate_restoration_and_descriptor_alignment(matcher, texture):
    config = matcher.config.model_copy(
        update={
            "preprocessing": matcher.config.preprocessing.model_copy(update={"max_image_size": 333})
        }
    )
    resized_matcher = SIFTMatcher(config)
    prepared = prepare_image(texture, config.preprocessing)
    width, height = prepared.original_size
    work_width, work_height = prepared.working_size
    assert (width, height) == (640, 460)
    assert (work_width, work_height) == (333, 239)
    params = config.sift
    native = cv2.SIFT_create(
        nfeatures=params.nfeatures,
        contrastThreshold=params.contrast_threshold,
        edgeThreshold=params.edge_threshold,
        sigma=params.sigma,
    )
    keypoints, descriptors = native.detectAndCompute(prepared.pixels, None)
    features = resized_matcher.extract_features(texture)
    assert features.descriptors.shape == (len(features.keypoints), 128)
    np.testing.assert_array_equal(features.descriptors, descriptors)
    work_points = np.array([point.pt for point in keypoints])
    expected = (work_points + 0.5) * [width / work_width, height / work_height] - 0.5
    np.testing.assert_allclose(features.keypoints, expected, atol=1e-5)

    target, matrix = make_target(texture, "perspective")
    result = resized_matcher.match_features(features, resized_matcher.extract_features(target))
    errors = correspondence_errors(result, matrix)
    assert errors.size > 30
    assert np.mean(errors <= 3.0) >= 0.8


def test_repeated_texture_is_ambiguous(matcher):
    texture = make_repeated_texture()
    target, matrix = make_target(texture, "repeated")
    result = matcher.match_features(
        matcher.extract_features(texture), matcher.extract_features(target)
    )
    errors = correspondence_errors(result, matrix)
    assert result.diagnostics.initial_match_count > 100
    assert result.match_count < result.diagnostics.initial_match_count * 0.2
    if errors.size:
        assert np.mean(errors <= 3.0) < 0.5


def test_unrelated_noise_does_not_meet_ratio_minimum(matcher, texture):
    result = matcher.match_features(
        matcher.extract_features(texture), matcher.extract_features(make_unrelated_texture())
    )
    assert result.diagnostics.feature_count_target > 0
    assert result.diagnostics.failure_code == "RATIO_MATCHES_INSUFFICIENT"


def test_unrelated_layouts_with_shared_motifs_can_pass_count_gate(matcher, texture):
    result = matcher.match_features(
        matcher.extract_features(texture), matcher.extract_features(make_texture(seed=202))
    )
    assert result.failure_reason is None
    assert result.match_count >= matcher.config.matching.min_good_matches
    assert result.diagnostics.homography_matrix is None


def test_preprocessing_color_clahe_and_invalid_input(matcher, texture):
    config = matcher.config.preprocessing
    color = prepare_image(texture, config.model_copy(update={"grayscale": False}))
    enhanced = prepare_image(
        texture, config.model_copy(update={"grayscale": False, "clahe_enabled": True})
    )
    assert color.pixels.shape == enhanced.pixels.shape == texture.shape
    assert not np.array_equal(enhanced.pixels, texture)
    with pytest.raises(ImagePreprocessingError, match="uint8"):
        matcher.extract_features(texture.astype(np.float32))
