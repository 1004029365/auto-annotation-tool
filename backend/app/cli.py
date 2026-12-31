"""命令行入口：校验配置、探测运行环境或执行实际 SIFT 图片对验证。"""

import argparse
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

from app.config.algorithm import AlgorithmConfig, AlgorithmConfigError, load_algorithm_config
from app.config.settings import PROJECT_ROOT, Settings
from app.core.matchers.pipeline import inspect_sift_pair
from app.core.matchers.sift import SIFTMatcher
from app.core.matchers.visualization import DebugImageError, save_debug_images
from app.services.pair_geometry import validate_pair_geometry
from app.services.pair_propagation import run_mask_propagation
from app.services.system import get_system_info
from app.utils.logging import configure_logging

logger = logging.getLogger("app.cli")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-config", help="Validate the algorithm configuration")
    commands.add_parser("system-info", help="Show runtime versions and check SIFT availability")
    match = commands.add_parser("match", help="Run SIFT + FLANN on two local images")
    match.add_argument("--template", type=Path, required=True)
    match.add_argument("--target", type=Path, required=True)
    match.add_argument("--geometry", action="store_true", help="Also validate RANSAC geometry")
    match.add_argument(
        "--mask-propagation",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Override algorithm.mask_propagation.enabled for this invocation",
    )
    match.add_argument(
        "--config", type=Path, help="Override the algorithm YAML for this invocation"
    )
    match.add_argument(
        "--debug",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Override algorithm.debug.save_match_image",
    )
    return parser.parse_args()


def _run_match(arguments: argparse.Namespace, config: AlgorithmConfig) -> int:
    if arguments.mask_propagation is not None:
        config.mask_propagation.enabled = arguments.mask_propagation
    matcher = SIFTMatcher(config)
    inspection = inspect_sift_pair(arguments.template, arguments.target, matcher)
    result = inspection.result
    diagnostics, geometry = result.diagnostics, None
    propagation = (
        run_mask_propagation(inspection, matcher) if config.mask_propagation.enabled else None
    )
    verify_geometry = arguments.geometry or propagation is not None
    if propagation is not None:
        diagnostics, geometry = propagation.final.diagnostics, propagation.final.geometry
    elif verify_geometry:
        diagnostics, geometry = validate_pair_geometry(result, config.ransac, config.quality)
    save_debug = config.debug.save_match_image if arguments.debug is None else arguments.debug
    debug_images: tuple[Path, ...] = ()
    debug_error = None
    if save_debug:
        try:
            debug_images = save_debug_images(
                inspection,
                PROJECT_ROOT / "data" / "debug",
                label_initial_target=propagation is not None,
                projected_mask=propagation.projected_mask if propagation else None,
                combined_mask=(
                    propagation.effective_mask
                    if propagation and propagation.report.transfer.manual_target_mask_combined
                    else None
                ),
                refined_match=propagation.refined_match if propagation else None,
            )
        except DebugImageError as error:
            debug_error = str(error)
            logger.error("%s", error)

    report = {
        "status": ("verified" if verify_geometry else "matched")
        if diagnostics.failure_reason is None
        else "failed",
        "algorithm": result.algorithm,
        "diagnostics": asdict(diagnostics),
        "debug_images": debug_images,
        "debug_error": debug_error,
    }
    if verify_geometry:
        report["geometry"] = asdict(geometry) if geometry is not None else None
    if propagation is not None:
        report["mask_propagation"] = asdict(propagation.report)
    sys.stdout.write(json.dumps(report, indent=2, default=str, allow_nan=False) + "\n")
    if debug_error is not None:
        return 1
    return 2 if diagnostics.failure_reason else 0


def main() -> int:
    arguments = _parse_args()
    settings = Settings()
    configure_logging(settings.log_level)
    if arguments.command == "system-info":
        info = get_system_info(settings.environment)
        logger.info("%s", info.model_dump_json())
        return 0 if info.sift_available else 1

    config_path = getattr(arguments, "config", None) or settings.algorithm_path
    try:
        config = load_algorithm_config(config_path)
    except AlgorithmConfigError as error:
        logger.error("%s", error)
        return 1
    if arguments.command == "match":
        return _run_match(arguments, config)
    logger.info("Algorithm configuration valid: %s", config_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
