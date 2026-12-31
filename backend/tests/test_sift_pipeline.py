import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml
from sift_synthetic import make_target, make_texture

from app.core.matchers.diagnostics import MatchStage
from app.core.matchers.pipeline import inspect_sift_pair
from app.core.matchers.sift import SIFTMatcher
from app.core.matchers.visualization import save_debug_images
from app.core.preprocessing.images import read_image


def write_image(path: Path, image: np.ndarray) -> Path:
    success, encoded = cv2.imencode(path.suffix, image)
    assert success
    path.write_bytes(encoded.tobytes())
    return path


def test_disk_pipeline_and_debug_outputs(tmp_path):
    template = write_image(tmp_path / "模板 图.png", make_texture())
    target = write_image(tmp_path / "目标 图.jpg", make_texture())
    destination = tmp_path / "调试 图"
    inspection = inspect_sift_pair(template, target, SIFTMatcher())
    diagnostics = inspection.result.diagnostics
    assert inspection.result.failure_reason is None
    assert diagnostics.template_size == diagnostics.target_size == (640, 460)
    assert diagnostics.target_working_size == (640, 460)
    assert [item.stage for item in diagnostics.stages] == [
        MatchStage.READ,
        MatchStage.READ,
        MatchStage.PREPROCESS,
        MatchStage.PREPROCESS,
        MatchStage.EXTRACT,
        MatchStage.EXTRACT,
        MatchStage.MATCH,
        MatchStage.RATIO_TEST,
    ]
    assert all(item.execution_time_ms >= 0 for item in diagnostics.stages)
    assert [item.image_role for item in diagnostics.stages[:6]] == ["template", "target"] * 3

    paths = save_debug_images(inspection, destination)
    assert {path.name for path in paths} == {
        "template_keypoints.png",
        "template_mask.png",
        "target_keypoints.png",
        "initial_matches.png",
        "ratio_matches.png",
    }
    assert all(path.parent.parent == destination for path in paths)
    assert all(read_image(path).shape[0] == 460 for path in paths)
    assert save_debug_images(inspection, destination)[0].parent != paths[0].parent


@pytest.mark.parametrize(
    ("contents", "reason"),
    [(None, "does not exist"), (b"", "empty"), (b"not a JPEG", "Corrupt or unsupported")],
)
def test_invalid_target_stops_after_read(tmp_path, contents, reason):
    template = write_image(tmp_path / "template.png", make_texture())
    target = tmp_path / "invalid.jpg"
    if contents is not None:
        target.write_bytes(contents)
    result = inspect_sift_pair(template, target, SIFTMatcher()).result
    diagnostics = result.diagnostics
    assert diagnostics.template_size == (640, 460)
    assert diagnostics.target_size is None
    assert diagnostics.feature_count_template is None
    assert diagnostics.initial_match_count is None
    assert diagnostics.failed_stage == MatchStage.READ
    assert diagnostics.failure_code == "TARGET_IMAGE_UNREADABLE"
    assert reason in result.failure_reason
    assert len(diagnostics.stages) == 2


def test_blank_target_has_measured_zero_but_no_match_stage(tmp_path):
    template = write_image(tmp_path / "template.png", make_texture())
    target = write_image(tmp_path / "blank.png", np.full((460, 640), 128, dtype=np.uint8))
    result = inspect_sift_pair(template, target, SIFTMatcher()).result
    assert result.diagnostics.feature_count_template > 0
    assert result.diagnostics.feature_count_target == 0
    assert result.diagnostics.failed_stage == MatchStage.EXTRACT
    assert result.diagnostics.failure_code == "TARGET_FEATURES_EMPTY"
    assert result.diagnostics.initial_match_count is None


def test_cli_reports_real_counts_and_exit_codes(tmp_path):
    image = write_image(tmp_path / "命令行 图.png", make_texture())
    backend = Path(__file__).resolve().parents[1]
    defaults = backend.parent / "config" / "algorithm.yaml"
    document = yaml.safe_load(defaults.read_text(encoding="utf-8"))
    document["algorithm"]["mask_propagation"] = {"enabled": False}
    config = tmp_path / "first-pass.yaml"
    config.write_text(yaml.safe_dump(document), encoding="utf-8")
    command = [
        sys.executable,
        "-m",
        "app.cli",
        "match",
        "--no-debug",
        "--config",
        str(config),
        "--template",
        str(image),
    ]
    success = subprocess.run(
        [*command, "--target", str(image)], cwd=backend, capture_output=True, check=True
    )
    report = json.loads(success.stdout)
    assert report["status"] == "matched"
    assert report["diagnostics"]["ratio_test_match_count"] > 100
    assert report["debug_images"] == []

    failure = subprocess.run(
        [*command, "--target", str(tmp_path / "missing.png")],
        cwd=backend,
        capture_output=True,
        check=False,
    )
    assert failure.returncode == 2
    report = json.loads(failure.stdout)
    assert report["diagnostics"]["failure_code"] == "TARGET_IMAGE_UNREADABLE"
    assert report["diagnostics"]["ratio_test_match_count"] is None


def test_cli_geometry_checks_generated_perspective_pair(tmp_path):
    template_image = make_texture()
    target_image, expected_matrix = make_target(template_image, "perspective")
    template = write_image(tmp_path / "template.png", template_image)
    target = write_image(tmp_path / "target.png", target_image)
    backend = Path(__file__).resolve().parents[1]
    command = [
        sys.executable,
        "-m",
        "app.cli",
        "match",
        "--geometry",
        "--no-debug",
        "--template",
        str(template),
        "--target",
        str(target),
    ]
    success = subprocess.run(command, cwd=backend, capture_output=True, check=True)
    report = json.loads(success.stdout)
    assert report["status"] == "verified"
    diagnostics = report["diagnostics"]
    assert diagnostics["inlier_ratio"] > 0.5
    assert diagnostics["reprojection_error"] < 1
    assert report["geometry"]["p95_reprojection_error"] <= 3
    probes = np.float64([[[44, 52], [590, 398], [325, 231]]])
    expected = cv2.perspectiveTransform(probes, expected_matrix)
    projected = cv2.perspectiveTransform(probes, np.float64(diagnostics["homography_matrix"]))
    assert np.linalg.norm(projected - expected, axis=2).max() < 2

    config = tmp_path / "strict-coverage.yaml"
    defaults = (backend.parent / "config" / "algorithm.yaml").read_text(encoding="utf-8")
    config.write_text(
        defaults.replace("min_inlier_coverage: 0.05", "min_inlier_coverage: 1.0"), encoding="utf-8"
    )
    failure = subprocess.run(
        [*command, "--config", str(config)], cwd=backend, capture_output=True, check=False
    )
    assert failure.returncode == 2
    report = json.loads(failure.stdout)
    assert report["status"] == "failed"
    assert report["diagnostics"]["homography_matrix"] is None
    assert report["diagnostics"]["failure_code"] == "HOMOGRAPHY_COVERAGE_INSUFFICIENT"
