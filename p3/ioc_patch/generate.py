from __future__ import annotations

import ast
import json
from collections.abc import Callable
from pathlib import Path

from .models import Patch

# JSON schema given to Ollama: the model can only answer with this shape.
PATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "op": {"type": "string", "enum": ["create", "modify", "delete"]},
                    "content": {"type": "string"},
                },
                "required": ["path", "op", "content"],
            },
        },
    },
    "required": ["summary", "files"],
}

SYSTEM_PROMPT = """You are a careful Python developer who edits a small project.
You answer ONLY with a JSON object: {"summary": "...", "files": [{"path": "...", "op": "...", "content": "..."}]}.
Rules:
- "op" is "modify" for a file that exists, "create" for a new file, "delete" to remove a file.
- "content" is the COMPLETE file after your change: copy every existing line you do not change,
  including docstrings, comments and imports. Never shorten or summarize the file.
- "path" is relative to the project, exactly as shown in the project files list.
- Change as few files as possible, never more than 3.
- Every function you write has a real body: no pass, no ..., no placeholder.
- Never copy the <<<FILE / FILE>>> markers into the content.
- Do not add new third-party imports."""

MAX_CONTEXT_FILES = 3
MAX_ANSWER_TOKENS = 3072   # a small model in JSON mode can loop forever: cut it off
SKIP_DIRS = {"__pycache__", "node_modules", "venv", ".venv", "dist", "build"}

# Functions given by the API, so p3 does not import p2.
Retriever = Callable[[str, int], list[dict]]
Chat = Callable[..., str]


def _project_files(target: Path) -> list[str]:
    """Lists the project's source files, skipping hidden and generated folders."""
    out = []
    for file in sorted(target.rglob("*")):
        rel = file.relative_to(target)
        if any(p.startswith(".") or p in SKIP_DIRS for p in rel.parts):
            continue
        if file.is_file() and not file.name.endswith(".ioc.tmp"):
            out.append(rel.as_posix())
    return out


def _symbols(target: Path, rel: str) -> str:
    """Gives the list of classes and functions of a Python file, e.g. "class NoteService, def add"."""
    if not rel.endswith(".py"):
        return ""
    try:
        tree = ast.parse((target / rel).read_text(errors="replace"))
    except SyntaxError:
        return ""
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            names.append(f"class {node.name}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.append(f"def {node.name}")
    return ", ".join(names)


def build_context(intent: str, target: Path, retrieve: Retriever, k: int) -> str:
    """Builds what the model reads: the project's files, the useful chunks, and the full files to edit."""
    files = _project_files(target)
    chunks = retrieve(intent, k)

    chosen: list[str] = [f for f in files if Path(f).name in intent]   # files named in the intent first
    for chunk in chunks:
        if chunk["path"] in files and chunk["path"] not in chosen:
            chosen.append(chunk["path"])
    chosen = chosen[:MAX_CONTEXT_FILES]

    parts = ["Project files (path: symbols):"]
    parts += [f"- {f}: {_symbols(target, f)}" for f in files]
    parts.append("\nMost relevant code for this task:")
    parts += [f"- {c['path']} line {c['start_line']}: {c['name']}" for c in chunks]
    parts.append("\nCurrent content of the files you will probably edit:")
    for rel in chosen:
        content = (target / rel).read_text(errors="replace")
        parts.append(f"<<<FILE {rel}\n{content}\nFILE>>>")
    return "\n".join(parts)


def build_messages(intent: str, context: str, previous_error: str | None) -> list[dict]:
    """Puts together the system rules, the context, the task, and the last error if any."""
    user = f"{context}\n\nTask: {intent}"
    if previous_error:
        user += ("\n\nYour previous patch was refused. Fix these problems and answer "
                 f"again with the full JSON:\n{previous_error}")
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user}]


def generate_patch(chat: Chat, model: str, messages: list[dict]) -> Patch:
    """Asks the model for a patch and checks that its answer is a well-formed patch."""
    raw = chat(model, messages, fmt=PATCH_SCHEMA,
               options={"temperature": 0.2, "num_ctx": 8192,
                        "num_predict": MAX_ANSWER_TOKENS})
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"the answer is not valid JSON: {e}") from e
    patch = Patch.from_dict(data)
    if not patch.files:
        raise ValueError("the patch changes no file")
    return patch
