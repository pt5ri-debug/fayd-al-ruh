# R7-A0.08 — Browser Bridge Owner Authorization Decisions

**Document type:** Governance decision record (documentation only).
**Baseline:** `main` @ `d054c85` — *R7-A0.07: propose an authorization boundary for
the 13 bridge operations* (PR #414 merged).
**Date of preparation:** 2026-12-28.
**D-07:** `DESIGN PROPOSED — ACCEPTANCE PENDING` (unchanged).
**Local API:** activation and token provisioning **not authorized** (unchanged).
**Owner decisions recorded:** **2 of 6** — **D-C `APPROVED`** (recorded in
R7-A0.09, §0) and **D-D `APPROVED`** (recorded in R7-A0.12, §0.3);
**D-A, D-B, D-E, and D-F remain `PENDING OWNER DECISION`.**
**D-C runtime enforcement:** **`COMPLETED`** (R7-A0.10, §0.1) — `knowledge.search`
is **technically unavailable** through the Browser Bridge, under a separate
narrowly scoped L2 authorization from the owner (not implied by D-C itself).

> **This document records two approvals: D-C (§0) and D-D (§0.3).** D-A, D-B,
> D-E, and D-F remain `PENDING OWNER DECISION` — no wording was supplied for them,
> so nothing was recorded for them, and no signature, date, or identity is invented
> anywhere. D-C is an L1 governance decision that **excludes** `knowledge.search`;
> D-D is an L1 privacy-policy decision about *which fields* may be published. Each
> authorizes no implementation, and neither is runtime authorization, **not** D-07
> acceptance, and **not** security verification.

---

## 0. Recorded owner decision — D-C (recorded in R7-A0.09)

Appended for provenance, following the project's own recorded-decision convention
(`R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md` §1A–§1C): a recorded decision is
*added*, and the preparation text below keeps the form in which it was written.

- **Decision identifier:** **D-C**.
- **Title:** Browser Bridge `knowledge.search` Authorization.
- **Owner decision:** **`APPROVED`**.
- **Level:** **L1 — governance and design only.** No implementation authorization
  and no runtime authorization.
- **Approval basis:** the project owner's explicit approval, supplied with the
  R7-A0.09 instruction and recorded here **verbatim** in the owner's own words.
  No signature, reviewer identity, timestamp, or evidence reference is invented.
  No approval date was supplied, so none is recorded — the DA-10 precedent:
  *"Approval date not specified; no approval date invented."*

**Owner wording (verbatim):**

```text
أعتمد إبقاء العملية knowledge.search خارج مجموعة عمليات Browser Bridge المصرّح بها.

ويترتب على هذا القرار:

1. لا تُمنح knowledge.search أي صلاحية ضمن Browser Bridge، ولا تُعد جزءاً من مجموعة العمليات المعتمدة في D-B.
2. لا يجوز للواجهة أو المتصفح استخدامها للوصول إلى محتوى فهرس المعرفة عبر Browser Bridge.
3. لا يُعد هذا القرار اعتماداً لتصفية المصادر (source filtering) أو استبعاد المحتوى (content exclusion) أو مصادقة المستدعي أو أي آلية تفويض بديلة.
4. لا يُصرّح بهذا القرار بتنفيذ تغييرات في المسار أو قائمة السماح أو المصادقة أو التفويض أو واجهة المستخدم.
5. يمكن دراسة أي تصميم مستقبلي لإعادة إتاحة البحث في قرار مستقل، بعد تحديد هوية المستدعي وآلية التفويض وحدود مصادر البيانات ومتطلبات الخصوصية والأمن، والحصول على موافقة صريحة مستقلة.
6. لا يُفسَّر هذا القرار على أنه قبول لـD-07 أو تجاوز لمتطلباته.

نطاق الاعتماد:
قرار حوكمي وتصميمي فقط (L1). لا يتضمن تصريحاً بالتنفيذ أو التشغيل.

النتيجة:
knowledge.search = NOT AUTHORIZED — EXCLUDED FROM BROWSER BRIDGE AUTHORIZED OPERATIONS.
```

- **Resulting operation status:** `knowledge.search = NOT AUTHORIZED — EXCLUDED
  FROM BROWSER BRIDGE AUTHORIZED OPERATIONS`.
- **What this decision does:** keeps `knowledge.search` outside the Browser Bridge
  authorized operation set, and therefore outside the set D-B proposes.
- **What this decision does not do:** it is **not** an approval of source
  filtering, content exclusion, caller authentication, source-level
  authorization, memory-owner authorization, or any alternative authorization
  mechanism; it authorizes **no** change to the route, the allowlist,
  authentication, authorization, or the UI; it is **not** D-07 acceptance and
  waives no D-07 requirement. Re-opening the search would require its own
  separate decision — with the caller's identity, the authorization mechanism,
  the data-source limits, and the privacy and security requirements settled
  first — and explicit independent approval.
- **Enforcement gap (recorded, deliberately not acted on).** The runtime allowlist
  is still the technical exposure list it always was — thirteen operations,
  `knowledge.search` among them (`ui/src/lib/runtime/approved.ts:13-27`;
  `api/desktop_routes.py:19-33`) — because this phase changes no code. D-C is
  therefore a **governance prohibition without runtime enforcement**: the
  interface must not use the operation, yet nothing in the build stops it. Closing
  that gap is an implementation act for a later L2 (withdraw the operation from
  the runtime allowlist and drop the UI's use of it); it is **not** authorized here
  and it is **not** the source filter, which D-C explicitly does not approve.
- **Register effect: none.** D-C is an R7 decision in the `D-A … D-F` namespace,
  not a `DA-`-numbered decision, so `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` is
  unchanged: no `2I` section was added, its §7 status line is untouched, and
  **`DA-11` remains `UNUSED — NOT ALLOCATED`** (D-A is still pending).
- **Provenance:** R7-A0.08 prepared six decisions and recorded none (`0 of 6`);
  R7-A0.09 records **D-C alone** (`1 of 6`). The prepared analysis in §3.3 is
  unchanged; only the status fields moved.

### 0.1 Runtime enforcement — R7-A0.10 (COMPLETED)

D-C was recorded in R7-A0.09 as a governance prohibition with **no** runtime
enforcement, and that gap was disclosed at the time. The project owner then
authorized a narrowly scoped L2 act to close it, and it is complete. This
subsection records the enforcement only: it does **not** re-open, widen, or
re-interpret D-C, and it is **not** an approval of D-A, D-B, D-D, D-E, or D-F.

- **D-C status:** `APPROVED` (L1) — unchanged.
- **Enforcement status:** **`COMPLETED`**. `knowledge.search` is **technically
  unavailable** through the Browser Bridge: it is not merely documented as
  prohibited and not merely hidden in the interface.
- **What changed, by layer:**
  - `api/desktop_routes.py` — the path is removed from the closed `BRIDGE_ROUTES`
    tuple (**12** routes remain) and kept only in `EXCLUDED_ROUTES` as a named,
    traceable exclusion.
  - `api/desktop_workspaces.py` — `knowledge_search_response`, its shared-corpus
    reader, its payload/result validators, its operation id, and its timeout are
    removed, and nothing for it is exported.
  - `core/desktop_ui.py` — the dispatch branch is removed, the operation is gone
    from `connected_operations` and `bridge_routes` (**12** connected), and the
    honest status names the exclusion in `withheld_operations` instead of listing
    the operation as connected.
  - `ui/src/lib/runtime/approved.ts` — the operation is absent from
    `APPROVED_OPERATIONS` (**12**), listed in `OWNER_EXCLUDED_OPERATIONS`, named in
    `WITHHELD_OPERATIONS` with the reason *excluded by the owner decision D-C*, and
    `contractAllowsExposure` refuses it, so a later contract change cannot
    re-expose it by itself.
  - `ui/src/lib/backend/workspace-read-models.ts` — `KNOWLEDGE_SEARCH_OPERATION`,
    `loadKnowledgeSearch`, and its types and parsers are removed, so no interface
    code holds a way to call the operation.
  - `ui/src/features/knowledge/memory-workspace.tsx` — the search form and its
    interactive workflow are removed and replaced by a static note naming D-C; no
    substitute endpoint, route, or indirect search was introduced.
- **Runtime evidence (not documentation):** a `POST /api/knowledge/search` — also
  with a trailing slash and with a query string — is answered **404** by the
  bridge's closed route table with no operation envelope, and every one of the
  twelve remaining routes still answers. Pinned by
  `tests/test_desktop_ui.py::test_the_excluded_knowledge_search_route_is_refused_at_runtime`,
  `::test_no_other_bridge_route_serves_a_knowledge_search`,
  `::test_every_remaining_operation_is_still_routed_and_answers`,
  `tests/test_desktop_workspaces.py::test_the_excluded_route_is_named_but_never_routed`,
  `::test_the_excluded_knowledge_search_operation_has_no_handler_left`,
  `tests/test_desktop_readonly.py::test_the_desktop_bridge_exposes_twelve_fixed_operations`,
  and in the interface by `approved.test.ts` (*excludes the operation the owner
  decision D-C withdrew*) and `workspace-workflows.test.tsx` (*offers no knowledge
  search and names the owner decision that closed it*).
- **Non-bridge knowledge functionality is untouched:** the project's own corpus
  tooling (`python -m cli knowledge …`, the Import Center, `core.knowledge_index`,
  the KB manager) never went through the bridge and is unchanged.
- **Name collision, stated to prevent a misreading:** the string `knowledge.search`
  is *also* a **Training Center capability id** for a direct, in-process Tkinter
  call (`gui/training_center.py:TrainingCenterService.knowledge_search`, used by
  `gui/training_center_dialog.py`; `gui/maintenance.py` has the same direct call).
  That is a **different namespace**: it is not a Browser Bridge operation, it has
  no route in `api/`, and no browser or interface process can reach it. D-C governs
  the **Browser Bridge**, so that Tk surface is outside its scope and is unchanged
  here; closing it as well would be a **separate decision**, not an inference from
  D-C.
- **Deliberately not done:** no source filtering, no content exclusion, no caller
  authentication, no new authorization mechanism, no Local API activation or token
  work, no Tauri IPC, no D-07 resolver, no `ProfileOwnerScope`, no memory-owner
  authorization, no schema/migration/backup change, no read of
  `data/romance/romance.db`, no Natasha privacy change, and no change to any other
  operation.
- **Unchanged:** D-07 `DESIGN PROPOSED — ACCEPTANCE PENDING`; Local API **NOT
  AUTHORIZED**; D-A, D-B, D-D, D-E, D-F `PENDING OWNER DECISION`; `DA-11` not
  allocated.

---

### 0.2 Decision package prepared — R7-A0.11 (D-D)

**Recorded here, not decided here.** R7-A0.11 prepared a decision package for **D-D**
(private-owner metadata through the Browser Bridge) in
[`R7_A0_11_DD_PRIVACY_METADATA_DECISION.md`](R7_A0_11_DD_PRIVACY_METADATA_DECISION.md).
It measures the real output of the remaining twelve operations on `cabf378`, analyses
every field that discloses or indirectly reveals a private owner (D-D.1 direct, D-D.2
indirect), sets out three options, and recommends one.

**§3.4's proposal below is preserved unchanged** — the R7-A0.11 package did not
rewrite the original D-D proposal; it supplied the field-by-field evidence the
proposal asked for. Only §3.4's *Owner decision status* line now points at the record
(§0.3), exactly as §3.3's does for D-C.

**D-D remained `PENDING OWNER DECISION` at the time of this record** (the owner
decided afterwards — R7-A0.12, §0.3). The package's recommendation was not an
approval, no option was selected, no field was removed, and no code, route, allowlist,
validator, React component, or contract key was changed. D-B stays `PENDING OWNER
DECISION`, D-07 stays `DESIGN PROPOSED — ACCEPTANCE PENDING`, the Local API stays
**NOT AUTHORIZED**, and `knowledge.search` stays excluded with its enforcement intact.

---

### 0.3 Owner decision recorded — D-D (R7-A0.12)

**Status: `APPROVED` — L1 governance and design only.** Recorded here from the
owner's own words; nothing is inferred, and no date, signature, or identity is
invented (the owner supplied none, so this record carries none).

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

**What it records.** The owner selected **Option B** of the R7-A0.11 package
(`R7_A0_11_DD_PRIVACY_METADATA_DECISION.md` §5.2 and §5.5): the Browser Bridge may
keep the workspace catalog and the general privacy-policy indicators, and must not
publish the unnecessary **derived counts** of owners nor a **machine-readable
private-owner classification**. The owner also accepted, explicitly, the residual
that Option B does not remove: **the existence of a private Memory Owner remains
inferable** from the catalog's own content. That acceptance is part of the decision,
not a defect of it.

**What it binds.** The policy binds the *shape* of the metadata operations **if and
when they are authorized**. When D-B is decided, the operations must be built to
this policy; the field-level reading is the package's §0.1 and §5.5 —
`private_owners`, `shareable_owners`, `home.status.summaries.characters.private` and
`.shareable`, and `characters.catalog[].scope` are **removed**;
`private_owner_excluded` (in both operations) and `aggregate.available` are
**kept**.

**What it does not do.**

- **It does not authorize `characters.catalog`.** The owner said so in the decision
  itself: the operation stays **NOT AUTHORIZED**, and **D-B remains independently
  `PENDING OWNER DECISION`**. D-D is a constraint on *what that operation may
  publish*, never a grant to publish it.
- **It authorizes no implementation.** No field is removed, no route, allowlist,
  handler, validator, React component, contract key, or test is changed, and no L2
  authorization exists. Removing the fields is a *future* act under its own L2
  record.
- **It changes nothing else.** D-07 stays `DESIGN PROPOSED — ACCEPTANCE PENDING`,
  the Local API stays **NOT AUTHORIZED**, and `knowledge.search` stays excluded with
  its R7-A0.10 enforcement intact.

**Recorded approvals: 2 of 6 (D-C, D-D).**

---

## 1. Executive summary

1. **The register check is conclusive: `DA-11` is unused and unallocated.** The
   identifier appears in **nine** places in the repository, and **all nine are the
   R7-A0.07 proposal or its `AGENTS.md` entry** — that is, its own working-
   identifier references. It appears in **no** decision record, **no** register
   section, and **no** code. No `DA-11`…`DA-20` reservation exists anywhere.
2. **An identifier is allocated by owner approval, not by proposal.** DA-10's own
   provenance reads *"the owner explicitly approved … Option B, allocating the new
   identifier DA-10."* This phase therefore does **not** allocate `DA-11`; the
   allocation happens if and when D-A is approved, and the register must be
   re-checked at that moment.
3. **Five of the six decisions remain `PENDING OWNER DECISION`; D-C is
   `APPROVED`.** When this record was prepared, no wording for D-A … D-F had been
   supplied, so none was recorded — recording an approval then would have meant
   inventing one, exactly as the project's own template requires (*"Blank means no
   decision. This template is not pre-approved."*). The owner has since approved
   **D-C** explicitly; it is recorded verbatim in §0 and nowhere else. D-A, D-B,
   D-D, D-E, and D-F remain blank, and their prepared fields are unchanged.
4. **The proposal is not the permission.** R7-A0.07 proposed that **eleven**
   metadata operations be authorized and that `characters.catalog` and
   `knowledge.search` be decided separately. Nothing in that proposal authorizes
   runtime behaviour, and nothing in this document changes it: **thirteen
   operations remain exposed, and all thirteen remain
   `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`.**
5. **`characters.catalog` keeps its own privacy decision (D-D), separate from
   D-B.** D-B is recorded as *eleven* candidates plus `characters.catalog`
   **conditional on D-D** — not as a flat twelve.
6. **`knowledge.search` stays out of the authorized set — now an approved
   decision (D-C).** The operation is `NOT AUTHORIZED — EXCLUDED FROM BROWSER
   BRIDGE AUTHORIZED OPERATIONS`. Source filtering remains a **possible future
   design**, which D-C explicitly does *not* approve and which is explicitly
   *not* a substitute for caller authentication.
7. **D-E records history as it is.** The 4 → 13 expansion remains *documented
   without a recorded authorization decision* — not an approved exception, not an
   accepted waiver.
8. **D-F keeps the transport/authentication distinction explicit.** Loopback,
   `Host`/`Origin`, payload limits, same-origin checks, and `credentials: 'omit'`
   are confinement; they authenticate nobody. Reusing a Local API token in a
   browser request is rejected on DA-03 constraint 12 and DA-04.

---

## 2. Baseline and decision-register verification

### 2.1 Baseline

| Item | Value |
| --- | --- |
| Branch | `main` |
| Commit | `d054c85` (`R7-A0.07 … (#414)`) |
| Preceding | `7891e98` (R7-A0.06 / PR #413), `aeff088` (R7-A0.05 / PR #412) |
| Working tree | one unrelated untracked file preserved, untouched |
| Clone | shallow (depth 10) — no commit archaeology claimed |

### 2.2 The authoritative register

| Element | Location |
| --- | --- |
| Decision register (authoritative) | `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md` |
| §2A–§2H | DA-01, DA-02, DA-03, DA-04, DA-05, DA-10, DA-07, P-15 |
| §3 | L2 — implementation authorization (identifies scope, files, tests, rollback, Git permission; **"No L2 is granted by R6-A0.17"**) |
| §4 | L3 — security acceptance |
| §7 | Status line naming exactly which decisions are approved |
| Response/recording precedent | `docs/architecture/R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md` |
| Identifier precedent | DA-10's provenance: the owner *allocates* the identifier by approving it |

### 2.3 The `DA-11` check (Workstream 1)

| Check | Result |
| --- | --- |
| `grep -rn "DA-11"` across the repository (excluding `.git`) | **9 hits** |
| Hits inside `R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md` | 7 — the proposal's own "working identifier" references |
| Hits inside `AGENTS.md` | 2 — the phase entry's summary of the same proposal |
| Hits inside `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` | **0** |
| Hits inside any other decision record or proposal | **0** |
| Hits inside application source, tests, or configuration | **0** |
| Any `DA-11`…`DA-20` reservation text | **none** |
| Highest assigned identifier | **DA-10** (plus P-15 as a separate namespace) |

**Verdict:** `DA-11` is **`UNUSED — NOT ALLOCATED`**. It is *referenced* as a
working identifier and *assigned* to nothing. That distinction matters: a working
identifier in a proposal is not an allocation, and DA-10's precedent shows the
owner allocates by approving. This phase therefore leaves the register untouched
and treats `DA-11` as **the proposed identifier, still free at the time of
preparation**.

**If it becomes unavailable before approval** (for example, an intervening
decision allocates it), the next valid identifier is the next unused `DA-` number
after a fresh check, and the conflict must be reported in the record rather than
silently renumbered. The re-check is step 4 of §7.

### 2.4 Location and format for a new decision record

The register's own shape defines it. A new decision is recorded as a new
**`## 2I. DA-NN — <title> (approved, L1 design only)`** section, mirroring the
DA-10 section field-for-field:

*Format illustration only — this is not a recorded decision.*

```text
## 2I. DA-NN — <title> (<status>, L1 design only)
**Owner decision:** <APPROVED | REJECTED | DEFERRED | PENDING OWNER DECISION>
**Approval provenance:** <owner wording, verbatim>; <date or "not specified">
**Approved scope:** <exactly what is approved, at design level>
**Explicit limitations:** <what this does not authorize>
**Blocker relationship:** <open blockers, unchanged>
```

plus a matching update to §7's status line and an entry in
`docs/architecture/README.md`. Where a decision is large enough to need its own
document, the register section summarises it and links to it — the pattern
`R6_A0_17` already uses for its own decision documents.

**Not done in this phase**, deliberately: no `2I` section was created and §7 was
not edited, because doing so would record a decision that does not exist.

---

## 3. D-A through D-F — decision matrix

Status vocabulary is exactly the four states the brief allows. The status column is
kept current: **D-C and D-D are `APPROVED`** (§0, §0.3); every other row remains
`PENDING OWNER DECISION`.

| ID | Decision | R7-A0.07 proposal | Status |
| --- | --- | --- | --- |
| **D-A** | Interpretation of DA-03 and the creation of a new decision | DA-03 governs the *named operation set*, transport-neutrally; create a **new** decision (`DA-11`) rather than expanding DA-03's closed list | **PENDING OWNER DECISION** |
| **D-B** | Explicit authorization of the metadata operation set | Authorize **11** metadata operations; `characters.catalog` only through D-D | **PENDING OWNER DECISION** |
| **D-C** | `knowledge.search` | Remain unavailable under the current contract; public/shared-only source filtering recorded as a *possible future design*, not a substitute for caller authentication | **`APPROVED`** (§0) |
| **D-D** | Private-owner metadata | Keep `scope: "private"`, keep `private_owner_excluded: true`, remove the `private_owners` count | **`APPROVED`** (§0.3) — **Option B**: remove the derived counts and the machine-readable classification, keep the catalog and the policy indicators; existence stays inferable (accepted). No implementation authorized |
| **D-E** | Future authorization gate | Record the prospective rule (named-operation decision + security review + owner authorization where protected data is involved + D-07 before owner mapping); preserve 4 → 13 as undocumented authorization | **PENDING OWNER DECISION** |
| **D-F** | Browser transport boundary | Keep loopback confinement for public operations, labelled "not authentication"; do not reuse Local API tokens in the browser | **PENDING OWNER DECISION** |

### 3.1 D-A — Interpretation of DA-03 and new decision

**Decision identifier:** D-A.

**Original question (Q-1).** Is the same-origin `POST /api/*` surface "the regular
UI" that DA-03's closed allowlist governs, or a transport DA-03 never
contemplated — and should a new decision be created rather than DA-03 expanded?

**Proposed resolution (R7-A0.07).** Treat DA-03 as the authorization boundary for
**named operations**, separately from transport restrictions; create **`DA-11`**
as an independent decision instead of expanding DA-03's closed list.

**Evidence.** DA-03 is `APPROVED — L1 DESIGN ONLY`, lists 22 names, and states
both *"No expansion beyond this list is approved"* and *"This list is not
permission to implement equivalent operations under different names."* DA-04
approves Tauri as the exclusive **Streaming** transport and treats transport as
its own subject. P-15's scope names "any future browser-based UI formally added to
project scope". D-07 `U-01` keeps the UI transport/service actor distinct from the
principal, OS user, owner, and profile. Against the thirteen operations the bridge
exposes: **1 exact name match**, 8 semantic equivalents, 1 weak, 3 with no
counterpart (`R7_A0_06` §4).

**Architectural consequences.** Approval would establish that operation names, not
transports, are the governed unit — which is the only reading consistent with the
record — and would create the container (`DA-11`) in which a named set can be
authorized. Rejection would leave the surface unclassified and force each future
screen to be argued from scratch. Either way DA-03 itself stays unamended and
un-reinterpreted.

**Privacy and security implications.** None directly: this decision is about which
document governs, not about what data moves. It does not authenticate anyone and
does not change any operation.

**What approval would permit.** Recording `DA-11` as an **L1 design** decision
(documentation only), allocating the identifier, and using it as the basis for
D-B/D-E/D-F.

**What approval would explicitly NOT permit.** Any runtime change; any change to
DA-03's allowlist or its history; any owner-scoped operation; any authentication
mechanism; any Local API activation; any claim that the thirteen operations are
now authorized (that is D-B, and even then at design level only).

**Dependencies / unresolved conditions.** Identifier availability at approval time
(§2.3); the owner's own wording; no new technical evidence is required.

**Owner decision status:** **PENDING OWNER DECISION.**

---

### 3.2 D-B — Explicit authorization of the metadata operation set

**Decision identifier:** D-B.

**Original question (Q-2).** May the project record a closed, named authorization
for the browser bridge's read-only metadata operations — and with which
membership?

**Proposed resolution (R7-A0.07).** Authorize the metadata set at L1 design;
`knowledge.search` excluded; `characters.catalog` decided separately.

**Proposed operation set (as prepared — *not* authorized):**

| # | Operation | Class | Status under D-B |
| --- | --- | --- | --- |
| 1 | `health.check` | health / public metadata | proposed |
| 2 | `health.ready` | health / public metadata | proposed |
| 3 | `app.info` | public metadata | proposed |
| 4 | `app.features` | public metadata | proposed |
| 5 | `home.status` | workspace/operational status | proposed |
| 6 | `conversation.status` | workspace/operational status | proposed |
| 7 | `memory.status` | memory status metadata | proposed |
| 8 | `learning.status` | learning status metadata | proposed |
| 9 | `studios.status` | character/studio catalog status | proposed |
| 10 | `settings.status` | Local API status metadata | proposed |
| 11 | `learning.curriculum` | learning status metadata (static seed) | proposed |
| 12 | `characters.catalog` | character identity metadata | **conditional on D-D — not authorized by D-B** |

**Evidence.** `R7_A0_06` §3–§4: eleven of these read only application metadata,
optional-runtime states, store **presence**, schema versions, category/kind names,
and the static curriculum seed; none resolves an owner, a profile, a record, a
token, or a path. `characters.catalog` is the exception: it discloses character
identity and a privacy scope label (`R7_A0_07` §4.2).

**Architectural consequences.** Approval would let the project describe eleven
operations as *authorized at L1 design*, closing the gap R7-A0.06 opened and
letting UI work continue on a recorded basis. It would **not** change the runtime:
the thirteen routes stay registered and exposed exactly as they are.

**Privacy and security implications.** The eleven reveal installation state
(which engines are installed, whether stores exist, schema vintage) and
capability intelligence. That is acceptable for a local single-owner application
**only because it is recorded**, not because "metadata is harmless". The set
deliberately excludes every operation that could carry a record or content.

**What approval would permit.** A named, closed, L1-design authorization for
eleven operations; UI work that *displays* their results; the drafting of a
separate L2 implementation record for any code change.

**What approval would explicitly NOT permit.** Any code, route, or allowlist
change (that needs L2); `characters.catalog` (needs D-D); `knowledge.search`
(needs D-C); any owner-scoped operation; any new operation not in the named set;
any claim of security acceptance; any inference that a read model authenticates a
caller.

**Dependencies / unresolved conditions.** D-A (the interpretation and the
identifier); D-D for the twelfth operation; a separate L2 before any code change;
the exact UI copy for each screen (so a status is never read as an identity).

**Owner decision status:** **`APPROVED`** — recorded verbatim in §0.3 (R7-A0.12),
L1 governance and design only. Resulting policy: **Option B** — remove the
unnecessary derived counts and the machine-readable private-owner classification
while preserving the workspace catalog and the general privacy-policy indicators;
the existence of a private owner remains inferable from the catalog's own content,
and the owner **accepted that explicitly**. **No implementation is authorized**, and
**D-D approval does not authorize `characters.catalog`** — D-B remains independently
`PENDING OWNER DECISION`.

---

### 3.3 D-C — Knowledge search

**Decision identifier:** D-C.

**Original question (Q-3).** Should `knowledge.search` remain unavailable under
the current contract, and is a public/shared-only source filter a sound future
design?

**Proposed resolution (R7-A0.07).** Remain unavailable; record source filtering as
a possible future design; do not treat it as a substitute for caller
authorization.

**Evidence.** `_knowledge_search` (`api/desktop_workspaces.py:546-572`) searches
`default_knowledge_base_dir()`; `KnowledgeTextIndex.search` (`core/knowledge_index.py:106`)
accepts only `query`, `limit`, `store` and therefore **cannot** exclude a source;
`gui/import_center.py:215` writes the user's own imports into that same store, and
`ingest/pipeline.py:74,438` tags them `source="ingested"`. DA-03 requires
`knowledge.search` to search "approved/authorized sources only" and to enforce
source-level authorization server-side. D-01 forbids a shared **mutable**
partition: `system_shared` is read-only and curated.

**Architectural consequences.** Holding the operation keeps the current UI
functional (it still renders its screen) while preventing any new workflow from
being built on it. Designing a public-source filter is a small, additive,
reversible change — but it changes a read path, so it needs its own L2.

**Privacy and security implications.** Four distinct things must not be
conflated, and this record keeps them apart:

| Concept | What it does | Present today? |
| --- | --- | --- |
| **Content exclusion** | removes user-provided material from the result set | no (no source filter exists) |
| **Caller authentication** | establishes *who* is asking | **no** |
| **Source-level authorization** | decides whether *this caller* may see *this source* | **no** |
| **Memory-owner authorization** | decides *whose* corpus may be read | **no** (D-07) |

Content exclusion removes the material that would need authorization; it does
**not** authorize anything and does **not** replace caller authentication. A
filtered search would still be unauthenticated.

**What approval would permit.** Keeping the operation outside the authorized set
(the default and recommended state), and recording a public-source filter as a
*future design* to be implemented only under a separate L2.

**What approval would explicitly NOT permit.** Implementing `exclude_sources` in
this phase; treating a filter as authentication or as source-level authorization;
authorizing any search over an owner's, a character's, or the Romance corpus;
enabling the operation for a new workflow.

**Dependencies / unresolved conditions.** D-A is not required; the hold can be
decided independently. An L2 record is required before any filter code. A variant
that searches an owner corpus additionally requires D-07. The allowed public
source tags must be named explicitly in any future decision.

**Owner decision status:** **`APPROVED`** — recorded verbatim in §0 (R7-A0.09), L1 governance and design only. Resulting status: `knowledge.search = NOT AUTHORIZED — EXCLUDED FROM BROWSER BRIDGE AUTHORIZED OPERATIONS`. No implementation, filter, authentication, authorization, route, allowlist, or UI change is authorized.

---

### 3.4 D-D — Private-owner metadata

**Decision identifier:** D-D.

**Original question (Q-4).** May the read models disclose that a private owner
exists, and in what form?

**Proposed resolution (R7-A0.07).** Preserve `scope: "private"` where necessary,
preserve the non-identifying exclusion indicator, and remove the `private_owners`
count.

**Evidence (verified in the merged implementation).**

- `characters.catalog` (`api/desktop_workspaces.py:341-367`) labels each row from
  `core.learning_isolation.is_private` — a boolean, not a record.
- `learning.status` (`:398-420`) returns
  `privacy: {shareable_owners: 6, private_owners: 1, private_owner_excluded: true}`
  — so **`private_owner_excluded: true` already exists** and the count is
  additional.
- `memory.status` (`:368-396`) already returns
  `access: {owner_scoped_reads: "blocked_by_d07", private_owner_excluded: true}`.

**Architectural consequence worth recording honestly.** Removing the count is
**cosmetic while `characters.catalog` keeps a per-row `scope: "private"` label**,
because that label already discloses the same fact; and `shareable_owners: 6`
alongside the catalog's eight owners reveals the arithmetic anyway. So D-D is
really a *pair* of questions — what the catalog row says, and what the counts
say — and this record presents it that way rather than implying that dropping one
number removes the disclosure.

**Privacy and security implications.** The disclosure is *existence*, not content:
no memory, learning record, corpus, configuration, path, or count of records. It
is consistent with DA-06/Q-07 (which governs private *data*) and `U-14` (which
denies private *authority*). It is still information about the owner's setup and
therefore an owner decision, not an implementation detail.

**What approval would permit.** Keeping the per-row scope label (so the UI stays
honest about a publicly documented character), keeping
`private_owner_excluded: true`, and removing `private_owners` — as a UI/contract
decision to be implemented under L2.

**What approval would explicitly NOT permit.** Reading or exposing any private
record; changing Natasha's isolation, sharing, or training exclusion; claiming
that the proposed output is already enforced (it is not — the count is still
returned today); expanding what the catalog reads (it reads shipped personas, not
the user's applied configuration).

**Dependencies / unresolved conditions.** Independent of D-A. Requires a decision
about `shareable_owners` for consistency; requires an L2 record for the output
change; the UI copy for the privacy label must be reviewed so it does not read as
an identity.

**Owner decision status:** **PENDING OWNER DECISION.**

---

### 3.5 D-E — Future authorization gate

**Decision identifier:** D-E.

**Original question (Q-5).** Was R7-A0.03's gate satisfied, waived, or amended for
the nine operations added after it — and what rule governs future additions?

**Proposed resolution (R7-A0.07).** Record the crossing as **unrecorded** (not
satisfied, not waived) and adopt a prospective rule.

**Proposed prospective rule (four conditions, as the brief states them).**

1. An explicit **named-operation authorization decision** is required.
2. A **documented security review** appropriate to the operation is required.
3. **Separate owner authorization** is required where protected owner-scoped data
   is involved.
4. **D-07 acceptance** is required before any operation needing trusted
   profile-to-owner mapping.

**Evidence.** R7-A0.03 §9: *"The next operation requires D-07 trusted
profile-to-owner mapping and a specific security review."* R7-A0.04 added seven
operations without citing it; PR #402 added two more with no report entry; PR #412
exposed all thirteen. No document records satisfaction, waiver, or amendment.

**Architectural consequences.** The rule converts a well-intentioned sentence into
an enforceable check and gives every future addition a traceable basis. It also
fixes the record's biggest gap: a reviewer can today conclude only that the
baseline was *widened*, not that it was *approved*.

**Privacy and security implications.** None directly; indirectly it is the control
that prevents the next silent expansion — which is exactly how nine operations
arrived without a decision.

**What approval would permit.** Recording the prospective rule, and recording the
4 → 13 expansion as *documented without a recorded authorization decision*.

**What approval would explicitly NOT permit.** Describing 4 → 13 as an approved
exception or an accepted waiver; retroactively declaring R7-A0.03 §9 satisfied;
rewriting R7-A0.03, R7-A0.04, or R7-A0.06; authorizing any operation.

**Dependencies / unresolved conditions.** Depends on D-A for the container it
refers to; the "appropriate security review" wording needs an owner-agreed
definition of who performs it (the independent review already appointed for D-07
is a candidate, but that appointment is not this decision).

**Owner decision status:** **PENDING OWNER DECISION.**

---

### 3.6 D-F — Browser transport boundary

**Decision identifier:** D-F.

**Original question (Q-6).** Does the browser transport need the Local API's
authentication, or does loopback confinement remain the model?

**Proposed resolution (R7-A0.07).** Keep loopback confinement for **public**
operations only, labelled explicitly "not authentication"; do not reuse Local API
tokens in browser requests; require caller authentication before any owner-scoped
operation.

**Evidence and the four-layer distinction the brief requires:**

| Layer | Question | Present in the bridge? |
| --- | --- | --- |
| **Loopback transport restriction** | where may a request come from? | yes — loopback bind, `Host` check, no forwarded headers (`core/desktop_ui.py:573-588`) |
| **Actual caller authentication** | who is calling? | **no** |
| **Application authorization** | may this caller perform this operation? | a static allowlist, not per-caller (`ui/src/lib/runtime/approved.ts:13-27`) |
| **Owner authorization** | whose data may be read? | **no** — D-07 |

**Confirmed:** `Host`/`Origin` validation, payload limits, same-origin checks, and
`credentials: 'omit'` are **not** caller authentication. `Host` and `Origin` are
client-supplied headers, and `_same_origin()` (`core/desktop_ui.py:589-600`)
deliberately allows a **missing** `Origin` for a local command-line probe; the
4 KB cap bounds size, not authority; `credentials: 'omit'`
(`ui/src/lib/backend/desktop-call.ts:176`) is a promise made by the client that
could simply not make it. Loopback identifies a machine interface, not a user —
on Windows another local user's process can reach the port unless the platform
restricts it (`U-12`, `B-02`/`B-03`/`B-19` remain unproduced evidence).

**Rejected by evidence:** reusing the Local API bearer token in a browser request.
DA-03 constraint 12 forbids exposing the privileged Gateway token to React or
browser-side code; DA-04 requires Tauri to hold tokens outside React; `U-07`
states a bearer secret is insufficient long-term.

**Architectural consequences.** Approval fixes the model in words, which is what
lets a later reviewer see that the public set rests on confinement *by decision*
rather than by accident. It changes no code and enables no operation.

**Privacy and security implications.** The honest consequence is uncomfortable and
must be recorded: for the public set, **any local process can call the routes**,
and the model accepts that because the data is public application metadata. The
moment an operation carries owner data, this model is insufficient — which is why
condition (iii) of D-F is absolute.

**What approval would permit.** Stating the confinement model in `DA-11`; keeping
the eleven public operations reachable; documenting that caller authentication is
a prerequisite for anything owner-scoped.

**What approval would explicitly NOT permit.** Enabling the Local API; provisioning,
inspecting, printing, or transmitting a token; presenting confinement as
authentication or as security acceptance; any owner-scoped operation; any Windows
claim (ACL, account, service, Named Pipe, or per-user loopback isolation).

**Dependencies / unresolved conditions.** Depends on D-A (the wording lives in
`DA-11`). Windows evidence is required before any statement stronger than
"unverified". Caller authentication depends on D-07 plus `U-07`/`U-08`/`U-09` and
is not authorized by any decision in this record.

**Owner decision status:** **PENDING OWNER DECISION.**

---

## 4. Evidence and rationale

### 4.1 What this record does not re-derive

R7-A0.06 established the inventory and the classification; R7-A0.07 established
the proposal and the six questions. This record does not re-litigate either. It
adds exactly three things: the **register check**, the **decision structure**, and
the **recording procedure**.

### 4.2 Proposal versus runtime, kept apart

| | Operations | Status |
| --- | --- | --- |
| **Proposed set** (R7-A0.07, not authorized) | 11 metadata candidates + `characters.catalog` (via D-D) | proposal |
| **Runtime today** (unchanged) | all **13** routes registered and exposed | `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED` |
| **Withheld by contract** (unchanged) | 13 owner-scoped / identity / Local API operations | withheld |

A reader must not conclude from D-B's existence that eleven operations are
authorized. Until D-A and D-B are `APPROVED` **and** recorded in the register, the
runtime state is exactly what R7-A0.06 measured.

### 4.3 Evidence table

| Claim | Evidence |
| --- | --- |
| `DA-11` is unallocated | repository-wide grep: 9 hits, all in R7-A0.07 / `AGENTS.md`; 0 in the register |
| An identifier is allocated by approval | DA-10 provenance: *"explicitly approved Option B, allocating the new identifier DA-10"* |
| The register's format | `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` §2F (DA-10) and §7 (status line) |
| Blank means no decision | `R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md`: *"Complete only the decisions you intend. Blank means no decision. This template is not pre-approved."* |
| No date is invented | DA-10: *"Approval date not specified; no approval date invented."* |
| The 11 read no owner/record/token/path | R7-A0.06 §3; `api/desktop_workspaces.py:283-574` |
| `characters.catalog` discloses a private owner | `api/desktop_workspaces.py:341-367`; `core.learning_isolation.is_private` |
| `private_owner_excluded` already exists | `api/desktop_workspaces.py:415`, `:391` |
| `knowledge.search` cannot filter by source | `core/knowledge_index.py:106-115` |
| User imports enter the shared corpus | `gui/import_center.py:215`; `ingest/pipeline.py:74,438` |
| Transport controls are not authentication | `core/desktop_ui.py:573-600`; `ui/src/lib/backend/desktop-call.ts:176` |

---

## 5. Authorization and privacy implications

### 5.1 What is approved today, and what approval would add

- **Approved today: D-C and D-D.** `knowledge.search` is `NOT AUTHORIZED —
  EXCLUDED` (D-C); D-D is a **privacy policy** on the metadata fields and authorizes
  no operation by itself.
- If D-A and D-B are approved as proposed, eleven operations become **authorized at
  L1 design**; `characters.catalog` needs **both** D-D (which constrains what it may
  publish) **and** D-B (which authorizes it at all) — D-D is now approved
  (R7-A0.12), but the operation stays **NOT AUTHORIZED** while D-B is pending, as
  the owner stated in the decision itself; and `knowledge.search` stays outside the
  set — D-C already settles that.
- A **prospective gate** governs every future addition.
- The confinement model is **recorded as confinement**, not as authentication.
- **No runtime change of any kind** follows automatically. Every code change still
  needs its own L2 record, and nothing owner-scoped moves without D-07.

### 5.2 If the remaining five are deferred or rejected

- The runtime state does not change (thirteen exposed, all unclassified); D-C's
  exclusion is a governance decision, and it too changes no runtime behaviour.
- UI development on the surface continues to rest on an unauthorized basis, which
  is the status quo R7-A0.06 measured.
- Nothing breaks; nothing is enabled.

### 5.3 Privacy implications, stated plainly

| Disclosure | Kept | Removed (D-D **approved** — R7-A0.12) |
| --- | --- | --- |
| A private owner exists (catalog row `scope`) | — | yes (the machine-readable classification) |
| A private owner exists (**inferable from the catalog's own content**) | **yes — accepted by the owner** | — |
| A private owner exists (count) | — | yes (`private_owners`) |
| Shareable owner count | — | yes (`shareable_owners` — the subtraction's other operand) |
| Store existence / schema vintage | yes | — |
| Document text from user imports | **withheld** (D-C) | — |
| Any private record, corpus, path, or token | **never** | — |

### 5.4 What remains unchanged regardless of these decisions

D-07 `DESIGN PROPOSED — ACCEPTANCE PENDING`; Local API disabled and unauthorized;
no token provisioned, inspected, or transmitted; `U-14`'s DENY on Natasha; the
thirteen withheld operations; `data/romance/romance.db` untouched; no Windows
configuration change.

---

## 6. Dependency matrix

| Decision | Independent? | Depends on | Additional evidence needed | Blocked by D-07? | Documentation-only? | Needs separate L2? |
| --- | --- | --- | --- | --- | --- | --- |
| **D-A** | **yes** (first) | — | none | no | yes | no |
| **D-B** | no | **D-A**; D-D for `characters.catalog` | none | no (for the 11) | the authorization is documentation; the set is design-level | **yes** for any code change |
| **D-C** | **yes** | — | allowed public source tags, named in a future decision | no for a public-only filter; **yes** for any owner-corpus variant | yes | **yes** before any filter code |
| **D-D** | **yes** | — (decided: the shareable count goes with the private one, R7-A0.12) | UI copy review | no | yes | **yes** for the output change |
| **D-E** | no | **D-A** (the container it refers to) | owner-agreed definition of "appropriate security review" | no | yes | no |
| **D-F** | no | **D-A** (the wording lives in `DA-11`) | Windows evidence for any claim beyond "unverified" | no for the public set; **yes** for caller authentication | yes | no |

**No circular dependencies.** The graph is a tree: `D-A → {D-B, D-E, D-F}`,
`D-B → D-D` (for one operation only), and `D-C` and `D-D` are independently
decidable. `D-C`'s L2 and `D-B`'s L2 are independent of each other.

### 6.1 Categorisation the brief asked for

| Category | Decisions |
| --- | --- |
| Can be made independently | **D-A**, **D-C**, **D-D** |
| Depends on another owner decision | **D-B** (D-A, D-D), **D-E** (D-A), **D-F** (D-A) |
| Requires additional evidence | **D-C** (allowed source tags), **D-D** (copy review), **D-E** (review definition), **D-F** (Windows evidence) |
| Remains blocked by D-07 | nothing in this record *in full*; the **owner-scoped** parts of D-C and D-F are blocked |
| Authorizes documentation only | **D-A**, **D-E**, **D-F**, and the *authorization* half of D-B/D-C/D-D |
| Would require a separate implementation authorization | every code change: the `knowledge.search` filter, the metadata output change, and any route or allowlist edit |

---

## 7. Owner decision recording procedure

This is the procedure a later phase follows **after** the owner supplies wording.
It is recorded here so the act of approving cannot drift from the project's own
conventions.

1. **The owner states the decision**, in their own words, per decision ID
   (D-A … D-F). Partial decisions are allowed; an unstated decision stays
   `PENDING OWNER DECISION`.
2. **The wording is recorded verbatim** — applied for D-C in §0, and the DA-03
   precedent
   («أوافق على DA-03 بصيغته الحالية، وأسمح بدمجه وثائقيًا في المشروع.») is the
   standard. No paraphrase replaces the owner's words.
3. **The status changes only to one of** `APPROVED`, `REJECTED`, `DEFERRED`,
   `PENDING OWNER DECISION`. There is no other state and no implicit approval.
4. **For D-A only:** re-run the `DA-11` check immediately before allocation
   (§2.3). If `DA-11` is still free, allocate it; if not, use the next free
   identifier and **report the conflict** rather than renumbering silently.
5. **Write the register section** in the `## 2I.` format of §2.4, update §7's
   status line, and add the `docs/architecture/README.md` entry — in the same
   commit as the recorded decision.
6. **Date and identity:** record a date only if the owner supplies one; otherwise
   write *"Approval date not specified; no approval date invented"* (DA-10's
   precedent). Never attribute a name, signature, or identity the owner did not
   supply.
7. **Separate the levels:** an L1 approval is never an L2. Any code change needs
   its own L2 record naming scope, files, tests, rollback, and Git permission
   (`R6_A0_17` §3).
8. **Never rewrite history:** R7-A0.03, R7-A0.04, R7-A0.06, and R7-A0.07 keep
   their findings and statuses. A later approval is *appended*, not backdated
   into them.
9. **Re-run the check that the runtime did not change** when the decision is
   recorded: thirteen routes, thirteen allowlisted operations, no owner resolver,
   Local API still disabled.

---

## 8. Explicit non-authorization statement

- This document **records two approvals — D-C** (§0) **and D-D** (§0.3), verbatim,
  at L1 — and nothing else. **D-A, D-B, D-E, and D-F remain `PENDING OWNER
  DECISION`.** No signature, date, or identity was invented, and no wording was
  invented for the four that remain open.
- **D-C authorizes no implementation.** It records that `knowledge.search` is
  `NOT AUTHORIZED — EXCLUDED FROM BROWSER BRIDGE AUTHORIZED OPERATIONS`; it does
  not authorize source filtering, content exclusion, caller authentication,
  source-level authorization, memory-owner authorization, or any route, allowlist,
  authentication, authorization, or UI change.
- **D-D authorizes no implementation either.** It records a privacy policy for the
  metadata fields (§0.3): the counts and the classification are to be **removed when
  the operations are authorized**, not now, and `characters.catalog` stays
  **NOT AUTHORIZED** until D-B.
- It does **not** authorize runtime implementation of anything: not the
  `knowledge.search` filter, not a metadata output change, not a route or
  allowlist edit, not authentication, not a resolver.
- It does **not** reclassify the thirteen operations. They remain
  `IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`, with `knowledge.search`
  conflicting with DA-03's source-authorization restriction.
- It does **not** accept, advance, or reinterpret D-07.
- It does **not** perform or claim security verification, Windows validation, or
  independent review.
- It does **not** enable, disable, add, remove, or re-route any operation, and it
  changes no authentication or authorization behaviour.
- It does **not** activate the Local API, and it did not inspect, provision, print,
  or transmit any token.
- It did **not** change Windows users, groups, ACLs, services, or Named Pipes.
- It did **not** read or modify `data/romance/romance.db`, any private record, any
  database, schema, migration, or backup, and it executed no search against user
  content.
- It does **not** authorize Tauri IPC and does not bypass D-07.

---

## 9. Next-step recommendations

| # | Step | Owner input needed | Code change | Gate |
| --- | --- | --- | --- | --- |
| 1 | Supply wording for **D-A** (and with it, allocate the identifier) | yes | none | D-A |
| 2 | Supply wording for **D-B** (eleven operations) | yes | none | D-A |
| 3 | ~~Supply wording for **D-C**~~ — **`APPROVED`** in R7-A0.09 (§0) | done | none | closed |
| 4 | Supply wording for **D-D**, including the `shareable_owners` question | yes | later, under L2 | independent |
| 5 | Supply wording for **D-E** (the prospective gate) | yes | none | D-A |
| 6 | Supply wording for **D-F** (the confinement model) | yes | none | D-A |
| 7 | **When D-A is approved:** allocate the identifier and record `DA-11` in the register (`2I` + §7 + index). D-C alone needs no register entry (different namespace) | — | none | D-A |
| 8 | **Enforce D-C** with an L2 record: withdraw `knowledge.search` from the runtime allowlist and stop the interface using it (the *filter* is **not** approved by D-C and needs its own decision) | — | yes | D-C + L2 |
| 9 | Separately, and only under the later decisions: an L2 record for the metadata output change (D-D) | — | yes | D-D |
| 10 | D-07 remains a separate track: independent review appointed but not performed; acceptance pending | yes | none | D-07 |

**Recommended immediate action:** **D-D** — it is independent of D-A, needs no
design work, and it is the remaining privacy question on an operation the UI
already displays. **D-C is closed:** it needs no design work, no dependency, and
no code, and it has already removed the only content-bearing operation from the
question of what may be built on next.

---

## Appendix A — Status summary

| Decision | Status | Blocks | Blocked by |
| --- | --- | --- | --- |
| D-A | `PENDING OWNER DECISION` | D-B, D-E, D-F | — |
| D-B | `PENDING OWNER DECISION` | UI work on the 11 | D-A (and D-D for the 12th) |
| D-C | **`APPROVED`** (§0) — L1 governance only | any new search workflow (excluded) | — |
| D-D | **`APPROVED`** (§0.3) — L1 privacy policy only | `characters.catalog` (with D-B) | — |
| D-E | `PENDING OWNER DECISION` | future operation additions | D-A |
| D-F | `PENDING OWNER DECISION` | the confinement wording | D-A |

**Recorded approvals: 2 of 6 (D-C, D-D). Runtime changes: 0.**

## Appendix B — Files inspected

`docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md`,
`docs/architecture/R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md`,
`docs/architecture/R7_A0_06_BROWSER_BRIDGE_OPERATION_CONTRACT_RECONCILIATION.md`,
`docs/architecture/R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md`,
`docs/architecture/PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`,
`docs/architecture/PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`,
`docs/architecture/PHASE_3M_16F_D07_DECISION_RECORD.md`,
`api/desktop_workspaces.py`, `api/desktop_routes.py`, `core/desktop_ui.py`,
`core/knowledge_index.py`, `gui/import_center.py`, `ingest/pipeline.py`,
`ui/src/lib/runtime/approved.ts`, `ui/src/lib/backend/desktop-call.ts`,
`AGENTS.md`.
