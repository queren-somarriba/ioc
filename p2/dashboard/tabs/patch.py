import json

from nicegui import ui
from api_client import ApiClientError, ArchitectApiClient
from state import DashboardState

STAGE_LABELS = {
    "generate": "generation",
    "sanity": "sanity check",
    "apply": "application",
    "validate": "validation",
}


async def run_patch(
    client: ArchitectApiClient,
    state: DashboardState,
    intent: str,
    k: int,
    refresh_callback,
) -> None:
    """Sends the intent to POST /patch and keeps the result for the tab."""
    cleaned = intent.strip()
    if not cleaned:
        ui.notify("Write an intent before running the loop.", type="warning")
        return
    try:
        state.last_patch_result = await client.post_patch(intent=cleaned, k=int(k))
        if state.last_patch_result.get("success"):
            ui.notify("Patch applied and validated.", type="positive")
        else:
            ui.notify("No valid patch: the project was rolled back.", type="warning")
    except ApiClientError as exc:
        ui.notify(exc.message, type="negative")
    refresh_callback()


def _attempt_title(attempt: dict) -> str:
    """One line per attempt, e.g. "attempt 2 · validation OK · add count()"."""
    stage = STAGE_LABELS.get(attempt.get("stage", ""), attempt.get("stage", "?"))
    status = "OK" if attempt.get("ok") else "failed"
    summary = (attempt.get("patch") or {}).get("summary", "")
    title = f"attempt {attempt.get('number', '?')} · {stage} {status}"
    return f"{title} · {summary}" if summary else title


def _render_attempt(attempt: dict) -> None:
    """Shows what happened during one attempt: refusals, validation output, touched files."""
    color = "text-emerald-400" if attempt.get("ok") else "text-rose-400"
    icon = "check_circle" if attempt.get("ok") else "error"
    with ui.expansion(_attempt_title(attempt), icon=icon).classes(
        f"w-full bg-slate-950 border border-slate-800 rounded mb-2 text-xs font-mono {color}"
    ):
        patch = attempt.get("patch")
        if patch:
            files = ", ".join(f"{f.get('op')} {f.get('path')}" for f in patch.get("files", []))
            ui.label(f"files: {files}").classes("text-xs text-slate-300")
        for err in attempt.get("errors") or []:
            ui.label(f"• {err}").classes("text-xs text-rose-300 whitespace-pre-wrap")
        log = attempt.get("log")
        if log:
            ui.label("validation output").classes("text-[10px] text-slate-400 mt-2")
            ui.code(log, language="text").classes("w-full text-xs")


@ui.refreshable
def render_patch_tab(client: ArchitectApiClient, state: DashboardState) -> None:
    """Patch Loop tab: intent form, then each attempt and the final patch."""
    def refresh_view() -> None:
        render_patch_tab.refresh(client, state)

    intent_holder = {"text": ""}
    k_holder = {"value": 5}

    with ui.column().classes("w-full gap-4 p-4"):
        with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4"):
            ui.label("PATCH LOOP").classes(
                "text-xs font-semibold tracking-wider text-slate-400 mb-1"
            )
            ui.label(
                "The LLM writes a JSON patch, IoC checks it, applies it atomically, "
                "runs the validation command, and rolls back after 3 failed attempts."
            ).classes("text-xs text-slate-400 mb-2")
            textarea = (
                ui.textarea(placeholder="Ex: add a function shout(text) in main.py that returns the text in uppercase")
                .classes("w-full font-mono text-xs")
                .props("rows=3 outlined")
            )
            textarea.on_value_change(lambda e: intent_holder.update({"text": e.value or ""}))

            with ui.row().classes("w-full items-center gap-3 mt-3"):
                k_input = (
                    ui.number(label="k", value=k_holder["value"], min=1, max=10, step=1)
                    .classes("w-24")
                    .props("dense outlined")
                )
                k_input.on_value_change(
                    lambda e: k_holder.update({"value": int(e.value) if e.value is not None else 5})
                )
                ui.label("max attempts 3").classes("text-xs text-slate-400")
                btn_run = ui.button(
                    "Run loop",
                    on_click=lambda: _guarded_run(
                        btn_run,
                        lambda: run_patch(client, state, intent_holder["text"],
                                          k_holder["value"], refresh_view),
                    ),
                ).props("unelevated color=primary")

        result = state.last_patch_result
        if result is None:
            return

        with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4"):
            attempts = result.get("attempts") or []
            n = len(attempts)
            with ui.row().classes("w-full items-center gap-3 mb-2"):
                if result.get("success"):
                    ui.badge(f"SUCCESS in {n} attempt(s)", color="positive")
                else:
                    ui.badge(f"ROLLED BACK after {n} attempt(s)", color="negative")
                ui.label(result.get("intent", "")).classes("text-xs text-slate-300 font-mono")

            patch = result.get("patch")
            if patch:
                with ui.expansion("Final patch", icon="description", value=True).classes(
                    "w-full bg-slate-950 border border-slate-800 rounded mb-2 text-xs"
                ):
                    ui.code(json.dumps(patch, indent=2), language="json").classes("w-full text-xs")
            else:
                ui.label("No patch kept: the project is exactly as it was before the loop.").classes(
                    "text-xs text-slate-400 mb-2"
                )

            for attempt in attempts:
                _render_attempt(attempt)


async def _guarded_run(button, coro_factory) -> None:
    """Disables the button and shows a spinner while the loop runs."""
    button.disable()
    spinner = ui.spinner("dots", size="sm")
    try:
        await coro_factory()
    finally:
        spinner.delete()
        button.enable()
