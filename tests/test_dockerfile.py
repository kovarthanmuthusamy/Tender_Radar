"""The image must contain every settings file the program loads, or it fails at start."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_every_loaded_settings_file_is_copied_into_the_image() -> None:
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    pipeline = (ROOT / "src/tender_radar/pipeline.py").read_text(encoding="utf-8")
    loaded = set(re.findall(r'config / "([\w.]+\.toml)"', pipeline)) | {"product_profile.toml"}
    assert len(loaded) >= 5
    assert [f for f in sorted(loaded) if f"config/{f}" not in docker] == []
    assert "COPY config/prompts" in docker
    assert "secrets" not in docker
