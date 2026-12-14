from __future__ import annotations

import os
from pathlib import Path

from .models import Patch

TMP_SUFFIX = ".ioc.tmp"   # already excluded by the p1 walker


class Snapshot:
    """Keeps an exact copy of the files before the loop touches them."""

    def __init__(self, target: Path) -> None:
        self.target = target
        self._saved: dict[str, bytes | None] = {}   # None = the file did not exist
        self._modes: dict[str, int] = {}             # file permissions, restored too
        self._new_dirs: set[Path] = set()           # folders the patch may create

    def save(self, paths: list[str]) -> None:
        """Remembers the original state of each file (only the first time we see it)."""
        for rel in paths:
            if rel in self._saved:
                continue
            file = self.target / rel
            if file.is_file():
                self._saved[rel] = file.read_bytes()
                self._modes[rel] = file.stat().st_mode
                continue
            self._saved[rel] = None
            parent = file.parent
            while parent != self.target and not parent.exists():
                self._new_dirs.add(parent)
                parent = parent.parent

    def restore(self) -> None:
        """Puts every saved file back exactly as it was, and removes what the patch created."""
        for rel, data in self._saved.items():
            file = self.target / rel
            if data is None:
                file.unlink(missing_ok=True)
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
                os.chmod(file, self._modes[rel])
        for folder in sorted(self._new_dirs, key=lambda p: len(p.parts), reverse=True):
            try:
                folder.rmdir()          # only works if the folder is empty
            except OSError:
                pass


def apply_patch(patch: Patch, target: Path) -> list[str]:
    """Writes every file to a .ioc.tmp first, then swaps them all in at once."""
    ready: list[tuple[Path, Path]] = []
    try:
        for change in patch.files:
            if change.op == "delete":
                continue
            final = target / change.path
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp = final.with_name(final.name + TMP_SUFFIX)
            content = change.content
            if content and not content.endswith("\n"):
                content += "\n"                      # files always end with a newline
            tmp.write_bytes(content.encode("utf-8"))
            if final.is_file():
                os.chmod(tmp, final.stat().st_mode)  # keep the file's permissions
            ready.append((tmp, final))
    except OSError:
        for tmp, _ in ready:
            tmp.unlink(missing_ok=True)
        raise
    for tmp, final in ready:
        os.replace(tmp, final)
    for change in patch.files:
        if change.op == "delete":
            (target / change.path).unlink(missing_ok=True)
    return [change.path for change in patch.files]
