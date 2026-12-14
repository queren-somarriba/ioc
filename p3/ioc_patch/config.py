from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG_NAME = "ioc.config.yml"
DEFAULT_VALIDATE = "python -m py_compile {files}"


@dataclass(frozen=True)
class PatchConfig:
    validate: str = DEFAULT_VALIDATE   # "{files}" is replaced by the touched files
    max_attempts: int = 3              # cannot be modified
    timeout: int = 60                  # seconds allowed to the validation command


def load_config(target: Path) -> PatchConfig:
    """Read <target>/ioc.config.yml and return a PatchConfig.

    Missing file, empty file or missing key -> default value.
    """
    path = target / CONFIG_NAME
    if not path.is_file():
        return PatchConfig()
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as e:
        raise ValueError(f"Failed to read {path}: {e}") from e
    
    if not isinstance(data, dict):
        raise ValueError(f"Invalid config format in {path}: expected a dictionary")
    val = data.get("validate", DEFAULT_VALIDATE)
    if not isinstance(val, str):
        raise ValueError(f"Invalid config format in {path}: 'validate' must be a string")
    if val.strip() == "":
        raise ValueError(f"Invalid config format in {path}: 'validate' cannot be empty")
    timeout = data.get("timeout", 60)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ValueError(f"Invalid config format in {path}: 'timeout' must be a positive integer")
    return PatchConfig(validate=val, timeout=timeout)