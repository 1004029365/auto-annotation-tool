from dataclasses import replace

import pytest

from app.core.matchers.diagnostics import MatchDiagnostics
from app.services.pair_geometry import GeometryMetrics, GeometryPass
from app.services.refinement_quality import compare_refinement


@pytest.fixture
def initial():
    return GeometryPass(
        MatchDiagnostics(
            template_size=(640, 460),
            ransac_inlier_count=100,
            inlier_ratio=0.70,
            reprojection_error=0.70,
            homography_matrix=((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        ),
        GeometryMetrics(0.50, 0.40, 1.55),
    )


def test_refinement_prefers_improved_consistent_fit_and_keeps_initial_on_tie(initial):
    refined = replace(initial, diagnostics=replace(initial.diagnostics, inlier_ratio=0.80))
    decision = compare_refinement(initial, refined, 3.0)
    assert decision.accept and "inlier ratio" in decision.reason
    assert decision.max_projection_disagreement_px == 0

    decision = compare_refinement(initial, initial, 3.0)
    assert not decision.accept and "did not materially improve" in decision.reason


@pytest.mark.parametrize(
    ("section", "field", "value", "reason"),
    [
        ("diagnostics", "ransac_inlier_count", 79, "inlier count"),
        ("diagnostics", "reprojection_error", 1.05, "median reprojection error"),
        ("geometry", "p95_reprojection_error", 2.0, "P95 reprojection error"),
        ("geometry", "template_inlier_coverage", 0.39, "template coverage"),
        ("geometry", "target_inlier_coverage", 0.31, "target coverage"),
        ("diagnostics", "homography_matrix", ((1, 0, 4), (0, 1, 0), (0, 0, 1)), "disagree"),
    ],
)
def test_quality_regression_rejects_h2_even_with_more_inliers_by_ratio(
    initial, section, field, value, reason
):
    refined = replace(initial, diagnostics=replace(initial.diagnostics, inlier_ratio=0.90))
    refined = replace(refined, **{section: replace(getattr(refined, section), **{field: value})})
    decision = compare_refinement(initial, refined, 3.0)
    assert not decision.accept and reason in decision.reason


def test_rejects_h2_on_inlier_ratio_loss_even_with_more_inliers(initial):
    refined = replace(
        initial,
        diagnostics=replace(initial.diagnostics, inlier_ratio=0.60, ransac_inlier_count=118),
    )
    decision = compare_refinement(initial, refined, 3.0)
    assert not decision.accept and "inlier ratio" in decision.reason
