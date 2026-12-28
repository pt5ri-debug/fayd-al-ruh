# Provider dependency audit — no mandatory paid AI provider

**Status:** audited; no mandatory paid dependency found; two honesty fixes applied.

This document answers one question: does Fayd Al-Ruh *require* OpenRouter
credits, a paid model subscription, or any paid external AI provider to build,
launch, or use its supported core functionality? The answer is **no**, and this
page records the evidence, the classification of every provider reference, the
small fixes made, and the one action that is *outside* this repository.

## 1. How the audit was performed

Read-only inspection of the workspace (`/workspace/project/fayd-al-ruh`):

| Check | Command | Result |
| --- | --- | --- |
| OpenRouter / LiteLLM references | `grep -rn -i "openrouter\|litellm"` | OpenRouter appears only as an *optional* Cloud catalog entry; **LiteLLM does not appear anywhere** (0 files). |
| Provider key variables | `grep -rn "OPENAI_API_KEY\|OPENROUTER_API_KEY\|DEEPSEEK_API_KEY\|FAYD_CLOUD_API_KEY"` | Only in `core/cloud_model.py` (catalog metadata), `ai/chat.py` / `ai/cloud.py` (error text). Nothing reads a key at import or startup. |
| Runtime dependencies | `requirements.txt`, `pyproject.toml` | `numpy`, `requests`, plus `pypdf` / `python-pptx` for CI. No provider SDK, no `openai`, no `litellm`, no paid client library. |
| CI | `.github/workflows/ci.yml`, `ui-ci.yml` | No `secrets.*`, no API key, no provider call. Tests run offline; the only network use is package installation. |
| Frontend | `grep -rn "fetch(\|https://" ui/src` | The React app calls only same-origin bridge routes. No external endpoint, no provider SDK. |
| Tauri shell | `ui/src-tauri/tauri.conf.json` | CSP `connect-src 'self' ipc: …` — the shell cannot reach an external host. |
| Startup without credentials | `python -m cli ui status`, `python -m cli cloud status` | Both run with **no** provider key present (see §5). |
| In-repo OpenHands config | `ls`, `find -name "*.toml"` | No OpenHands/LiteLLM configuration file is stored in this repository. |

## 2. Classification of every finding

### 2.1 Mandatory paid dependency — **none**

No build step, startup path, test, CI job, packaging step, or default
configuration requires a paid provider. Every language model the project ships
with is a local GGUF or the project's own trained checkpoint, and the retrieval
mouth (Jarvis) needs no model at all.

### 2.2 Optional paid integration

| Item | Location | Why it is not mandatory |
| --- | --- | --- |
| Cloud mouth providers (`openai`, `anthropic`, `gemini`, `groq`, `openrouter`, `mistral`, `deepseek`) | `core/cloud_model.py` | Reached only when the user selects the Cloud mouth / passes `--cloud`. Two gates deny it by default: the permission policy (`Capability.EXTERNAL_TOOL`) **and** the human-approval gate. A bare `CloudEngine` reaches nothing. |
| `DEFAULT_PROVIDER_KEY = "openai"` | `core/cloud_model.py` | The default *inside* the already-opt-in Cloud mouth. It is never consulted by any other mouth, by startup, or by a fallback path. Changing it is a product decision, not a dependency fix, so it was left alone. |
| Model weights downloads (`download_model`, `--approve`) | `core/ultron.py`, `core/vision_model.py`, `core/banner.py`, `companion/model.py`, `hakeem/model.py`, `core/docs_model.py`, `core/shared_models.py` | Every fetch needs explicit `--approve`; nothing downloads on install, import, or launch. Hugging Face hosts these weights free of charge, but the fetch is governed regardless. |

### 2.3 Free-provider integration

| Item | Location | Note |
| --- | --- | --- |
| Gemini, Groq, OpenRouter, Mistral "no card" entries (`free=True`) | `core/cloud_model.py` | The catalog records each provider's own free-tier offer. Because third-party pricing changes, the project now states that the user must confirm current pricing — see §3. |
| `ollama`, `lmstudio` | `core/cloud_model.py`, `core/coder_model.py` | Local servers: no key, no account, no internet. |

### 2.4 Local / offline integration

| Item | Location |
| --- | --- |
| Jarvis (retrieval over the project's own corpus) | `core/assistant.py`, `core/rag.py` |
| Ultron, Vision, Banner, Doc's Studio (in-process GGUF) | `core/ultron.py`, `core/vision_model.py`, `core/banner.py`, `core/docs_model.py` |
| Natasha (companion), Hakeem (scholar) | `companion/`, `hakeem/` |
| The project's own trained checkpoint | `ai/mind.py`, `ml/` |
| Code / Presentation / Scene studios | `core/coder_model.py`, `core/presentation_model.py`, `gui/scene3d.py` |
| Enforced offline mode | `core/offline.py` (`FAYD_OFFLINE=1` blocks every non-loopback connection) |

### 2.5 Documentation / obsolete configuration

| Item | Location | Action |
| --- | --- | --- |
| "Two of the catalog entries need no card — both have a free tier" presented as settled fact | `README.md` | Qualified: the text now says a free tier is the provider's own offer and must be confirmed. |
| `cloud status` naming only the paid default provider's key | `core/cloud_model.py` | The no-key message now states that no cloud provider is required and points at `python -m cli cloud free`. |
| No LiteLLM configuration | — | Nothing to remove. |

## 3. Remediation performed

Small and additive; no architecture, schema, data, or security boundary changed.

1. `core/cloud_model.py`
   - `FREE_TIER_NOTE` (new): a free tier is the provider's own offer, and no
     cloud provider is required.
   - `cloud_status()`: a missing key now reports "No cloud provider is required:
     every other mouth runs on this machine" and points at `python -m cli cloud
     free`, instead of only naming one paid provider's key variable.
   - `free_provider_summaries()` documents that "free" is the catalog's record of
     the provider's offer, not a promise by this project.
2. `ai/cloud.py` — `cloud providers` prints `FREE_TIER_NOTE` after the free-provider
   block, so the CLI and the window cannot disagree.
3. `README.md` — the free-tier paragraph carries the confirmation caveat and the
   statement that no cloud provider is required.

Nothing was removed from the default execution path because nothing paid was on
it. Paid integrations stay optional and opt-in, exactly as before.

## 4. Startup without a paid provider

`python -m cli ui status` and `python -m cli cloud status` were run with **no**
provider key in the environment:

- `python -m cli ui status` reports the React workspace state and the Local API
  state; it needs no provider and no key.
- `python -m cli cloud status` reports honestly that no key is set for the
  chosen provider, that no cloud provider is required, and the next step for
  either a free provider or staying local. It makes no network request.
- The default answering mouth is the project's own model (or the grounded
  retrieval mouth), never a cloud provider.

## 5. Tests executed

```bash
python -m pytest -q tests/test_desktop_ui.py tests/test_cloud_model.py tests/test_local_api_cli.py
```

Focused on provider configuration/default selection, startup without credentials,
the preview boundary, and the desktop launch path. Results are recorded in the
pull request that carries this document.

## 6. Remaining limitations

- The Cloud mouth's **default provider is still OpenAI** when a user opts into
  that mouth and has not chosen one. It is never reached implicitly, but it is a
  paid provider being the first suggestion. Changing it is a product decision
  (which provider should an opt-in surface suggest?), so it was not changed here.
- Free-tier availability is a third-party fact that this repository cannot
  verify at runtime; the UI and CLI therefore state that the user must confirm it.
- A local mouth needs its own weights. The project never downloads them
  automatically; `python -m cli shared-models download --approve` and the per-mouth
  `download --approve` commands are the governed path.
- `ui/dist` is a build artifact. A hosted preview needs `npm ci && npm run build`
  once; the preview itself downloads nothing.

## 7. OpenHands runtime configuration — separate, external action

The **agent runtime** that runs this task selects its model/provider outside this
repository. On this machine the profiles live under `/var/openhands/profiles/`
(`Default.json`, `deepseek-v4.1-flash.json`, `openhands_deepseek-v4.1-flash.json`);
they were **not** read for values, **not** modified, and no key was displayed.

Therefore:

- Changing files in this repository **does not** change the OpenHands/LiteLLM
  model or provider selection.
- Switching the runtime to a free or local provider is a separate configuration
  action in the runtime's own settings (its profile/provider settings or the
  `LLM_MODEL` / `LLM_BASE_URL` / `LLM_API_KEY` environment it is started with).
- That action was **not performed** here and is **not** claimed as completed. It
  needs the owner's own decision and credentials, and it is out of scope for a
  repository change.
