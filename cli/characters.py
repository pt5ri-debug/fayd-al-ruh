"""The Characters CLI: the headless twin of the Characters window.

It drives the *same* :class:`gui.character_manager.CharacterManagerService` the
window drives, so the CLI and the window share one set of characters, one applied
configuration, one learning store per character, and one knowledge-sharing gate --
no logic is reimplemented here.

Commands:

* ``list`` -- the seven characters and the project's own model, with their state;
* ``show <character>`` -- the full configuration, section by section;
* ``set <character> --section ...`` -- apply an edited section (validated, with
  rollback, exactly like the window's APPLY);
* ``reset <character>`` -- back to the shipped default;
* ``stats <character>`` / ``records <character>`` / ``search <character> <q>`` --
  the character's own learning store;
* ``verify`` / ``reject`` -- supervised verification of a record;
* ``export <character>`` -- back the records up to a JSON file;
* ``reset-learning <character> --confirm`` -- forget a character's records;
* ``share <character>|--all`` -- the main model learning from the permitted
  characters (Natasha is refused in the backend);
* ``main`` -- what the main model has learned into its own store;
* ``audit`` -- the learning audit, including refused accesses;
* ``shareable`` -- which characters may be shared and which may not, and why.

Exit codes: ``0`` success, ``2`` invalid arguments, ``3`` the character or record
is unknown, ``4`` a gate refused the operation, ``5`` an unexpected failure.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import replace

from core.character_config import (
    CharacterConfig,
    ConfigError,
    GeneralConfig,
    KnowledgeConfig,
    LearningSettings,
    ModelConfig,
    PersonalityConfig,
    VoiceConfig,
)
from core.learning_isolation import LearningAccessError
from gui.character_manager import CharacterManagerService


def _service() -> CharacterManagerService:
    return CharacterManagerService()


def _fail(message: str, code: int = 2) -> int:
    print(message)
    return code


def _trusted_owner(*, required: bool = False) -> str:
    """Return no acting owner from the CLI's process environment.

    An environment variable or command-line flag is caller-controlled and cannot
    prove an identity. A mutating character-memory operation therefore fails
    closed unless the caller reaches the authenticated local API. Read-only
    commands use the main model's policy-checked view.
    """
    from core.learning_isolation import LearningAccessError

    if required:
        raise LearningAccessError(
            "This operation needs an authenticated acting owner. Run it through "
            "the authenticated local API; an environment variable or CLI flag is "
            "not an identity."
        )
    return ""


# ------------------------------------------------------------------ commands


def _cmd_list(args: argparse.Namespace) -> int:
    service = _service()
    if args.json:
        rows = [
            {
                "key": row.key,
                "name": row.name,
                "role": row.role,
                "active": row.active,
                "private": row.private,
                "records": row.records,
            }
            for row in service.summaries()
        ]
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print(service.status())
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    service = _service()
    try:
        text = service.describe_config(args.character)
    except LearningAccessError as error:
        return _fail(str(error), 3)
    if args.json:
        print(
            json.dumps(
                service.config(args.character).to_primitive(), ensure_ascii=False, indent=2
            )
        )
        return 0
    print(text)
    return 0


def _cmd_set(args: argparse.Namespace) -> int:
    """Apply an edited section (the CLI's APPLY)."""
    service = _service()
    try:
        config = service.config(args.character)
    except LearningAccessError as error:
        return _fail(str(error), 3)
    try:
        updated = _edit_section(config, args)
    except ConfigError as error:
        return _fail(f"Not applied: {error}", 4)
    result = service.apply(updated)
    print(result.describe())
    if result.error is not None:
        return 4
    return 0 if result.ok else 4


def _cmd_reset(args: argparse.Namespace) -> int:
    service = _service()
    try:
        config = service.reset(args.character)
    except LearningAccessError as error:
        return _fail(str(error), 3)
    print(f"{args.character} is back to the shipped default ({config.general.name}).")
    return 0


def _cmd_knowledge(args: argparse.Namespace) -> int:
    """Show or query a character's own knowledge corpus (read-only, offline)."""
    from core.character_knowledge import CharacterKnowledge
    from core.learning_isolation import LearningAccessError, owner_for

    try:
        owner = owner_for(args.character)
        config = _service().config(args.character)
        knowledge = CharacterKnowledge(
            owner,
            reader=owner,
            limit=config.knowledge.limit,
            max_chars=config.knowledge.max_chars,
            passage_chars=config.knowledge.passage_chars,
        )
    except LearningAccessError as error:
        return _fail(str(error), 3)
    if args.query is None:
        stats = knowledge.stats()
        if args.json:
            print(json.dumps(stats, ensure_ascii=False, indent=2))
            return 0
        print(knowledge.describe())
        if stats.get("present"):
            print(f"  dir      : {stats['dir']}")
            print(f"  source   : {stats.get('source') or '(mixed)'}   lang: {stats.get('lang') or '(mixed)'}")
            print(f"  articles : {stats.get('articles')}   indexed: {stats.get('indexed')}")
        print(
            f"  injection: up to {config.knowledge.limit} passages, "
            f"{config.knowledge.max_chars} chars, {config.knowledge.passage_chars}/passage"
        )
        print(f"  training : {'on' if config.effective_training else 'off'}")
        return 0
    hits = knowledge.retrieve(args.query, limit=args.limit)
    if args.json:
        print(json.dumps([hit.__dict__ for hit in hits], ensure_ascii=False, indent=2))
        return 0
    if not hits:
        print(f"No passage in {owner}'s corpus matches {args.query!r}.")
        return 0
    for hit in hits:
        print(f"[{hit.score:.3f}] {hit.title} ({hit.source})")
        print(f"    {' '.join(hit.text.split())[:300]}")
    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    service = _service()
    stats = service.stats(args.character)
    if args.json:
        print(json.dumps(stats.to_primitive(), ensure_ascii=False, indent=2))
        return 0
    print(stats.summary())
    return 0


def _cmd_records(args: argparse.Namespace) -> int:
    service = _service()
    rows = service.records(args.character, limit=args.limit)
    if args.json:
        print(json.dumps([record.to_primitive() for record in rows], ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print(f"{args.character} has no learning records yet.")
        return 0
    for record in rows:
        print(service.describe_record(record))
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    service = _service()
    rows = service.search(args.character, args.query, limit=args.limit)
    if not rows:
        print(f"No records in {args.character} match {args.query!r}.")
        return 0
    for record in rows:
        print(service.describe_record(record))
    return 0


def _cmd_remember(args: argparse.Namespace) -> int:
    service = _service()
    stored = service.remember_fact(args.character, args.fact)
    if not stored:
        print(f"{args.character} already knew that, or the fact was empty.")
        return 0
    print(f"{args.character} will remember: {args.fact.strip()}")
    return 0


def _cmd_facts(args: argparse.Namespace) -> int:
    service = _service()
    facts = service.facts(args.character)
    if args.json:
        print(json.dumps(list(facts), ensure_ascii=False, indent=2))
        return 0
    if not facts:
        print(f"{args.character} has not been told anything to remember yet.")
        return 0
    for fact in facts:
        print(f"- {fact}")
    return 0


def _cmd_forget_facts(args: argparse.Namespace) -> int:
    service = _service()
    if not args.confirm:
        return _fail("Refusing to forget: pass --confirm to confirm the reset.", 4)
    service.forget_facts(args.character, confirm=True)
    print(f"{args.character}'s memory (facts and exchanges) was cleared.")
    return 0


def _cmd_seed(args: argparse.Namespace) -> int:
    """Seed a character (or every character) from the project's own knowledge."""
    service = _service()
    if args.all:
        report = service.seed_all(
            limit=args.limit, conversations=args.conversations, records=args.records
        )
        outcomes = report.outcomes
    else:
        outcomes = (
            service.seed(
                args.character,
                limit=args.limit,
                conversations=args.conversations,
                records=args.records,
            ),
        )
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "key": o.key,
                        "name": o.name,
                        "added": o.added,
                        "already_known": o.already_known,
                        "offered": o.offered,
                        "domain": o.domain,
                    }
                    for o in outcomes
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.all:
        print(report.describe())
    else:
        print(outcomes[0].describe())
    return 0


def _cmd_fill(args: argparse.Namespace) -> int:
    """Show how full each character's memory is (facts, exchanges, ratio)."""
    service = _service()
    # With no character and no --all, report every character -- the same default
    # ``list`` uses -- rather than an empty row for the empty key.
    keys = service.character_keys() if (args.all or not args.character) else (args.character,)
    rows = []
    for key in keys:
        facts, exchanges, ratio = service.memory_fill(key)
        rows.append((key, facts, exchanges, ratio))
    if args.json:
        print(
            json.dumps(
                [
                    {"key": k, "facts": f, "exchanges": e, "fill": r}
                    for k, f, e, r in rows
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    for key, facts, exchanges, ratio in rows:
        print(f"{key}: {facts} fact(s), {exchanges} exchange(s) — {round(ratio * 100)}% full")
    return 0


def _cmd_memory(args: argparse.Namespace) -> int:
    """The unified, read-only view of one character's whole memory."""
    from core.character_memory_view import CharacterMemoryView
    from core.learning_isolation import MAIN_MODEL_OWNER

    try:
        reader = _trusted_owner() or MAIN_MODEL_OWNER
    except LearningAccessError as error:
        return _fail(str(error), 4)
    view = CharacterMemoryView(args.character, reader=reader)
    if args.search:
        hits = view.search(args.search, limit=args.limit)
        if args.json:
            print(json.dumps([h.describe() for h in hits], ensure_ascii=False, indent=2))
            return 0
        if not hits:
            print(f"No memory in {args.character} matches {args.search!r}.")
            return 0
        for hit in hits:
            print(f"  {hit.describe()}")
        return 0
    if args.recall:
        exchanges = view.rank_exchanges(args.recall, limit=args.limit)
        if args.json:
            print(
                json.dumps(
                    [e.to_primitive() for e in exchanges], ensure_ascii=False, indent=2
                )
            )
            return 0
        if not exchanges:
            print(f"Nothing in {args.character}'s memory bears on {args.recall!r}.")
            return 0
        for exchange in exchanges:
            print(f"  {exchange.recall_line()}")
        return 0
    if args.decay:
        ranked = view.fact_decay(rate=args.rate)
        faded = [fact for fact, retention in ranked if retention < args.floor]
        if args.json:
            print(
                json.dumps(
                    {"ranked": [[f, r] for f, r in ranked], "faded": faded},
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        print(f"{args.character}: {len(ranked)} fact(s), {len(faded)} below floor {args.floor}")
        for fact, retention in ranked[: args.limit]:
            print(f"  {retention:.4f}  {fact}")
        return 0
    if args.json:
        stats = view.stats()
        print(json.dumps(stats.__dict__, ensure_ascii=False, indent=2, default=str))
        return 0
    print(view.describe())
    return 0


def _cmd_decay(args: argparse.Namespace) -> int:
    """Report (or apply) the gradual forgetting of faded character facts."""
    from core.character_memory_view import CharacterMemoryView
    from core.learning_isolation import MAIN_MODEL_OWNER, owner_for

    try:
        actor = _trusted_owner(required=args.apply)
    except LearningAccessError as error:
        return _fail(str(error), 4)
    keys = (args.character,) if args.character else _service().character_keys()
    rows = []
    for key in keys:
        if args.apply and actor and owner_for(key) != actor:
            return _fail(
                f"Refusing to prune {key} as {actor}; an owner may prune only its own memory.",
                4,
            )
        reader = actor or MAIN_MODEL_OWNER
        view = CharacterMemoryView(key, reader=reader)
        if args.apply and not view.allowed:
            return _fail(view.denied_reason, 4)
        try:
            faded = view.prune_faded(floor=args.floor, rate=args.rate, apply=args.apply)
        except LearningAccessError as error:
            return _fail(str(error), 4)
        rows.append((key, faded))
    if args.json:
        print(
            json.dumps(
                [{"character": k, "faded": list(v), "applied": args.apply} for k, v in rows],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    verb = "forgot" if args.apply else "would forget"
    total = 0
    for key, faded in rows:
        total += len(faded)
        if faded:
            print(f"{key}: {verb} {len(faded)} faded fact(s)")
            for fact in faded[: args.limit]:
                print(f"  {fact}")
    print(f"{total} faded fact(s) across {len(rows)} character(s).")
    return 0


def _cmd_consistency(args: argparse.Namespace) -> int:
    """Report whether each character's standing configuration is consistent."""
    from core.character_consistency import check_consistency
    from core.character_registry import default_registry

    registry = default_registry()
    keys = registry.keys() if (args.all or not args.character) else (args.character,)
    reports = []
    for key in keys:
        report = check_consistency(registry.load(key))
        reports.append(report)
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "character": r.key,
                        "consistent": r.ok,
                        "issues": [w.describe() for w in r.warnings],
                    }
                    for r in reports
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    for report in reports:
        print(report.describe())
    return 0


def _cmd_evaluate(args: argparse.Namespace) -> int:
    """Score the characters on the four dimensions, honestly."""
    from gui.character_evaluation import evaluate_characters

    report = evaluate_characters()
    if args.json:
        print(json.dumps(report.to_primitive(), ensure_ascii=False, indent=2))
        return 0
    print(report.describe())
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    service = _service()
    record = service.verify(args.character, args.record_id, note=args.note)
    if record is None:
        return _fail(f"No record {args.record_id!r} in {args.character}.", 3)
    print(f"Verified: {service.describe_record(record)}")
    return 0


def _cmd_reject(args: argparse.Namespace) -> int:
    service = _service()
    record = service.reject(args.character, args.record_id, note=args.note)
    if record is None:
        return _fail(f"No record {args.record_id!r} in {args.character}.", 3)
    print(f"Rejected: {service.describe_record(record)}")
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    service = _service()
    path = service.export(args.character, args.output)
    print(f"Exported {args.character}'s learning records to {path}.")
    return 0


def _cmd_reset_learning(args: argparse.Namespace) -> int:
    service = _service()
    if not args.confirm:
        return _fail(
            "Refusing to forget the records: pass --confirm to confirm the reset.", 4
        )
    service.reset_learning(args.character, confirm=True)
    print(f"{args.character}'s learning records were reset.")
    return 0


def _cmd_share(args: argparse.Namespace) -> int:
    service = _service()
    if args.all:
        report = service.learn_from_all_characters(limit=args.limit)
        print(report.describe())
        # ``--all`` never targets a private character, so a refusal here would be
        # a real fault; it is still reported through the exit code.
        return 4 if any(result.skipped_private for result in report.results) else 0
    result = service.learn_from_character(args.character, limit=args.limit)
    print(result.describe())
    # A refused cross-character access is a gate refusal, so it is machine-
    # detectable (exit 4) as well as logged -- not reported as a plain success.
    return 4 if result.skipped_private else 0


def _cmd_main(args: argparse.Namespace) -> int:
    service = _service()
    rows = service.main_model_records(limit=args.limit)
    if args.json:
        print(json.dumps([record.to_primitive() for record in rows], ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("The main model has not learned from any character yet.")
        return 0
    for record in rows:
        print(service.describe_record(record))
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    service = _service()
    if args.denials:
        lines = service.denials(limit=args.limit)
        header = "Refused cross-character access attempts:"
    else:
        lines = service.audit_tail(limit=args.limit)
        header = "Recent learning operations:"
    print(header)
    if not lines:
        print("  (none)")
    for line in lines:
        print(f"  {line}")
    return 0


def _cmd_shareable(args: argparse.Namespace) -> int:
    service = _service()
    if args.json:
        print(
            json.dumps(
                {
                    "shareable": list(service.shareable_characters()),
                    "private": list(service.private_characters()),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print("The main model may learn from:")
    for key in service.shareable_characters():
        print(f"  {key}")
    print("Never shared:")
    for key in service.private_characters():
        print(f"  {key} — {service.share_reason(key)}")
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    """Compare the characters dimension by dimension (the contrast tool)."""
    from core import character_compare

    if args.a and args.b:
        contrast = character_compare.compare_characters(args.a, args.b)
        if args.json:
            print(
                json.dumps(
                    {
                        "first": contrast.first.describe(),
                        "second": contrast.second.describe(),
                        "difference_score": contrast.difference_score,
                        "dimensions": [
                            {
                                "dimension": diff.label,
                                "first": diff.first,
                                "second": diff.second,
                                "relation": diff.relation,
                            }
                            for diff in contrast.diffs
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        print(contrast.describe())
        return 0
    if args.rank:
        if args.json:
            print(
                json.dumps(
                    [
                        {"first": first, "second": second, "differences": score}
                        for first, second, score in character_compare.most_different()
                    ],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        for first, second, score in character_compare.most_different():
            print(f"{first} vs {second}: {score} dimensions differ")
        return 0
    table = character_compare.comparison_table()
    if args.json:
        print(
            json.dumps(
                {
                    "characters": [profile.describe() for profile in table.profiles],
                    "rows": [
                        {"dimension": label, "values": [str(value) for value in values]}
                        for label, values in table.rows
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print(table.describe())
    return 0


def _cmd_identity(args: argparse.Namespace) -> int:
    """Show each character's one identity (owner, mouth, name, role)."""
    from core.character_identity import all_identities, identity_for

    if args.character:
        identity = identity_for(args.character)
        if args.json:
            print(
                json.dumps(
                    {
                        "owner": identity.owner,
                        "mouth": identity.mouth,
                        "name": identity.name,
                        "role": identity.role,
                        "private": identity.private,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        print(identity.describe())
        return 0
    identities = all_identities()
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "owner": item.owner,
                        "mouth": item.mouth,
                        "name": item.name,
                        "role": item.role,
                        "private": item.private,
                    }
                    for item in identities
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    for item in identities:
        print(item.describe())
    return 0


# ------------------------------------------------------------------- editing


def _edit_section(config: CharacterConfig, args: argparse.Namespace) -> CharacterConfig:
    """Build the edited configuration from the flags the caller passed.

    Only the fields actually given are changed, so ``set jarvis --temperature 0.2``
    does not disturb anything else. A value that is out of range is caught by
    :meth:`CharacterConfig.validate` (through the service's APPLY), so a bad edit
    is refused with a rollback rather than silently clamped here.
    """
    general: GeneralConfig = config.general
    personality: PersonalityConfig = config.personality
    model: ModelConfig = config.model
    voice: VoiceConfig = config.voice
    learning: LearningSettings = config.learning
    changed = False

    if args.name is not None:
        general = replace(general, name=args.name)
        changed = True
    if args.description is not None:
        general = replace(general, description=args.description)
        changed = True
    if args.role is not None:
        general = replace(general, role=args.role)
        changed = True
    if args.active is not None:
        general = replace(general, active=args.active)
        changed = True

    if args.instructions is not None:
        personality = replace(personality, instructions=args.instructions)
        changed = True
    if args.formality is not None:
        personality = replace(personality, formality=args.formality)
        changed = True
    if args.language is not None:
        personality = replace(personality, preferred_language=args.language)
        changed = True

    if args.model is not None:
        model = replace(model, key=args.model)
        changed = True
    if args.temperature is not None:
        model = replace(model, temperature=args.temperature)
        changed = True
    if args.context is not None:
        model = replace(model, context_length=args.context)
        changed = True
    if args.max_tokens is not None:
        model = replace(model, max_tokens=args.max_tokens)
        changed = True
    if args.model_active is not None:
        model = replace(model, active=args.model_active)
        changed = True

    if args.voice is not None:
        voice = replace(voice, voice=args.voice)
        changed = True
    if args.voice_engine is not None:
        voice = replace(voice, engine=args.voice_engine)
        changed = True
    if args.speed is not None:
        voice = replace(voice, speed=args.speed)
        changed = True
    if args.pitch is not None:
        voice = replace(voice, pitch=args.pitch)
        changed = True
    if args.volume is not None:
        voice = replace(voice, volume=args.volume)
        changed = True

    if args.learning is not None:
        learning = replace(learning, enabled=args.learning)
        changed = True
    if args.learn_from_model is not None:
        learning = replace(learning, learn_from_model=args.learn_from_model)
        changed = True
    if args.learn_from_internet is not None:
        learning = replace(learning, learn_from_internet=args.learn_from_internet)
        changed = True
    if args.mode is not None:
        learning = replace(learning, mode=args.mode)
        changed = True
    if args.verification_threshold is not None:
        learning = replace(learning, verification_threshold=args.verification_threshold)
        changed = True
    if args.confidence_threshold is not None:
        learning = replace(learning, confidence_threshold=args.confidence_threshold)
        changed = True
    if args.share is not None:
        learning = replace(learning, share_with_main_model=args.share)
        changed = True

    knowledge: KnowledgeConfig = config.knowledge
    if args.knowledge_limit is not None:
        knowledge = replace(knowledge, limit=args.knowledge_limit)
        changed = True
    if args.knowledge_max_chars is not None:
        knowledge = replace(knowledge, max_chars=args.knowledge_max_chars)
        changed = True
    if args.knowledge_passage_chars is not None:
        knowledge = replace(knowledge, passage_chars=args.knowledge_passage_chars)
        changed = True
    if args.train_on_corpus is not None:
        knowledge = replace(knowledge, train_on_corpus=args.train_on_corpus)
        changed = True
    if args.train_chunks is not None:
        knowledge = replace(knowledge, train_max_chunks=args.train_chunks)
        changed = True

    if not changed:
        raise ConfigError("general", "", "nothing was given to change.")
    return replace(
        config,
        general=general,
        personality=personality,
        model=model,
        voice=voice,
        learning=learning,
        knowledge=knowledge,
    )


# ------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli characters",
        description="Manage the seven characters and the project's own model.",
    )
    sub = parser.add_subparsers(dest="command")

    p_list = sub.add_parser("list", help="list every character and its state")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=_cmd_list)

    p_show = sub.add_parser("show", help="show one character's configuration")
    p_show.add_argument("character")
    p_show.add_argument("--json", action="store_true")
    p_show.set_defaults(func=_cmd_show)

    p_set = sub.add_parser("set", help="edit and APPLY one character's settings")
    p_set.add_argument("character")
    p_set.add_argument("--name")
    p_set.add_argument("--description")
    p_set.add_argument("--role")
    p_set.add_argument("--active", type=_boolean, default=None)
    p_set.add_argument("--instructions")
    p_set.add_argument("--formality", type=float)
    p_set.add_argument("--language")
    p_set.add_argument("--model")
    p_set.add_argument("--temperature", type=float)
    p_set.add_argument("--context", type=int)
    p_set.add_argument("--max-tokens", type=int, dest="max_tokens")
    p_set.add_argument("--model-active", type=_boolean, default=None, dest="model_active")
    p_set.add_argument("--voice")
    p_set.add_argument("--voice-engine", dest="voice_engine")
    p_set.add_argument("--speed", type=float)
    p_set.add_argument("--pitch", type=float)
    p_set.add_argument("--volume", type=float)
    p_set.add_argument("--learning", type=_boolean, default=None)
    p_set.add_argument("--learn-from-model", type=_boolean, default=None, dest="learn_from_model")
    p_set.add_argument(
        "--learn-from-internet", type=_boolean, default=None, dest="learn_from_internet"
    )
    p_set.add_argument("--mode")
    p_set.add_argument(
        "--verification-threshold", type=float, dest="verification_threshold"
    )
    p_set.add_argument("--confidence-threshold", type=float, dest="confidence_threshold")
    p_set.add_argument("--share", type=_boolean, default=None)
    p_set.add_argument(
        "--knowledge-limit",
        type=int,
        default=None,
        dest="knowledge_limit",
        help="how many passages of the character's own corpus to inject per answer",
    )
    p_set.add_argument(
        "--knowledge-max-chars",
        type=int,
        default=None,
        dest="knowledge_max_chars",
        help="the most characters the injected knowledge block may carry",
    )
    p_set.add_argument(
        "--knowledge-passage-chars",
        type=int,
        default=None,
        dest="knowledge_passage_chars",
        help="the most characters one injected passage contributes",
    )
    p_set.add_argument(
        "--train-on-corpus",
        type=_boolean,
        default=None,
        dest="train_on_corpus",
        help="whether the character's own corpus may enter the training text "
        "(refused for a private character)",
    )
    p_set.add_argument(
        "--train-chunks",
        type=int,
        default=None,
        dest="train_chunks",
        help="how many chunks of the character's corpus to train on when enabled",
    )
    p_set.set_defaults(func=_cmd_set)

    p_reset = sub.add_parser("reset", help="back to the shipped default")
    p_reset.add_argument("character")
    p_reset.set_defaults(func=_cmd_reset)

    p_stats = sub.add_parser("stats", help="a character's learning statistics")
    p_stats.add_argument("character")
    p_stats.add_argument("--json", action="store_true")
    p_stats.set_defaults(func=_cmd_stats)

    p_knowledge = sub.add_parser(
        "knowledge", help="a character's own knowledge corpus (status, or search it)"
    )
    p_knowledge.add_argument("character")
    p_knowledge.add_argument("query", nargs="?", default=None)
    p_knowledge.add_argument("--limit", type=int, default=4)
    p_knowledge.add_argument("--json", action="store_true")
    p_knowledge.set_defaults(func=_cmd_knowledge)

    p_records = sub.add_parser("records", help="a character's learning records")
    p_records.add_argument("character")
    p_records.add_argument("--limit", type=int, default=50)
    p_records.add_argument("--json", action="store_true")
    p_records.set_defaults(func=_cmd_records)

    p_search = sub.add_parser("search", help="search a character's own records")
    p_search.add_argument("character")
    p_search.add_argument("query")
    p_search.add_argument("--limit", type=int, default=50)
    p_search.set_defaults(func=_cmd_search)

    p_remember = sub.add_parser("remember", help="teach a character one durable fact")
    p_remember.add_argument("character")
    p_remember.add_argument("fact")
    p_remember.set_defaults(func=_cmd_remember)

    p_facts = sub.add_parser("facts", help="the facts a character has been told")
    p_facts.add_argument("character")
    p_facts.add_argument("--json", action="store_true")
    p_facts.set_defaults(func=_cmd_facts)

    p_forget = sub.add_parser("forget-facts", help="clear a character's memory")
    p_forget.add_argument("character")
    p_forget.add_argument("--confirm", action="store_true")
    p_forget.set_defaults(func=_cmd_forget_facts)

    p_seed = sub.add_parser(
        "seed", help="teach a character the project's own knowledge (authored facts only)"
    )
    p_seed.add_argument("character", nargs="?", default="")
    p_seed.add_argument("--all", action="store_true", help="seed every character")
    p_seed.add_argument("--limit", type=int, default=24, help="how many facts to offer")
    p_seed.add_argument(
        "--conversations",
        action="store_true",
        help="also seed exchanges from the project's own cited answers",
    )
    p_seed.add_argument(
        "--records",
        action="store_true",
        help="also write provenance-carrying learning records through the real pipeline",
    )
    p_seed.add_argument("--json", action="store_true")
    p_seed.set_defaults(func=_cmd_seed)

    p_fill = sub.add_parser("fill", help="how full each character's memory is")
    p_fill.add_argument("character", nargs="?", default="")
    p_fill.add_argument("--all", action="store_true")
    p_fill.add_argument("--json", action="store_true")
    p_fill.set_defaults(func=_cmd_fill)

    p_memory = sub.add_parser("memory", help="the unified view of a character's memory")
    p_memory.add_argument("character")
    p_memory.add_argument("--search", default="", help="find entries by meaning then by word")
    p_memory.add_argument(
        "--recall", default="", help="rank the exchanges that bear on this question"
    )
    p_memory.add_argument(
        "--decay", action="store_true", help="order facts by the forgetting curve"
    )
    p_memory.add_argument("--rate", type=float, default=0.01, help="decay rate for --decay")
    p_memory.add_argument("--floor", type=float, default=0.05, help="faded-below floor")
    p_memory.add_argument("--limit", type=int, default=5)
    p_memory.add_argument("--json", action="store_true")
    p_memory.set_defaults(func=_cmd_memory)

    p_decay = sub.add_parser(
        "decay", help="report (or apply) the gradual forgetting of faded facts"
    )
    p_decay.add_argument("character", nargs="?", default="")
    p_decay.add_argument("--apply", action="store_true", help="forget the faded facts")
    p_decay.add_argument("--rate", type=float, default=0.01)
    p_decay.add_argument("--floor", type=float, default=0.05)
    p_decay.add_argument("--limit", type=int, default=10)
    p_decay.add_argument("--json", action="store_true")
    p_decay.set_defaults(func=_cmd_decay)

    p_consistency = sub.add_parser(
        "consistency", help="is a character's standing configuration consistent?"
    )
    p_consistency.add_argument("character", nargs="?", default="")
    p_consistency.add_argument("--all", action="store_true")
    p_consistency.add_argument("--json", action="store_true")
    p_consistency.set_defaults(func=_cmd_consistency)

    p_evaluate = sub.add_parser(
        "evaluate", help="score the characters on the four dimensions"
    )
    p_evaluate.add_argument("--json", action="store_true")
    p_evaluate.set_defaults(func=_cmd_evaluate)

    p_verify = sub.add_parser("verify", help="verify one record (supervised)")
    p_verify.add_argument("character")
    p_verify.add_argument("record_id")
    p_verify.add_argument("--note", default="")
    p_verify.set_defaults(func=_cmd_verify)

    p_reject = sub.add_parser("reject", help="reject one record, keeping it")
    p_reject.add_argument("character")
    p_reject.add_argument("record_id")
    p_reject.add_argument("--note", default="")
    p_reject.set_defaults(func=_cmd_reject)

    p_export = sub.add_parser("export", help="back a character's records up to JSON")
    p_export.add_argument("character")
    p_export.add_argument("--output")
    p_export.set_defaults(func=_cmd_export)

    p_reset_learning = sub.add_parser("reset-learning", help="forget a character's records")
    p_reset_learning.add_argument("character")
    p_reset_learning.add_argument("--confirm", action="store_true")
    p_reset_learning.set_defaults(func=_cmd_reset_learning)

    p_share = sub.add_parser("share", help="the main model learns from a character")
    p_share.add_argument("character", nargs="?", default="")
    p_share.add_argument("--all", action="store_true")
    p_share.add_argument("--limit", type=int, default=100)
    p_share.set_defaults(func=_cmd_share)

    p_main = sub.add_parser("main", help="what the main model has learned")
    p_main.add_argument("--limit", type=int, default=50)
    p_main.add_argument("--json", action="store_true")
    p_main.set_defaults(func=_cmd_main)

    p_audit = sub.add_parser("audit", help="the learning audit")
    p_audit.add_argument("--denials", action="store_true")
    p_audit.add_argument("--limit", type=int, default=40)
    p_audit.set_defaults(func=_cmd_audit)

    p_shareable = sub.add_parser("shareable", help="who may be shared, and who may not")
    p_shareable.add_argument("--json", action="store_true")
    p_shareable.set_defaults(func=_cmd_shareable)

    p_compare = sub.add_parser(
        "compare", help="compare the characters (tone, length, language, voice)"
    )
    p_compare.add_argument("a", nargs="?", help="the first character (with B)")
    p_compare.add_argument("b", nargs="?", help="the second character (with A)")
    p_compare.add_argument(
        "--rank", action="store_true", help="rank every pair by how much they differ"
    )
    p_compare.add_argument("--json", action="store_true")
    p_compare.set_defaults(func=_cmd_compare)

    p_identity = sub.add_parser(
        "identity", help="each character's one identity (owner, mouth, name)"
    )
    p_identity.add_argument("character", nargs="?", help="one character (optional)")
    p_identity.add_argument("--json", action="store_true")
    p_identity.set_defaults(func=_cmd_identity)

    return parser


def _boolean(value: str) -> bool:
    """Parse an on/off flag value."""
    lowered = value.strip().lower()
    if lowered in {"1", "true", "yes", "on", "y"}:
        return True
    if lowered in {"0", "false", "no", "off", "n"}:
        return False
    raise argparse.ArgumentTypeError(f"expected a boolean, got {value!r}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if getattr(args, "func", None) is None:
        return _cmd_list(argparse.Namespace(json=False))
    try:
        return int(args.func(args))
    except LearningAccessError as error:
        return _fail(str(error), 3)
    except (ValueError, OSError, KeyError) as error:
        return _fail(f"{type(error).__name__}: {error}", 5)


__all__ = ["build_parser", "main"]
if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
