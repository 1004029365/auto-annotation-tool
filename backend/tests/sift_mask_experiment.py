"""本地实测入口；只写入 Git 忽略的 data/debug/ 下新目录。"""

import json
from pathlib import Path
from statistics import median
from tempfile import mkdtemp

import cv2
import numpy as np
from sift_synthetic import correspondence_errors, make_watermarked_pair
from test_sift_pipeline import write_image

from app.config.algorithm import SiftMasksConfig
from app.config.settings import PROJECT_ROOT
from app.core.matchers.pipeline import inspect_sift_pair
from app.core.matchers.sift import SIFTMatcher
from app.core.matchers.visualization import save_debug_images

SCENARIOS = (
    "perspective",
    "oblique",
    "rotation_22",
    "rotation_-52",
    "scale_0.65",
    "scale_1.35",
    "uneven_light",
)


def measure_pair(template, target, matcher, truth, debug_root=None):
    runs = []
    for _ in range(3):
        cv2.setRNGSeed(32)
        inspection = inspect_sift_pair(template, target, matcher)
        runs.append(inspection.result.diagnostics)
    result = inspection.result
    diagnostics = result.diagnostics
    errors = correspondence_errors(result, truth)
    accurate_indices = np.flatnonzero(errors <= 3)
    accurate = [result.matches[i] for i in accurate_indices]
    sizes = (diagnostics.template_size, diagnostics.target_size)
    points = (
        [result.template_keypoints[match.template_index] for match in accurate],
        [result.target_keypoints[match.target_index] for match in accurate],
    )
    coverage = [
        float(cv2.contourArea(cv2.convexHull(np.float32(side_points)))) / (size[0] * size[1])
        if len(side_points) >= 3
        else 0.0
        for side_points, size in zip(points, sizes, strict=True)
    ]
    return {
        "features": [diagnostics.feature_count_template, diagnostics.feature_count_target],
        "initial": diagnostics.initial_match_count,
        "ratio": diagnostics.ratio_test_match_count,
        "total_ms": median(run.execution_time_ms for run in runs),
        "sift_ms": median(
            sum(s.execution_time_ms for s in run.stages if s.stage == "extract") for run in runs
        ),
        "flann_ms": median(
            sum(s.execution_time_ms for s in run.stages if s.stage == "match") for run in runs
        ),
        "scene_error_median_px": float(np.median(errors)) if len(errors) else None,
        "scene_error_p95_px": float(np.percentile(errors, 95)) if len(errors) else None,
        "correct_le_3px": len(accurate),
        "correct_fraction": len(accurate) / len(errors) if len(errors) else None,
        "correct_hull_coverage": coverage,
        "failure_code": diagnostics.failure_code,
        "debug_images": [str(p) for p in save_debug_images(inspection, debug_root)]
        if debug_root
        else [],
    }


def main() -> None:
    """生成合成柜体图片对并保存逐场景两种模式的真实测量。"""
    debug_root = PROJECT_ROOT / "data" / "debug"
    debug_root.mkdir(parents=True, exist_ok=True)
    directory = Path(mkdtemp(prefix="sift-mask-experiment-", dir=debug_root))
    cv2.setNumThreads(1)
    matcher = SIFTMatcher()
    # 工作图尺寸刻意不是原图尺寸的整数比例。
    config = matcher.config.model_copy(
        update={
            "preprocessing": matcher.config.preprocessing.model_copy(update={"max_image_size": 513})
        }
    )
    allowed = {"include": [{"x0": 0, "y0": 0.145, "x1": 1, "y1": 0.87}]}
    masked = SiftMasksConfig.model_validate({"template": allowed, "target": allowed})
    matchers = (
        ("unmasked", SIFTMatcher(config)),
        ("masked", SIFTMatcher(config.model_copy(update={"sift_masks": masked}))),
    )
    results = {}
    for scene in SCENARIOS:
        template, target, truth = make_watermarked_pair(scene)
        scene_dir = directory / scene
        scene_dir.mkdir()
        source_path = write_image(scene_dir / "template.png", template)
        target_path = write_image(scene_dir / "target.png", target)
        results[scene] = {
            mode: measure_pair(
                source_path,
                target_path,
                sift,
                truth,
                scene_dir / mode if scene in {"oblique", "rotation_-52"} else None,
            )
            for mode, sift in matchers
        }
    report = directory / "comparison.json"
    report.write_text(json.dumps(results, indent=2, allow_nan=False), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
