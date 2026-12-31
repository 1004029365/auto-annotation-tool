import json
import sys
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml
from sift_synthetic import make_target, make_texture
from test_sift_pipeline import write_image

from app import cli
from app.config.algorithm import AlgorithmConfig, load_algorithm_config
from app.core.matchers.base import FeatureSet
from app.core.matchers.diagnostics import StageStatus
from app.core.matchers.pipeline import inspect_sift_pair
from app.core.matchers.sift import SIFTMatcher
from app.services.pair_propagation import run_mask_propagation


class TrackingMatcher(SIFTMatcher):
    def __init__(self, config, *, fail_refinement=False, ignore_refinement_mask=False):
        super().__init__(config)
        self.fail_refinement = fail_refinement
        self.ignore_refinement_mask = ignore_refinement_mask
        self.extractions = []
        self.template_features = []
        self.target_features = []

    def extract_prepared_features(self, image, *, mask=None):
        self.extractions.append((image, mask))
        if self.fail_refinement and len(self.extractions) == 3:
            return FeatureSet(keypoints=())
        if self.ignore_refinement_mask and len(self.extractions) == 3:
            return super().extract_prepared_features(image)
        return super().extract_prepared_features(image, mask=mask)

    def match_with_candidates(self, template, target):
        self.template_features.append(template)
        self.target_features.append(target)
        return super().match_with_candidates(template, target)


def _configuration(*, refine=True, manual=False, fallback=True, enabled=True):
    document = SIFTMatcher().config.model_dump()
    document["preprocessing"]["max_image_size"] = 451
    document["sift_masks"] = {
        "template": {
            "exclude": [
                {"x0": 0.0, "y0": 0.90, "x1": 1.0, "y1": 1.0},
                {
                    "type": "rotated_rect",
                    "cx": 0.46,
                    "cy": 0.51,
                    "width": 0.23,
                    "height": 0.16,
                    "angle": 30.0,
                },
            ]
        },
        "target": {"exclude": [{"x0": 0.0, "y0": 0.0, "x1": 0.21, "y1": 1.0}]} if manual else None,
    }
    document["mask_propagation"] = {
        "enabled": enabled,
        "refine_matching": refine,
        "fallback_to_initial": fallback,
    }
    return AlgorithmConfig.model_validate(document)


@pytest.fixture
def perspective_pair(tmp_path):
    template = make_texture()
    target, truth = make_target(template, "perspective")
    target = cv2.copyMakeBorder(target, 0, 27, 0, 43, cv2.BORDER_CONSTANT, value=(34, 34, 34))
    return (
        write_image(tmp_path / "template.png", template),
        write_image(tmp_path / "target.png", target),
        truth,
    )


def _assert_close_to_truth(matrix, truth):
    probes = np.float64([[[56, 50], [576, 394], [325, 233]]])
    expected = cv2.perspectiveTransform(probes, truth)
    actual = cv2.perspectiveTransform(probes, np.float64(matrix))
    assert np.linalg.norm(expected - actual, axis=2).max() < 2.0


def test_refinement_reuses_template_and_intersects_manual_target_mask(perspective_pair):
    template, target, truth = perspective_pair
    matcher = TrackingMatcher(_configuration(manual=True))
    cv2.setRNGSeed(32)
    initial = inspect_sift_pair(template, target, matcher)
    outcome = run_mask_propagation(initial, matcher)
    report = outcome.report
    assert report.transfer.status == StageStatus.SUCCEEDED
    assert report.transfer.manual_target_mask_combined
    assert len(matcher.extractions) == 3
    first_target, manual = matcher.extractions[1]
    refined_target, effective = matcher.extractions[2]
    assert manual is initial.target_mask and manual is not None
    assert first_target is refined_target
    assert matcher.template_features[0] is matcher.template_features[1]
    assert matcher.target_features[0].descriptors is not matcher.target_features[1].descriptors
    assert report.initial.diagnostics.template_working_size == (451, 324)
    assert report.initial.diagnostics.target_working_size == (451, 322)
    assert effective is outcome.effective_mask
    np.testing.assert_array_equal(effective, np.minimum(manual, outcome.projected_mask))
    assert 0 < report.transfer.effective_allowed_ratio < report.transfer.projected_allowed_ratio
    assert report.refined is not None
    assert report.refinement_status == StageStatus.SUCCEEDED
    assert report.initial_target_feature_count == len(initial.result.target_keypoints)
    assert report.refined_target_feature_count == len(outcome.refined_match.target_keypoints) > 0
    assert report.refined_target_excluded_count == 0
    width, height = refined_target.original_size
    rows, cols = effective.shape
    for x, y in outcome.refined_match.target_keypoints:
        col = int((x + 0.5) * cols / width)
        row = int((y + 0.5) * rows / height)
        assert 0 <= col < cols and 0 <= row < rows and effective[row, col] == 255
    for match_pass in (report.initial, report.refined):
        diagnostics = match_pass.diagnostics
        assert diagnostics.feature_count_template > 0 and diagnostics.feature_count_target > 0
        assert diagnostics.execution_time_ms > 0 and diagnostics.ransac_inlier_count > 15
        assert match_pass.geometry.p95_reprojection_error < 3
        _assert_close_to_truth(diagnostics.homography_matrix, truth)
    _assert_close_to_truth(report.final_homography_matrix, truth)


def test_center_check_detects_an_ignored_mask(perspective_pair):
    template, target, _ = perspective_pair
    matcher = TrackingMatcher(_configuration(manual=True), ignore_refinement_mask=True)
    cv2.setRNGSeed(32)
    outcome = run_mask_propagation(inspect_sift_pair(template, target, matcher), matcher)
    assert outcome.report.transfer.status == StageStatus.SUCCEEDED
    assert outcome.report.refined_target_excluded_count > 0


def test_refinement_selects_h2_when_projected_mask_removes_duplicate_features(tmp_path):
    texture = make_texture()
    scene = np.full((492, 1024, 3), 34, np.uint8)
    scene[16:476, 16:656] = texture
    # 裁取局部重复纹理放在投影区域之外，制造一批首轮不能消歧的近邻。
    scene[16:476, 704:1008] = texture[:, :304]
    template = write_image(tmp_path / "template.png", texture)
    target = write_image(tmp_path / "target.png", scene)
    config = _configuration()
    config.preprocessing.max_image_size = 2048
    matcher = SIFTMatcher(config)
    cv2.setRNGSeed(32)
    outcome = run_mask_propagation(inspect_sift_pair(template, target, matcher), matcher)
    report = outcome.report
    assert report.selected_pass == "refined", report.selection_reason + str(report.fallback_reason)
    assert (
        report.refined.diagnostics.ransac_inlier_count
        > report.initial.diagnostics.ransac_inlier_count
    )
    assert report.final_homography_matrix == report.refined.diagnostics.homography_matrix
    truth = np.float64([[1, 0, 16], [0, 1, 16], [0, 0, 1]])
    _assert_close_to_truth(report.final_homography_matrix, truth)


@pytest.mark.parametrize("allow_fallback", [True, False])
def test_second_pass_failure_preserves_h1_only_when_fallback_enabled(
    perspective_pair, allow_fallback
):
    template, target, truth = perspective_pair
    matcher = TrackingMatcher(_configuration(fallback=allow_fallback), fail_refinement=True)
    cv2.setRNGSeed(32)
    initial = inspect_sift_pair(template, target, matcher)
    assert matcher.extractions[1][1] is None
    outcome = run_mask_propagation(initial, matcher)
    report = outcome.report
    h1 = report.initial.diagnostics.homography_matrix
    _assert_close_to_truth(h1, truth)
    assert report.transfer.status == StageStatus.SUCCEEDED
    assert report.refined.diagnostics.feature_count_target == 0
    assert report.refinement_status == StageStatus.FAILED
    assert report.refined_target_feature_count == report.refined_target_excluded_count == 0
    assert report.refined.diagnostics.failure_code == "TARGET_FEATURES_EMPTY"
    assert report.refined.diagnostics.homography_matrix is None
    assert report.fallback_used is allow_fallback
    if allow_fallback:
        assert report.selected_pass == "initial"
        assert report.final_homography_matrix == outcome.final.diagnostics.homography_matrix == h1
        assert "No SIFT features" in report.fallback_reason
    else:
        assert report.selected_pass is None
        assert report.final_homography_matrix is None
        assert outcome.final.diagnostics.failure_code == "TARGET_FEATURES_EMPTY"


def test_unverified_first_pass_does_not_propagate(perspective_pair):
    template, target, _ = perspective_pair
    config = _configuration()
    config.quality.min_inlier_coverage = 1.0
    matcher = TrackingMatcher(config)
    initial = inspect_sift_pair(template, target, matcher)
    assert initial.result.failure_reason is None
    outcome = run_mask_propagation(initial, matcher)
    assert outcome.report.transfer.status == StageStatus.SKIPPED
    assert outcome.report.refined is None and outcome.projected_mask is None
    assert outcome.final.diagnostics.failure_code == "HOMOGRAPHY_COVERAGE_INSUFFICIENT"
    assert outcome.final.diagnostics.homography_matrix is None
    assert len(matcher.extractions) == 2


def test_first_pass_missing_target_stops_before_projection(perspective_pair):
    template, target, _ = perspective_pair
    matcher = TrackingMatcher(_configuration())
    initial = inspect_sift_pair(template, target.with_name("missing.png"), matcher)
    outcome = run_mask_propagation(initial, matcher)
    assert outcome.report.transfer.status == StageStatus.SKIPPED
    assert outcome.final.diagnostics.failure_code == "TARGET_IMAGE_UNREADABLE"
    assert not matcher.extractions and outcome.report.refined is None


def test_no_template_mask_preserves_initial_matrix_and_reports_skip(perspective_pair):
    template, target, _ = perspective_pair
    config = _configuration()
    config.sift_masks.template = None
    matcher = TrackingMatcher(config)
    initial = inspect_sift_pair(template, target, matcher)
    outcome = run_mask_propagation(initial, matcher)
    assert outcome.report.selected_pass == "initial"
    assert outcome.report.transfer.status == StageStatus.SKIPPED
    assert outcome.report.fallback_reason == "No template mask is configured"
    assert len(matcher.extractions) == 2


def test_template_mask_switch_skips_propagation_and_keeps_manual_target_mask(
    perspective_pair, tmp_path
):
    template, target, _ = perspective_pair
    document = _configuration(manual=True, fallback=False).model_dump()
    masks = document["sift_masks"]
    del masks["template_enabled"]
    config_path = tmp_path / "algorithm.yaml"
    config_path.write_text(yaml.safe_dump({"algorithm": document}), encoding="utf-8")
    enabled_config = load_algorithm_config(config_path)
    assert enabled_config.sift_masks.template_enabled
    enabled = inspect_sift_pair(template, target, SIFTMatcher(enabled_config))

    masks["template_enabled"] = False
    config_path.write_text(yaml.safe_dump({"algorithm": document}), encoding="utf-8")
    disabled_config = load_algorithm_config(config_path)
    assert disabled_config.sift_masks.template == enabled_config.sift_masks.template
    matcher = TrackingMatcher(disabled_config)
    disabled = inspect_sift_pair(template, target, matcher)
    assert enabled.template_mask is not None
    assert disabled.template_mask is None and matcher.extractions[0][1] is None
    assert len(disabled.result.template_keypoints) > len(enabled.result.template_keypoints)
    assert disabled.target_mask is not None
    np.testing.assert_array_equal(disabled.target_mask, enabled.target_mask)
    assert disabled.result.target_keypoints == enabled.result.target_keypoints

    outcome = run_mask_propagation(disabled, matcher)
    assert outcome.report.transfer.status == StageStatus.SKIPPED
    assert outcome.report.transfer.failure_reason == "Template mask is disabled"
    assert outcome.projected_mask is None and len(matcher.extractions) == 2
    assert outcome.report.refinement_status == StageStatus.SKIPPED
    assert outcome.report.selected_pass == "initial" and not outcome.report.fallback_used
    assert outcome.final.diagnostics.homography_matrix is not None


def test_empty_manual_intersection_stops_before_refining(perspective_pair):
    template, target, _ = perspective_pair
    matcher = TrackingMatcher(_configuration())
    initial = inspect_sift_pair(template, target, matcher)
    # 模拟首轮取得 H1 后，投影区与目标可用区完全无交集的边界情况。
    width, height = initial.result.diagnostics.target_working_size
    no_overlap = replace(initial, target_mask=np.zeros((height, width), np.uint8))
    outcome = run_mask_propagation(no_overlap, matcher)
    assert outcome.report.transfer.status == StageStatus.FAILED
    assert outcome.report.transfer.projected_allowed_ratio > 0
    assert outcome.report.transfer.effective_allowed_ratio == 0
    assert outcome.report.refined is None and len(matcher.extractions) == 2
    assert outcome.report.selected_pass == "initial"


@pytest.mark.parametrize("mode", ["absent", "disabled", "propagate", "refine"])
def test_cli_modes_and_debug_outputs(perspective_pair, tmp_path, monkeypatch, capsys, mode):
    template, target, truth = perspective_pair
    active = mode in {"propagate", "refine"}
    config = _configuration(enabled=active, refine=mode == "refine", manual=mode == "refine")
    document = config.model_dump()
    if mode == "absent":
        del document["mask_propagation"]
    config_path = tmp_path / "algorithm.yaml"
    config_path.write_text(yaml.safe_dump({"algorithm": document}), encoding="utf-8")
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.cli",
            "match",
            "--template",
            str(template),
            "--target",
            str(target),
            "--config",
            str(config_path),
            "--debug",
        ],
    )
    cv2.setRNGSeed(32)
    assert cli.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == ("verified" if active else "matched")
    debug = {Path(path).name: path for path in report["debug_images"]}
    original_names = {
        "template_mask.png",
        "template_keypoints.png",
        "target_keypoints.png",
        "initial_matches.png",
        "ratio_matches.png",
    }
    if not active:
        assert "mask_propagation" not in report and "geometry" not in report
        assert set(debug) == original_names
        return
    propagation = report["mask_propagation"]
    assert propagation["enabled"] and propagation["transfer"]["status"] == "succeeded"
    assert propagation["final_homography_matrix"] == report["diagnostics"]["homography_matrix"]
    _assert_close_to_truth(propagation["final_homography_matrix"], truth)
    new_names = {
        "target_initial_keypoints.png",
        "target_propagated_mask.png",
        "target_propagated_mask_overlay.png",
    }
    assert (
        Path(debug["target_initial_keypoints.png"]).read_bytes()
        == Path(debug["target_keypoints.png"]).read_bytes()
    )
    assert propagation["initial_target_feature_count"] > 0
    if mode == "refine":
        assert propagation["refined"]["geometry"] is not None
        assert propagation["refinement_status"] == "succeeded"
        assert propagation["refined_target_feature_count"] > 0
        assert propagation["refined_target_excluded_count"] == 0
        new_names |= {
            "target_mask.png",
            "target_combined_mask.png",
            "refined_matches.png",
            "target_refined_keypoints.png",
            "target_refined_keypoints_overlay.png",
        }
        refined = cv2.imread(debug["target_refined_keypoints.png"])
        refined_overlay = cv2.imread(debug["target_refined_keypoints_overlay.png"])
        assert not np.array_equal(refined, cv2.imread(debug["target_initial_keypoints.png"]))
        assert refined_overlay[-20, -20, 2] > refined[-20, -20, 2]
    else:
        assert propagation["refined"] is None and propagation["selected_pass"] == "initial"
        assert propagation["refinement_status"] == "skipped"
        assert propagation["refined_target_excluded_count"] is None
    assert set(debug) == original_names | new_names
    binary = cv2.imread(debug["target_propagated_mask.png"], cv2.IMREAD_UNCHANGED)
    overlay = cv2.imread(debug["target_propagated_mask_overlay.png"])
    original = cv2.imread(str(target))
    assert binary.shape == (322, 451) and set(np.unique(binary)) == {0, 255}
    assert overlay.shape == original.shape
    assert overlay[-20, -20, 2] > original[-20, -20, 2]


@pytest.mark.parametrize("yaml_enabled", [False, True])
def test_cli_mask_propagation_override(
    perspective_pair, tmp_path, monkeypatch, capsys, yaml_enabled
):
    template, target, _ = perspective_pair
    config = _configuration(enabled=yaml_enabled, refine=True, manual=True)
    config_path = tmp_path / "algorithm.yaml"
    yaml_text = yaml.safe_dump({"algorithm": config.model_dump()})
    config_path.write_text(yaml_text, encoding="utf-8")
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    flag = "--no-mask-propagation" if yaml_enabled else "--mask-propagation"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.cli",
            "match",
            "--config",
            str(config_path),
            "--template",
            str(template),
            "--target",
            str(target),
            "--geometry",
            "--debug",
            flag,
        ],
    )
    cv2.setRNGSeed(32)
    assert cli.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "verified"
    assert report["diagnostics"]["homography_matrix"] is not None
    debug_names = {Path(path).name for path in report["debug_images"]}
    assert {"template_mask.png", "target_mask.png"} <= debug_names
    if yaml_enabled:
        assert "mask_propagation" not in report
        assert "target_propagated_mask.png" not in debug_names
        assert "target_refined_keypoints.png" not in debug_names
    else:
        assert report["mask_propagation"]["refinement_status"] == "succeeded"
        assert {"target_propagated_mask.png", "target_refined_keypoints.png"} <= debug_names
    assert config_path.read_text(encoding="utf-8") == yaml_text
