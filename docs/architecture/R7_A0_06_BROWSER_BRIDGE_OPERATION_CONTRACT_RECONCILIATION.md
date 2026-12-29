# R7-A0.06 — Browser Bridge Operation Contract Reconciliation

**Document type:** Contract and authorization reconciliation (read-only review).
**Baseline:** `main` @ `aeff088` — *R7-A0.05: give the workspace a named runtime,
and the browser is the one that works* (PR #412 merged).
**Date:** 2026-12-28.
**D-07:** **DESIGN PROPOSED — ACCEPTANCE PENDING** (unchanged by this document).
**Local API:** activation and token provisioning **not authorized** (unchanged).
**Tauri desktop runtime:** outside the currently operational browser scope
(unchanged).
**Scope:** documentation only. No application source, bridge registration,
dispatch, authorization logic, allowlist, Windows configuration, token, database,
schema, backup, or private data was read, modified, or exercised.

> This is **not** D-07 acceptance, **not** a security audit, and **not** security
> acceptance. It establishes what the merged implementation exposes and what
> authorization basis each operation has — nothing more.

---

## 1. Executive summary

1. The Browser Bridge exposes **exactly 13 operations**, all of them
   `POST` requests to fixed same-origin routes served by the Python desktop
   workspace server (`python -m cli ui`), all `readOnly: true`,
   `requiresAuthentication: false`, `ownerPolicy: 'none'`.
2. **No operation has an established governance authorization basis.** No owner
   decision names these routes; no approved technical contract authorizes this
   transport; the R7 reports that introduced them describe themselves as
   *implemented*, and argue technical safety (read-only, owner-free, no token)
   rather than citing an authorization.
3. **The previous four-operation baseline was not superseded by a decision.** It
   was widened three times inside the same technical workstream:
   4 (R7-A0.03) → 7 (R7-A0.04) → 9 (PR #402) → **13** (PR #412's allowlist).
   The gate that R7-A0.03 itself named — *"The next operation requires D-07
   trusted profile-to-owner mapping and a specific security review"* — was not
   recorded as satisfied, nor formally amended.
4. **DA-03 cannot be read as authorizing the surface.** DA-03 is
   `APPROVED — L1 DESIGN ONLY` (design, not implementation), its allowlist is a
   closed list of **22 named operations**, it states *"No expansion beyond this
   list is approved"* and *"This list is not permission to implement equivalent
   operations under different names"*. Against the bridge: **1 exact name
   match** (`knowledge.search`), **8 semantic equivalents**, **1 weak
   equivalent**, **3 with no DA-03 counterpart**.
5. **The one exact name match does not satisfy the restriction DA-03 attaches to
   it.** DA-03 requires `knowledge.search` to *"enforce source-level
   authorization server-side"* and to search *"approved/authorized sources
   only"*. The bridge route is **unauthenticated**, has **no caller identity**,
   and performs **no source-level authorization**; it searches the whole shared
   knowledge base and returns text snippets.
6. **`knowledge.search` is the only content-bearing operation.** The other
   twelve return metadata only — booleans, counts, keys, labels, versions,
   states. It is therefore the operation that most materially expands the
   boundary, because the shared knowledge base can contain documents the user
   imported through the Import Center.
7. **The Natasha privacy boundary holds.** No operation reads her memory,
   learning records, configuration, or corpus. Two read models disclose only
   that a private owner exists (`scope: "private"` on her catalog row, and a
   `private_owners: 1` count) — metadata, not private data, but a disclosure the
   owner should accept or reject explicitly.
8. **Classification:** all 13 are `IMPLEMENTED — AUTHORIZATION NOT
   ESTABLISHED`; `knowledge.search` additionally conflicts with the restriction
   DA-03 attaches to its own name. None is silently approved, removed, or
   changed by this document.

---

## 2. Verified implementation baseline and method

| Item | Value |
| --- | --- |
| Branch | `main` |
| Commit | `aeff088` (`R7-A0.05: … (#412)`) |
| Parent | `162ffd6` (`R7: make the desktop workspaces genuinely interactive (#411)`) |
| Clone depth | **shallow (`git rev-list --count HEAD` = 10)** |
| Working tree at review | one unrelated untracked file preserved, untouched |

**Method:** every operation was read from its registration, dispatch, route
table, validator, and handler in the merged source — not from documentation.
Line numbers below are from commit `aeff088`.

**Documented limit:** the clone is shallow, so `git log -S` cannot attribute an
introduction commit: it reports the shallow graft (`4afdcaa`) for every symbol.
Provenance in §5 is therefore taken from the reports' own recorded baselines and
from which operations each report enumerates, **not** from commit archaeology.

### 2.1 Where the contract lives

| Layer | Symbol | Location |
| --- | --- | --- |
| Operation ids (26, closed) | `OPERATION_IDS` | `ui/src/lib/backend/contract.ts:20-47` |
| Per-operation spec table | `OPERATION_SPECS` | `ui/src/lib/backend/contract.ts:78-…` |
| Runtime allowlist (13) | `APPROVED_OPERATIONS` | `ui/src/lib/runtime/approved.ts:13-27` |
| Exposure rule | `contractAllowsExposure` | `ui/src/lib/runtime/approved.ts:38-47` |
| Withheld operations (13) | `WITHHELD_OPERATIONS` | `ui/src/lib/runtime/approved.ts:53-73` |
| Browser adapter (refuses before building a request) | `createBrowserRuntime().invoke` | `ui/src/lib/runtime/browser.ts:18-35` |
| Transport (no credential) | `callDesktopOperation` | `ui/src/lib/backend/desktop-call.ts` |
| Python route constants (13) | `BRIDGE_ROUTES` | `api/desktop_routes.py:19-33` |
| Python dispatch | `_serve_operation` | `core/desktop_ui.py:471-542` |
| Envelope validator | `validate_operation_request` | `api/desktop_contract.py:30-73` |
| Read models | `*_response` builders | `api/desktop_workspaces.py:1004-1190` |
| Health/readiness | `health_check_response`, `ready_check_response` | `api/desktop_health.py:379`, `:397` |
| App metadata/features | `app_info_response`, `app_features_response` | `api/desktop_app.py:204`, `:247` |

### 2.2 How a call is confined (the substitute for authentication)

Every operation passes through the same four guards, and no operation has any
other authorization step:

1. **Route closure** — `_bridge_path()` (`core/desktop_ui.py:570`) compares the
   path against `BRIDGE_ROUTES`; an unlisted path is a static-file request or a
   `404`. The dispatch chain (`:503-542`) is a fixed `if/elif` on the path, so
   there is no operation-by-name dispatch and no generic invoke.
2. **Loopback-only** — `_request_is_allowed()` (`:573`): the `Host` header must
   resolve to a loopback host, a present `Origin` must be loopback, and any
   `Forwarded`/`X-Forwarded-*` header refuses the request.
3. **Same-origin** — `_same_origin()` (`:589`): a present `Origin` must equal the
   request `Host` exactly. **A missing `Origin` is allowed** ("for a local
   command-line probe"), so a local process that is not a browser can call every
   route.
4. **Envelope exactness** — a `4_096`-byte body cap (`:494`), `application/json`
   only, `REQUEST_KEYS` must match exactly (`api/desktop_contract.py:20`), the
   payload key set must match exactly (`:63-66`), and a wrong `operation`,
   unknown key, oversized body, or malformed JSON is a `400` with
   `INVALID_REQUEST` / `UNSUPPORTED_OPERATION`.

**This is transport confinement, not authentication.** There is no caller
identity, no token, no actor, no owner, and no per-request authorization
decision. `desktop-call.ts:176` sends `credentials: 'omit'`.

---

## 3. Complete inventory of the 13 operations

All thirteen share: `POST`, `DesktopOperationRequest.v1` →
`DesktopOperationResponse.v1`, `readOnly: true`, `requiresAuthentication: false`,
`ownerPolicy: 'none'`, `credentials: 'omit'`, a `400` `INVALID_REQUEST` on any
envelope violation, and a `503`-class `unavailable` result (never a fabricated
one) when a backend source is absent. Differences are in the columns below.

| # | Operation | Route | Handler | Input | Data read | Content? |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `health.check` | `/api/health` | `api/desktop_health.py:379` | `{}` | Local API `GET /health` (proxied, no token) | metadata |
| 2 | `health.ready` | `/api/health/ready` | `api/desktop_health.py:397` | `{}` | Local API `GET /ready` (proxied, no token) | metadata |
| 3 | `app.info` | `/api/app/info` | `api/desktop_app.py:204` | `{}` | `core.version`, `core.paths`, `core.offline` | metadata |
| 4 | `app.features` | `/api/app/features` | `api/desktop_app.py:247` | `{}` | `core.optional_deps` (fixed key set) | metadata |
| 5 | `home.status` | `/api/home/status` | `api/desktop_workspaces.py:1004` | `{}` | composite of 3, 4, 7, 8, 9, 10 + Local API state | metadata |
| 6 | `conversation.status` | `/api/conversation/status` | `:1020` | `{}` | optional-runtime states, `llama_cpp` presence | metadata |
| 7 | `memory.status` | `/api/memory/status` | `:1035` | `{}` | store/index **presence** booleans, schema version, category names | metadata |
| 8 | `learning.status` | `/api/learning/status` | `:1050` | `{}` | store **presence**, schema version, kind names, owner **counts** | metadata |
| 9 | `characters.catalog` | `/api/characters/catalog` | `:1065` | `{}` | static `PERSONAS` + isolation scope labels | metadata |
| 10 | `studios.status` | `/api/studios/status` | `:1080` | `{}` | optional-runtime states per studio | metadata |
| 11 | `settings.status` | `/api/settings/status` | `:1177` | `{}` | app info, Local API state, feature counts, **presence** booleans | metadata |
| 12 | `knowledge.search` | `/api/knowledge/search` | `:1095` | `{query, limit}` | shared knowledge base + FTS index | **text snippets** |
| 13 | `learning.curriculum` | `/api/learning/curriculum` | `:1162` | `{}` | `core.curriculum_knowledge.courses()` seed | metadata |

### 3.1 Input validation (exact)

- Twelve operations: `payload_keys=None` → the payload must be exactly `{}`;
  any key (including `owner`, `actor`, `profile`) makes the request
  `INVALID_REQUEST` (`api/desktop_contract.py:63-66`).
- `knowledge.search`: exactly `{query, limit}`; `query` 1–120 characters,
  `limit` 1–8 (`api/desktop_workspaces.py:152`, `:1123-1130`).
- Every operation: `timeout_ms` bounded per operation
  (`MIN_OPERATION_TIMEOUT_MS`…`*_MAX_TIMEOUT_MS`), `request_id` matched against
  `REQUEST_ID_RE` (`api/desktop_contract.py:19`).

### 3.2 Output shape discipline

Each operation has its own `_valid_*` validator on the Python side and a strict
TypeScript parser on the UI side; an extra field, an unknown state value, or any
token-bearing field is rejected (`ui/src/lib/backend/workspace-read-models.ts`).
No result carries a token, a token path, a filesystem path, an owner record, a
memory record, a learning record, or a character configuration
(`api/desktop_workspaces.py:1-24`).

---

## 4. Per-operation authorization matrix

Classification vocabulary, as required by the review brief:

- **A1** — explicitly authorized by an approved project decision.
- **A2** — explicitly authorized by an existing approved technical contract.
- **A3** — `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`.
- **A4** — conflicts with an approved restriction.
- **A5** — not applicable, with a documented reason.

| # | Operation | Closest DA-03 name | Match | Class |
| --- | --- | --- | --- | --- |
| 1 | `health.check` | `monitoring.get_service_health` | semantic equivalent | **A3** |
| 2 | `health.ready` | `monitoring.get_service_health` | semantic equivalent (second op → same name) | **A3** |
| 3 | `app.info` | `app.get_version` (+ `app.get_status`) | semantic equivalent | **A3** |
| 4 | `app.features` | `app.get_capabilities` | semantic equivalent | **A3** |
| 5 | `home.status` | — (composite of `app.get_status` + `monitoring.get_service_health` + counts) | no single name | **A3** |
| 6 | `conversation.status` | — | no DA-03 counterpart (DA-03 has session ops, not availability) | **A3** |
| 7 | `memory.status` | `memory.get_workspace_status` | semantic equivalent | **A3** |
| 8 | `learning.status` | `learning.get_status` | semantic equivalent | **A3** |
| 9 | `characters.catalog` | `characters.list_available` | semantic equivalent | **A3** |
| 10 | `studios.status` | `app.get_capabilities` | semantic equivalent | **A3** |
| 11 | `settings.status` | `settings.get_preferences` | **not** equivalent (reads configuration/presence, not presentation preferences) | **A3** |
| 12 | `knowledge.search` | `knowledge.search` | **exact name** | **A3 + A4** |
| 13 | `learning.curriculum` | `learning.list_available` | weak equivalent (a seed catalogue, not the caller's items) | **A3** |

Counts: **A1 = 0, A2 = 0, A3 = 13, A4 = 1 (also A3), A5 = 0.**

### 4.1 Why A1 and A2 are empty

- **A1:** no decision in `docs/architecture/` names any of the thirteen routes.
  `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` is the authoritative decision register;
  it names `DA-01`…`DA-10`, `P-15`, and the DA-03 allowlist — none of them a
  desktop same-origin route.
- **A2:** `R7_A0_01_BACKEND_INTEGRATION_FOUNDATION.md` is a *report*, not an
  approved contract, and it says so itself: its §12 heading is *"Next integrated
  implementation batch (**not authorized by this one**)"*, with "approve the exact
  operation subset" as step 2 and the Rust IPC proxy as step 3. No later document
  records that approval.

### 4.2 Why DA-03 does not cover the surface

Three independent reasons, any one of which is sufficient:

1. **Level.** DA-03 is `APPROVED — L1 DESIGN ONLY`. Its own text: *"DA-03 does
   not implement any operation, change runtime behavior, establish Gateway
   enforcement, close a blocker, or grant security acceptance."*
   `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` §3 states: *"No L2 is granted by
   R6-A0.17."*
2. **Names.** *"No expansion beyond this list is approved"* and *"This list is
   not permission to implement equivalent operations under different names."*
   Eleven of the thirteen are therefore not covered even by analogy; one
   (`settings.status`) is not even an analogy; one (`knowledge.search`) matches.
3. **Mandatory constraints.** DA-03 requires, for **every** approved operation,
   *"Authenticate the actual caller through the trusted application/service
   boundary"* (5) and *"Enforce authorization server-side for every request"* (6).
   The bridge has no caller authentication and no per-request authorization; it
   substitutes loopback binding, `Host`/`Origin` checks, and exact envelopes
   (§2.2). That substitution may be reasonable for a local desktop surface — but
   it is a **different model**, and it is not what DA-03 approved.

**Two readings, one disposition.** Either (a) the desktop same-origin route *is*
the regular UI's operation surface, in which case DA-03's closed list applies and
everything outside it is unauthorized; or (b) it is a transport DA-03 never
contemplated, in which case a new decision is required. Under both readings the
disposition is the same: **no operation has an established authorization basis,
and a formal decision or amendment is required.** This document takes no position
on which reading is correct — that is the owner's call.

### 4.3 The `knowledge.search` restriction conflict (A4)

DA-03 attaches two restrictions to the only exact name match:

> `knowledge.search` searches approved/authorized sources only, enforces
> source-level authorization server-side, and is not permission to private
> memory or unrestricted filesystem content.

The bridge operation:

- has **no caller identity** and **no source-level authorization**;
- searches **the whole shared knowledge base**
  (`core.knowledge_base.default_knowledge_base_dir()`) via
  `KnowledgeTextIndex.search` (`api/desktop_workspaces.py:546-572`);
- returns up to **8 snippets of 500 characters** plus title, source tag,
  category, and score.

It does **not** reach private memory or an unrestricted filesystem (it is bounded
to one store, one index, one query, eight rows), so the *second* half of the
restriction is respected. The *first* half — source-level authorization — is not
implemented at all. This is a conflict with an approved restriction, not merely a
missing authorization, and it must be resolved by decision, not by argument.

---

## 5. Reconciliation of the four-operation baseline with the thirteen

### 5.1 The actual sequence

| Step | Operations | Evidence |
| --- | --- | --- |
| R7-A0.02 | 1 — `health.check` | report header: *"one read-only operation was connected"*; baseline `dbe8138` |
| R7-A0.03 | 4 — `+ health.ready`, `app.info`, `app.features` | report table of four; baseline `00500b6` |
| R7-A0.04 | 7 — `+ home.status`, `conversation.status`, `memory.status`, `learning.status`, `characters.catalog`, `studios.status`, `settings.status` | report table of seven; `AGENTS.md` Phase 77 |
| PR #402 (*"R7-A0.05: complete safe workspace read-model workflows"*) | 9 — `+ knowledge.search`, `learning.curriculum` | the two operations exist in `BRIDGE_ROUTES` and in `OPERATION_SPECS`, but **no architecture report enumerates them**; the R7-A0.04 report lists seven |
| PR #412 (*"R7-A0.05: …"*) | 13 — the runtime allowlist equals the route table | `ui/src/lib/runtime/approved.ts:13-27`; the capability surface reports *"13 of 13"* |

### 5.2 The nine beyond the four

| Operation | Introduced by | Access | Expands the boundary? |
| --- | --- | --- | --- |
| `home.status` | R7-A0.04 | aggregates 3/4/7/8/9/10 + Local API **state** | yes — new composite, but metadata only |
| `conversation.status` | R7-A0.04 | optional-runtime states | yes — new: reports which answering services exist |
| `memory.status` | R7-A0.04 | store **presence**, schema version, category names | yes — new: reveals storage layout *existence* |
| `learning.status` | R7-A0.04 | store **presence**, schema version, kind names, **owner counts** | yes — new: reveals privacy *counts* |
| `characters.catalog` | R7-A0.04 | static personas + scope labels | yes — new: reveals character identity + privacy labels |
| `studios.status` | R7-A0.04 | optional-runtime states | yes — new: reveals which studios can run |
| `settings.status` | R7-A0.04 | app, Local API, features, **presence** booleans | yes — new: reveals data-directory *existence* |
| `knowledge.search` | PR #402 | shared corpus + FTS | **yes — first content-bearing operation** |
| `learning.curriculum` | PR #402 | static curriculum seed | yes — new: returns 48 courses / concepts / relation counts |

### 5.3 Did the expansion require a decision?

**Yes, by the workstream's own rule.** R7-A0.03 §9:

> The next operation requires D-07 trusted profile-to-owner mapping and a
> specific security review.

R7-A0.04 crossed that gate for seven operations, and PR #402 for two more,
without recording either condition. The crossing was argued rather than decided:
the new operations are *owner-free*, and the gate's wording ("the next
operation") was read as "the next owner-scoped operation". That is a defensible
technical reading — none of the nine selects or reads an owner — but it is a
reading adopted in implementation, not a determination recorded by the owner.

**Therefore the four-operation baseline was not superseded; it was widened.** A
reviewer cannot conclude from PR #412 that 13 is approved. The correct statement
is: 4 were the last operation set with a documented (if self-imposed) gate, and 9
were added afterwards without one.

### 5.4 A documentation defect worth fixing

Two different batches carry the identifier **R7-A0.05**: PR #402 (*complete safe
workspace read-model workflows*) and PR #412 (*browser runtime integration*). The
architecture index lists neither, and the two operations added by #402 appear in
no architecture report. Whatever the disposition of the operations, the
identifier collision and the missing report entry should be corrected.

---

## 6. Protected-data and owner-context analysis

### 6.1 Does any operation need an owner or profile context?

**No.** All thirteen declare `ownerPolicy: 'none'`, all thirteen accept an empty
payload (except `knowledge.search`, which accepts only `query`/`limit`), and any
`owner`/`actor`/`profile` key makes the request invalid. No route resolves a
profile, a persona, or a memory owner. D-07's trusted
profile-to-memory-owner mapping is therefore **not** exercised anywhere — which
is why every owner-scoped operation remains withheld
(`ui/src/lib/runtime/approved.ts:53-73`).

### 6.2 What is actually read, by sensitivity

| Class | Operations | What is disclosed |
| --- | --- | --- |
| **General application information** | 1, 2, 3, 4, 6, 10, 13 | service health/readiness, version, build metadata, optional-runtime availability, the public curriculum seed |
| **Storage architecture metadata** | 7, 8, 11 (and 5 by composition) | *whether* a store/index/directory exists, schema versions, category and kind names, owner **counts** |
| **Character identity metadata** | 9 (and 5) | the eight owners' key, display name, role, and privacy scope label |
| **Shared corpus content** | 12 | up to 8 text snippets (≤500 chars each) from `data/knowledge_base` |
| **Private / owner-scoped data** | **none** | no memory record, learning record, character configuration, private corpus, audit event, token, or path |

### 6.3 The one genuinely material question

`data/knowledge_base` is the **shared** store — but it is shared by the
application, not guaranteed to contain only public material: the Import Center
and the ingestion subsystem write the user's own imported documents into the same
store (`gui/import_center.py:215` defaults `store_dir` to
`default_knowledge_base_dir()`, and `ingest/` writes chunks tagged
`INGESTED_SOURCE="ingested"`). So `knowledge.search` can
return text from a document the user imported, to any process that can reach the
loopback port (and to any page on the same origin).

That is **not** an owner-scoped read in the D-07 sense — the store has no owner —
but it is user-supplied content, and it is the only operation where the
distinction between "general application information" and "the user's own
material" becomes thin. The owner should decide explicitly whether that is
acceptable for an unauthenticated loopback route, or whether `knowledge.search`
should (a) be restricted to non-`ingested` sources, (b) require the Local API's
authentication, or (c) remain as it is. This document does not change it.

---

## 7. Natasha privacy boundary assessment

| Question | Finding |
| --- | --- |
| Is her memory read? | **No.** No route touches `data/characters/natasha`, `data/learning/.../natasha`, or any per-owner store. |
| Is her learning record read? | **No.** `learning.status` returns *counts* (`SHAREABLE_OWNERS`, `PRIVATE_OWNERS`), never a record. |
| Is her configuration read? | **No.** `characters.catalog` reads the static `PERSONAS` table, not `core.character_registry` (the user's applied configuration). |
| Is her identity disclosed? | **Yes, as metadata.** Her catalog row carries `scope: "private"`, and `learning.status` reports `private_owners: 1`. Both confirm a private owner exists; neither exposes a record, a path, a count of her memories, or her corpus. |
| Does anything widen her sharing? | **No.** `effective_sharing`/`effective_training` and the isolation policy are untouched; no bridge operation writes anything. |
| Does the "share all" path become reachable? | **No.** No operation reaches `KnowledgeSharing` or `learn_from_all`. |

**Assessment:** the DA-06/Q-07 privacy boundary is **preserved**. The two
metadata disclosures above are the only Natasha-related facts on the wire, and
they should be recorded as an accepted (or rejected) disclosure rather than left
implicit — a private owner's *existence* is still information.

A related fidelity note (not a privacy issue): because the catalog reads the
shipped `PERSONAS` table, a character the user renamed through the Characters
window still appears under its shipped name. The read model is honest about what
it reads; it is simply not reading the applied configuration (which is
owner-scoped and therefore correctly out of scope).

---

## 8. Findings, discrepancies, and unresolved questions

| ID | Finding | Severity |
| --- | --- | --- |
| F-01 | No operation has a governance authorization basis (A1 = 0, A2 = 0). | **High** (governance) |
| F-02 | DA-03's closed list cannot cover the surface: L1 only, "no expansion", "not permission … under different names", and its mandatory caller-authentication constraint is not met by design. | **High** (governance) |
| F-03 | `knowledge.search` conflicts with the source-authorization restriction DA-03 attaches to its own name. | **High** (contract) |
| F-04 | The 4 → 13 expansion crossed R7-A0.03 §9's own gate ("the next operation requires D-07 … and a specific security review") without recording either condition. | **High** (process) |
| F-05 | `knowledge.search` is the first content-bearing operation, and the shared corpus may contain user-imported documents. | **Medium** (data) |
| F-06 | `characters.catalog` and `learning.status` disclose that a private owner exists (metadata only). | **Low** (disclosure) |
| F-07 | Two batches share the identifier R7-A0.05; `knowledge.search`/`learning.curriculum` appear in no architecture report. | **Low** (documentation) |
| F-08 | `settings.status` has no DA-03 counterpart at all (it is not `settings.get_preferences`). | **Low** (mapping) |
| F-09 | The bridge is unauthenticated by design and accepts a missing `Origin`, so any local process — not only the workspace page — can call every route. | **Medium** (confinement model) |
| F-10 | Shallow clone: introduction commits could not be verified from history. | **Informational** |

### Unresolved questions (explicitly open)

1. **Q-1 — Which reading of DA-03 governs the desktop surface?** Is the
   same-origin route the "regular UI" (closed list applies) or a new transport
   (new decision needed)? *Open — owner.*
2. **Q-2 — Does the owner authorize the thirteen operations as a named set**, at
   L1 design, with a companion L2 implementation record? *Open — owner.*
3. **Q-3 — May an unauthenticated loopback route return corpus text** that may
   include user-imported documents? *Open — owner.*
4. **Q-4 — Is the metadata disclosure of a private owner's existence accepted?**
   *Open — owner.*
5. **Q-5 — Was R7-A0.03 §9's gate satisfied, waived, or amended** for the nine
   later operations? *Open — owner.*
6. **Q-6 — Does the browser transport need the Local API's authentication** once
   the Local API is activated, or does loopback confinement remain the model?
   *Open — and it cannot be answered by enabling the Local API, which remains
   unauthorized.*

---

## 9. Recommended disposition per operation

No operation is approved, removed, or modified by this document. These are
recommendations for the owner's decision.

| # | Operation | Recommendation |
| --- | --- | --- |
| 1 | `health.check` | Retain. Lowest-risk operation; a natural first entry in an authorized read-only set. Record it explicitly in the decision that covers the surface. |
| 2 | `health.ready` | Retain, but decide whether two operations are needed for one DA-03 name, or whether `ready` is a distinct capability. |
| 3 | `app.info` | Retain. Public build metadata; maps cleanly to `app.get_version`. |
| 4 | `app.features` | Retain. Maps cleanly to `app.get_capabilities`. |
| 5 | `home.status` | Retain if composites are acceptable; otherwise have the Home workspace compose 3/4/7/8/9/10 client-side and drop the route. Its value is one round trip, not new data. |
| 6 | `conversation.status` | Retain. It reports capability availability, not conversation content; name it in the decision as a *status* operation so it is not mistaken for `chat.*`. |
| 7 | `memory.status` | Retain. Presence booleans only; the closest match to DA-03's `memory.get_workspace_status`. |
| 8 | `learning.status` | Retain. Consider dropping the `private_owners` count (see Q-4) — the `private_owner_excluded: true` flag already carries the guarantee without the count. |
| 9 | `characters.catalog` | Retain, and decide Q-4 explicitly. Consider returning the privacy *policy* rather than a per-owner `scope` label. |
| 10 | `studios.status` | Retain. Availability only; a gated studio is reported gated. |
| 11 | `settings.status` | Retain, but stop describing it as `settings.get_preferences`: it reads configuration/data presence and writes nothing. Either rename the concept in the decision or merge it into `home.status`. |
| 12 | `knowledge.search` | **Decide first, keep second.** Resolve Q-3 before treating it as authorized: either restrict it to non-`ingested` sources, or require authentication, or accept the current behavior in writing. Do not let the exact name match imply approval — the restriction attached to that name is unmet. |
| 13 | `learning.curriculum` | Retain. A static seed catalogue; the weakest DA-03 mapping (`list_available`), so name it explicitly rather than relying on analogy. |

### 9.1 What must not be inferred from this document

- That the thirteen operations are approved — **they are not**.
- That the thirteen are prohibited — **they are not**; they are
  implemented-and-unclassified.
- That D-07 is closer to acceptance — **it is not**; nothing here exercises the
  owner mapping, and the owner-scoped set remains withheld.
- That the security posture has been verified — **it has not**; no test, attack,
  or review was performed.

---

## 10. Final acceptance status and next steps

**R7-A0.06 status:** `RECONCILIATION COMPLETE — AUTHORIZATION BASIS NOT
ESTABLISHED FOR ANY OF THE 13 OPERATIONS — OWNER DECISION REQUIRED`.

**Acceptance of the operations: none.** All thirteen remain
`IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`, with `knowledge.search`
additionally `CONFLICT — DA-03 source-authorization restriction`.

### Ordered next steps

1. **Owner decision (Q-1, Q-2).** Record a named decision covering the desktop
   read-only operation set — either as an amendment to DA-03 (if the same-origin
   route is the regular UI) or as a new decision (if it is a new transport),
   stating the transport's confinement model explicitly instead of inheriting
   DA-03's caller-authentication constraint by silence.
2. **Resolve `knowledge.search` (Q-3)** before any further work on it: source
   restriction, authentication, or written acceptance.
3. **Decide the metadata disclosure (Q-4)** for `characters.catalog` and
   `learning.status`.
4. **Close the process gap (Q-5)** by recording whether R7-A0.03 §9's gate was
   satisfied, waived, or amended, so the 4 → 13 expansion has a traceable basis.
5. **Fix the documentation defects (F-07):** resolve the duplicate R7-A0.05
   identifier and add the two PR-#402 operations to the architecture index.
6. **Only then** consider an L2 implementation record and any further
   operation — and D-07 remains a separate, unreached gate for every
   owner-scoped capability.

### Explicit non-claims

- D-07 is **not** accepted by this document; it remains
  `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- No security acceptance, vulnerability assessment, penetration test, or Windows
  verification is claimed.
- No application code, bridge registration, dispatch, authorization logic,
  allowlist, Windows setting, token, database, schema, backup, or private record
  was modified or read beyond the source inspection described in §2.
- The Local API was not enabled; no token was inspected, provisioned, displayed,
  or transmitted.

---

## Appendix A — Files inspected

`api/desktop_routes.py`, `api/desktop_contract.py`, `api/desktop_health.py`,
`api/desktop_app.py`, `api/desktop_workspaces.py`, `core/desktop_ui.py`,
`ui/src/lib/backend/contract.ts`, `ui/src/lib/runtime/{approved,browser,detect,types}.ts`,
`ui/src/lib/backend/{desktop-call,workspace-read-models}.ts`,
`tests/test_desktop_readonly.py`, `tests/test_desktop_workspaces.py`,
`docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md`,
`docs/architecture/R7_A0_01_BACKEND_INTEGRATION_FOUNDATION.md`,
`docs/architecture/R7_A0_02_HEALTH_CHECK_INTEGRATION.md`,
`docs/architecture/R7_A0_03_READ_ONLY_CAPABILITIES.md`,
`docs/architecture/R7_A0_04_WORKSPACE_READ_MODELS.md`,
`docs/architecture/R7_A0_05_BROWSER_RUNTIME_INTEGRATION.md`,
`docs/architecture/README.md`, `AGENTS.md`.

## Appendix B — The 13 operations, one line each

```text
health.check         POST /api/health              → Local API GET /health (proxied, no token)
health.ready         POST /api/health/ready        → Local API GET /ready  (proxied, no token)
app.info             POST /api/app/info            → version, build, offline state
app.features         POST /api/app/features        → fixed optional-runtime key set
home.status          POST /api/home/status         → composite summaries + Local API state
conversation.status  POST /api/conversation/status → answering-service availability
memory.status        POST /api/memory/status       → store presence, schema, categories
learning.status      POST /api/learning/status     → store presence, schema, kinds, counts
characters.catalog   POST /api/characters/catalog  → eight owners: key, name, role, scope
studios.status       POST /api/studios/status      → per-studio availability
settings.status      POST /api/settings/status     → app, Local API, features, presence
knowledge.search     POST /api/knowledge/search    → up to 8 snippets from the shared corpus
learning.curriculum  POST /api/learning/curriculum → static curriculum seed catalogue
```
