# D-07 — Owner Certification of the Independent Reviewer Appointment

**Document type:** Owner governance certification (documentation only)
**Classification:** Internal — security architecture governance
**Recorded:** 2026-12-29 · **Baseline:** `main` @ `ae8109f`
**Recorded at:** the project owner's explicit instruction

```
INDEPENDENT REVIEWER APPOINTMENT: CLOSED — OWNER-CERTIFIED
INDEPENDENT REVIEW: PERFORMED — VERDICT `INSUFFICIENT EVIDENCE`
FINDINGS (F-1 … F-8): OPEN — NONE RESOLVED
WINDOWS EVIDENCE: COMPLETED WITH LIMITATIONS — NOT PASSED, NOT SECURITY VERIFIED
D-07: DESIGN PROPOSED — ACCEPTANCE PENDING
RUNTIME IMPLEMENTATION: NOT AUTHORIZED
```

> **Two acts, two authors, never merged.** The certification in §2 is the **project owner's**
> governance act and is attributable only to the owner. The reviewer's declaration and
> signature (§3) are the **reviewer's** and are left unmade here. This document records the
> first and deliberately does **not** supply the second.

---

## 1. Purpose and scope

This addendum records that the project owner personally verified the appointment of the human
independent reviewer and accepted it, and that the **independent reviewer appointment
requirement is therefore closed**.

It is a governance record. It changes no architecture, no contract, no test result, and no
evidence status, and it authorizes no implementation.

It supplements — and does not replace — the documents that define the appointment and the
review:

| Document | Role |
| --- | --- |
| [`D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md`](D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md) | the appointment criteria the owner verified against (§3, §8, §9) |
| [`D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`](D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md) | the Windows evidence and findings F-1…F-3 |
| [`PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`](PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md) | the four-gate separation and the design-only approval |
| [`../../D-07_OWNER_EDITION_ADAPTATION_REVIEW.md`](../../D-07_OWNER_EDITION_ADAPTATION_REVIEW.md) | the adaptation review and the W/T matrices |
| [`../../D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`](../../D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md) | the review request handed to the reviewer |

## 2. Owner certification (the owner's statement)

The following is the project owner's certification, recorded here at the owner's instruction.
No element beyond what the owner directed was added; nothing in it is attributed to the
reviewer.

> **I, the project owner of Fayd Al-Ruh, certify that — before accepting this appointment — I
> personally verified:**
>
> **(a)** the **identity** of the human independent reviewer;
> **(b)** the reviewer's **qualifications** for Windows security, authorization, identity
> boundaries, and memory isolation, as the appointment package requires;
> **(c)** the reviewer's stated **methodology**, and its compliance with
> `D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md` — the six review areas, the
> evidence acceptance criteria and quality levels, the execution boundaries, and the six
> required deliverables;
> **(d)** the reviewer's **independence** from the authorship of the D-07 design, its
> contracts, and its governance decisions, including that the reviewer is not an AI agent or
> a session of one;
> **(e)** the reviewer's **conflict-of-interest disclosures**.
>
> **On that basis I accept the reviewer's appointment, and I record the independent reviewer
> appointment requirement as CLOSED.**
>
> **This certification is a governance act only.** It does **not** alter the assessment's
> technical conclusion — **`INSUFFICIENT EVIDENCE`** — does **not** resolve findings
> **F-1 through F-8**, does **not** grant D-07 final technical acceptance, and does **not**
> authorize runtime implementation, Local API activation, any change to Natasha data access,
> or any Windows ACL change.

**Attribution:** project owner · **Date recorded:** 2026-12-29 · **Scope:** appointment
requirement only.

## 3. Reviewer attribution fields — deliberately unfilled

The appointment package (§3.1) requires a reviewer identity and independence declaration. Those
fields belong to the reviewer and were **not supplied in this record**. They are listed here so
the gap is visible rather than silently filled.

| Field | Value in this record |
| --- | --- |
| Reviewer name | **`NOT SUPPLIED — NOT RECORDED HERE`** |
| Professional capacity / affiliation | **`NOT SUPPLIED — NOT RECORDED HERE`** |
| Declaration reference (the reviewer's signed independence declaration) | **`NOT SUPPLIED — NOT RECORDED HERE`** |
| Reviewer signature | **`NOT SUPPLIED — NOT RECORDED HERE`** |
| Reviewer date | **`NOT SUPPLIED — NOT RECORDED HERE`** |

**Nothing in the five rows above was invented, inferred, or filled with a placeholder that
reads as a person.** The owner's verification of identity and qualification (§2(a)–(b)) is the
owner's own act and does not, by itself, put the reviewer's name or signature into the
repository.

> Where the reviewer's declaration and signature are filed is a **separate act by the
> reviewer**, and the fields above stay `NOT SUPPLIED` until that act is recorded. An owner
> certification and a reviewer declaration are two documents with two signatories; one cannot
> stand in for the other.

## 4. What is separated (and what each act can and cannot close)

| | Owner certification (this record, §2) | Reviewer declaration (not in this record, §3) |
| --- | --- | --- |
| Author | the project owner | the reviewer |
| Signature | the owner's, by this instruction | **absent here** |
| Closes | the **appointment requirement** | nothing by itself — it evidences independence |
| Cannot do | make the review's verdict, resolve a finding, accept D-07 | close the appointment, or accept D-07 |
| Attributable as | owner governance | reviewer independence |

A reader must never cite the owner's certification as the reviewer's declaration, and must
never cite either as D-07 acceptance.

## 5. The assessment's technical conclusion is preserved

The independent assessment's conclusion is recorded, unchanged, as **`INSUFFICIENT EVIDENCE`**
— one of the three outcomes the appointment package permits (§8, Deliverable F).

| Item | Value |
| --- | --- |
| Verdict | **`INSUFFICIENT EVIDENCE`** |
| Meaning in the package's own vocabulary | the reviewer could not reasonably establish the required security properties from the available evidence |
| Effect on D-07 | **none** — `DESIGN PROPOSED — ACCEPTANCE PENDING` |
| Effect on gate 2 | the review was **performed**, and it did **not** find the design sound — the gate is **not passed** |
| Effect on implementation | **none** — still not authorized |

**Provenance of this verdict, stated honestly.** The verdict is recorded here **on the project
owner's authority**. The assessment document that produced it is **not filed in this
repository**, so this record asserts *the verdict and its governance effect* and does **not**
claim to contain the assessor's reasoning, its matrices, or its signatures. Filing the
assessment is a separate action; until it is filed, a reader has the verdict, not the evidence
behind it.

## 6. Findings — none resolved

| ID | What is documented in this repository | Status |
| --- | --- | --- |
| **F-1** | inherited `CodexSandboxUsers` read/execute on `data/…` (holds `data/local_api` and the characters' private stores) | **OPEN — REMEDIATION REQUIRED** |
| **F-2** | `gui/kb_manager.py` default owner selection — routing, not authorization; a reviewer question | **OPEN** |
| **F-3** | `core/trusted_identity.py` / `core/memory_reference_validation.py` are not the D-07 owner mapping | **OPEN** (a standing warning, not closed by any act) |
| **F-4 … F-8** | **referenced by the owner's instruction; not defined in this repository** | **OPEN** |

**On F-4 … F-8:** this record asserts **no content** for them. What each one is belongs to the
assessment, which is not filed here. Recording an identifier to keep it open is not the same as
describing it, and this document deliberately does not describe them.

**No finding in this table is marked resolved, mitigated, accepted, or closed** — not by the
certification, not by the verdict, and not by this filing.

## 7. Status after this record

```
INDEPENDENT REVIEWER APPOINTMENT: CLOSED — OWNER-CERTIFIED
INDEPENDENT REVIEW: PERFORMED — `INSUFFICIENT EVIDENCE`
FINDINGS F-1 … F-8: OPEN — NONE RESOLVED
WINDOWS EVIDENCE: COMPLETED WITH LIMITATIONS — NOT PASSED, NOT SECURITY VERIFIED
D-07: DESIGN PROPOSED — ACCEPTANCE PENDING
RUNTIME IMPLEMENTATION: NOT AUTHORIZED
```

| Gate | Before | After |
| --- | --- | --- |
| 1. Owner Edition governance approval | `APPROVED — DESIGN ONLY` | unchanged |
| Reviewer appointment requirement | `PENDING — REVIEWER NOT APPOINTED` | **`CLOSED — OWNER-CERTIFIED`** |
| 2. Independent technical review | `NOT PERFORMED` | **`PERFORMED — INSUFFICIENT EVIDENCE`** (not passed) |
| 3. Windows security evidence | `PARTIAL / NOT PASSED` | unchanged |
| 4. Final D-07 acceptance | `DESIGN PROPOSED — ACCEPTANCE PENDING` | **unchanged** |

Progression: `ADAPTATION PROPOSED` → `PROPOSALS RECORDED` → `DECISIONS APPROVED` →
**`INDEPENDENT REVIEW PERFORMED — INSUFFICIENT EVIDENCE`**.

## 8. Not authorized by this record

This record does not authorize, and must not be cited to justify, any of the following:

- runtime implementation of `ProfileOwnerScope`, an owner resolver, or owner-mapping storage;
- Local API activation, token generation, or token inspection;
- any change to Windows ACLs, inherited permissions, accounts, services, or Named Pipes;
- any change to Natasha's data access, storage, or privacy boundary;
- any database, schema, or data migration;
- any reclassification of W-02/W-03 (`NOT TESTABLE` while the token file does not exist) or of
  W-01 (`PARTIALLY VERIFIED — WINDOWS, INITIAL`);
- any statement that F-1 … F-8 are resolved;
- any statement that D-07 is accepted.

## 9. Change control

An amendment to this certification requires a new dated record; this one is not edited in
place. The appointment package, the evidence record, the approval record, and the review
package keep their own text; their **status references** are updated to point at this record,
and their original wording is preserved.
