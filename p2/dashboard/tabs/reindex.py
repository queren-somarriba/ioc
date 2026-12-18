from datetime import datetime

from nicegui import ui
from api_client import ApiClientError, ArchitectApiClient
from state import DashboardState


async def run_reindex(
    client: ArchitectApiClient,
    state: DashboardState,
    after_reindex,
    refresh_callback,
) -> None:
    """Trigger a full reindex and store the result for the tab.

    Args:
        client: API client used to call POST /reindex.
        state: Shared dashboard state.
        after_reindex: Async callback that refreshes the other tabs.
        refresh_callback: Callback that redraws the result card.
    """
    chunks_before = state.status.get("chunks")
    try:
        res = await client.post_reindex()
        await after_reindex()
        state.last_reindex = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "indexed": res.get("indexed", 0),
            "removed": res.get("removed", 0),
            "chunks_before": chunks_before,
            "chunks_after": state.status.get("chunks"),
        }
        message = f"Reindex: {res.get('indexed', 0)} indexed, {res.get('removed', 0)} removed"
        state.push_activity(state.last_reindex["time"], "reindex", message)
        ui.notify(message, type="positive")
    except ApiClientError as exc:
        ui.notify(exc.message, type="negative")
    refresh_callback()


@ui.refreshable
def render_reindex_result(state: DashboardState) -> None:
    """Draw the result of the last reindex.

    Args:
        state: Shared dashboard state.
    """
    with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4"):
        ui.label("LAST REINDEX").classes(
            "text-xs font-semibold tracking-wider text-slate-400 mb-2"
        )
        result = state.last_reindex
        if result is None:
            ui.label("No reindex since the dashboard started.").classes("text-xs text-slate-400")
            return
        with ui.row().classes("items-center gap-3"):
            ui.badge(f"at {result['time']}", color="slate")
            ui.badge(f"{result['indexed']} files indexed", color="positive")
            ui.badge(f"{result['removed']} files removed", color="warning")
        ui.label(
            f"chunks: {result['chunks_before']} -> {result['chunks_after']}"
        ).classes("text-xs font-mono text-slate-300 mt-2")


def render_reindex_tab(client: ArchitectApiClient, state: DashboardState, after_reindex) -> None:
    """Reindex tab: a button, then the result of the last run.

    Args:
        client: API client used to call POST /reindex.
        state: Shared dashboard state.
        after_reindex: Async callback that refreshes the other tabs.
    """
    with ui.column().classes("w-full gap-4 p-4"):
        with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4"):
            ui.label("REINDEX").classes(
                "text-xs font-semibold tracking-wider text-slate-400 mb-1"
            )
            ui.label(
                "Rebuilds the index from the files on disk. Use it when the watcher "
                "missed an event."
            ).classes("text-xs text-slate-400 mb-2")
            button = ui.button("Reindex", icon="sync").props("unelevated color=primary")
            button.on_click(
                lambda: _guarded_run(
                    button,
                    lambda: run_reindex(
                        client, state, after_reindex,
                        lambda: render_reindex_result.refresh(state),
                    ),
                )
            )
        render_reindex_result(state)


async def _guarded_run(button, coro_factory) -> None:
    """Disable the button and show a spinner while the reindex runs."""
    button.disable()
    spinner = ui.spinner("dots", size="sm")
    try:
        await coro_factory()
    finally:
        spinner.delete()
        button.enable()