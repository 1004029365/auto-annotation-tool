"""独立调试绘图；每次运行写入一个新目录，输入图保持不变。"""

from pathlib import Path
from tempfile import mkdtemp

import cv2

from app.core.geometry.types import PixelPoint
from app.core.matchers.base import FeatureMatch, MatchResult
from app.core.matchers.pipeline import SiftPairInspection
from app.core.preprocessing.images import Image

MAX_DISPLAYED_MATCHES = 100


class DebugImageError(ValueError):
    """无法将实际调试结果写入本地目录。"""


def _keypoints(points: tuple[PixelPoint, ...]) -> list[cv2.KeyPoint]:
    # 原图位置已在提取时恢复。绘图仅显示位置，不把固定绘图标记当作特征尺度。
    return [cv2.KeyPoint(x_coord, y_coord, 1.0) for x_coord, y_coord in points]


def _write_png(path: Path, image: Image) -> None:
    encoded_ok, encoded = cv2.imencode(".png", image)
    if not encoded_ok:
        raise DebugImageError(f"Cannot encode debug image: {path}")
    path.write_bytes(encoded.tobytes())


def _draw_matches(
    template: Image,
    target: Image,
    template_points: list[cv2.KeyPoint],
    target_points: list[cv2.KeyPoint],
    matches: tuple[FeatureMatch, ...],
) -> Image:
    # 均匀抽取匹配列表中的线条以减少遮挡，不影响诊断和匹配结果。
    total = len(matches)
    shown = min(total, MAX_DISPLAYED_MATCHES)
    plotted = [matches[index * total // shown] for index in range(shown)]
    lines = [cv2.DMatch(match.template_index, match.target_index, 0.0) for match in plotted]
    return cv2.drawMatches(
        template,
        template_points,
        target,
        target_points,
        lines,
        None,
        matchColor=(64, 220, 64),
        flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS,
    )


def _save_mask_overlays(inspection: SiftPairInspection, directory: Path) -> list[Path]:
    paths = []
    for role, image, mask in (
        ("template", inspection.template_image, inspection.template_mask),
        ("target", inspection.target_image, inspection.target_mask),
    ):
        if image is None or mask is None:
            continue
        path = directory / f"{role}_mask.png"
        _write_png(path, _overlay(image, mask))
        paths.append(path)
    return paths


def _overlay(image: Image, mask: Image) -> Image:
    height, width = image.shape[:2]
    # 显示工作图掩膜，按最近像素中心回到原图大小。
    visible = cv2.resize(mask, (width, height), interpolation=cv2.INTER_NEAREST_EXACT)
    canvas = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image.copy()
    excluded = visible == 0
    canvas[excluded] = canvas[excluded] * 0.5 + (0, 0, 128)
    return canvas


def _save_refinement_debug(
    inspection: SiftPairInspection,
    directory: Path,
    projected_mask: Image | None,
    combined_mask: Image | None,
    refined_match: MatchResult | None,
) -> list[Path]:
    paths = []
    template, target = inspection.template_image, inspection.target_image
    if target is not None and projected_mask is not None:
        mask_path = directory / "target_propagated_mask.png"
        overlay_path = directory / "target_propagated_mask_overlay.png"
        _write_png(mask_path, projected_mask)
        _write_png(overlay_path, _overlay(target, projected_mask))
        paths.extend((mask_path, overlay_path))
    if combined_mask is not None:
        combined_path = directory / "target_combined_mask.png"
        _write_png(combined_path, combined_mask)
        paths.append(combined_path)
    if (
        target is not None
        and refined_match is not None
        and refined_match.diagnostics.feature_count_target is not None
    ):
        points = _keypoints(refined_match.target_keypoints)
        path = directory / "target_refined_keypoints.png"
        _write_png(path, cv2.drawKeypoints(target, points, None, color=(64, 220, 64)))
        paths.append(path)
        effective_mask = combined_mask if combined_mask is not None else projected_mask
        if effective_mask is not None:
            path = directory / "target_refined_keypoints_overlay.png"
            canvas = _overlay(target, effective_mask)
            _write_png(path, cv2.drawKeypoints(canvas, points, None, color=(64, 220, 64)))
            paths.append(path)
    if (
        template is not None
        and target is not None
        and refined_match is not None
        and refined_match.diagnostics.ratio_test_match_count is not None
    ):
        path = directory / "refined_matches.png"
        canvas = _draw_matches(
            template,
            target,
            _keypoints(refined_match.template_keypoints),
            _keypoints(refined_match.target_keypoints),
            refined_match.matches,
        )
        _write_png(path, canvas)
        paths.append(path)
    return paths


def save_debug_images(
    inspection: SiftPairInspection,
    debug_root: Path,
    *,
    label_initial_target: bool = False,
    projected_mask: Image | None = None,
    combined_mask: Image | None = None,
    refined_match: MatchResult | None = None,
) -> tuple[Path, ...]:
    """仅绘制已执行的阶段，返回保存的 PNG 路径；失败抛出 DebugImageError。"""
    result = inspection.result
    diagnostics = result.diagnostics
    if (
        diagnostics.feature_count_template is None
        and diagnostics.feature_count_target is None
        and inspection.template_mask is None
        and inspection.target_mask is None
    ):
        return ()

    paths = []
    try:
        debug_root.mkdir(parents=True, exist_ok=True)
        directory = Path(mkdtemp(prefix="sift-", dir=debug_root))
        paths.extend(_save_mask_overlays(inspection, directory))
        template_points = _keypoints(result.template_keypoints)
        target_points = _keypoints(result.target_keypoints)
        feature_images = (
            (
                "template",
                inspection.template_image,
                template_points,
                diagnostics.feature_count_template,
            ),
            ("target", inspection.target_image, target_points, diagnostics.feature_count_target),
        )
        for role, image, points, count in feature_images:
            if image is not None and count is not None:
                path = directory / f"{role}_keypoints.png"
                canvas = cv2.drawKeypoints(image, points, None, color=(64, 220, 64))
                _write_png(path, canvas)
                paths.append(path)
                if role == "target" and label_initial_target:
                    path = directory / "target_initial_keypoints.png"
                    _write_png(path, canvas)
                    paths.append(path)

        if inspection.template_image is not None and inspection.target_image is not None:
            match_images = (
                (
                    "initial_matches.png",
                    inspection.initial_matches,
                    diagnostics.initial_match_count,
                ),
                ("ratio_matches.png", result.matches, diagnostics.ratio_test_match_count),
            )
            for name, matches, count in match_images:
                if count is not None:
                    path = directory / name
                    canvas = _draw_matches(
                        inspection.template_image,
                        inspection.target_image,
                        template_points,
                        target_points,
                        matches,
                    )
                    _write_png(path, canvas)
                    paths.append(path)
        paths.extend(
            _save_refinement_debug(
                inspection, directory, projected_mask, combined_mask, refined_match
            )
        )
    except (OSError, cv2.error) as error:
        raise DebugImageError(f"Cannot save debug images under {debug_root}: {error}") from error
    return tuple(paths)
