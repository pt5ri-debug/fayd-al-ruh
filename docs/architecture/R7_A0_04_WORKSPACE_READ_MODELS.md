# R7-A0.04 — Workspace Read Models

**Status:** implemented.

The React desktop workspace previously rendered authored static descriptions.
R7-A0.04 connects seven fixed, read-only, owner-free read models so each
workspace shows the real Python configuration and architecture state it can
safely expose.

## Operations

| Operation | Route | Result |
| --- | --- | --- |
| `home.status` | `POST /api/home/status` | App info, Local API configuration state, character/memory/learning/studio/feature summaries, health/readiness state. |
| `conversation.status` | `POST /api/conversation/status` | Which answering services are available, which require approval, and which are blocked by D-07. |
| `memory.status` | `POST /api/memory/status` | Memory store presence, schema version, the four memory categories, knowledge-base/index presence, and the owner-scoped read boundary. |
| `learning.status` | `POST /api/learning/status` | Learning store presence, schema version, learning kinds, training availability, privacy counts, and the aggregate boundary. |
| `characters.catalog` | `POST /api/characters/catalog` | The seven public characters and the project model: key, name, role, and privacy scope only. |
| `studios.status` | `POST /api/studios/status` | Real runtime availability for each studio; a gated studio is reported as gated. |
| `settings.status` | `POST /api/settings/status` | App, Local API, feature, and data-availability metadata. |

All seven use the existing `DesktopOperationRequest.v1` /
`DesktopOperationResponse.v1` envelope, a fixed same-origin route, and a closed
result shape validated on both sides.

## Boundaries

- No owner is selected or inferred.
- No memory record, learning record, character configuration, or conversation
  history is read.
- No bearer token, token path, data path, or secret is returned.
- The token is represented only by `token_provisioned` and `token_valid` booleans.
- D-07-gated operations remain reported as blocked, never simulated.
- The Local API stays disabled unless the user explicitly enables it; the
  read models only report that configuration.

## Local API activation

The Local API is opt-in and is **never silently enabled or token-provisioned**
by the desktop runtime. `python -m cli ui` starts it only when the saved
configuration is enabled and a token already exists; otherwise the runtime
reports the real next step and leaves the service alone. `--no-local-api` tells
the launcher not to manage the Local API at all, so a caller can start or adopt
it separately.

On Windows PowerShell, the safe sequence is:

```powershell
python -m cli local-api status
python -m cli local-api enable
python -m cli local-api token-status
# Only when token-status says it is not provisioned:
python -m cli local-api token-provision
python -m cli ui
```

`token-provision` creates the owner-only token file; the token value is never
printed and never reaches React. `python -m cli ui` starts the enabled service,
adopts an already-running one, and the workspace's health and readiness panels
then become available.

To keep the service disabled while the workspace runs:

```powershell
python -m cli ui --no-local-api
```

To run the API in its own foreground process instead:

```powershell
python -m cli local-api start
# In another terminal:
python -m cli ui --no-local-api
```

## Verification

Focused checks:

```bash
python -m pytest -q tests/test_desktop_workspaces.py tests/test_desktop_readonly.py \
  tests/test_desktop_ui.py tests/test_desktop_runtime.py tests/test_local_api_cli.py
python -m ruff check api/desktop_workspaces.py api/desktop_routes.py core/desktop_ui.py
cd ui && npm run typecheck && npm run lint && npm test && npm run build
```

The Python tests pin the exact result shapes, the token-free boundary, the
disabled/enabled Local API states, and the `--no-local-api` launch path. The UI
tests exercise the real parsers and workspace components against the same
contract, including rejection of an extra token field and an extra character
field.
