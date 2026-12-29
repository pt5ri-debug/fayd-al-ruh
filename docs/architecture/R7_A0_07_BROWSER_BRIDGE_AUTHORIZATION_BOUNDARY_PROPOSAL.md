# R7-A0.07 — Browser Bridge Authorization Boundary Proposal

**Document type:** Governance and architecture proposal (documentation only).
**Baseline:** `main` @ `7891e98` — *R7-A0.06: reconcile the 13 browser-bridge
operations against the approved decisions* (PR #413 merged).
**Date:** 2026-12-28.
**D-07:** `DESIGN PROPOSED — ACCEPTANCE PENDING` (unchanged).
**Local API:** activation and token provisioning **not authorized** (unchanged).
**Tauri desktop runtime:** outside the currently operational browser scope
(unchanged).
**Status of this document:** `PROPOSAL PREPARED — NO OPERATION AUTHORIZED — OWNER
DECISIONS REQUIRED`.

> **This document grants nothing.** It does not authorize runtime implementation,
> does not accept D-07, does not perform or claim security verification, and does
> not reclassify any of the thirteen operations. R7-A0.06's finding stands
> unchanged: every operation is `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`,
> and `knowledge.search` additionally conflicts with the restriction DA-03
> attaches to its own name.

---

## 1. Executive summary

1. **The thirteen operations split cleanly into three authorization classes**,
   and only one of them needs something the project does not have:
   - **eleven** are public application/architecture metadata with no owner, no
     record, and no user content — a defensible candidate for an explicit
     *non-owner-scoped* authorization;
   - **one** (`knowledge.search`) returns **document text** from a shared store
     that also holds user imports, and cannot be made safe by argument — it needs
     a source-level restriction and a separate decision;
   - **one** (`characters.catalog`) is metadata about identities, including the
     existence of a private owner, which needs a disclosure decision rather than
     an authorization decision.
2. **DA-03 governs the operation set, not the transport.** DA-04 treats the
   transport separately (Tauri is the exclusive *streaming* channel), and P-15
   explicitly contemplates "any future browser-based UI formally added to project
   scope". Reading DA-03 as *transport-neutral* is therefore the reading most
   consistent with the record — and it changes nothing about the outcome, because
   DA-03's list is closed, is L1-only, and its own text forbids re-implementing
   its operations "under different names".
3. **The smallest honest path is one new decision, not an amendment.** Amending
   DA-03 would retroactively reinterpret a closed, owner-approved list — exactly
   what the project's own provenance rule forbids. This document therefore
   proposes a **new decision (working identifier `DA-11`)** that names a closed
   read-only operation set, states its confinement model, and explicitly records
   that confinement is **not** caller authentication.
4. **`knowledge.search` should be restricted before it is authorized.** The
   shared corpus mixes public fetches (Wikipedia/Gutenberg/Wikisource) with
   documents the Import Center wrote there (`source="ingested"`), and the index
   query has **no source filter** (`KnowledgeTextIndex.search` accepts only
   `query`, `limit`, `store`). A source allow-list is a small, additive change
   that makes the operation defensible **without** D-07 — because it removes
   user-provided content rather than authenticating a reader.
5. **Transport controls are not authentication, and this proposal says so
   explicitly.** Loopback binding, `Host`/`Origin` checks, a 4 KB payload cap,
   and `credentials: 'omit'` bound *where* and *how much*, never *who*. Any local
   process — including a different local user's process on Windows — can call
   every route today; the same-origin check even permits a **missing** `Origin`
   by design. That is acceptable only for content that is genuinely public, and
   it must be recorded as the model rather than inherited by silence.
6. **The current browser UI can keep working unchanged.** Eleven operations keep
   their screens exactly as they are; `knowledge.search` keeps its screen but its
   *result set* should be narrowed to public sources; nothing is disabled,
   removed, or re-routed by this phase.
7. **Nothing owner-scoped moves.** D-07 remains a hard prerequisite; no
   profile-to-owner resolver, no owner selection, no memory/learning/character
   record, no Local API activation, no token, no Windows change, and Natasha
   stays permanently outside the ordinary Owner Edition scope (`U-14` DENY).

---

## 2. Verified baseline

| Item | Value |
| --- | --- |
| Branch | `main` |
| Commit | `7891e98` (`R7-A0.06 … (#413)`) |
| Preceding | `aeff088` (R7-A0.05 / PR #412), `162ffd6` (PR #411), `23189a2` (PR #410) |
| Working tree | one unrelated untracked file preserved, untouched |
| Clone | shallow (depth 10) — no commit archaeology claimed |

### 2.1 Evidence used

| Evidence | What it establishes |
| --- | --- |
| `R7_A0_06_BROWSER_BRIDGE_OPERATION_CONTRACT_RECONCILIATION.md` | the 13 operations, their handlers, inputs, data reads, and the A1/A2/A3/A4 classification |
| `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` | DA-01…DA-10, P-15; L1/L2/L3; DA-03's closed 22-name list, its restrictions, its mandatory constraints, and "No L2 is granted" |
| `PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md` §D-01 | hybrid graph storage: owner partitions + **read-only** `system_shared`; no shared mutable partition |
| `PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md` | D-01…D-09 `APPROVED — L1`; D-07 a hard prerequisite, mapping OPEN |
| `PHASE_3M_16F_D07_DECISION_RECORD.md` | `U-01`…`U-15` (profile/owner 1:1, opaque id, approval separation, session/token limits, immutable snapshot, **`U-14` DENY** Natasha exception, audit separation) |
| `R7_A0_03_READ_ONLY_CAPABILITIES.md` §9 | the self-imposed gate the nine later operations crossed |
| `api/desktop_routes.py`, `core/desktop_ui.py`, `api/desktop_contract.py`, `api/desktop_workspaces.py`, `api/desktop_health.py`, `api/desktop_app.py` | the implementation as merged |
| `ui/src/lib/runtime/{approved,browser}.ts`, `ui/src/lib/backend/desktop-call.ts` | the runtime allowlist and the credential-free transport |
| `core/knowledge_index.py` `search()`, `ingest/pipeline.py` `INGESTED_SOURCE`, `gui/import_center.py:215` | the corpus composition and the absence of a source filter |

### 2.2 Preserved statuses (not reinterpreted)

| Status | Value |
| --- | --- |
| D-07 | `DESIGN PROPOSED — ACCEPTANCE PENDING` |
| Local API | disabled; activation and token provisioning not authorized |
| DA-03 | `APPROVED — L1 DESIGN ONLY`; closed list of 22 names |
| L2 implementation authorization | none granted |
| R7-A0.06 classification | 13 × `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`; 1 × conflict |
| Tauri IPC | no bridge; D-07 decision outstanding |

---

## 3. Q-1 through Q-6 — resolution analysis

### Q-1 — Which reading of DA-03 governs the desktop same-origin surface?

**Exact question.** Is the same-origin `POST /api/*` route surface "the regular
UI" that DA-03's allowlist governs, or a transport DA-03 never contemplated (so
that a new decision is required)?

**Relevant decisions and evidence.**
- DA-03 is `APPROVED — L1 DESIGN ONLY`; it approves a *list of operation names*
  for "the regular UI", and forbids expansion or equivalents under other names.
- DA-04 approves **Tauri as the exclusive Streaming transport** and treats
  transport as its own subject ("Ordinary UI Streaming must remain separate from
  administrative and Broker operations"). Transport and operation set are
  therefore already separate concerns in the record.
- P-15's scope is "all project UI platforms — React + Tauri, Tkinter, and **any
  future browser-based UI formally added to project scope**", again treating the
  *platform/transport* as a separate axis from the operation list.
- D-07 `U-01` keeps the "UI Transport/Service Actor" distinct from the principal,
  the OS user, the owner, and the profile — again: transport ≠ operation ≠
  identity.

**Available interpretations.**

| # | Reading | Consequence |
| --- | --- | --- |
| R-1 | The same-origin route **is** the regular UI surface | DA-03's closed list applies verbatim; all 13 are unauthorized; the surface should arguably not exist |
| R-2 | It is a **new transport** outside DA-03 | DA-03 neither authorizes nor forbids; a new decision is required |
| R-3 | DA-03 governs the **operation set**, transport-neutrally | The names still govern; 1 exact match, 11 equivalents (forbidden by DA-03's own text), 1 with no counterpart → 12 of 13 fail on names alone |

**Security and architectural consequences.** R-1 and R-3 both conclude the surface
is unauthorized as built; R-2 concludes it is unclassified. None concludes it is
authorized. R-1 would additionally imply the surface should be withdrawn, which
would break a delivered UI on a technicality rather than a finding.

**Recommended resolution.** Adopt **R-3 as the working interpretation**, because it
is the only one consistent with how the record already separates transport from
operation set (DA-04, P-15, `U-01`) — and then note that R-3's consequence is the
same as R-1's: **the operation set needs an explicit decision.** Do not amend
DA-03 (that would rewrite a closed owner-approved list); record a **new decision**.

**Owner decision required?** **Yes** — the interpretation itself is a governance
act, and the decision that follows from it is the owner's.

**Blocked by D-07?** **No.** The interpretation concerns non-owner-scoped
operations. D-07 governs what may be *added* once a caller can be identified.

---

### Q-2 — Does the owner authorize the thirteen operations as a named set?

**Exact question.** May the project record a closed, named authorization for the
browser bridge's read-only operation set — and if so, at which level and with
which membership?

**Evidence.** R7-A0.06: A1 = 0, A2 = 0, A3 = 13. R7-A0.01 §12 named "approve the
exact operation subset" as a prerequisite and said the batch was "not authorized
by this one". No later record performs that approval.

**Interpretations.**
- **I-1 — Authorize all 13 now.** Simple, but includes `knowledge.search`
  (content) before its source question is settled — this would authorize a
  known-open risk.
- **I-2 — Authorize 12 now, hold 1.** Excludes the content-bearing operation
  until Q-3 is decided; everything the UI shows today keeps working.
- **I-3 — Authorize none; keep developing unclassified.** Preserves the current
  state but leaves every future UI change resting on an unauthorized surface.

**Consequences.** I-1 converts an open risk into an approved one. I-3 leaves the
project's own "no operation without a basis" principle unmet indefinitely and
makes each new screen a fresh governance question. I-2 is the only option that
authorizes nothing that is not defensible today.

**Recommended resolution.** **I-2**, recorded as a new decision (working id
`DA-11`) at **L1 design**, with:
- a closed list of the 12 non-content operations;
- an explicit statement of the **confinement model** (loopback + `Host`/`Origin`
  + payload cap + exact envelope) and an explicit statement that this is **not**
  caller authentication;
- an explicit statement that no owner-scoped operation is covered;
- a companion **L2 implementation record** naming the files, tests, and rollback
  for any change that follows (including the `knowledge.search` filter);
- a named owner for the decision and its date.

`knowledge.search` then enters the set only through a **separate** decision after
Q-3.

**Owner decision required?** **Yes** — this is the substantive authorization.

**Blocked by D-07?** **No** for the 12. **Yes** for anything owner-scoped, which
this decision must state it does not cover.

---

### Q-3 — May an unauthenticated loopback route return corpus text?

**Exact question.** Is it acceptable for an unauthenticated same-origin route to
return up to eight 500-character snippets from `data/knowledge_base`, given that
the store also contains documents the user imported?

**Evidence.**
- `_knowledge_search` (`api/desktop_workspaces.py:546-572`) searches
  `default_knowledge_base_dir()` through `KnowledgeTextIndex.search`.
- `KnowledgeTextIndex.search(query, *, limit, store)` (`core/knowledge_index.py:106`)
  has **no source filter** — it returns the best BM25 matches from the whole
  index.
- `gui/import_center.py:215` defaults `store_dir` to that same directory, and
  `ingest/pipeline.py:74,438` writes those chunks with `source="ingested"`.
- DA-03 restricts `knowledge.search` to "approved/authorized sources only" with
  "source-level authorization server-side".
- D-01 forbids a shared **mutable** partition: `system_shared` is read-only and
  curated; user material belongs in owner partitions.

**Interpretations.**
- **K-1 — Keep as built.** The store is "shared" by design, so its contents are
  shared. Rejected: it is shared by *storage location*, not by *authorization*;
  D-01's model says user material is not system-shared.
- **K-2 — Restrict to public source tags.** Search only chunks whose `source` is
  a known public fetcher tag, excluding `ingested`. Defensible without D-07,
  because it removes user content rather than identifying a reader.
- **K-3 — Require authentication.** Strongest, but requires the caller-auth work
  the project does not have (Q-6), and would block a legitimate public search.
- **K-4 — Accept the current behaviour in writing.** Honest but leaves D-01's
  partition principle contradicted by an approved operation.

**Consequences.** K-1 and K-4 make an approved operation contradict D-01. K-3
couples a public feature to an unbuilt authentication model. K-2 is small
(additive), reversible, and removes the only genuinely user-derived content from
the result set.

**Recommended resolution.** **K-2**, implemented as an additive
`exclude_sources`/`source_filter` parameter on `KnowledgeTextIndex.search` plus a
`_knowledge_search` that passes `("ingested",)` — or, stricter, an
`allowed_sources` allow-list of the public fetcher tags. Ship it under an L2
record. Until then, `knowledge.search` stays **outside** the authorized set.

**Owner decision required?** **Yes** — this is a content-disclosure decision, and
the choice between K-2/K-3/K-4 is the owner's.

**Blocked by D-07?** **No** for K-2 (it removes content, it does not identify a
caller). **Yes** for any variant that would let the route search an owner's own
corpus.

---

### Q-4 — Is the private-owner metadata disclosure accepted?

**Exact question.** May the read models disclose that a private owner exists —
`scope: "private"` on Natasha's catalog row and `private_owners: 1` in
`learning.status`?

**Evidence.** `_public_characters` (`api/desktop_workspaces.py:341-367`) labels
each row from `core.learning_isolation.is_private`; `_learning_status` (`:398`)
reports `len(PRIVATE_OWNERS)`. Neither reads a record, a count of her memories, a
path, or her corpus. DA-06/Q-07 (`APPROVED — L1 POLICY ONLY`) governs
own/shareable/Natasha-private *data*, not the existence of the owner; `U-14`
denies any Natasha *authority*.

**Interpretations.**
- **P-1 — Accept both.** The UI can then show privacy honestly ("one private
  character") without reading anything private.
- **P-2 — Accept the per-row scope, drop the count.** The boolean
  `private_owner_excluded: true` already carries the guarantee; the count adds
  only a number.
- **P-3 — Disclose nothing.** The catalog would then have to hide a character
  that the product documents publicly, and the UI could not explain why one
  character behaves differently.

**Consequences.** P-1 is defensible but slightly wider than necessary. P-3 makes
the UI dishonest about a publicly documented character. P-2 keeps the honesty the
UI needs and removes the only aggregated figure.

**Recommended resolution.** **P-2**, recorded explicitly so it is an accepted
disclosure rather than an accident.

**Owner decision required?** **Yes** (low severity, but it is a privacy
statement).

**Blocked by D-07?** **No** — no owner-scoped data is read.

---

### Q-5 — Was the R7-A0.03 gate satisfied, waived, or amended?

**Exact question.** R7-A0.03 §9 said *"The next operation requires D-07 trusted
profile-to-owner mapping and a specific security review."* Nine operations were
added afterwards. Was that gate met, waived, or amended?

**Evidence.** No document records any of the three. R7-A0.04's report describes
seven owner-free read models and does not cite the gate; PR #402 added two more
with no report entry at all; PR #412's allowlist reflects all thirteen.

**Interpretations.**
- **G-1 — Satisfied.** Not supported: D-07 is still `ACCEPTANCE PENDING` and no
  security review of the nine is recorded.
- **G-2 — Waived implicitly** because the nine are owner-free. Plausible reading
  of intent, but a waiver that is never written down is not a waiver.
- **G-3 — Amended by practice, unrecorded.** The gate's wording ("the next
  operation") was read as "the next owner-scoped operation". Defensible, but it
  is an interpretation adopted in implementation.
- **G-4 — Not satisfied, not waived: unrecorded.** The factual description.

**Recommended resolution.** Record **G-4** as the finding, and have the new
decision (Q-2) **supersede the gate prospectively**: from `DA-11` onward, the
rule is "a new operation requires an entry in the authorized set and, where
owner-scoped, D-07". Do **not** retroactively declare the gate satisfied.

**Owner decision required?** **Yes** — ratifying the prospective rule and
acknowledging the unrecorded crossing.

**Blocked by D-07?** **No.**

---

### Q-6 — Does the browser transport need the Local API's authentication?

**Exact question.** Once the Local API is activated, must the same-origin bridge
route authenticate its caller through it — or does loopback confinement remain
the model?

**Evidence.**
- The Local API is a separate loopback service with a bearer token and an explicit
  lifecycle (`api/lifecycle.py`); it is **disabled** and its activation is
  unauthorized.
- DA-03 constraint 12: *"Never expose the privileged Gateway token to React or
  browser-side application code."* DA-04: Tauri must keep tokens outside React.
- `U-07`: *"bearer secret insufficient long-term for multiple profiles"*; `U-08`:
  session/token lifetimes; `U-09`: immutable snapshot and revalidation.
- The bridge sends `credentials: 'omit'` (`desktop-call.ts:176`) and the server
  accepts a **missing** `Origin` for local probes.

**Interpretations.**
- **A-1 — Reuse the Local API token in the browser.** Rejected outright: it
  violates DA-03 constraint 12 and DA-04's token boundary.
- **A-2 — Keep loopback confinement, explicitly documented as *not*
  authentication**, for public metadata only. Smallest, honest, no new service.
- **A-3 — Add a real caller identity for the browser** (OS peer credentials via a
  Windows Named Pipe per DA-05/`U-12`, or a Tauri-mediated trusted channel per
  DA-04). Correct for anything owner-scoped, but it is implementation work that
  D-07 has not authorized.
- **A-4 — Wait for D-07 and do nothing.** Blocks even the public metadata work.

**Consequences.** A-1 is prohibited. A-3/A-4 block delivered functionality on an
unbuilt identity model. A-2 is exactly what the current design already is — the
proposal's contribution is to **name** it, bound it to public content, and state
its limits.

**Recommended resolution.** **A-2 for the 12 public operations**, with three
explicit conditions: (i) no owner-scoped operation may use this model; (ii) the
decision text must say "confinement, not authentication"; (iii) **A-3 becomes a
prerequisite for any owner-scoped operation**, alongside D-07. Note also that
loopback on Windows is not per-user: a different local user's process can reach
the port unless the platform restricts it, which is exactly the kind of Windows
evidence `U-12`/`B-02`/`B-03`/`B-19` already require.

**Owner decision required?** **Yes** — the model itself is the decision.

**Blocked by D-07?** **No** for the public set. **Yes** for A-3 and for anything
owner-scoped.

---

## 4. Full 13-operation disposition matrix

Vocabulary is the one the brief supplies; these are **proposals**, not grants.

| # | Operation | Class | Proposed disposition | Rationale | Owner decision | D-07 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `health.check` | 1 — health/public metadata | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Service name + contract version only; no actor, no owner, no record | Q-2 | No |
| 2 | `health.ready` | 1 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Same class as 1; decide whether it is a distinct capability or folds into 1 | Q-2 | No |
| 3 | `app.info` | 1 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Version/build/offline flag; public by nature | Q-2 | No |
| 4 | `app.features` | 1 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Fixed optional-runtime key set | Q-2 | No |
| 5 | `home.status` | 2 — workspace/operational status | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Composite of 3/4/7/8/9/10; adds no new data, only round trips | Q-2 | No |
| 6 | `conversation.status` | 2 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Service availability only; must be named a *status* op so it is never confused with `chat.*` | Q-2 | No |
| 7 | `memory.status` | 4 — memory/learning status metadata | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Presence booleans + schema version + category names; no record, no count of records | Q-2 | No |
| 8 | `learning.status` | 4 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` **after** Q-4 | As 7, plus owner **counts** — the one figure Q-4 asks to drop | Q-2, Q-4 | No |
| 9 | `characters.catalog` | 3 — character/studio catalogs | `REQUIRES SEPARATE SECURITY AND PRIVACY DECISION` | Identity metadata, including a private owner's existence; the catalog reads shipped personas, not applied configuration | Q-4 | No |
| 10 | `studios.status` | 3 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Optional-runtime availability per studio; a gated studio is reported gated | Q-2 | No |
| 11 | `settings.status` | 6 — Local API status metadata | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | App + Local API **configuration state** + presence booleans; token represented only as two booleans; must stop being described as `settings.get_preferences` | Q-2 | No |
| 12 | `knowledge.search` | 5 — knowledge search returning content | `REQUIRES SEPARATE SECURITY AND PRIVACY DECISION` — and, until resolved, `DO NOT EXPOSE UNDER CURRENT CONTRACT` | Returns document text from a store that also holds user imports; no source filter; no caller identity | Q-3 | No for K-2; Yes for any owner-corpus variant |
| 13 | `learning.curriculum` | 4 | `CANDIDATE FOR EXPLICIT NON-OWNER-SCOPED AUTHORIZATION` | Static curriculum seed; no user data; the weakest DA-03 name match, so it must be named explicitly | Q-2 | No |

### 4.1 Operations explicitly **not** recommended for any class

`memory.recall`, `memory.remember`, `memory.read`, `memory.correct`,
`memory.archive`, `memory.promote`, `audit.list`, `characters.list`,
`localApi.status`, `localApi.start`, `localApi.stop`,
`localApi.token.provision`, `localApi.token.rotate` — the thirteen the contract
already withholds (`ui/src/lib/runtime/approved.ts:53-73`). Every one of them is
either owner-scoped (`REQUIRES TRUSTED OWNER CONTEXT — D-07`), identity-bearing
(`REQUIRES AUTHENTICATED CALLER`), or Local API control
(`DO NOT EXPOSE UNDER CURRENT CONTRACT`). They are listed here only so the
boundary is complete.

### 4.2 Why "read-only metadata" is not automatically harmless

The brief is right to insist on this, and three of the thirteen show why:

- **`characters.catalog`** reveals that a private owner exists, and which
  characters are shareable — a *privacy* fact even without a record.
- **`memory.status` / `learning.status` / `settings.status`** reveal *whether*
  stores exist and their schema versions — an attacker's map of what is worth
  attacking, and a fingerprint of the installation's vintage.
- **`conversation.status` / `studios.status` / `app.features`** reveal which
  local engines are installed — capability intelligence.

Each is defensible for a local single-owner application; none is defensible
*by default*. That is why the proposal authorizes a **named set** rather than a
principle ("metadata is fine").

---

## 5. `knowledge.search` — dedicated analysis

### 5.1 What the store is, and what enters it

| Producer | What it writes | Source tag |
| --- | --- | --- |
| `build_knowledge_base` (Wikipedia fetcher) | public articles | Wikipedia tag |
| Gutenberg fetcher | public-domain literary text | Gutenberg tag |
| Wikisource fetcher | public-domain / CC-BY-SA text | Wikisource tag |
| **Import Center** (`gui/import_center.py:215`) and the ingestion CLI | **the user's own files, folders, URLs, boards** | `ingested` (`ingest/pipeline.py:74,438`) |

So the store is a **single mutable location holding both public and
user-provided material**. Per-owner stores are elsewhere and are *not* in it:
`data/characters/<owner>/knowledge_base` (per character) and
`data/romance/characters/<id>/knowledge_base` (per companion) are separate
directories, and no bridge operation reaches them.

### 5.2 Can the operation return user-provided content today?

**Yes.** `KnowledgeTextIndex.search` (`core/knowledge_index.py:106`) takes only
`query`, `limit`, and `store`; it has no source predicate, so an `ingested` chunk
that matches a query is returned like any other. `_knowledge_search` then returns
its `title`, a 500-character `snippet`, `source`, `category`, and `score`
(`api/desktop_workspaces.py:558-572`). The only limits are 8 rows and 500
characters per row.

### 5.3 The absence of caller identity, and DA-03's requirement

DA-03 requires `knowledge.search` to *"enforce source-level authorization
server-side"*. The route has no caller identity to authorize *against*: no
authenticated principal, no profile, no owner, no session, no audit attribution.
Adding a source filter does not create that identity — it removes the material
that would need it.

### 5.4 Can a safe public-only boundary exist without D-07?

**Yes, and only in that direction.** D-07 exists to answer *"whose data is this?"*.
A public-only search never asks that question: it excludes everything whose
provenance is a user action. The boundary is therefore expressible as a
**property of the data**, not of the caller:

```text
allowed  : chunks whose source is a public fetcher tag (wikipedia/gutenberg/wikisource)
excluded : chunks whose source is "ingested" (user-provided)
fallback : if the store has no public chunk, return available=false rather than an empty success
```

This is consistent with D-01, which keeps `system_shared` **read-only and
curated** — exactly what the public fetcher tags are, and exactly what `ingested`
is not.

### 5.5 Recommended treatment

1. **Now:** treat `knowledge.search` as `DO NOT EXPOSE UNDER CURRENT CONTRACT`
   for any new workflow, and keep the existing screen displaying an honest
   result rather than building anything on it. Nothing is disabled in this phase.
2. **Next (small L2 change):** add `exclude_sources` (or `allowed_sources`) to
   `KnowledgeTextIndex.search` and pass the user-content tags from
   `_knowledge_search`; add a negative test proving an `ingested` chunk is never
   returned.
3. **Then:** authorize the operation as a public-source search, in its own
   decision, naming the allowed tags.
4. **Never, under this proposal:** a variant that searches an owner's corpus,
   character corpus, or Romance corpus. Those need D-07 and per-owner scoping.

**Not done here:** no search was executed against user data, and
`data/romance/romance.db` was not read or modified.

---

## 6. Proposed authorization architecture

Six layers, in order of what they actually prove. **Only layers 2–6 authorize a
caller; layer 1 only bounds where a request can come from.**

| Layer | Question it answers | Today | Proposed |
| --- | --- | --- | --- |
| **L-1 Transport restriction** | *Where* may a request come from, and how big may it be? | loopback bind, `Host`/`Origin` check, no forwarded headers, 4 KB body cap, exact envelope, `credentials: 'omit'` | keep, and **name it as confinement** |
| **L-2 Caller authentication** | *Who* is calling? | **absent** | absent for the public set; required before any owner-scoped operation |
| **L-3 Application authorization** | May *this caller* perform *this operation*? | a static allowlist, not per-caller | a named, closed operation set (the `DA-11` proposal) |
| **L-4 Memory-owner authorization** | *Whose* data is this, and may this caller read it? | not implemented; D-07 | D-07 only |
| **L-5 Source-level knowledge authorization** | Is this *source* approved for this search? | not implemented | public-source filter (K-2), then per-owner partitions per D-01 |
| **L-6 State-changing authorization** | Is this change approved, and is it recorded? | not applicable (all 13 are read-only) | approval gate + audit (`U-15`, DA-10 separation) |

### 6.1 Why the four transport controls do not authenticate the caller

This is the crux, so it is stated plainly:

- **Loopback binding identifies a machine interface, not a person or process.**
  Every process of every local session can connect. On Windows, loopback is not
  per-user: another local user's process can reach the port unless the platform
  restricts it — which is why `U-12`, `B-02`, `B-03`, and `B-19` require Windows
  evidence before anyone may claim otherwise.
- **`Host` and `Origin` are client-supplied headers.** They are checked to stop
  *cross-origin browser* calls; they are trivially omitted by a non-browser
  client, and `_same_origin()` **deliberately allows a missing `Origin`**
  (`core/desktop_ui.py:589-600`, "allowed for a local command-line probe"). They
  can never establish *who* is calling.
- **Payload and timeout limits bound size and duration, not authority.** A 4 KB
  request from an unauthorized caller is still an unauthorized request.
- **`credentials: 'omit'` is a promise made by the client code that could
  withhold a credential.** It prevents nothing from any other client, and it is
  not a server-side control at all.

**Conclusion.** The current model answers L-1 only. It is honest for public
metadata and insufficient for anything else. Saying so is the proposal's main
contribution.

### 6.2 Smallest contract changes required

| Change | Why | Size | Depends on |
| --- | --- | --- | --- |
| `KnowledgeTextIndex.search(..., exclude_sources= / allowed_sources=)` | makes `knowledge.search` public-only (K-2) | one parameter + one call site + one test | Q-3 decision |
| A named decision record for the operation set | replaces "implemented" with "authorized" | documentation | Q-1, Q-2 |
| L2 record naming files/tests/rollback | required by the project's own L1/L2/L3 split | documentation | the decision above |
| *(later)* caller authentication for owner-scoped work | L-2 | implementation | D-07 + `U-07`/`U-08`/`U-09` |

No new service, dependency, database, token, or Windows configuration is proposed.

---

## 7. Existing UI compatibility plan

Nothing is modified, disabled, or re-routed in this phase. The plan distinguishes
four states so a later decision can be applied without breaking the UI.

### 7.1 Existing display functionality (unchanged)

| Screen | Operation(s) | State after this proposal |
| --- | --- | --- |
| Settings → Runtime / About | `health.check`, `health.ready`, `app.info`, `app.features` | unchanged; honest `unavailable` when a route is not served |
| Home | `home.status` | unchanged |
| Conversation | `conversation.status` | unchanged |
| Knowledge / Memory | `memory.status` | unchanged |
| Learning | `learning.status`, `learning.curriculum` | unchanged (except the optional `private_owners` count, Q-4) |
| Characters | `characters.catalog` | unchanged pending Q-4 |
| Studios | `studios.status` | unchanged |
| Settings | `settings.status` | unchanged |

### 7.2 Technically available but must not back a protected workflow

All thirteen. They may render **status**; none may be used to build, infer, or
gate an owner-scoped action (for example: "the character list came back, so the
user is authenticated", or "memory status says the store exists, so recall is
allowed"). Visibility is not authorization (`DA-07` B-3).

### 7.3 Requires explicit authorization before further use

- `knowledge.search` — any **new** workflow (a search box on another screen, a
  citation feature, an automation) waits for Q-3.
- `characters.catalog` — any use that treats the catalog as an identity source
  waits for Q-4.
- Any **new** operation — waits for an entry in the authorized set.

### 7.4 Must be withheld from future UI workflows

The thirteen already withheld operations, and permanently: Natasha's memory,
learning, corpus, and configuration; `data/romance/romance.db`; audit export;
Local API control and token operations; any owner selection.

### 7.5 What keeping the current runtime operational does **not** mean

It is **not** security approval, **not** authorization, and **not** evidence that
the confinement model is sufficient on Windows. The UI keeps working because
nothing in this phase changes it — not because the surface has been accepted.

---

## 8. D-07 and Natasha boundary assessment

| Boundary | State | Evidence |
| --- | --- | --- |
| Profile-to-owner resolver | **not implemented, not authorized** | D-07 `ACCEPTANCE PENDING`; `U-01`/`U-02` |
| Active owner selection | none; no route resolves an owner | `ownerPolicy: 'none'` on all 13; any `owner`/`actor` key → `INVALID_REQUEST` |
| Private memory / learning access | none | no route touches a per-owner store |
| Natasha access or scope expansion | none | `U-14` **DENY**; isolation policy untouched |
| Natasha in the ordinary Owner Edition scope | **permanently outside** | `U-14`; DA-06/Q-07 L1 policy |
| Local API activation | not authorized, not performed | `api/lifecycle.py` disabled |
| Token provisioning / inspection | not authorized, not performed | token represented only as two booleans |
| Windows ACL / account / service / Named Pipe | unchanged | no platform change in this phase |
| `data/romance/romance.db` | not read, not modified | — |

**One architectural note, recorded without a claim:** the two metadata
disclosures in Q-4 are the *only* Natasha-related facts on the wire. They are
consistent with DA-06/Q-07 (no private *data*) and with `U-14` (no Natasha
*authority*). They remain an owner decision rather than an accepted fact.

---

## 9. Required project-owner decisions

Each is a decision only the owner can make. None is pre-filled.

| ID | Decision | Recommended option | Blocks |
| --- | --- | --- | --- |
| **D-A** | Q-1: adopt the transport-neutral reading of DA-03, and authorize the operation set by a **new** decision (`DA-11`) rather than amending DA-03 | adopt R-3 + new decision | everything below |
| **D-B** | Q-2: authorize the **12** non-content operations as a closed, named set at L1, with an L2 record for any change | I-2 | any further UI development on this surface |
| **D-C** | Q-3: restrict `knowledge.search` to public source tags (K-2), require authentication (K-3), or accept as built (K-4) | K-2 | the search operation; any new search workflow |
| **D-D** | Q-4: accept the per-row privacy scope and drop the owner count (P-2), accept both (P-1), or disclose nothing (P-3) | P-2 | `characters.catalog`, `learning.status` |
| **D-E** | Q-5: record the unrecorded gate crossing (G-4) and adopt the prospective rule | G-4 + prospective rule | the traceability of 4 → 13 |
| **D-F** | Q-6: adopt loopback confinement as the model for **public** operations, explicitly labelled "not authentication", with caller authentication required before any owner-scoped operation | A-2 (+ A-3 later) | the confinement statement in `DA-11` |

**Identifier disclosure:** `DA-11` is a *working* identifier. The register
currently ends at `DA-10`; the shallow clone prevents a claim of global
uniqueness, so the identifier must be validated against the register before use —
the same disclosure the project made for `P-15`.

---

## 10. Implementation dependencies and recommended sequencing

```text
D-A (interpretation + new decision)
  │
  ├─> D-B (authorize the 12)  ──────────────► L2 record ──► any UI work on the 12
  │        │
  │        └─> D-E (ratify the gate rule) ──► traceability of 4 → 13 closed
  │
  ├─> D-C (knowledge.search) ──► L2: exclude_sources on search ──► negative test
  │                                  └─► separate decision to authorize the op
  │
  ├─> D-D (privacy metadata) ──► drop private_owners count ──► UI copy unchanged
  │
  └─> D-F (confinement model) ──► wording in DA-11; no code
                                    │
                                    └─> (later, not authorized)
                                        D-07 acceptance
                                          ├─> profile-to-owner resolver (U-01/U-02)
                                          ├─> caller authentication (U-07/U-08/U-09)
                                          ├─> owner-scoped operations
                                          └─> Local API activation + token provisioning
```

**Ordering rules.**

1. **Decisions before code.** D-A/D-B/D-C/D-D/D-E/D-F are documentation; no
   source change should precede them.
2. **The `knowledge.search` filter is the only code change this proposal
   recommends**, and it is small, additive, reversible, and testable in isolation.
3. **Nothing owner-scoped may start before D-07 is accepted**, and D-07 needs the
   independent review already appointed (PR #409/#410) — which this phase does
   not perform or pre-empt.
4. **Local API activation and token provisioning remain unauthorized** and are not
   a prerequisite for anything above.
5. **No Windows evidence is claimed.** The confinement model's Windows behaviour
   (`U-12`, `B-02`/`B-03`/`B-19`) remains `UNVERIFIED`.

---

## 11. Explicit non-authorization statement

This document **is not** authorization, acceptance, or verification of anything.

- It does **not** authorize runtime implementation of any operation, filter,
  resolver, authentication mechanism, service, schema, or configuration.
- It does **not** accept D-07, advance it, or reinterpret it. D-07 remains
  `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- It does **not** perform, claim, or substitute for security verification,
  penetration testing, Windows validation, or independent review.
- It does **not** reclassify the thirteen operations. R7-A0.06's
  `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED` (×13) and the `knowledge.search`
  conflict stand unchanged.
- It does **not** enable, disable, add, remove, or re-route any operation, and it
  does **not** change any allowlist, authentication, or authorization behaviour.
- It does **not** authorize Local API activation, token provisioning, or token
  inspection, and it did not perform any of them.
- It does **not** change Windows accounts, groups, ACLs, services, or Named
  Pipes.
- It did **not** read or modify `data/romance/romance.db`, any owner-scoped
  record, or any private data, and it executed no search against user content.
- It does **not** authorize an owner-scoped operation, an owner selection, a
  profile-to-owner mapping, or any Natasha access — and `U-14`'s DENY stands.

Every disposition in §4 is a **proposal awaiting an owner decision**. Until those
decisions are recorded, the correct description of the surface is the one
R7-A0.06 established: thirteen implemented operations, none with an established
authorization basis.

---

## Appendix A — Files inspected

`api/desktop_routes.py`, `api/desktop_contract.py`, `api/desktop_health.py`,
`api/desktop_app.py`, `api/desktop_workspaces.py`, `api/lifecycle.py`,
`core/desktop_ui.py`, `core/knowledge_index.py`, `core/knowledge_base.py`,
`ingest/pipeline.py`, `gui/import_center.py`,
`ui/src/lib/backend/{contract,desktop-call,workspace-read-models}.ts`,
`ui/src/lib/runtime/{approved,browser}.ts`,
`docs/architecture/{R6_A0_17_AUTHORIZATION_BOUNDARIES,R7_A0_01_BACKEND_INTEGRATION_FOUNDATION,R7_A0_03_READ_ONLY_CAPABILITIES,R7_A0_04_WORKSPACE_READ_MODELS,R7_A0_05_BROWSER_RUNTIME_INTEGRATION,R7_A0_06_BROWSER_BRIDGE_OPERATION_CONTRACT_RECONCILIATION,PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS,PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS,PHASE_3M_16F_D07_DECISION_RECORD}.md`,
`AGENTS.md`.

## Appendix B — The three authorization classes at a glance

```text
PUBLIC METADATA (11)          identity/records (1)          content (1)
health.check                  characters.catalog            knowledge.search
health.ready                  └─ needs a privacy            └─ needs a source
app.info                         decision (Q-4)                restriction (Q-3)
app.features                                                  + separate decision
home.status
conversation.status
memory.status
learning.status
studios.status
settings.status
learning.curriculum
└─ candidate for explicit non-owner-scoped authorization (Q-2)
```
