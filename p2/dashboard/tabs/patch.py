from nicegui import ui
from api_client import ApiClientError, ArchitectApiClient
from state import DashboardState


async def run_patch(
    client: ArchitectApiClient,
    state: DashboardState,
    intent: str,
    k: int,
    refresh_callback,
) -> None:
    """Send the intent to POST /patch and store the result in state.

    TODO (same shape as run_ask in tabs/ask.py):
      - refuse an empty intent with ui.notify(..., type="warning")
      - state.last_patch_result = await client.post_patch(...)
      - ApiClientError -> ui.notify(exc.message, type="negative")
      - refresh_callback()
    """
    raise NotImplementedError


@ui.refreshable
def render_patch_tab(client: ArchitectApiClient, state: DashboardState) -> None:
    """Patch Loop tab (see Figure VI.4 of the subject).

    TODO:
      - form card: textarea for the intent, number input for k, "Run loop"
        button (disable it + spinner while the loop runs, like ask.py)
      - result card, if state.last_patch_result:
          badge "SUCCESS in N attempt(s)" or "ROLLED BACK after N attempts"
          one ui.expansion per attempt: number, stage, ok,
            errors (sanity refusals) and log (validation output)
          final patch: ui.code(json.dumps(patch, indent=2), language="json")
      - then wire it in main.py: replace the placeholder card of the
        "Patch Loop" tab_panel by render_patch_tab(client, state)
    """
    raise NotImplementedError
