import cv2
import numpy as np
import pytest

from app.config.algorithm import QualityConfig, RansacConfig
from app.core.geometry.homography import HomographyError, estimate_homography
from app.core.matchers.base import FeatureMatch, MatchResult
from app.core.matchers.diagnostics import MatchDiagnostics, MatchStage
from app.services.pair_geometry import validate_pair_geometry

RANSAC = RansacConfig(reprojection_threshold=3.0, max_iterations=2000, confidence=0.995)
QUALITY = QualityConfig(min_inlier_count=15, min_inlier_ratio=0.5)
TRUE_MATRIX = np.array([[0.91, -0.06, 34], [0.04, 0.89, 25], [0.0002, -0.0001, 1]])


def grid(x_range=(50, 570), y_range=(30, 410)):
    return tuple(
        (float(x), float(y)) for x in np.linspace(*x_range, 6) for y in np.linspace(*y_range, 5)
    )


def project(points, matrix=TRUE_MATRIX):
    xy = cv2.perspectiveTransform(np.float64(points).reshape(-1, 1, 2), matrix).reshape(-1, 2)
    return tuple((float(x), float(y)) for x, y in xy)


def inspect(source, target):
    match = MatchResult(
        algorithm="synthetic",
        template_keypoints=source,
        target_keypoints=target,
        matches=tuple(FeatureMatch(template_index=i, target_index=i) for i in range(len(source))),
        execution_time_ms=0,
        diagnostics=MatchDiagnostics(template_size=(640, 460), target_size=(640, 460)),
    )
    return validate_pair_geometry(match, RANSAC, QUALITY)


def test_known_perspective_rejects_interleaved_outliers_and_repeated_endpoint():
    source = grid()
    target = list(project(source))
    outlier_indices = {2, 9, 13, 23, 29}
    for index in outlier_indices:
        x, y = target[index]
        target[index] = (x + 98, y - 47)
    target = tuple(target)
    # 不同模板点也不能用同一个目标像素位置重复计票。
    source += ((400.0, 440.0), source[0])
    target += (target[0], target[0])
    estimate = estimate_homography(source, target, **RANSAC.model_dump())
    assert estimate.inlier_mask == tuple(i not in outlier_indices for i in range(30)) + (
        False,
        False,
    )
    probes = ((12, 22), (620, 438), (320, 213))
    np.testing.assert_allclose(
        project(probes, np.asarray(estimate.matrix)), project(probes), atol=0.01
    )
    diagnostics, metrics = inspect(source, target)
    assert diagnostics.homography_matrix is not None
    assert diagnostics.ransac_inlier_count == 25
    assert diagnostics.ransac_outlier_count == 7
    assert diagnostics.inlier_ratio == 25 / 32
    assert diagnostics.reprojection_error < 0.01
    assert metrics.p95_reprojection_error < 0.01


@pytest.mark.parametrize(
    "source",
    [
        ((0, 0),) * 20,
        tuple((x, 2 * x) for x in range(20)),
        tuple((x, 2 * x + 1e-6 * (x % 2)) for x in range(20)),
    ],
)
def test_degenerate_points_fail_before_quality(source):
    diagnostics, metrics = inspect(source, source)
    assert diagnostics.failed_stage == MatchStage.RANSAC
    assert diagnostics.failure_code == "HOMOGRAPHY_ESTIMATION_FAILED"
    assert diagnostics.ransac_inlier_count is None
    assert diagnostics.homography_matrix is None
    assert metrics is None


@pytest.mark.parametrize("target_cluster", [False, True])
def test_low_coverage_rejects_even_perfect_fit(target_cluster):
    wide = grid()
    cluster = grid((120, 150), (130, 155))
    diagnostics, metrics = inspect(wide, cluster) if target_cluster else inspect(cluster, wide)
    assert diagnostics.ransac_inlier_count == 30
    assert diagnostics.failed_stage == MatchStage.QUALITY
    assert diagnostics.failure_code == "HOMOGRAPHY_COVERAGE_INSUFFICIENT"
    assert diagnostics.homography_matrix is None
    assert (metrics.target_inlier_coverage < 0.05) == target_cluster
    assert (metrics.template_inlier_coverage < 0.05) != target_cluster


def test_low_inlier_ratio_is_rejected_despite_broad_fit():
    rng = np.random.default_rng(67)
    good_source = grid()
    good_target = project(good_source)
    source = good_source + tuple(map(tuple, rng.uniform((0, 0), (640, 460), (40, 2))))
    target = good_target + tuple(map(tuple, rng.uniform((0, 0), (640, 460), (40, 2))))
    diagnostics, metrics = inspect(source, target)
    assert diagnostics.ransac_inlier_count >= 15
    assert diagnostics.inlier_ratio < 0.5
    assert min(metrics.template_inlier_coverage, metrics.target_inlier_coverage) > 0.05
    assert diagnostics.failure_code == "HOMOGRAPHY_INLIERS_INSUFFICIENT"
    assert diagnostics.homography_matrix is None


def test_nonfinite_point_rejected():
    source = grid()
    target = ((float("nan"), 0.0), *source[1:])
    with pytest.raises(HomographyError, match="finite"):
        estimate_homography(source, target, **RANSAC.model_dump())


def test_projection_with_horizon_inside_template_is_rejected():
    source = grid((40, 260), (35, 390))
    matrix = np.array([[0.3, 0, 0], [0, 0.3, 0], [-1 / 380, 0, 1]])
    target = project(source, matrix)
    diagnostics, _ = inspect(source, target)
    assert diagnostics.failure_code == "HOMOGRAPHY_CROSSES_HORIZON"
    assert diagnostics.homography_matrix is None
