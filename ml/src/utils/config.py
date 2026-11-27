"""Configuration loading utilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def get_project_root() -> Path:
    """Return the repository root directory containing `configs/`."""
    return Path(__file__).resolve().parents[2]


def load_yaml_config(config_path: str | Path) -> dict[str, Any]:
    """Load a YAML configuration file relative to project root or absolute path."""
    path = Path(config_path)
    if not path.is_absolute():
        path = get_project_root() / path
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping at root of {path}, got {type(data).__name__}")
    return data
