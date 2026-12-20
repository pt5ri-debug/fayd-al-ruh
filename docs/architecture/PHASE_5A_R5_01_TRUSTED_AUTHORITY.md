# Phase 5A-R5-01 — Trusted Authority and Capability Security

**Branch:** `phase-5a-security-remediation`
**Checkpoint HEAD:** `96bef6e17487bd479b6a245a812e6d786b461ba1`
**Status:** PASS for the supported threat model; hostile in-process Python is an
explicit, documented limitation.

## 1. Threat-model decision

The supported boundary is **untrusted clients and untrusted input**: an HTTP
client, a request body/header/query, a CLI argument, a GUI field, or a file
parsed by the project. The authenticated local API is the process boundary the
project exposes.

**Hostile Python code already running inside this interpreter is outside the
supported boundary.** Such code can read `data/` directly, import module
internals, or call any in-process function. No Python naming convention
(underscores, private modules, `__all__`, hidden references) is claimed as a
security boundary. A guarantee against hostile in-process code requires an
OS-enforced process/container boundary or a separate authority process; that is
not implemented in this task and is recorded as residual risk.

## 2. Capability model

`core/trusted_identity.py`

| Symbol | Line | Behavior |
|---|---:|---|
| `TrustedActor` | 35 | Immutable actor + capability; an arbitrary caller-created value is rejected by verification. |
| `TrustedAuthority` | 50 | Holds a random 32-byte HMAC secret and a random issuer id. |
| `TrustedIssuer` | 84 | Explicit minting handle bound to the process-local authority. |
| `_DEFAULT_AUTHORITY` | 100 | The one authority `verify_trusted_actor` accepts. |
| `_TRUSTED_ISSUER` | 111 | The one issuer accepted for a private-owner mint. |
| `trusted_issuer()` | 114 | Returns the process-local issuer to trusted entry points. |
| `issue_trusted_actor()` | 119 | Refuses a private actor unless given `_TRUSTED_ISSUER`; public owners remain compatible. |
| `verify_trusted_actor()` | 140 | HMAC verification against the process-local authority. |
| `require_private_authority()` | 146 | Fails closed for Natasha, checks the actor matches the owner. |

Controls:

1. A caller-created `TrustedActor` with a guessed/forged capability is rejected.
2. A caller-created `TrustedAuthority` issues capabilities that the process-local
   verifier rejects.
3. A caller-created `TrustedIssuer` is not the process-local issuer and is
   rejected for a private owner.
4. `issue_trusted_actor("natasha")` raises `TrustedIdentityError`; an owner
   string alone is not authentication.
5. A capability is bound to one actor by the HMAC input and by
   `require_private_authority`'s actor comparison.
6. No serialization/reconstruction path exists: the capability is an opaque HMAC
   value, and a reconstructed value is rejected unless it matches the secret.
7. Public owners keep the old behavior and need no capability.

## 3. Complete minting call graph

`issue_trusted_actor(..., issuer=trusted_issuer())` call sites:

| File | Line | Entry point |
|---|---:|---|
| `api/server.py` | 186 | Local API, after configuration/token binding |
| `gui/character_manager.py` | 162 | Characters window/service |
| `gui/character_evaluation.py` | 500, 516, 660, 675 | Character evaluation |
| `ai/characters.py` | 165 | Character mouth wrapper |
| `cli/characters.py` | 159 | Characters CLI |
| `cli/kb_manager.py` | 122 | Knowledge Base Manager CLI |
| `core/character_seeding.py` | 474, 537, 584 | Character seeding |
| `core/agents/system.py` | 153, 161 | Agent system memory/learning |
| `core/agents/learning_scope.py` | 117 | Agent learning scope |
| `core/character_identity_gate.py` | 258, 299, 319 | Held-out gate |
| `core/character_isolation_gate.py` | 140 | Held-out gate |
| `core/character_memory_gate.py` | 125, 164 | Held-out gate |
| `core/character_knowledge_gate.py` | 94 | Held-out gate |
| `core/learning_gate.py` | 350, 361 | Held-out gate |
| `core/memory_gate.py` | 258 | Held-out gate |

Every production mint is now a trusted local entry point or a test/gate; none
takes a raw user-supplied owner string as the only argument.

## 4. Guard call graph (private-owner fail-closed)

`require_private_authority` is called before path resolution or store opening in:

- `core/long_term_memory.py:187`
- `core/memory_db.py:159`
- `core/memory_management.py:541,564`
- `core/memory_api.py:119,228,246,300,328,409`
- `core/learning_store.py:160`
- `core/character_learning.py:490`
- `core/character_learning_store.py:156`
- `core/character_knowledge.py:155,183`
- `core/agents/memory_access.py:70`
- `core/memory_backup.py:364`

## 5. Mandatory tests

`tests/test_security_phase5a_r5.py`:

- `test_private_capability_requires_the_trusted_issuer`
- `test_capability_is_bound_to_its_actor`
- `test_public_owner_behavior_is_unchanged`
- `test_memory_session_requires_a_private_capability`

`tests/test_security_phase5a_r4.py` and the owner-isolation suites add the
registry, constructor, and cross-owner cases.

## 6. Acceptance

**PASS for the supported threat model.** The private-owner capability is
demonstrably required and actor-bound. **Residual:** hostile in-process Python
can still call the trusted issuer or read files; closing that requires a process
boundary. This document does **not** claim that limitation is closed.
