from __future__ import annotations

from dataclasses import dataclass, field

OPS = ("create", "modify", "delete")
MAX_FILES = 3
MAX_SHRINK = 0.60
EMPTY_CONTENTS = ("", "None", "null")
RETRIEVAL_MARKERS = ("<<<FILE", "FILE>>>", "<<<CHUNK", "CHUNK>>>")


@dataclass
class FileChange:
    path: str        
    op: str          
    content: str    


@dataclass
class Patch:
    summary: str
    files: list[FileChange]

    def to_dict(self) -> dict:
        """Return a dict that can be serialized to JSON."""
        return {
            "summary": self.summary,
            "files": [
                {"path": f.path, "op": f.op, "content": f.content}
                for f in self.files
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Patch:
        if not isinstance(data, dict):
            raise ValueError("Patch data must be a dict")
        summary = data.get("summary")
        if not isinstance(summary, str):
            raise ValueError("Patch summary must be a string")
        files_data = data.get("files")
        if not isinstance(files_data, list):
            raise ValueError("Patch files must be a list")
        list_files = []
        for i, item in enumerate(files_data):
            if not isinstance(item, dict):
                raise ValueError(f"Patch file at index {i} must be a dict")
            path = item.get("path")
            if not isinstance(path, str) or not path.strip():
                raise ValueError(f"Patch file path at index {i} must be a non-empty string")
            path = path.strip()
            op = item.get("op")
            content = item.get("content")
            if op not in OPS:
                raise ValueError(f"Patch file op at index {i} must be one of {OPS}")
            if op == "delete" and content is None:
                content = ""
            if not isinstance(content, str):
                raise ValueError(f"Patch file content at index {i} must be a string")
            list_files.append(FileChange(path=path, op=op, content=content))
        return cls(
            summary=summary,
            files=list_files,
        )
      


@dataclass
class Attempt:
    """What happened during one iteration of the loop (shown in the dashboard)."""
    number: int
    stage: str                  # last stage reached: generate, sanity, apply, validate
    ok: bool
    patch: Patch | None = None
    errors: list[str] = field(default_factory=list)   # sanity refusals / parse errors
    log: str = ""                                      # validation output


@dataclass
class LoopResult:
    success: bool
    intent: str
    attempts: list[Attempt]
    patch: Patch | None = None  # the validated patch, None after a rollback
