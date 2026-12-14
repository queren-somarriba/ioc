from __future__ import annotations

import ast
from pathlib import Path

from .models import RETRIEVAL_MARKERS, FileChange, Patch

MAX_FILES = 3
MAX_SHRINK = 0.60                    
EMPTY_CONTENTS = ("", "None", "null")


def check_patch(patch: Patch, target: Path) -> list[str]:
    """Run every check and return the list of refusals (empty = patch accepted)."""
    if len(patch.files) > MAX_FILES:
        return [f"Patch contains {len(patch.files)} files, maximum is {MAX_FILES}"]
    errors = []
    for change in patch.files:
        err = _path_error(change, target)
        if err: errors.append(err); continue
        for err in [_marker_error(change), _create_error(change, target),
                    _empty_error(change, target), _shrink_error(change, target)]:
            if err: errors.append(err)
        errors.extend(_stub_errors(change))
        errors.extend(_docstring_errors(change, target))
    return errors
    
    


def _path_error(change: FileChange, target: Path) -> str | None:
    """Refuse an absolute path or a path that resolves outside the target."""
    if Path(change.path).is_absolute():
        return f"{change.path}: absolute paths are not allowed, use a path relative to the project"
    if not (target / change.path).resolve().is_relative_to(target.resolve()):
        return f"{change.path}: path goes outside the project"
    return None


def _marker_error(change: FileChange) -> str | None:
    """Refuse a content containing one of RETRIEVAL_MARKERS."""
    for marker in RETRIEVAL_MARKERS:
        if marker in change.content:
            return f"{change.path}: content contains the prompt marker '{marker}', write only code"
    return None


def _create_error(change: FileChange, target: Path) -> str | None:
    """Refuse op == "create" when the file already exists."""
    if change.op == "create" and (target / change.path).exists():
        return f"{change.path}: already exists, use op 'modify' instead of 'create'"
    return None


def _empty_error(change: FileChange, target: Path) -> str | None:
    """Refuse a modify that replaces a non-empty file by an EMPTY_CONTENTS value."""
    file = target / change.path
    if change.op != "modify" or not file.is_file():
        return None
    old = file.read_text(errors="replace")
    if old.strip() and change.content.strip() in EMPTY_CONTENTS:
        return f"{change.path}: a non-empty file cannot be replaced by an empty content"
    return None


def _shrink_error(change: FileChange, target: Path) -> str | None:
    """Refuse a modify where the new content is < 40 % of the old size."""
    file = target / change.path
    if change.op != "modify" or not file.is_file():
        return None
    old_size = len(file.read_text(errors="replace"))
    new_size = len(change.content)
    if old_size > 0 and new_size < old_size * (1 - MAX_SHRINK):
        return (f"{change.path}: file shrinks from {old_size} to {new_size} characters "
                f"(more than {int(MAX_SHRINK * 100)} %), return the COMPLETE file")
    return None


def _is_docstring(stmt: ast.stmt) -> bool:
    """A bare string literal used as first statement."""
    return (isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str))


def _is_stub_statement(stmt: ast.stmt) -> bool:
    """pass, ..., a bare `return` or `return None`."""
    if isinstance(stmt, ast.Pass):
        return True
    if (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
            and stmt.value.value is Ellipsis):
        return True
    if isinstance(stmt, ast.Return):
        return stmt.value is None or (isinstance(stmt.value, ast.Constant)
                                      and stmt.value.value is None)
    return False


def _stub_errors(change: FileChange) -> list[str]:
    """For a .py file, refuse every function whose body is only a stub."""
    if not change.path.endswith(".py") or change.op == "delete":
        return []
    try:
        tree = ast.parse(change.content)
    except SyntaxError:
        return [] 
    errors = []
    for node in ast.walk(tree):  
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = node.body
        if body and _is_docstring(body[0]):
            body = body[1:]
        if len(body) == 1 and _is_stub_statement(body[0]):
            errors.append(f"{change.path}: function '{node.name}' "
                          f"(line {node.lineno}) is a stub, write a real body")
    return errors


def _docstrings(source: str) -> dict[str, set[str]] | None:
    """Gives the docstrings of the classes and functions of a Python file, by name."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    docs: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            name = node.name
            doc = ast.get_docstring(node, clean=False)
            docs.setdefault(name, set())
            if doc:
                docs[name].add(doc)
    return docs


def _docstring_errors(change: FileChange, target: Path) -> list[str]:
    """Refuses a modify that drops the docstring of a class or function that still exists."""
    file = target / change.path
    if change.op != "modify" or not change.path.endswith(".py") or not file.is_file():
        return []
    old = _docstrings(file.read_text(errors="replace"))
    new = _docstrings(change.content)
    if old is None or new is None:
        return []
    errors = []
    for name, docs in old.items():
        if docs and name in new and not new[name]:      # it had one, it has none anymore
            errors.append(f"{change.path}: the docstring of '{name}' was removed, "
                          "keep every existing docstring")
    return errors
