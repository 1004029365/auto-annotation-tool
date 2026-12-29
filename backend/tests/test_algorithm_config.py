from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config.algorithm import AlgorithmConfigError, load_algorithm_config
from app.config.settings import Settings
from app.main import create_app


def test_default_configuration_loads():
    config = load_algorithm_config(Settings().algorithm_path)
    assert config.matcher == "sift"
    assert config.matching.ratio_threshold == 0.65


@pytest.mark.parametrize(
    ("old", "new", "bad_field"),
    [
        ("ratio_threshold: 0.65", "ratio_threshold: 1.5", "ratio_threshold"),
        ("matcher: sift", "matcher: lightglue", "matcher"),
        ("grayscale: true", "greyscale: true", "greyscale"),
        ("clahe_enabled: false", 'clahe_enabled: "false"', "clahe_enabled"),
    ],
)
def test_rejects_invalid_values_and_unknown_fields(
    tmp_path: Path, old: str, new: str, bad_field: str
):
    config_path = tmp_path / "invalid.yaml"
    config_path.write_text(
        Settings().algorithm_path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8"
    )
    with pytest.raises(AlgorithmConfigError, match=bad_field):
        load_algorithm_config(config_path)


def test_application_start_fails_for_missing_configuration(tmp_path: Path):
    settings = Settings(algorithm_config=tmp_path / "missing.yaml")
    with pytest.raises(AlgorithmConfigError, match="missing.yaml"):
        with TestClient(create_app(settings)):
            pytest.fail("Startup must fail before serving requests")
