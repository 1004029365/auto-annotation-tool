"""命令行入口：校验配置或查看本机实际算法运行能力。"""

import argparse
import logging

from app.config.algorithm import AlgorithmConfigError, load_algorithm_config
from app.config.settings import Settings
from app.services.system import get_system_info
from app.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check-config", "system-info"))
    arguments = parser.parse_args()
    settings = Settings()
    configure_logging(settings.log_level)

    if arguments.command == "check-config":
        try:
            load_algorithm_config(settings.algorithm_path)
        except AlgorithmConfigError as error:
            logger.error("%s", error)
            return 1
        logger.info("Algorithm configuration valid: %s", settings.algorithm_path)
        return 0

    info = get_system_info(settings.environment)
    logger.info("%s", info.model_dump_json())
    return 0 if info.sift_available else 1


if __name__ == "__main__":
    raise SystemExit(main())
