from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .apply import Snapshot, apply_patch
from .config import load_config
from .generate import Chat, Retriever, build_context, build_messages, generate_patch
from .models import Attempt, LoopResult
from .sanity import check_patch
from .validate import run_validation


class PatchLoop:
    def __init__(self, target: Path, retrieve: Retriever, chat: Chat, model: str,
                 on_touched: Callable[[list[str]], None] | None = None) -> None:
        self.target = target
        self.retrieve = retrieve
        self.chat = chat
        self.model = model
        self.on_touched = on_touched   # called with the changed files after a success (reindex)

    def run(self, intent: str, k: int = 5) -> LoopResult:
        """Tries up to 3 times to generate, check, apply and validate a patch; rolls back if all fail."""
        config = load_config(self.target)
        snapshot = Snapshot(self.target)
        context = build_context(intent, self.target, self.retrieve, k)
        attempts: list[Attempt] = []
        previous_error = None
        try:
            for number in range(1, config.max_attempts + 1):
                snapshot.restore()      # every attempt starts from the original project
                messages = build_messages(intent, context, previous_error)

                try:
                    patch = generate_patch(self.chat, self.model, messages)
                except ValueError as e:
                    attempts.append(Attempt(number, "generate", False, errors=[str(e)]))
                    previous_error = f"- {e}"
                    continue

                errors = check_patch(patch, self.target)
                if errors:
                    attempts.append(Attempt(number, "sanity", False, patch, errors=errors))
                    previous_error = "\n".join(f"- {e}" for e in errors)
                    continue

                snapshot.save([change.path for change in patch.files])
                try:
                    touched = apply_patch(patch, self.target)
                except OSError as e:
                    attempts.append(Attempt(number, "apply", False, patch, errors=[str(e)]))
                    previous_error = f"- cannot write the files: {e}"
                    continue

                result = run_validation(config.validate, touched, self.target, config.timeout)
                attempts.append(Attempt(number, "validate", result.ok, patch, log=result.log))
                if result.ok:
                    break
                previous_error = f"The validation command failed with this output:\n{result.log}"
            else:
                snapshot.restore()      # 3 failures: back to the exact original state
                return LoopResult(False, intent, attempts)
        except BaseException:
            snapshot.restore()          # crash or Ollama down: never leave the project half patched
            raise

        if self.on_touched:
            try:
                self.on_touched(touched)
            except Exception:
                pass                    # the watcher's polling will reindex anyway
        return LoopResult(True, intent, attempts, patch)
