import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml
from sift_synthetic import correspondence_errors, make_texture, make_watermarked_pair
from test_sift_pipeline import write_image

from app.config.algorithm import AlgorithmConfigError, FeatureMaskConfig, load_algorithm_config
from app.config.settings import Settings
from app.core.matchers.pipeline import inspect_sift_pair
from app.core.matchers.sift import SIFTMatcher
from app.core.matchers.visualization import save_debug_images
from app.core.preprocessing.images import prepare_image, read_image
from app.core.preprocessing.masks import build_feature_mask


def _config_file(path, *, template=None, target=None):
    config = yaml.safe_load(Settings().algorithm_path.read_text(encoding="utf-8"))
    config["algorithm"]["sift_masks"] = {"template": template, "target": target}
    config["algorithm"]["mask_propagation"] = {"enabled": False}
    config["algorithm"]["preprocessing"]["max_image_size"] = 333
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def _region(x0, y0, x1, y1):
    return dict(x0=x0, y0=y0, x1=x1, y1=y1)


def test_union_includes_and_subtracts_exclusions_at_working_pixel_centers():
    matcher = SIFTMatcher()
    prep_config = matcher.config.preprocessing.model_copy(update={"max_image_size": 333})
    prepared = prepare_image(make_texture(), prep_config)
    assert prepared.working_size == (333, 239)
    config = FeatureMaskConfig.model_validate(
        {
            "include": [_region(0, 0, 0.32, 1), _region(0.66, 0, 1, 1)],
            "exclude": [_region(0, 0.25, 1, 0.5)],
        }
    )
    mask = build_feature_mask(config, prepared.working_size)
    assert mask.shape == (239, 333) and mask.dtype == np.uint8
    for row in (0, 59, 60, 119, 120, 238):
        for col in (0, 106, 107, 219, 220, 332):
            x, y = prepared.to_original((col, row))
            x, y = (x + 0.5) / 640, (y + 0.5) / 460
            expected = (x < 0.32 or x >= 0.66) and not 0.25 <= y < 0.5
            assert mask[row, col] == (255 if expected else 0)


def test_native_sift_keeps_masked_centers_and_descriptor_row_order():
    matcher = SIFTMatcher()
    prep_config = matcher.config.preprocessing.model_copy(update={"max_image_size": 333})
    prepared = prepare_image(make_texture(), prep_config)
    mask = build_feature_mask(
        FeatureMaskConfig.model_validate({"exclude": [_region(0, 0, 1, 0.5)]}),
        prepared.working_size,
    )
    params = matcher.config.sift
    detector = cv2.SIFT_create(
        nfeatures=params.nfeatures,
        contrastThreshold=params.contrast_threshold,
        edgeThreshold=params.edge_threshold,
        sigma=params.sigma,
    )
    detected, descriptors = detector.detectAndCompute(prepared.pixels, mask)
    features = matcher.extract_prepared_features(prepared, mask=mask)
    assert len(features.keypoints) > 30
    for point in detected:
        col, row = (int(coord + 0.5) for coord in point.pt)
        assert mask[row, col] == 255
    assert features.keypoints == tuple(prepared.to_original(point.pt) for point in detected)
    np.testing.assert_array_equal(features.descriptors, descriptors)

    assert build_feature_mask(FeatureMaskConfig(), prepared.working_size) is None
    default = matcher.extract_prepared_features(prepared)
    explicit = matcher.extract_prepared_features(prepared, mask=None)
    assert default.keypoints == explicit.keypoints
    np.testing.assert_array_equal(default.descriptors, explicit.descriptors)


@pytest.mark.parametrize(
    "region", [_region(-0.01, 0, 1, 1), _region(0.8, 0, 0.3, 1), _region(0, 0, 1, 1.1)]
)
def test_invalid_mask_regions_are_config_errors(tmp_path, region):
    path = _config_file(tmp_path / "bad.yaml", target={"include": [region]})
    with pytest.raises(AlgorithmConfigError, match="sift_masks.target.include"):
        load_algorithm_config(path)


def test_cli_applies_distinct_masks_and_saves_overlays(tmp_path):
    image = make_texture()
    path = write_image(tmp_path / "模板样本.png", image)
    config_path = _config_file(
        tmp_path / "mask.yaml",
        template={"exclude": [_region(0, 0, 1, 0.30)]},
        target={"exclude": [_region(0, 0.75, 1, 1)]},
    )
    backend = Path(__file__).resolve().parents[1]
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "app.cli",
            "match",
            "--config",
            str(config_path),
            "--template",
            str(path),
            "--target",
            str(path),
            "--no-debug",
        ],
        cwd=backend,
        capture_output=True,
        check=True,
    )
    report = json.loads(completed.stdout)
    assert report["status"] == "matched"
    assert report["diagnostics"]["ratio_test_match_count"] > 20

    matcher = SIFTMatcher(load_algorithm_config(config_path))
    inspection = inspect_sift_pair(path, path, matcher)
    result = inspection.result
    assert min(y for _, y in result.template_keypoints) > 130
    assert max(y for _, y in result.target_keypoints) < 351
    assert min(y for _, y in result.target_keypoints) < 130
    assert max(y for _, y in result.template_keypoints) > 351
    debug = {p.name: read_image(p) for p in save_debug_images(inspection, tmp_path / "debug")}
    for role, hidden_y, visible_y in (("template", 10, 230), ("target", 450, 230)):
        overlay = debug[f"{role}_mask.png"]
        assert overlay.shape == image.shape
        assert overlay[hidden_y, 10, 2] > image[hidden_y, 10, 2]
        np.testing.assert_array_equal(overlay[visible_y, 10], image[visible_y, 10])


def test_known_oblique_warp_filters_camera_fixed_false_matches(tmp_path):
    template, target, truth = make_watermarked_pair("oblique")
    template_path = write_image(tmp_path / "template.png", template)
    target_path = write_image(tmp_path / "target.png", target)
    roles = {"include": [_region(0, 0.145, 1, 0.87)]}
    baseline_path = _config_file(tmp_path / "baseline.yaml")
    masked_path = _config_file(tmp_path / "masked.yaml", template=roles, target=roles)
    errors = []
    for config_path in (baseline_path, masked_path):
        cv2.setRNGSeed(32)
        matcher = SIFTMatcher(load_algorithm_config(config_path))
        result = inspect_sift_pair(template_path, target_path, matcher).result
        assert result.failure_reason is None
        errors.append(correspondence_errors(result, truth))
    baseline, masked = errors
    assert (baseline <= 3).mean() < 0.5
    assert (masked <= 3).mean() > 0.75
    assert np.count_nonzero(masked <= 3) > 80
    assert np.median(masked) < 1


def test_target_only_mask_can_exclude_all_features_and_still_show_overlay(tmp_path):
    path = write_image(tmp_path / "sample.png", make_texture())
    config_path = _config_file(tmp_path / "mask.yaml", target={"exclude": [_region(0, 0, 1, 1)]})
    inspection = inspect_sift_pair(path, path, SIFTMatcher(load_algorithm_config(config_path)))
    diagnostics = inspection.result.diagnostics
    assert diagnostics.feature_count_template > 0
    assert diagnostics.feature_count_target == 0
    assert diagnostics.failure_code == "TARGET_FEATURES_EMPTY"
    assert diagnostics.initial_match_count is None
    names = {p.name for p in save_debug_images(inspection, tmp_path / "debug")}
    assert names == {"template_keypoints.png", "target_keypoints.png", "target_mask.png"}
