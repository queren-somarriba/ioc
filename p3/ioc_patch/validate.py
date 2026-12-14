from __future__ import annotations

import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

MAX_LOG = 3000   # characters of log sent back to the model


@dataclass
class ValidationResult:
    ok: bool
    log: str      # what the command printed, sent back to the model on failure


def build_command(template: str, files: list[str]) -> list[str]:
    """Turns "python -m py_compile {files}" into a list of arguments with the real file names."""
    args: list[str] = []
    for word in shlex.split(template):
        if word == "{files}":
            args.extend(files)
        else:
            args.append(word)
    return args


def run_validation(template: str, files: list[str], target: Path,
                   timeout: int) -> ValidationResult:
    """Runs the validation command in the project folder and says if it passed."""
    existing = [f for f in files if f.endswith(".py") and (target / f).is_file()]
    if "{files}" in template and not existing:
        return ValidationResult(True, "no Python file left to check")
    args = build_command(template, existing)
    env = {**os.environ, "PYTHONPYCACHEPREFIX": "/tmp/ioc-pycache"}  # no __pycache__ in the project
    try:
        proc = subprocess.run(args, cwd=target, capture_output=True, text=True,
                              timeout=timeout, stdin=subprocess.DEVNULL, env=env)
    except subprocess.TimeoutExpired:
        return ValidationResult(False, f"validation took more than {timeout} s and was stopped")
    except OSError as e:
        return ValidationResult(False, f"cannot run the validation command: {e}")
    log = (proc.stdout + proc.stderr).strip()
    return ValidationResult(proc.returncode == 0, log[-MAX_LOG:])
