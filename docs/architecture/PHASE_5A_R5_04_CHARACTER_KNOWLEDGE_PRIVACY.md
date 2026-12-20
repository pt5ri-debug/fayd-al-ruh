# Phase 5A-R5-04 — Natasha Character Knowledge Privacy

**Status:** PASS. Natasha's character-specific knowledge corpus now follows the
same private-owner boundary as her memory and learning stores.

## 1. Decision

The existing policy (`PRIVATE_OWNERS = {"natasha"}`, `SHAREABLE_OWNERS`, D01-D18)
was not changed. Natasha's corpus is treated as private by applying the existing
policy, not by inventing a new owner matrix.

## 2. Enforcement

| File | Symbol | Line | Behavior |
|---|---|---:|---|
| `core/character_knowledge.py` | `character_knowledge_dir` | 143 | Resolves the owner, requires the private capability, and only then returns a path. |
| `core/character_knowledge.py` | `CharacterKnowledge.__init__` | 174 | Requires capability, resolves the explicit `reader`, and calls `assert_read` before path resolution. |
| `gui/kb_manager.py` | `KnowledgeBaseManagerService.__init__` | 151 | Accepts an explicit `TrustedActor`; `_authority_for` returns it only for the matching owner. |
| `gui/kb_manager.py` | `character_dir` / `knowledge` | 214/473 | Pass the capability to the guarded resolver; an unauthorized Natasha operation fails before a directory is created. |
| `gui/character_manager.py` | `knowledge_stats` | 478 | Passes the service's authority. |
| `ai/characters.py` | `_build_knowledge` | 265 | Passes the mouth's authority and reader; a denied reader leaves no knowledge block. |
| `cli/characters.py` | `_cmd_knowledge` | 150 | Passes the trusted issuer's capability. |
| `cli/kb_manager.py` | `_service` | 119 | Passes the trusted issuer's capability. |
| `ml/llm/corpus.py` | `_permitted_corpus_keys` | 205 | Excludes a private owner from training corpora. |

## 3. Mandatory tests

`tests/test_security_phase5a_r5.py`:

- `test_natasha_knowledge_requires_a_capability_and_creates_no_path`
- `test_public_character_knowledge_is_unchanged`
- `test_character_training_corpus_excludes_natasha`
- `test_natasha_knowledge_rejects_a_wrong_owner_capability_and_other_persona`
- `test_natasha_knowledge_is_not_copied_into_a_unified_backup`

`tests/test_character_knowledge.py` and `tests/test_kb_manager.py` retain the
positive public-owner and authorized-Natasha paths.

## 4. Result

- Main actor cannot open Natasha knowledge.
- Another persona cannot open it.
- Missing/wrong capability is rejected before a path exists.
- Authorized Natasha self-access works through the trusted boundary.
- Training excludes Natasha.
- The unified backup does not copy the knowledge corpus.
- Public character corpora are unchanged.
