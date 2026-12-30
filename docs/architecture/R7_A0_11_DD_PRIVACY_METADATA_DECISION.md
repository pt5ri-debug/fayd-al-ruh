# R7-A0.11 — D-D Privacy Metadata Decision Package

| | |
| --- | --- |
| **Task** | R7-A0.11 — prepare the owner decision package for **D-D** |
| **Decision identifier** | **D-D** — private-owner metadata through the Browser Bridge |
| **Decision status** | **`APPROVED` — L1 governance and design only**: the owner selected **Option B** (recorded in §0.1; canonical record in R7-A0.08 §0.3) |
| **Implementation authorization** | **NONE** — neither this document nor the D-D approval authorizes a code change |
| **Measured against** | `cabf378` (`R7-A0.10`, merged) on `main` |
| **Supersedes** | nothing — the D-D proposal's substance in R7-A0.08 §3.4 is preserved; only its *Owner decision status* line now points at the record (§0.1 / R7-A0.08 §0.3) |
| **Grants** | nothing |

---

## 0. What this document is, and what it is not

**It is** a decision package: the measured facts, a field-by-field analysis of every
field that can disclose or indirectly reveal a private Memory Owner, three explicit
options with a comparison, and one technical recommendation. It exists so the owner
can choose an option with the real evidence in front of them.

**It is not** an approval, an implementation, or a reinterpretation of any earlier
decision. Specifically:

- **This document decides nothing.** It was prepared with D-D `PENDING OWNER
  DECISION`; the owner has since supplied the decision, and it is recorded in §0.1
  (canonically in R7-A0.08 §0.3). The recommendation in §5.5 is not the decision —
  the owner's own words are.
- **No runtime behaviour changed.** No route, allowlist, handler, validator, response
  field, React component, or contract key was touched. This task was documentation
  and analysis only, and the prohibitions in the task (no source filtering, no
  authentication, no D-07 resolver, no Local API, no Tauri, no database, no private
  data) were observed.
- **No private data was read.** Every number below comes from shipped constants
  (`core.character_learning.PERSONAS`, `core.learning_isolation.PRIVATE_OWNERS`,
  `SHAREABLE_OWNERS`) and from directory *existence* checks the operations already
  perform. No owner record, memory record, learning record, conversation, path
  listing, or database was opened — in particular `data/romance/romance.db` was not
  opened and Natasha's memory/learning records were not read.

---

## 0.1 Recorded owner decision — D-D (R7-A0.12)

**D-D is `APPROVED` — L1 governance and design only.** The register's canonical
record is R7-A0.08 §0.3; this section carries the decision and its field-level
reading. Nothing is inferred: the owner's words are quoted, and no date, signature,
or identity is invented (none was supplied, so the record carries none).

**The owner's decision, verbatim:**

> D-D: B
>
> I accept that the existence of a private Memory Owner remains inferable from the
> Browser Bridge metadata.
>
> Remove unnecessary derived counts and machine-readable private-owner
> classification, while preserving the workspace catalog and general privacy-policy
> indicators.
>
> D-D approval does not authorize characters.catalog.
> D-B remains independently pending.

**Reading it against §5.2 and §5.5 — Option B, exactly as specified there:**

| Field | Treatment the decision approves (as policy) | The code today |
| --- | --- | --- |
| `characters.catalog[].scope` | **remove** the machine-readable classification | **unchanged** — still published |
| `characters.catalog[].key/.name/.role` | **keep** — the workspace catalog | unchanged |
| `learning.status.privacy.private_owners` | **remove** (an unnecessary derived count) | **unchanged** — still published |
| `learning.status.privacy.shareable_owners` | **remove** (the subtraction's other operand) | **unchanged** — still published |
| `home.status.summaries.characters.private` / `.shareable` | **remove** | **unchanged** — still published |
| `learning.status.privacy.private_owner_excluded` | **keep** — a general privacy-policy indicator | unchanged |
| `memory.status.access.private_owner_excluded` | **keep** — a general privacy-policy indicator | unchanged |
| `learning.status.aggregate.available` | **keep** (boolean) | unchanged |

**The accepted residual, in the owner's own terms:** *"the existence of a private
Memory Owner remains inferable from the Browser Bridge metadata."* That is exactly
the disclosure §5.2 recorded as surviving Option B; the owner accepted it
explicitly, so it is now a **recorded, accepted** property of the policy rather than
an open question — and this package must not be read as having removed it.

**What the approval does not do** — the owner's own boundary, quoted because it is
the operative constraint:

1. **It does not authorize `characters.catalog`.** The operation stays
   **NOT AUTHORIZED**; D-B is what would authorize it, and **D-B remains
   independently `PENDING OWNER DECISION`**.
2. **It authorizes no implementation.** No field was removed, no route, allowlist,
   handler, validator, React component, contract key, or test was changed, and no L2
   authorization exists. Removing the fields is a *future* act under its own L2
   record.
3. **It changes nothing else.** D-07 stays `DESIGN PROPOSED — ACCEPTANCE PENDING`,
   the Local API stays **NOT AUTHORIZED**, and `knowledge.search` stays excluded with
   its R7-A0.10 enforcement intact.

**Consequence for the next step.** When D-B is decided, the metadata operations must
be built to this policy: the table above *is* the specification, and the surfaces it
touches are `_LEARNING_PRIVACY_KEYS`, `_HOME_CHARACTER_SUMMARY_KEYS`,
`_CHARACTER_KEYS`, their TypeScript mirror in
`ui/src/lib/backend/workspace-read-models.ts`, and the two UI tiles plus the
breakdown string (§5.5).

---

## 1. Baseline verification

### 1.1 Repository state

Measured with `git log origin/main` after `git fetch origin`:

| Expected | Measured | Result |
| --- | --- | --- |
| R7-A0.09 / PR #416 / commit `7946c8d` present | `7946c8d R7-A0.09: record the owner's D-C decision (knowledge.search excluded) (#416)` | **present** |
| R7-A0.10 / PR #417 / merge commit `cabf378` present | `cabf378 R7-A0.10: enforce the D-C decision at runtime (knowledge.search withdrawn) (#417)` — and `origin/main` == `cabf378` | **present** |
| `knowledge.search` remains excluded at runtime | `BRIDGE_ROUTES` has no `/api/knowledge/search`; `EXCLUDED_ROUTES == ('/api/knowledge/search',)` | **enforced** |
| The Browser Bridge has 12 remaining operations | `len(BRIDGE_ROUTES) == 12` | **confirmed** |
| D-D was `PENDING OWNER DECISION` at preparation | R7-A0.08 §3.4 closed with *"**Owner decision status:** **PENDING OWNER DECISION**"* | **true at preparation** — the owner decided afterwards (§0.1) |

### 1.2 Runtime state — the twelve connected operations

`python -m cli ui status` on `cabf378` reports:

```
withheld: knowledge.search -> excluded by the owner decision D-C (R7-A0.09); the route is not registered and answers 404
note   : twelve read-only operations are connected; every owner-scoped capability remains gated by D-07.
```

The twelve routes, in registration order:

```
/api/health                /api/memory/status
/api/health/ready          /api/learning/status
/api/app/info              /api/characters/catalog
/api/app/features          /api/studios/status
/api/home/status           /api/settings/status
/api/conversation/status   /api/learning/curriculum
```

D-C's enforcement is therefore **preserved**, and this package does not touch it: the
fields analysed here live in the operations that **remain**, not in the withdrawn one.

### 1.3 Decision state

| Decision | Status (unchanged by this document) |
| --- | --- |
| **D-C** | **APPROVED** (L1) — runtime enforcement **COMPLETED** (R7-A0.10) |
| **D-D** | **`APPROVED`** — L1 only (Option B; §0.1 / R7-A0.08 §0.3) |
| **D-B** | **PENDING OWNER DECISION** (authorization of the metadata operations themselves) |
| **D-A**, **D-E**, **D-F** | **PENDING OWNER DECISION** |
| **D-07** | **DESIGN PROPOSED — ACCEPTANCE PENDING** |
| **Local API** | **NOT AUTHORIZED** |
| `DA-11` | not allocated |

---

## 2. Evidence — the actual output of the remaining operations

### 2.1 Method

Each response builder was called in-process with a valid
`DesktopOperationRequest.v1` envelope (`request_id: "req-dd-probe"`,
`timeout_ms: 1500`, `payload: {}`), i.e. the **same** code path the bridge serves, and
the returned `result` object was recorded verbatim. No HTTP server was started, no
owner was selected, and no record store was opened. The output below is the real
output on `cabf378`, not an illustration.

### 2.2 `characters.catalog` — 200, eight rows

```json
[
  {"key": "sources", "name": "Jarvis", "role": "the grounded assistant who answers from the project's own sources and cites them", "scope": "shareable"},
  {"key": "ultron",  "name": "Ultron", "role": "the general local model that can speak on any subject", "scope": "shareable"},
  {"key": "vision",  "name": "Vision", "role": "the petroleum-engineering specialist (reservoir, drilling, production, PVT)", "scope": "shareable"},
  {"key": "banner",  "name": "Banner", "role": "the instructor who turns a discussion into an outline and slide content", "scope": "shareable"},
  {"key": "natasha", "name": "Natasha", "role": "the companion: a steady personality with a lasting memory and a changing mood", "scope": "private"},
  {"key": "hakeem",  "name": "Hakeem", "role": "the scholar of religion and history who compares the Abrahamic faiths", "scope": "shareable"},
  {"key": "cloud",   "name": "Cloud",  "role": "the remote model reached over the network", "scope": "shareable"},
  {"key": "model",   "name": "Fayd Al-Ruh Model", "role": "the project's own language model, trained on this repository's knowledge", "scope": "project"}
]
```

Source: `api/desktop_workspaces.py:335-360` (`_public_characters`), which reads
`core.character_learning.PERSONAS` — **shipped constants**, not the owner's applied
configuration — and classifies each row with `core.learning_isolation.is_private`.
Validated against `_CHARACTER_KEYS = {key, name, role, scope}` (`:111`).

### 2.3 `learning.status` — 200

```json
{
  "storage": {"present": true, "schema_version": 1},
  "kinds": [{"key": "knowledge"}, {"key": "experience"}, {"key": "feedback"},
            {"key": "pattern"}, {"key": "procedure"}, {"key": "rollback"}],
  "training": {"state": "missing_packages"},
  "privacy": {"shareable_owners": 6, "private_owners": 1, "private_owner_excluded": true},
  "aggregate": {"available": true, "owner_scoped_reads": "blocked_by_d07"}
}
```

Source: `api/desktop_workspaces.py:392-417`. `shareable_owners` and `private_owners`
are `len()` of the isolation sets (`core/learning_isolation.py:86,89-90`);
`private_owner_excluded` is the literal `True`; `aggregate.available` is
`bool(SHAREABLE_OWNERS)`.

### 2.4 `memory.status` — 200

```json
{
  "storage": {"present": false, "schema_version": 1},
  "categories": [{"key": "working", "durable": false}, {"key": "episodic", "durable": true},
                 {"key": "semantic", "durable": true}, {"key": "procedural", "durable": true}],
  "knowledge": {"base_present": false, "index_present": false},
  "access": {"owner_scoped_reads": "blocked_by_d07", "private_owner_excluded": true}
}
```

Source: `api/desktop_workspaces.py:362-390`. Both `access` values are literals; the
operation reads **no** owner data (its `storage.present` is a directory existence
check on the memory *root*, not on any owner folder).

### 2.5 `home.status` — 200 (summary excerpt)

```json
{
  "app": {"name": "Fayd Al-Ruh", "version": "2.3.0", "packaging": "source",
          "python_version": "3.13", "default_interface": "tkinter", "offline": "not_enforced"},
  "local_api": {"enabled": false, "config_valid": true, "state": "disabled", "running": false,
                "ready": false, "managed": false, "host": "127.0.0.1", "port": 8765,
                "token_provisioned": false, "token_valid": false},
  "summaries": {
    "characters": {"total": 8, "shareable": 6, "private": 1, "project": 1},
    "memory_categories": 4,
    "learning_kinds": 6,
    "studios": {"total": 8, "available": 3, "gated": 1},
    "features": {"available": 0, "total": 11}
  },
  "services": {"health": "unavailable", "readiness": "unavailable"}
}
```

Source: `api/desktop_workspaces.py:485-517`; the `characters` object is counted from
the same eight rows (`:496-502`). Validated by `_valid_home` (`:734-755`).

### 2.6 The operations that disclose **nothing** about private owners

| Operation | Verified content | Private-owner relevance |
| --- | --- | --- |
| `app.info` | `name`, `version`, `packaging`, `python_version`, `default_interface`, `offline` | none |
| `app.features` | 11 feature rows (`key`, `title`, `state`) | none — optional *runtimes*, not owners |
| `settings.status` | `app`, `local_api`, `features {available,total}`, `data {data_root_present, memory_store_present, learning_store_present, knowledge_base_present}` | none — store **roots**, not owners (see §4.4 note) |
| `conversation.status` | 5 service rows (`owner_scoped`, `blocked_by`) + 3 boundaries | `owner_scoped` is a property of a *service*, never of an owner |
| `studios.status` | 8 studios (`key`, `state`, `feature`) | none |
| `learning.curriculum` | 48 courses, 10 categories, `summary {courses 48, concepts 321, relations 317}` | none — the shared curriculum seed |
| `health.check` / `health.ready` | service name + contract version | none |

### 2.7 Where the disclosed fields are **displayed**

The bridge is not the only exposure: the interface prints these values on screen, so
the owner's decision should cover the rendered surface too.

| Field | Rendered in | Copy |
| --- | --- | --- |
| `characters[].scope` | `ui/src/features/characters/characters-workspace.tsx:104,187,242,271,287-289` | a **Private** filter chip, a warning badge on the row, and the note *"Natasha is private. Her memory and exchanges are never exposed to this workspace."* (`translations.ts:671,697`) |
| `learning.privacy.shareable_owners` / `.private_owners` | `ui/src/features/learning/learning-workspace.tsx:155-180` | two tiles: *Shareable owners* → `6`, *Private owners* → `1` (`translations.ts:162-163`); and *"{count} private owner excluded before any path is opened."* (`:166`) |
| `home.summaries.characters.private` | `ui/src/features/home/home-workspace.tsx:133-145` | *"6 shareable · 1 private · 1 project"* (`translations.ts:132`) |
| `memory.access.private_owner_excluded` | `ui/src/features/knowledge/memory-workspace.tsx:136` | the isolation card text |

---

## 3. D-D.1 — direct private-owner metadata

Direct metadata is a field whose **value** answers "does a private owner exist?", "how
many?", or "which one?" without any arithmetic. Four fields qualify today.

### F1 — `characters.catalog[].scope == "private"`

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:335-360` (`_public_characters`, the `is_private` branch at `:350-356`); validated at `:573-598`; rendered at `characters-workspace.tsx:242,271,287`. |
| **Reveals existence** | **Yes** — and not merely existence: it identifies **which** row is private. |
| **Reveals count** | **Yes** — the number of rows with `scope == "private"` (today 1). |
| **Reveals identity** | **Yes, in combination with the row itself** — the same object carries `key: "natasha"`, `name: "Natasha"`, and a `role` describing a lasting memory and a changing mood. The classification is what turns the catalog into "Natasha *is the* private owner". |
| **Removal alone sufficient?** | **No.** `learning.status.privacy.private_owners = 1` and `home.status.summaries.characters.private = 1` still state the count, and `shareable_owners = 6` beside eight rows still yields it arithmetically (§4.2). |
| **Operational value** | Real but small: the interface uses it for a filter chip, a badge, and the privacy note when the character is selected. The same honesty can be produced from the client's **static** product copy (§4.4). |
| **Privacy impact** | **Low today, structural tomorrow.** In the Owner Edition the private owner is a *shipped, publicly documented* character (Natasha appears in `AGENTS.md` and the README), so the value discloses nothing the user does not already know. The risk is architectural: the contract would carry a per-owner privacy classification, which becomes a genuine leak the day a second, user-created private owner exists — a case the Owner Edition forbids but the *shape* of the contract should not presume. |
| **Recommended treatment** | **Remove the machine-readable classification; keep the row.** The catalog remains a catalog (`key`, `name`, `role`), and the interface's privacy wording becomes static product copy rather than runtime-derived classification (Option B, §5.5). Under Option A the row itself is omitted. |

### F2 — `characters.catalog[].key` / `.name` / `.role` (the private owner's identity)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:352-358`; `core/character_learning.PERSONAS` (shipped constants). |
| **Reveals existence / count** | Not by itself — it is a list of the product's characters. It becomes a private-owner disclosure **only** because F1 classifies one row. |
| **Removal alone sufficient?** | Removing the row *is* Option A; removing the fields but keeping the row is impossible (a catalog row without a name is not a catalog). |
| **Operational value** | **High** — this is the Characters workspace's entire content. |
| **Privacy impact** | **None by itself.** The personas are shipped constants, publicly documented, and are **not** the owner's edited configuration. |
| **Recommended treatment** | **Keep.** Removing them would delete the workspace's purpose. The disclosure problem is F1's label, not the catalog's content. |

### F3 — `learning.status.privacy.private_owners` (integer)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:408` (`len(PRIVATE_OWNERS)`), validated at `:669`, rendered at `learning-workspace.tsx:162-163`. |
| **Reveals existence** | **Yes** — a non-zero value states existence; today it states `1`. |
| **Reveals count** | **Yes, exactly** — it is the live cardinality of `PRIVATE_OWNERS`. |
| **Removal alone sufficient?** | **No.** F1 (per-row label), F4 (`home` summary) and the arithmetic of §4.2 each still yield the same fact. |
| **Operational value** | **None.** The interface prints it as a number in a tile; no workflow depends on it, no decision reads it, and it is not an input to any operation. |
| **Privacy impact** | **The clearest instance in the set**: a derived count of private owners, published to the browser with no operational purpose. |
| **Recommended treatment** | **Remove.** (Under Option C it would be kept, with a written policy saying so.) |

### F4 — `home.status.summaries.characters.private` (integer)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:500`, validated at `:745-749`, rendered at `home-workspace.tsx:140`. |
| **Reveals existence / count** | **Yes, exactly** — `private: 1`, and the tile prints *"6 shareable · 1 private · 1 project"*. |
| **Removal alone sufficient?** | **No** — same three partners as F3. |
| **Operational value** | **None** for the owner's work; it exists to fill a summary tile. The tile can show `total` (and `project`) without it. |
| **Privacy impact** | Same as F3: a derived count with no function. |
| **Recommended treatment** | **Remove** (together with `shareable`, see F5 — removing one of the pair without the other is cosmetic). |

**D-D.1 summary.** Today the browser learns, with no arithmetic: *a private owner
exists*, *it is Natasha*, and *there is exactly one*. F1 supplies the identity, F3/F4
supply the count, and F2 supplies the name the classification attaches to.

---

## 4. D-D.2 — indirect metadata and inference

Indirect metadata does not answer the question by itself; it constrains it, or it
combines with another field to answer it.

### F5 — `learning.status.privacy.shareable_owners` (integer)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:407` (`len(SHAREABLE_OWNERS)`), validated at `:667`, rendered at `learning-workspace.tsx:155-160`. |
| **Reveals existence** | Not directly, but see the arithmetic below: **6 shareable beside 8 catalog rows and 1 project row ⇒ exactly 1 private row.** |
| **Reveals count** | **Yes, by subtraction** (with F2's row count and F9's `project` count). |
| **Removal alone sufficient?** | **No** — F1's label and F3/F4's counts remain. But note the converse, which is the point the R7-A0.08 proposal already made: **removing F3 and F4 alone is cosmetic while F1, F5, and F9 remain.** |
| **Operational value** | Small: one tile and `aggregate.available` (which can be published as a boolean without the number). |
| **Privacy impact** | Moderate — it is the pivot of the subtraction, because the catalog's row count is unavoidably public (it is a list). |
| **Recommended treatment** | **Remove the number**; keep the aggregate's `available` boolean, which says "a shareable set exists" without sizing it. |

### F6 — `learning.status.privacy.private_owner_excluded` (boolean)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:409`; validated at `:671` (`is not True` → invalid); rendered at `learning-workspace.tsx:177-182`. |
| **Reveals existence** | **Yes, weakly** — an exclusion statement implies something to exclude. It does **not** reveal which owner or how many. |
| **Reveals count** | **No.** |
| **Removal alone sufficient?** | Not applicable — this is the field a *policy* decision would keep (Option B) or drop (Option A). Removing it alone would not hide anything while F1/F3/F4/F5 remain. |
| **Operational value** | **High as a safety statement**: it is the interface's honest disclosure that private memory is excluded before any path is opened. Losing it would make the UI less honest about isolation. |
| **Privacy impact** | **Lowest of the set** — it is a statement of *policy*, not of *data* (see §4.4). |
| **Recommended treatment** | **Keep** (Option B), and re-word the surrounding copy so it does not interpolate the count. |

### F7 — `memory.status.access.private_owner_excluded` (boolean)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:387`; validated at `:626-631`; rendered at `memory-workspace.tsx:136`. |
| **Reveals existence** | **Yes, weakly** (same as F6). **No** count, **no** identity. |
| **Removal alone sufficient?** | Not applicable — policy field. |
| **Operational value** | **High as a safety statement** on the memory screen specifically: it is the line that tells the reader private memory is never opened from this surface. |
| **Privacy impact** | Lowest of the set. |
| **Recommended treatment** | **Keep** (Option B). |

### F8 — `learning.status.aggregate.available` (boolean)

| Attribute | Finding |
| --- | --- |
| **Exposure location** | `api/desktop_workspaces.py:413` (`bool(SHAREABLE_OWNERS)`). |
| **Reveals existence / count** | **No** private-owner fact. It states only that a non-empty shareable set exists — which follows from any catalog row at all. |
| **Removal alone sufficient?** | Irrelevant to private owners. |
| **Operational value** | Low but real (the aggregate tile). |
| **Privacy impact** | None. |
| **Recommended treatment** | **Keep** as a boolean; it must not be paired with a shareable **count** if F5 is removed. |

### F9 — The arithmetic identity (the decisive finding)

The catalog is a **list**, so its length is published by construction. With the fields
as they are today:

```
catalog rows (8)  −  shareable_owners (6)  −  rows with scope "project" (1)  =  private rows (1)
        F2                    F5                            F1 (project)                F1
```

The subtraction therefore reproduces the private count **without** F3 or F4. Measured
on `cabf378`: `8 − 6 − 1 = 1`.

Consequences, in order of importance:

1. **Removing `private_owners` alone is cosmetic** — the R7-A0.08 proposal said so
   before the count was ever questioned, and the measurement confirms it.
2. **Removing F3 + F4 + F1's label but keeping F5 is still cosmetic** — the
   subtraction needs only the catalog's *length* and the shareable *count*.
3. **The only configuration that hides the count** is one where **no published number
   can be subtracted from the catalog's length**: i.e. no `shareable_owners`, no
   `private`, no `shareable`, no `total`/`project` breakdown — or a catalog that does
   not contain the private row at all (Option A).
4. **Hiding *existence* (not just the count)** additionally requires that the catalog
   not contain a row the reader can recognise as the private owner — which means
   omitting the row (Option A), or accepting that the catalog's content discloses it
   (Option B, stated honestly).

### F10 — Cross-operation consistency

`home.status.summaries.characters` (F4) and `learning.status.privacy` (F3/F5) publish
the *same* cardinalities through two different operations, so removing one and not the
other changes nothing. A policy that removes counts must remove **both**, or state
that the remaining one is intentional.

### F11 — Fields that look related but disclose nothing about owners

- `settings.status.data.learning_store_present` / `memory_store_present` — the
  **root** directories' existence, not per-owner folders. (Store existence is a
  different question, governed by the DA-06/Q-07 area; D-D does not cover it and this
  package does not decide it.)
- `conversation.status.services[].owner_scoped` — a property of a *service* row
  ("message_submission is owner-scoped"), not of any owner.
- `learning.status.storage.schema_version` / `memory.status.storage.schema_version` —
  the store's own vintage, not its contents.

### F12 — Inference matrix: what a partial removal leaves visible

Each row is a candidate policy; each column is what the browser can still conclude.

| Policy applied | Private owner **exists**? | Private owner **count**? | **Which** owner? |
| --- | --- | --- | --- |
| Today (no change) | yes | yes (1) | yes (Natasha) |
| Remove F3 + F4 only | yes | **yes** — via F1 or `8 − 6 − 1` | yes |
| Remove F3 + F4 + F5 | yes | **yes** — via F1's label | yes |
| Remove F3 + F4 + F5 + F1's label, keep the row | yes (the row is recognisably a character the docs call private) | no | no (the row is unlabelled) |
| Remove F3 + F4 + F5 + F1's label + the row (**Option A**) | **no** | **no** | **no** |
| Keep F3/F4/F5, write the policy down (**Option C**) | yes | yes | yes |
| Remove F3/F4/F5, keep F6/F7 and the row (**Option B**, recommended) | yes — stated, not counted | **no** | **no** (unlabelled row) |

The matrix is the reason the recommendation is B rather than "remove the count": B is
the strongest policy that does not delete a shipped character from the workspace, and
it is honest about what it does not achieve.

---

## 5. Options

### 5.1 Option A — no private-owner existence, classification, or count disclosure

**What it means.** The Browser Bridge publishes nothing from which a private owner's
existence can be inferred: no per-row classification, no counts, and **no row for the
private owner** in `characters.catalog`. The constant exclusion indicators (F6, F7)
are dropped as well, because their presence implies an exclusion.

**Fields removed:** F1 (label **and** row), F3, F4, F5, F6, F7.

**Consequences.**

- **Security / privacy:** the strongest guarantee. The browser cannot learn that a
  private owner exists, how many there are, or which character it is.
- **Operational usefulness:** **materially reduced.** The Characters workspace can no
  longer list the companion the user can talk to in Tkinter and in the chat window, so
  the desktop workspace stops being a complete front end; the memory and learning
  screens lose the sentence that explains why private memory is never read — the one
  line that makes the isolation visible rather than assumed.
- **Implementation implications:** the catalog builder must filter by
  `core.learning_isolation.is_private` (a *source filter* inside a read model), the
  contract keys and validators change in three operations, and the UI loses a filter
  chip, a badge, a note, and two tiles. It also creates a visible inconsistency
  between surfaces ("Natasha is missing here") that the interface would have to
  explain, which itself re-discloses her existence.

### 5.2 Option B — limited non-identifying exclusion indicators; no names, classifications, or counts

**What it means.** The bridge keeps a **policy** statement that private owners are
excluded, and stops publishing every **derived** fact about them: no per-owner
classification, no counts, no breakdown that permits subtraction. The catalog keeps
its rows (a catalog must name its characters; those names are shipped constants, not
the owner's data), but carries no machine-readable privacy label.

**Fields removed:** F1's `scope` key (the row keeps `{key, name, role}`; see the caveat
below on why a renamed classification is not an option), F3, F4, F5.
**Fields kept:** F6, F7 (as policy statements), F8 (as a boolean), F2 (the catalog
itself).

**Caveat that must be recorded, not hidden.** Two residual disclosures survive B, and
the owner should accept them explicitly:

1. **Existence is still inferable** from the catalog's content — a row named
   *Natasha* with a role describing "a lasting memory" is recognisably the private
   companion to anyone who has read the project's own documentation. B removes the
   *metadata*, not the *character*.
2. **The `scope` key needs a decision of its own.** If the private row keeps
   `scope: "shareable"` the contract would state something false; if it keeps any
   distinct value the classification survives under a new name. B's coherent form is
   therefore: **`scope` is dropped from the row entirely** (the UI derives the privacy
   note from its own static copy, keyed by the character's stable `key`), or the
   private row is omitted (which is Option A).

**Consequences.**

- **Security / privacy:** removes every *count* and every *machine-readable
  classification*; does not pretend to remove *existence*.
- **Operational usefulness:** **preserved.** The workspace stays complete and the
  isolation statement stays visible.
- **Implementation implications:** three response builders, three validator key sets
  (`_LEARNING_PRIVACY_KEYS`, `_HOME_CHARACTER_SUMMARY_KEYS`, `_CHARACTER_KEYS`), the
  TypeScript mirror in `ui/src/lib/backend/workspace-read-models.ts:112,121-123,220,226-228`,
  the two UI tiles and the breakdown string, and the `characters-workspace` badge/
  filter. All contract-local; no route, allowlist, handler, or storage change.

### 5.3 Option C — selected metadata under an explicitly defined disclosure policy

**What it means.** Keep today's shape (F1–F5 as they are) and **write down** the
policy: the bridge may publish the existence, classification, and count of private
owners; it may never publish records, contents, paths, or identifiers beyond the
catalog's public names. The policy becomes a contract test so a future field cannot
widen it silently.

**Consequences.**

- **Security / privacy:** the weakest. It legitimises a derived count that has no
  operational purpose.
- **Operational usefulness:** highest — nothing changes.
- **Implementation implications:** smallest (documentation + a contract test), but it
  also means the owner is *deciding in favour of* publishing a count they do not use.

### 5.4 Comparison

| Criterion | Option A | **Option B (recommended — and selected, §0.1)** | Option C |
| --- | --- | --- | --- |
| Private-owner **existence** disclosed | no | **yes — stated, not counted** | yes |
| Private-owner **count** disclosed | no | **no** | yes |
| Private-owner **classification** in the contract | no | **no** | yes |
| Private-owner **identity** disclosed | no | yes (the catalog's public content) | yes |
| Workspace completeness | **reduced** (a shipped character disappears) | **preserved** | preserved |
| Isolation statement visible to the user | **lost** | **preserved** (policy wording) | preserved |
| Fields removed | 6 | **4** | 0 |
| Contract/validator/UI work | high | **moderate** | none |
| Honest about what it does not achieve | yes | **yes** | n/a (it publishes everything) |
| Reversibility | hard (a filtered catalog is a product decision) | **easy (contract-local)** | n/a |

### 5.5 Recommendation — Option B, with the following exact treatment

**The owner selected this option — see §0.1; the table below is the policy now in
force.** It was recommended for four reasons: it removes **every field that has no
operational value**
(F3, F4, F5 — three derived numbers), it keeps the interface **honest** (the catalog
stays a catalog; the isolation statement stays visible), it **does not pretend** to
achieve non-disclosure of existence (so the record is accurate rather than cosmetic),
and it is **contract-local** — no route, handler, allowlist, storage, or authorization
change.

| Field | Operation | Recommended treatment under Option B |
| --- | --- | --- |
| `characters.catalog[].scope` | `characters.catalog` | **Remove the key** (`_CHARACTER_KEYS` → `{key, name, role}`); the interface shows its privacy note from static copy keyed by `key`. |
| `characters.catalog[].key/.name/.role` | `characters.catalog` | **Keep** — shipped constants, the catalog's content. |
| `learning.status.privacy.private_owners` | `learning.status` | **Remove.** |
| `learning.status.privacy.shareable_owners` | `learning.status` | **Remove.** |
| `learning.status.privacy.private_owner_excluded` | `learning.status` | **Keep** as a policy statement; re-word the UI copy so it does not interpolate a count. |
| `learning.status.aggregate.available` | `learning.status` | **Keep** as a boolean. |
| `home.status.summaries.characters.private` | `home.status` | **Remove.** |
| `home.status.summaries.characters.shareable` | `home.status` | **Remove** (it is the subtraction's other operand). |
| `home.status.summaries.characters.total` / `.project` | `home.status` | **Remove**, or keep only if `shareable` and `private` are also removed — with both gone, `total` no longer yields a private remainder. |
| `memory.status.access.private_owner_excluded` | `memory.status` | **Keep** as a policy statement. |
| `memory.status.access.owner_scoped_reads` | `memory.status` | **Keep** — it names D-07, which is not private-owner metadata. |

**If the owner's threat model requires that existence itself not be disclosed, the
answer is Option A — and it must be chosen knowingly, with the workspace cost in §5.1
accepted in writing.**

**Nothing in this table is implemented.** Each row is a future change that needs its
own L2 implementation record (see §6).

---

## 6. Decision boundaries

These four things are **independent**, and this package must not be read as merging
them:

| Thing | What it governs | Status after this document |
| --- | --- | --- |
| **D-D** (this package) | *What privacy metadata the bridge may publish* — the fields in §3–§5. | **`APPROVED`** — L1 policy (Option B); §0.1 |
| **D-B** | *Whether the metadata operations are authorized at all* (`home.status`, `memory.status`, `learning.status`, `characters.catalog`, `settings.status`, …). | **PENDING OWNER DECISION** — untouched |
| **D-07** | *Memory Owner authorization* — who may read an owner's memory, and the resolver/`ProfileOwnerScope` work. | **DESIGN PROPOSED — ACCEPTANCE PENDING** — untouched |
| **Runtime enforcement** | *What the code actually does* (routes registered, handlers present, fields returned). | **unchanged** — D-C's enforcement preserved; no field removed |

**Three statements the owner should be able to rely on:**

1. **D-D approval alone does not authorize `characters.catalog`.** D-D is a *privacy
   policy* about fields; D-B is the *authorization* of the operation. A D-D decision
   that says "the catalog must not carry a `scope` label" is a constraint on an
   operation that remains unauthorized until D-B is decided.
2. **Removing private-owner metadata does not grant authorization.** A response with
   fewer fields is still a response; it needs D-B, and any *implementation* of the
   removal needs its own L2 record.
3. **No option here reinterprets D-07, D-C, or the Local API.** D-07's acceptance
   status is not changed by anything in this document, `knowledge.search` stays
   excluded, and the Local API stays unauthorized.

---

## 7. How the owner records a decision

Following the register's own procedure (R7-A0.08 §0 and
`R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md`: *"Complete only the decisions you
intend. Blank means no decision."*), a D-D decision is recorded by writing, in the
owner's own words:

```
D-D: <OPTION A | OPTION B | OPTION C | a modified policy>
Accepted residual disclosures: <e.g. "existence may remain inferable from the catalog">
Authorized implementation: <none | L2 record identifier>
Date: <the owner's date — never invented by the agent>
```

**This template is now completed:** the owner supplied the decision in those terms
(recorded verbatim in §0.1), and supplied no date — so none was recorded. Until that
line existed, D-D was `PENDING OWNER DECISION` and this document's recommendation
carried no authority.

If the owner chooses **B**, the natural next step is a narrowly scoped L2 record for
the contract change in §5.5 — exactly as R7-A0.10 was scoped for D-C. If the owner
chooses **A**, the L2 record must additionally state that the catalog may filter by
`is_private` (a product decision that hides a shipped character).

---

## 8. What this document does not do

- It does not modify source code, runtime behaviour, routes, allowlists, handlers,
  validators, React components, contract keys, or tests.
- It does not expose or enable `characters.catalog` (it remains unauthorized pending
  D-B), and it does not re-enable `knowledge.search`.
- It does not introduce source filtering or authentication, implement a D-07 resolver
  or `ProfileOwnerScope`, change Memory Owner authorization, activate the Local API,
  provision tokens, enable Tauri IPC, or touch Windows accounts, ACLs, services, or
  Named Pipes.
- It does not modify databases, schemas, migrations, or backups, does not read
  `data/romance/romance.db`, and does not access Natasha's private data.
- It does not record an owner approval that has not been supplied.

---

## 9. Status line

```
D-C:             APPROVED — RUNTIME ENFORCEMENT COMPLETED
D-D:             APPROVED — L1 DESIGN ONLY (Option B)
D-B:             PENDING OWNER DECISION
D-07:            DESIGN PROPOSED — ACCEPTANCE PENDING
LOCAL API:       NOT AUTHORIZED
knowledge.search: EXCLUDED FROM BROWSER BRIDGE
```

---

## 10. References

- [`R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md`](R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md)
  — the six questions Q-1 … Q-6, including Q-4 (private-owner metadata).
- [`R7_A0_08_BROWSER_BRIDGE_OWNER_AUTHORIZATION_DECISIONS.md`](R7_A0_08_BROWSER_BRIDGE_OWNER_AUTHORIZATION_DECISIONS.md)
  — §3.4 the **preserved** D-D proposal; §5.3 the disclosure table; §0 the D-C
  decision; §0.1 the R7-A0.10 enforcement that produced the runtime state measured in
  §1.2 (twelve operations, `knowledge.search` excluded, 404); §0.2 the pointer to this
  package.
- `api/desktop_workspaces.py` — the response builders and validators cited in §2–§4.
- `core/learning_isolation.py` — `PRIVATE_OWNERS` (`:86`), `SHAREABLE_OWNERS`
  (`:89-90`), `is_private` (`:153`), `is_main_model` (`:148`).
- `ui/src/lib/backend/workspace-read-models.ts` — the strict TypeScript mirror of the
  same keys (`:112`, `:121-123`, `:220`, `:226-228`).
