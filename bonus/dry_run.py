import difflib
from pathlib import Path

def safe_path(root, relative):
    """Resolve a patch path and ensure it stays inside the target.

    Args:
        root: Target project directory.
        relative: Path given by the model.

    Returns:
        The resolved Path.

    Raises:
        ValueError: If the path escapes the target directory.
    """
    base = Path(root).resolve()
    path = (base / relative).resolve()
    if not path.is_relative_to(base):
        raise ValueError(f"path outside target: {relative}")
    return path


def build_diff(patch, root):
    """Build a unified diff for a patch without writing to disk.

    Args:
        patch: Dict shaped as {summary, files: [{path, op, content}]}.
        root: Target project directory.

    Returns:
        The diff as a single string.
    """
    chunks = []
    for item in patch["files"]:
        path = safe_path(root, item["path"])
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        new = "" if item["op"] == "delete" else item["content"]
        for line in difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"a/{item['path']}",
            tofile=f"b/{item['path']}"
        ):
            if not line.endwith("\n"):
                line += "\n\\ No newline at end of file\n"
            chunks.append(line)
    return "".join(chunks)