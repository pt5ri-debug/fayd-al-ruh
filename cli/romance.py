"""CLI for the Romance & Companion Studio, headless.

    python -m cli romance status                 # what the Studio holds right now
    python -m cli romance personas             # the user's own personas (who you speak as)
    python -m cli romance persona-library      # the ready-made personas to speak as
    python -m cli romance persona-categories   # the ready-made persona archetypes
    python -m cli romance add-persona-library "Dr. Salma"   # add one and speak as it
    python -m cli romance seed-persona-library --category academic
    python -m cli romance library              # the ready-made companion library
    python -m cli romance library-categories   # the ready-made companion archetypes
    python -m cli romance add-library "Farida" # add one ready-made companion
    python -m cli romance open-library "Farida"  # add it once and make it ready to talk
    python -m cli romance seed-library --category lovers
    python -m cli romance characters             # the character library
    python -m cli romance characters --archived  # include archived characters
    python -m cli romance new "Layla" --age 27 --interest coffee --interest poetry
    python -m cli romance show CHR-…             # one character's full profile
    python -m cli romance favorite CHR-…         # star a character
    python -m cli romance archive CHR-…          # move to the archive
    python -m cli romance restore CHR-…          # bring it back
    python -m cli romance delete CHR-… --choice keep   # delete, keeping memories
    python -m cli romance export CHR-… out.json
    python -m cli romance import out.json
    python -m cli romance modes                  # the conversation modes
    python -m cli romance chat CHR-… "hello"     # one turn (opens a conversation)
    python -m cli romance chat CHR-… "hello" --conversation CON-…
    python -m cli romance send CON-… "hello"     # a turn in an existing conversation
    python -m cli romance history CON-…          # a conversation's messages
    python -m cli romance conversations CHR-…    # a character's conversations
    python -m cli romance relationship CHR-…     # the relationship state
    python -m cli romance milestones CHR-…       # the relationship history
    python -m cli romance reset-relationship CHR-…
    python -m cli romance memories CHR-…         # the character's memories
    python -m cli romance recall CHR-… "coffee"  # rank memories for a query
    python -m cli romance remember CHR-… "likes tea" --kind semantic_personal
    python -m cli romance forget MEM-…           # forget one memory
    python -m cli romance export-memories CHR-…  # the memories as JSON
    python -m cli romance scenarios              # the scenario library
    python -m cli romance scenario "Coffee" --category coffee_shop --character CHR-…
    python -m cli romance voices                 # the voices this machine really has
    python -m cli romance set-voice CHR-… --voice system:… --speed 1.1
    python -m cli romance safety                 # the safety/local-only status
    python -m cli romance adult --on --confirm   # enable adult mode (needs --confirm)
    python -m cli romance boundary CHR-… "no politics"
    python -m cli romance files CHR-…            # its own profile/knowledge/learning
    python -m cli romance knowledge CHR-… "text" --title "Her work"
    python -m cli romance knowledge-pack CHR-… --target-mb 50   # its own knowledge base
    python -m cli romance knowledge-status CHR-…                # what that base holds
    python -m cli romance facts CHR-…            # the durable facts it was told
    python -m cli romance remember-fact CHR-… "she loves jasmine tea"
    python -m cli romance forget-fact CHR-… "she loves jasmine tea"
    python -m cli romance recall-facts CHR-…     # the exchanges it remembers

This is the headless twin of the Studio window: it drives the *same*
:class:`gui.romance.RomanceStudioService`, so the CLI and the window share one
database, one character library, and one conversation history, and no workflow
logic is reimplemented here.

The shared flags (``--data-root``, ``--json``) are accepted **before or after**
the subcommand, exactly like the Workplace and Code Studio CLIs.

Exit codes: ``0`` success, ``2`` invalid arguments, ``3`` the Studio or a model
is not available, ``4`` an operation was refused, ``5`` an unexpected failure.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from core.romance.characters import CharacterError
from core.romance.memory import MemoryError
from core.romance.model import ROLE_USER
from core.romance.orchestrator import OrchestratorError
from core.romance.relationship import RelationshipError
from core.romance.roleplay import RoleplayError
from core.romance.voice import VoiceAdapterError
from gui.romance import RomanceStudioService

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_UNAVAILABLE = 3
EXIT_REFUSED = 4
EXIT_FAILURE = 5

_DOMAIN_ERRORS = (
    CharacterError,
    MemoryError,
    OrchestratorError,
    RelationshipError,
    RoleplayError,
    VoiceAdapterError,
)


def _common_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--data-root", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    parser.add_argument(
        "--json", action="store_true", dest="as_json", default=argparse.SUPPRESS,
        help=argparse.SUPPRESS,
    )


def _sub(parser: argparse._SubParsersAction, name: str, help: str) -> argparse.ArgumentParser:
    child = parser.add_parser(name, help=help)
    _common_flags(child)
    return child


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="romance", description=__doc__)
    parser.add_argument("--data-root", default=None, help="Override the data folder.")
    parser.add_argument(
        "--json", action="store_true", dest="as_json", help="Machine-readable output."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    _sub(sub, "status", help="What the Studio holds right now.")
    _sub(sub, "modes", help="The conversation modes.")

    model = _sub(
        sub, "model",
        help="Check, load, test, or unload the companion's local language model.",
    )
    model.add_argument("--key", default="", help="The model key (default: the Studio's choice).")
    model.add_argument("--check", action="store_true", help="Read the model's live state (default).")
    model.add_argument("--load", action="store_true", help="Load it through the Model Manager.")
    model.add_argument("--test", action="store_true", help="Ask it a trivial question.")
    model.add_argument("--unload", action="store_true", help="Unload it.")

    _sub(sub, "personas", help="The user's own personas (who you speak as).")
    persona_new = _sub(sub, "new-persona", help="Create a persona for the user.")
    persona_new.add_argument("name")
    persona_new.add_argument("--age", type=int, default=None)
    persona_new.add_argument("--nickname", default="")
    persona_new.add_argument("--gender", default="")
    persona_new.add_argument("--biography", default="")
    persona_new.add_argument("--nationality", default="")
    persona_new.add_argument("--appearance", default="")
    persona_new.add_argument("--kinship", default="", help="Who you are to the companions.")
    persona_new.add_argument("--activate", action="store_true", help="Speak as it now.")
    persona_use = _sub(sub, "use-persona", help="Make a persona the one you speak as.")
    persona_use.add_argument("character_id")

    avatar = _sub(sub, "avatar", help="A character's picture (upload or generate).")
    avatar.add_argument("character_id")
    avatar.add_argument("--set", default="", help="Upload a picture from this file.")
    avatar.add_argument("--generate", action="store_true", help="Generate one.")
    avatar.add_argument("--backend", default="procedural", choices=("procedural", "diffusion"))
    avatar.add_argument("--prompt", default="")
    avatar.add_argument("--clear", action="store_true", help="Remove the picture.")

    body = _sub(sub, "body", help="Build a character's body (shape, size, templates).")
    body.add_argument("character_id", nargs="?", default="")
    body.add_argument("--dials", action="store_true", help="List every editable measurement.")
    body.add_argument("--presets", action="store_true", help="List the ready-made bodies.")
    body.add_argument(
        "--breast-shapes", action="store_true",
        help="List the ready-made breast shapes (flat, small, medium, large, full).",
    )
    body.add_argument(
        "--breast-shape", default="", metavar="KEY",
        help="Apply a ready-made breast shape (flat, small, medium, large, full).",
    )
    body.add_argument("--summary", action="store_true", help="Describe the current body.")
    body.add_argument(
        "--figures", action="store_true",
        help="List the four ready-made figures (woman, girl, man, boy) and the slot in force.",
    )
    body.add_argument(
        "--templates", action="store_true",
        help="List the character engine's four base templates (woman, girl, man, boy).",
    )
    body.add_argument(
        "--template", default="", metavar="KEY",
        help="Open the body on one of the four engine templates.",
    )
    body.add_argument(
        "--save-body", action="store_true",
        help="Save this character's own body (its template and every dial).",
    )
    body.add_argument(
        "--restore-body", action="store_true",
        help="Restore this character's saved body.",
    )
    body.add_argument(
        "--body-config", action="store_true",
        help="Show this character's saved body configuration (template, version, timestamp).",
    )
    body.add_argument(
        "--save-preset", default="", metavar="NAME",
        help="Save the current body as a named preset.",
    )
    body.add_argument(
        "--load-preset", default="", metavar="ID",
        help="Apply a saved body preset by id.",
    )
    body.add_argument(
        "--body-presets", action="store_true",
        help="List the saved body presets.",
    )
    body.add_argument(
        "--light", type=float, default=1.0,
        help="Scale the studio lighting in the render (0.2..2.5).",
    )
    body.add_argument(
        "--engine-status", action="store_true",
        help="Report the character engine's honest status (what it can and cannot do).",
    )
    body.add_argument(
        "--figure", default="", metavar="SLOT",
        help="Use one of the four figures (woman, girl, man, boy) as the body to show/edit.",
    )
    body.add_argument(
        "--import-figure", default="", metavar="FILE",
        help="Import a ready-made model (OBJ/STL/PLY) into the --figure slot.",
    )
    body.add_argument(
        "--figure-source", default="", metavar="ORIGIN",
        help="Where an imported figure came from (a URL or product name), for the record.",
    )
    body.add_argument(
        "--clear-figure", action="store_true",
        help="Forget the model imported into the --figure slot (back to the built-in).",
    )
    body.add_argument(
        "--set", action="append", default=[], metavar="KEY=VALUE",
        help="Set a measurement (repeatable), e.g. --set height=1.9 --set bust=0.6.",
    )
    body.add_argument("--preset", default="", help="Start from a ready-made body.")
    body.add_argument("--poses", action="store_true", help="List the ready-made poses.")
    body.add_argument("--pose", default="", help="Set a ready-made pose by key.")
    body.add_argument(
        "--pose-text", default="", metavar="INSTRUCTION",
        help="Set the pose from a plain-language instruction, e.g. \"sit down\".",
    )
    body.add_argument(
        "--view", default="full", choices=("full", "face"), help="Which framing to render."
    )
    body.add_argument("--azimuth", type=float, default=0.0, help="Camera turn in degrees.")
    body.add_argument("--elevation", type=float, default=0.0, help="Camera height in degrees.")
    body.add_argument("--zoom", type=float, default=1.0, help="Camera distance multiplier.")
    body.add_argument(
        "--camera", default="", help="A ready-made camera angle (front, back, left, ...)."
    )
    body.add_argument("--cameras", action="store_true", help="List the ready-made camera angles.")
    body.add_argument(
        "--model", default="",
        help="Show and edit a ready-made human model (OBJ, STL, PLY) instead of the built body.",
    )
    body.add_argument(
        "--model-from-figure", action="store_true",
        help="Turn the built body into an editable model (the starting point for edits).",
    )
    body.add_argument(
        "--regions", action="store_true", help="List the editable parts of a body model."
    )
    body.add_argument(
        "--part-shapes", action="store_true", help="List the shapes a missing part can be added from."
    )
    body.add_argument(
        "--edit-part", default="", metavar="REGION",
        help="Edit one region of the model (with --scale/--move/--rotate-part).",
    )
    body.add_argument(
        "--scale", default="", metavar="SX,SY,SZ",
        help="Scale a region (a size multiplier per axis), e.g. 1.2,1.0,1.2.",
    )
    body.add_argument(
        "--move", default="", metavar="DX,DY,DZ",
        help="Move a region by these metres, e.g. 0,0.02,0.",
    )
    body.add_argument(
        "--rotate-part", default="", metavar="RX,RY,RZ",
        help="Rotate a region by these degrees, e.g. 0,20,0.",
    )
    body.add_argument(
        "--add-shape", default="", metavar="SHAPE",
        help="Add a missing part (sphere, ellipsoid, capsule, box) at --at.",
    )
    body.add_argument(
        "--at", default="", metavar="X,Y,Z",
        help="Where to place an added part (or default to the --edit-part's centre).",
    )
    body.add_argument(
        "--part-size", type=float, default=0.09,
        help="The size of an added part in metres (its radius / half-extent).",
    )
    body.add_argument(
        "--save-model", default="", metavar="FILE",
        help="Write the edited model to this file (OBJ), to keep or re-open later.",
    )
    body.add_argument("--render", default="", help="Write the render to this PNG file.")
    body.add_argument(
        "--use-as-picture", action="store_true",
        help="Store the render as the character's picture.",
    )

    characters = _sub(sub, "characters", help="The character library.")
    characters.add_argument("--archived", action="store_true", help="Include archived.")
    characters.add_argument("--search", default="", help="Filter by name or tag.")
    characters.add_argument("--favorites", action="store_true", help="Only favorites.")

    new = _sub(sub, "new", help="Create a character.")
    new.add_argument("name")
    new.add_argument("--age", type=int, default=None, help="Fictional age (adults only).")
    new.add_argument("--nickname", default="")
    new.add_argument("--gender", default="")
    new.add_argument("--biography", default="")
    new.add_argument("--nationality", default="")
    new.add_argument("--language", action="append", default=[], dest="languages")
    new.add_argument("--appearance", default="")
    new.add_argument("--kinship", default="", help="Who this character is to you.")
    new.add_argument("--relationship-style", default="")
    new.add_argument("--mode", default="general", help="Default conversation mode.")
    new.add_argument("--model", default="", help="Assigned language-model key.")
    new.add_argument("--interest", action="append", default=[], dest="interests")
    new.add_argument("--boundary", action="append", default=[], dest="boundaries")

    show = _sub(sub, "show", help="One character's full profile.")
    show.add_argument("character_id")

    _sub(sub, "discover", help="The clearly-labelled example companions this build ships.")
    add_example = _sub(sub, "add-example", help="Add one shipped example companion by name.")
    add_example.add_argument("name")
    _sub(sub, "library-categories", help="The ready-made character archetypes.")
    library = _sub(sub, "library", help="The ready-made companion library, by archetype.")
    library.add_argument("--category", default="")
    library.add_argument("--search", default="")
    add_library = _sub(sub, "add-library", help="Add one ready-made library companion by name.")
    add_library.add_argument("name")
    open_library = _sub(
        sub, "open-library",
        help="Open a ready-made library companion for talking (adds it once if new).",
    )
    open_library.add_argument("name")
    seed_library = _sub(sub, "seed-library", help="Create every library companion in an archetype.")
    seed_library.add_argument("--category", default="")

    _sub(sub, "persona-categories", help="The ready-made persona archetypes.")
    persona_library = _sub(
        sub, "persona-library", help="The ready-made personas (who you can be)."
    )
    persona_library.add_argument("--category", default="")
    persona_library.add_argument("--search", default="")
    add_persona_library = _sub(
        sub, "add-persona-library", help="Add one ready-made persona by name and speak as it."
    )
    add_persona_library.add_argument("name")
    seed_persona_library = _sub(
        sub, "seed-persona-library", help="Create every ready-made persona in an archetype."
    )
    seed_persona_library.add_argument("--category", default="")

    for name, help_text in (
        ("favorite", "Star a character."),
        ("unfavorite", "Un-star a character."),
        ("archive", "Move a character to the archive."),
        ("restore", "Restore a character from the archive."),
    ):
        command = _sub(sub, name, help=help_text)
        command.add_argument("character_id")

    delete = _sub(sub, "delete", help="Delete a character (with a retention choice).")

    delete.add_argument("character_id")
    delete.add_argument(
        "--choice", default="keep", choices=("keep", "purge", "anonymize"),
        help="keep the conversations and memories, purge them, or anonymize them.",
    )

    export = _sub(sub, "export", help="Export a character to a file.")
    export.add_argument("character_id")
    export.add_argument("destination")

    importc = _sub(sub, "import", help="Import a character from a file.")
    importc.add_argument("source")
    importc.add_argument("--name", default="")

    chat = _sub(sub, "chat", help="One turn with a character (opens a conversation).")
    chat.add_argument("character_id")
    chat.add_argument("message")
    chat.add_argument("--conversation", default="", help="Use an existing conversation.")
    chat.add_argument("--mode", default="", help="Override the conversation mode.")
    chat.add_argument("--title", default="Conversation")

    send = _sub(sub, "send", help="A turn in an existing conversation.")
    send.add_argument("conversation_id")
    send.add_argument("message")
    send.add_argument("--mode", default="")

    history = _sub(sub, "history", help="A conversation's messages.")
    history.add_argument("conversation_id")
    history.add_argument("--limit", type=int, default=0)

    conversations = _sub(sub, "conversations", help="A character's conversations.")
    conversations.add_argument("character_id")

    recent = _sub(sub, "recent", help="The most recent conversations.")
    recent.add_argument("--limit", type=int, default=20)

    relationship = _sub(sub, "relationship", help="The relationship state.")
    relationship.add_argument("character_id")

    milestones = _sub(sub, "milestones", help="The relationship history.")
    milestones.add_argument("character_id")

    reset = _sub(sub, "reset-relationship", help="Reset a relationship.")
    reset.add_argument("character_id")

    memories = _sub(sub, "memories", help="A character's memories.")
    memories.add_argument("character_id")

    recall = _sub(sub, "recall", help="Rank a character's memories for a query.")
    recall.add_argument("character_id")
    recall.add_argument("query", nargs="?", default="")
    recall.add_argument("--limit", type=int, default=6)

    remember = _sub(sub, "remember", help="Store a memory for a character.")
    remember.add_argument("character_id")
    remember.add_argument("content")
    remember.add_argument("--kind", default="semantic_personal")
    remember.add_argument("--importance", type=float, default=0.5)

    forget = _sub(sub, "forget", help="Forget one memory.")
    forget.add_argument("memory_id")

    export_memories = _sub(sub, "export-memories", help="A character's memories as JSON.")
    export_memories.add_argument("character_id")

    _sub(sub, "scenarios", help="The scenario library.")
    scenario = _sub(sub, "scenario", help="Create a scenario.")
    scenario.add_argument("title")
    scenario.add_argument("--category", default="first_meeting")
    scenario.add_argument("--description", default="")
    scenario.add_argument("--location", default="")
    scenario.add_argument("--character", default="", help="Add a participating character.")

    voices = _sub(sub, "voices", help="The voices this machine really has.")
    voices.add_argument("--engine", default="", help="Narrow to one engine.")
    voices.add_argument("--language", default="", help="Narrow to one language.")

    set_voice = _sub(sub, "set-voice", help="Set a character's voice.")
    set_voice.add_argument("character_id")
    set_voice.add_argument("--engine", default="")
    set_voice.add_argument("--voice", default="", dest="voice_key")
    set_voice.add_argument("--language", default="")
    set_voice.add_argument("--speed", type=float, default=None)
    set_voice.add_argument("--pitch", type=float, default=None)
    set_voice.add_argument("--volume", type=float, default=None)
    set_voice.add_argument("--mood", default="")
    set_voice.add_argument("--enable", action="store_true")
    set_voice.add_argument("--disable", action="store_true")

    _sub(sub, "safety", help="The safety and local-only status.")
    adult = _sub(sub, "adult", help="Turn adult mode on or off.")
    adult.add_argument("--on", action="store_true", dest="adult_on")
    adult.add_argument("--off", action="store_true", dest="adult_off")
    adult.add_argument("--confirm", action="store_true", help="Confirm adult eligibility.")

    boundary = _sub(sub, "boundary", help="Add a conversation boundary.")
    boundary.add_argument("character_id")
    boundary.add_argument("value")

    files = _sub(sub, "files", help="A companion's own profile, knowledge, and learning.")
    files.add_argument("character_id")

    knowledge = _sub(sub, "knowledge", help="Add to a companion's own knowledge bank.")
    knowledge.add_argument("character_id")
    knowledge.add_argument("text")
    knowledge.add_argument("--title", default="note")

    pack = _sub(
        sub,
        "knowledge-pack",
        help="Build a companion's own knowledge base (its voice and world).",
    )
    pack.add_argument("character_id")
    pack.add_argument("--target-mb", type=float, default=None)
    pack.add_argument("--lang", action="append", default=None, help="en and/or ar.")
    pack.add_argument("--reset", action="store_true", help="Rebuild from empty.")

    pack_status = _sub(
        sub, "knowledge-status", help="What a companion's own knowledge base holds."
    )
    pack_status.add_argument("character_id")

    facts = _sub(sub, "facts", help="The durable facts a companion was told.")
    facts.add_argument("character_id")

    remember_fact = _sub(sub, "remember-fact", help="Tell a companion a durable fact.")
    remember_fact.add_argument("character_id")
    remember_fact.add_argument("text")

    forget_fact = _sub(sub, "forget-fact", help="Forget one of a companion's facts.")
    forget_fact.add_argument("character_id")
    forget_fact.add_argument("text")

    recall_facts = _sub(sub, "recall-facts", help="The exchanges a companion remembers.")
    recall_facts.add_argument("character_id")

    return parser


# -- helpers --------------------------------------------------------------


def _service(args: argparse.Namespace) -> RomanceStudioService:
    root = getattr(args, "data_root", None)
    return RomanceStudioService(root=root)


def _emit(args: argparse.Namespace, payload: Any, text: str) -> None:
    if getattr(args, "as_json", False):
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    else:
        print(text)


def _character_row(row: Any) -> dict[str, Any]:
    return {
        "character_id": row.character_id,
        "name": row.name,
        "nickname": row.nickname,
        "role": getattr(row, "role", "companion"),
        "is_active": getattr(row, "is_active", False),
        "favorite": row.favorite,
        "archived": row.archived,
        "conversation_count": row.conversation_count,
        "memory_count": row.memory_count,
        "last_active": row.last_active,
        "stage": row.stage_title,
    }


# -- handlers -------------------------------------------------------------


def run_status(args: argparse.Namespace) -> int:
    status = _service(args).status()
    _emit(args, status.__dict__, status.describe())
    return EXIT_OK


def run_modes(args: argparse.Namespace) -> int:
    rows = _service(args).modes()
    text = "\n".join(f"{key}: {title} — {summary}" for key, title, summary in rows)
    _emit(args, [{"key": k, "title": t, "summary": s} for k, t, s in rows], text)
    return EXIT_OK


def run_characters(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.character_rows(
        include_archived=args.archived,
        search=args.search,
        favorite=True if args.favorites else None,
    )
    if not rows:
        _emit(args, [], "No characters yet. Create one with `romance new`.")
        return EXIT_OK
    lines = []
    for row in rows:
        lines.append(
            f"{row.character_id}  {row.label()}"
            + (f"  [{row.stage_title}]" if row.stage_title else "")
            + f"  ({row.conversation_count} chats, {row.memory_count} memories)"
        )
    _emit(args, [_character_row(r) for r in rows], "\n".join(lines))
    return EXIT_OK


def run_new(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.create_character(
        args.name,
        fictional_age=args.age,
        nickname=args.nickname,
        gender=args.gender,
        biography=args.biography,
        nationality=args.nationality,
        languages=tuple(args.languages),
        appearance=args.appearance,
        relationship_style=args.relationship_style,
        kinship=args.kinship,
        default_mode=args.mode,
        model_key=args.model,
        interests=tuple(args.interests),
        boundaries=tuple(args.boundaries),
    )
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name},
        f"Created {bundle.name} ({bundle.id}).",
    )
    return EXIT_OK


def run_personas(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.persona_rows()
    active = service.active_persona_name()
    payload = {
        "active": active,
        "personas": [_character_row(row) for row in rows],
    }
    if not rows:
        _emit(args, payload, "No personas yet. Create one with `romance new-persona`.")
        return EXIT_OK
    lines = [
        f"{row.character_id}  {row.label()}" + ("  [active]" if row.is_active else "")
        for row in rows
    ]
    lines.append(f"You are speaking as: {active or 'no persona (the user)'}")
    _emit(args, payload, "\n".join(lines))
    return EXIT_OK


def run_new_persona(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.create_persona(
        args.name,
        fictional_age=args.age,
        nickname=args.nickname,
        gender=args.gender,
        biography=args.biography,
        nationality=args.nationality,
        appearance=args.appearance,
        kinship=args.kinship,
    )
    if args.activate:
        service.activate_persona(bundle.id)
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name, "active": bool(args.activate)},
        f"Created persona {bundle.name} ({bundle.id})."
        + (" Now speaking as it." if args.activate else ""),
    )
    return EXIT_OK


def run_use_persona(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.activate_persona(args.character_id)
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name},
        f"Now speaking as {bundle.name}.",
    )
    return EXIT_OK


def run_avatar(args: argparse.Namespace) -> int:
    service = _service(args)
    if args.clear:
        service.clear_avatar(args.character_id)
        _emit(args, {"character_id": args.character_id, "cleared": True}, "Avatar cleared.")
        return EXIT_OK
    if args.set:
        result = service.set_avatar_from_file(args.character_id, args.set)
    else:
        result = service.generate_avatar(
            args.character_id, prompt=args.prompt, backend=args.backend
        )
    _emit(
        args,
        {
            "character_id": args.character_id,
            "path": str(result.path),
            "source": result.source,
        },
        result.describe(),
    )
    return EXIT_OK


def run_body(args: argparse.Namespace) -> int:
    """Build a character's body: list the dials, set measurements, render, store."""
    service = _service(args)
    if args.dials:
        rows = [
            {
                "key": dial.key,
                "label": dial.label,
                "group": dial.group,
                "kind": dial.kind,
                "minimum": dial.minimum,
                "maximum": dial.maximum,
                "choices": list(dial.choices),
            }
            for _key, _title, dials in service.body_dial_groups()
            for dial in dials
        ]
        _emit(
            args,
            rows,
            "\n".join(
                f"{row['group']:12s} {row['key']:18s} {row['label']} "
                + (
                    "(" + " / ".join(row["choices"]) + ")"
                    if row["kind"] == "choice"
                    else f"({row['minimum']}..{row['maximum']})"
                )
                for row in rows
            ),
        )
        return EXIT_OK
    if args.presets:
        rows = [{"key": key, "title": title} for key, title in service.body_presets()]
        _emit(args, rows, "\n".join(f"{row['key']:12s} {row['title']}" for row in rows))
        return EXIT_OK
    if args.breast_shapes:
        from core.romance.body import breast_preset_titles

        rows = [{"key": key, "title": title} for key, title in breast_preset_titles("en")]
        _emit(args, rows, "\n".join(f"{row['key']:10s} {row['title']}" for row in rows))
        return EXIT_OK
    if args.poses:
        rows = [{"key": key, "title": title} for key, title in service.body_poses()]
        _emit(args, rows, "\n".join(f"{row['key']:14s} {row['title']}" for row in rows))
        return EXIT_OK
    if args.cameras:
        rows = [
            {"key": key, "title": title, "azimuth": azimuth, "elevation": elevation}
            for key, title, azimuth, elevation in (
                (key, title, *service.body_camera_preset(key))
                for key, title in service.body_camera_presets()
            )
        ]
        _emit(
            args,
            rows,
            "\n".join(
                f"{row['key']:14s} {row['title']:14s} "
                f"azimuth {row['azimuth']:.0f}°, height {row['elevation']:.0f}°"
                for row in rows
            ),
        )
        return EXIT_OK
    if args.regions:
        rows = [{"key": key, "title": title} for key, title in service.body_model_region_titles()]
        _emit(args, rows, "\n".join(f"{row['key']:14s} {row['title']}" for row in rows))
        return EXIT_OK
    if args.part_shapes:
        rows = [{"key": key, "title": title} for key, title in service.body_model_part_shapes()]
        _emit(args, rows, "\n".join(f"{row['key']:14s} {row['title']}" for row in rows))
        return EXIT_OK

    # -- the character engine's templates and persistence ------------------
    if args.templates:
        rows = [{"key": key, "title": title} for key, title in service.character_templates()]
        _emit(args, rows, "\n".join(f"{row['key']:10s} {row['title']}" for row in rows))
        return EXIT_OK
    if args.body_presets:
        rows = [{"key": key, "title": title} for key, title in service.body_preset_names()]
        _emit(args, rows, "\n".join(f"{row['key']:20s} {row['title']}" for row in rows))
        return EXIT_OK
    if args.engine_status:
        _emit(args, service.character_engine_status(), _describe_engine_status(service))
        return EXIT_OK
    if args.body_config:
        config = service.character_body_config(args.character_id)
        if config is None:
            _emit(args, {"saved": False}, "This character has no saved body yet.")
            return EXIT_OK
        body_payload = {
            "saved": True,
            "template_id": config.template_id,
            "character_id": config.character_id,
            "preset_id": config.preset_id,
            "engine_version": config.engine_version,
            "config_version": config.config_version,
            "last_modified": config.last_modified,
        }
        _emit(args, body_payload, _describe_body_config(config))
        return EXIT_OK

    # -- the four ready-made figures (the studio's default) ----------------
    if args.figures:
        rows = [
            {
                "slot": slot,
                "title": title,
                "imported": imported,
                "summary": service.figure_slot_summary(slot),
            }
            for slot, title, imported in service.figure_slots()
        ]
        active = args.figure or (
            service.character_figure_slot(args.character_id) if args.character_id else ""
        )
        text = "\n".join(
            ("* " if row["slot"] == active else "  ")
            + f"{row['slot']:8s} {row['title']:8s} {row['summary']}"
            for row in rows
        )
        _emit(args, rows, text)
        return EXIT_OK

    figure_slot = args.figure or (
        service.character_figure_slot(args.character_id) if args.character_id else ""
    )
    if args.import_figure:
        if not figure_slot:
            print(
                "romance: --import-figure needs a --figure slot or a character id",
                file=sys.stderr,
            )
            return EXIT_USAGE
        try:
            entry = service.import_figure_model(
                figure_slot, args.import_figure, origin=args.figure_source
            )
        except Exception as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
        _emit(
            args,
            {"slot": figure_slot, "filename": entry.filename, "source": entry.source},
            f"Imported into the {figure_slot} figure: {entry.filename}",
        )
        return EXIT_OK
    if args.clear_figure:
        if not figure_slot:
            print(
                "romance: --clear-figure needs a --figure slot or a character id",
                file=sys.stderr,
            )
            return EXIT_USAGE
        removed = service.clear_figure_slot(figure_slot)
        message = (
            f"Removed the imported model from the {figure_slot} figure."
            if removed
            else f"The {figure_slot} figure had no imported model."
        )
        _emit(args, {"slot": figure_slot, "removed": removed}, message)
        return EXIT_OK

    params = service.body_parameters(args.character_id, preset=args.preset)
    if figure_slot and not args.preset:
        params = service.figure_slot_parameters(figure_slot).with_changes(
            name=params.name or service.figure_slot_parameters(figure_slot).name
        )
    if args.template:
        try:
            params = service.set_character_body_template(args.character_id, args.template)
        except KeyError as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
    if args.restore_body:
        saved = service.character_body_parameters(args.character_id)
        if saved is not None:
            params = saved
    if args.load_preset:
        loaded = service.apply_body_preset_instance(params, args.load_preset)
        if loaded is None:
            print(f"romance: no such body preset: {args.load_preset!r}", file=sys.stderr)
            return EXIT_USAGE
        params = loaded
    if args.breast_shape:
        from core.romance.body import breast_preset_changes

        try:
            params = service.set_body_dials(
                params, breast_preset_changes(args.breast_shape)
            )
        except KeyError as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
    if args.pose:
        try:
            params = service.set_body_pose(params, args.pose)
        except KeyError as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
    if args.pose_text:
        params, note = service.apply_body_pose_instruction(params, args.pose_text)
        print(note, file=sys.stderr)
    changes: dict[str, Any] = {}
    for item in args.set:
        key, _, value = item.partition("=")
        if not key or not value:
            print(f"romance: --set wants KEY=VALUE, got {item!r}", file=sys.stderr)
            return EXIT_USAGE
        changes[key.strip()] = _coerce(value.strip())
    try:
        params = service.set_body_dials(params, changes)
    except (KeyError, ValueError) as error:
        print(f"romance: {error}", file=sys.stderr)
        return EXIT_USAGE

    payload: dict[str, Any] = {
        "character_id": args.character_id,
        "build": params.build,
        "summary": service.body_summary(params),
        "dials": service.body_values(params),
    }

    # -- an imported or edited model (the body is a mesh, not only the dials) --
    mesh: Any = None
    if args.model:
        try:
            mesh = service.load_body_model(args.model)
        except Exception as error:  # a bad file is reported, never a crash
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
        payload["model"] = {"source": args.model, "summary": service.body_model_summary(mesh)}
    elif args.model_from_figure:
        mesh = (
            service.figure_slot_mesh(figure_slot)
            if figure_slot
            else service.body_model_from_figure(params)
        )
        payload["model"] = {
            "source": figure_slot or "figure",
            "summary": service.body_model_summary(mesh),
        }
    if mesh is not None and args.edit_part and (args.scale or args.move or args.rotate_part):
        scale = _vector(args.scale, "scale") if args.scale else None
        move = _vector(args.move, "move") if args.move else None
        rotate = _vector(args.rotate_part, "rotate") if args.rotate_part else None
        if (args.scale and scale is None) or (args.move and move is None) or (
            args.rotate_part and rotate is None
        ):
            return EXIT_USAGE
        try:
            mesh = service.edit_body_model_region(
                mesh, params, args.edit_part, scale=scale, move=move, rotate=rotate
            )
        except Exception as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
        payload["edited"] = args.edit_part
        payload["model"]["summary"] = service.body_model_summary(mesh)
    if mesh is not None and args.add_shape:
        centre = _vector(args.at, "at")
        if centre is None:
            centre = _region_centre(service, params, args.edit_part)
        try:
            mesh = service.add_body_model_part(
                mesh, shape=args.add_shape, centre=centre, size=float(args.part_size)
            )
        except Exception as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
        payload["added"] = {"shape": args.add_shape, "centre": list(centre)}
        payload["model"]["summary"] = service.body_model_summary(mesh)
    if mesh is not None and args.save_model:
        try:
            saved = service.export_body_model(mesh, args.save_model)
        except Exception as error:
            print(f"romance: {error}", file=sys.stderr)
            return EXIT_USAGE
        payload["saved_model"] = str(saved)

    if args.summary:
        _emit(args, payload, payload["summary"])
        return EXIT_OK

    if args.render:
        from pathlib import Path

        azimuth = float(args.azimuth)
        elevation = float(args.elevation)
        if args.camera:
            try:
                azimuth, elevation = service.body_camera_preset(args.camera)
            except KeyError as error:
                print(f"romance: {error}", file=sys.stderr)
                return EXIT_USAGE
        target = Path(args.render)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(
            service.render_body(
                params,
                view=args.view,
                azimuth=azimuth,
                elevation=elevation,
                zoom=float(args.zoom),
                light_scale=float(args.light),
                mesh=mesh,
            )
        )
        payload["render"] = str(target)
        payload["camera"] = {
            "azimuth": azimuth,
            "elevation": elevation,
            "zoom": float(args.zoom),
        }
        payload["light"] = float(args.light)
    if args.use_as_picture:
        if not args.character_id:
            print("romance: --use-as-picture needs a character id", file=sys.stderr)
            return EXIT_USAGE
        if mesh is not None:
            print(
                "romance: --use-as-picture stores the built figure's portrait; "
                "use --save-model to keep an edited model, then --model to re-open it.",
                file=sys.stderr,
            )
        result = service.use_body_as_avatar(args.character_id, params)
        payload["picture"] = str(result.path)
    if args.save_body:
        if not args.character_id:
            print("romance: --save-body needs a character id", file=sys.stderr)
            return EXIT_USAGE
        config = service.save_character_body(args.character_id, params)
        payload["saved_body"] = {
            "template_id": config.template_id,
            "engine_version": config.engine_version,
        }
    if args.save_preset:
        preset = service.save_body_preset_for(
            args.save_preset, args.save_preset, service.character_body_template(
                args.character_id
            ),
            params,
        )
        payload["saved_preset"] = preset.preset_id
    _emit(args, payload, payload["summary"])
    return EXIT_OK


def _describe_engine_status(service: Any) -> str:
    """A readable, honest engine status (what it can and cannot do)."""
    status = service.character_engine_status()
    lines = [
        "FR-CCE character engine",
        f"  templates : {', '.join(status['templates'])}",
        f"  parameters: {status['parameters']} in {len(status['groups'])} groups",
        f"  version   : {status['engine_version']} (config {status['config_version']})",
        "  materials :",
    ]
    for name, supported in status["materials"].items():
        lines.append(f"    {'yes' if supported else ' no'} {name}")
    lines.append(f"  {status['honesty']}")
    return "\n".join(lines)


def _describe_body_config(config: Any) -> str:
    """A readable view of one character's saved body configuration."""
    return "\n".join(
        [
            f"Character {config.character_id}",
            f"  template      : {config.template_id}",
            f"  preset        : {config.preset_id or '(none)'}",
            f"  engine version: {config.engine_version}",
            f"  config version: {config.config_version}",
            f"  last modified : {config.last_modified}",
        ]
    )


def _vector(text: str, name: str) -> tuple[float, float, float] | None:
    """Read a ``X,Y,Z`` triple; a blank string is the identity (zeros), else refuse."""
    if not text:
        return (0.0, 0.0, 0.0)
    parts = [item.strip() for item in text.replace(" ", "").split(",")]
    if len(parts) != 3:
        print(f"romance: --{name} wants X,Y,Z, got {text!r}", file=sys.stderr)
        return None
    try:
        return (float(parts[0]), float(parts[1]), float(parts[2]))
    except ValueError:
        print(f"romance: --{name} wants numbers, got {text!r}", file=sys.stderr)
        return None


def _region_centre(service: Any, params: Any, region_key: str) -> tuple[float, float, float]:
    """The centre of a named region, so a new part lands where that part is."""
    for region in service.body_model_region_objects(params):
        if region.key == region_key:
            return tuple(region.centre)  # type: ignore[return-value]
    return (0.0, float(params.height) * 0.5, 0.0)


def _coerce(text: str) -> Any:
    """Read a ``--set`` value as a number when it looks like one, else as text."""
    try:
        return float(text)
    except ValueError:
        return text


def run_model(args: argparse.Namespace) -> int:
    """Drive the companion model through the same router the window uses."""
    service = _service(args)
    action = "unload" if args.unload else "test" if args.test else "load" if args.load else "check"
    if action == "load":
        result = service.load_model(args.key)
        payload = {"action": action, "ok": bool(result.ok), "detail": result.describe()}
        _emit(args, payload, f"load: {result.describe()}")
        return EXIT_OK if result.ok else EXIT_REFUSED
    if action == "test":
        result = service.test_model(args.key)
        payload = {"action": action, "ok": bool(result.ok), "detail": result.describe()}
        _emit(args, payload, f"test: {result.describe()}")
        return EXIT_OK if result.ok else EXIT_REFUSED
    if action == "unload":
        result = service.unload_model(args.key)
        payload = {"action": action, "ok": bool(result.ok), "detail": result.describe()}
        _emit(args, payload, f"unload: {result.describe()}")
        return EXIT_OK if result.ok else EXIT_REFUSED
    health = service.model_health(args.key)
    if health is None:
        payload = {"action": action, "available": False, "detail": "no model subsystem"}
        _emit(args, payload, "The model subsystem is not available on this build.")
        return EXIT_REFUSED
    payload = {
        "action": action,
        "key": health.key,
        "ready": health.ready,
        "loaded": health.loaded,
        "runtime": health.runtime,
        "detail": health.detail,
        "hint": health.hint,
    }
    _emit(args, payload, health.describe())
    return EXIT_OK if health.ready else EXIT_REFUSED


def run_show(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.character(args.character_id)
    character = bundle.character
    payload = {
        "character_id": bundle.id,
        "name": character.name,
        "nickname": character.nickname,
        "role": character.role,
        "fictional_age": character.fictional_age,
        "adult_eligible": character.adult_eligible,
        "gender": character.gender,
        "biography": character.biography,
        "nationality": character.nationality,
        "languages": list(character.languages),
        "kinship": character.kinship,
        "interests": list(bundle.interests()),
        "default_mode": character.default_mode,
        "model_key": character.model_key,
        "favorite": character.favorite,
        "archived": character.archived,
    }
    lines = [f"{character.name} ({bundle.id})"]
    for key, value in payload.items():
        if key in {"character_id", "name"}:
            continue
        if value not in ("", None, [], ()):
            lines.append(f"  {key}: {value}")
    _emit(args, payload, "\n".join(lines))
    return EXIT_OK


def run_discover(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.discover_examples()
    payload = [
        {"name": draft.name, "nickname": draft.nickname, "gender": draft.gender,
         "fictional_age": draft.fictional_age, "present": present}
        for draft, present in rows
    ]
    if not payload:
        _emit(args, [], "This build ships no example companions.")
        return EXIT_OK
    lines = [
        f"{'✓' if row['present'] else '＋'} {row['name']}"
        + (f" ({row['nickname']})" if row["nickname"] else "")
        + f" — {row['fictional_age']}, {row['gender']}"
        for row in payload
    ]
    _emit(args, payload, "\n".join(lines))
    return EXIT_OK


def run_add_example(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.add_example(args.name)
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name},
        f"Added {bundle.name} ({bundle.id}).",
    )
    return EXIT_OK


def run_library_categories(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.library_categories()
    payload = [
        {"key": key, "title": title, "icon": icon, "summary": summary}
        for key, title, icon, summary in rows
    ]
    lines = [f"{icon} {title} [{key}] — {summary}" for key, title, icon, summary in rows]
    _emit(args, payload, "\n".join(lines) or "No archetypes are shipped.")
    return EXIT_OK


def run_library(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.library_rows(category=args.category, search=args.search)
    payload = [row.__dict__ for row in rows]
    lines = [f"{row.label()}\n    {row.blurb}" for row in rows]
    _emit(args, payload, "\n".join(lines) or "No library companions match.")
    return EXIT_OK


def run_add_library(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.add_library_character(args.name)
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name},
        f"Added {bundle.name} ({bundle.id}).",
    )
    return EXIT_OK


def run_open_library(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.open_library_character(args.name)
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name},
        f"{bundle.name} is ready to talk ({bundle.id}).",
    )
    return EXIT_OK


def run_seed_library(args: argparse.Namespace) -> int:
    service = _service(args)
    created = service.seed_library_category(args.category)
    scope = args.category or "every archetype"
    _emit(args, {"created": created}, f"Created {created} companion(s) for {scope}.")
    return EXIT_OK


def run_persona_categories(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.persona_library_categories()
    payload = [
        {"key": key, "title": title, "icon": icon, "summary": summary}
        for key, title, icon, summary in rows
    ]
    lines = [f"{icon} {title} [{key}] — {summary}" for key, title, icon, summary in rows]
    _emit(args, payload, "\n".join(lines) or "No persona archetypes are shipped.")
    return EXIT_OK


def run_persona_library(args: argparse.Namespace) -> int:
    service = _service(args)
    rows = service.library_rows(category=args.category, search=args.search, role=ROLE_USER)
    payload = [row.__dict__ for row in rows]
    lines = [f"{row.label()}\n    {row.blurb}" for row in rows]
    _emit(args, payload, "\n".join(lines) or "No ready-made personas match.")
    return EXIT_OK


def run_add_persona_library(args: argparse.Namespace) -> int:
    service = _service(args)
    bundle = service.add_persona_library_character(args.name)
    service.activate_persona(bundle.id)
    _emit(
        args,
        {"character_id": bundle.id, "name": bundle.name},
        f"Now speaking as {bundle.name} ({bundle.id}).",
    )
    return EXIT_OK


def run_seed_persona_library(args: argparse.Namespace) -> int:
    service = _service(args)
    created = service.seed_persona_library_category(args.category)
    scope = args.category or "every archetype"
    _emit(args, {"created": created}, f"Created {created} persona(s) for {scope}.")
    return EXIT_OK


def run_favorite(args: argparse.Namespace) -> int:
    bundle = _service(args).set_favorite(args.character_id, True)
    _emit(args, {"character_id": bundle.id}, f"Starred {bundle.name}.")
    return EXIT_OK


def run_unfavorite(args: argparse.Namespace) -> int:
    bundle = _service(args).set_favorite(args.character_id, False)
    _emit(args, {"character_id": bundle.id}, f"Un-starred {bundle.name}.")
    return EXIT_OK


def run_archive(args: argparse.Namespace) -> int:
    bundle = _service(args).archive_character(args.character_id)
    _emit(args, {"character_id": bundle.id}, f"Archived {bundle.name}.")
    return EXIT_OK


def run_restore(args: argparse.Namespace) -> int:
    bundle = _service(args).restore_character(args.character_id)
    _emit(args, {"character_id": bundle.id}, f"Restored {bundle.name}.")
    return EXIT_OK


def run_delete(args: argparse.Namespace) -> int:
    report = _service(args).delete_character(args.character_id, choice=args.choice)
    payload = report.to_primitive() if hasattr(report, "to_primitive") else {"character_id": args.character_id, "choice": args.choice}
    _emit(args, payload, f"Deleted {args.character_id} ({args.choice}).")
    return EXIT_OK


def run_export(args: argparse.Namespace) -> int:
    path = _service(args).export_character(args.character_id, args.destination)
    _emit(args, {"path": str(path)}, f"Exported to {path}.")
    return EXIT_OK


def run_import(args: argparse.Namespace) -> int:
    bundle = _service(args).import_character(args.source, name=args.name)
    _emit(args, {"character_id": bundle.id, "name": bundle.name}, f"Imported {bundle.name} ({bundle.id}).")
    return EXIT_OK


def _stream_reply(service: Any, conversation_id: str, message: str, *, mode: str = "") -> Any:
    """Stream one turn to stdout, so a long answer is read as it is written.

    The headless twin of the window's live bubble: each piece of the reply is
    written as it arrives (no trailing newline until the turn ends), and the exit
    code matches the non-streaming path. With ``--json`` the pieces are not
    interleaved with machine output, so the whole reply is printed once at the end.
    """
    final = None
    printed = False
    for event in service.send_stream(conversation_id, message, mode=mode):
        if event.is_delta:
            print(event.text, end="", flush=True)
            printed = True
        else:
            final = event
    if printed:
        print()
    return final


def run_chat(args: argparse.Namespace) -> int:
    service = _service(args)
    conversation_id = args.conversation
    if not conversation_id:
        conversation = service.start_conversation(
            args.character_id, title=args.title, mode=args.mode or "general"
        )
        conversation_id = conversation.record_id
    if not args.as_json:
        final = _stream_reply(service, conversation_id, args.message, mode=args.mode)
        return _report_stream(args, final)
    result = service.send(conversation_id, args.message, mode=args.mode)
    if result.refused:
        _emit(args, {"refused": True, "reason": result.reason}, f"Refused: {result.reason}")
        return EXIT_REFUSED
    if not result.ok:
        _emit(args, {"ok": False, "error": result.error}, f"No answer: {result.error}")
        return EXIT_UNAVAILABLE
    payload = {
        "conversation_id": conversation_id,
        "reply": result.reply,
        "speaker": result.speakers[0] if result.speakers else "",
    }
    _emit(args, payload, f"{payload['speaker']}: {result.reply}")
    return EXIT_OK


def _report_stream(args: argparse.Namespace, final: Any) -> int:
    """Report a streamed turn's end honestly and return the CLI exit code."""
    if final is None:
        print("No answer: the model returned nothing.")
        return EXIT_UNAVAILABLE
    if final.kind == "refused":
        print(f"\nRefused: {final.reason}")
        return EXIT_REFUSED
    if final.kind != "done":
        print(f"\nNo answer: {final.reason or 'the model returned nothing'}")
        return EXIT_UNAVAILABLE
    return EXIT_OK


def run_send(args: argparse.Namespace) -> int:
    service = _service(args)
    if not args.as_json:
        final = _stream_reply(service, args.conversation_id, args.message, mode=args.mode)
        return _report_stream(args, final)
    result = service.send(args.conversation_id, args.message, mode=args.mode)
    if result.refused:
        _emit(args, {"refused": True, "reason": result.reason}, f"Refused: {result.reason}")
        return EXIT_REFUSED
    if not result.ok:
        _emit(args, {"ok": False, "error": result.error}, f"No answer: {result.error}")
        return EXIT_UNAVAILABLE
    _emit(args, {"reply": result.reply}, f"{result.speakers[0] if result.speakers else ''}: {result.reply}")
    return EXIT_OK


def run_history(args: argparse.Namespace) -> int:
    turns = _service(args).messages(args.conversation_id, limit=args.limit or None)
    payload = [{"role": t.role, "speaker": getattr(t, "speaker", ""), "content": t.content} for t in turns]
    text = "\n".join(
        f"[{t['role']}] {t['speaker'] + ': ' if t['speaker'] else ''}{t['content']}" for t in payload
    )
    _emit(args, payload, text or "(no messages)")
    return EXIT_OK


def run_conversations(args: argparse.Namespace) -> int:
    rows = _service(args).conversations_for(args.character_id)
    payload = [
        {
            "conversation_id": r.conversation_id,
            "title": r.title,
            "mode": r.mode,
            "message_count": r.message_count,
            "last_active": r.last_active,
        }
        for r in rows
    ]
    text = "\n".join(f"{r['conversation_id']}  {r['title']}  [{r['mode']}]  {r['message_count']} msgs" for r in payload)
    _emit(args, payload, text or "(no conversations)")
    return EXIT_OK


def run_recent(args: argparse.Namespace) -> int:
    rows = _service(args).recent_conversations(limit=args.limit)
    payload = [
        {"conversation_id": r.conversation_id, "title": r.title, "character_id": r.character_id, "message_count": r.message_count}
        for r in rows
    ]
    text = "\n".join(f"{r['conversation_id']}  {r['title']}  ({r['message_count']} msgs)" for r in payload)
    _emit(args, payload, text or "(no conversations)")
    return EXIT_OK


def run_relationship(args: argparse.Namespace) -> int:
    snapshot = _service(args).relationship(args.character_id)
    payload = {
        "character_id": args.character_id,
        "stage": snapshot.stage,
        "stage_title": snapshot.stage_title,
        "overall": snapshot.overall,
        "dimensions": snapshot.dimensions,
        "event_count": snapshot.event_count,
    }
    _emit(args, payload, snapshot.describe())
    return EXIT_OK


def run_milestones(args: argparse.Namespace) -> int:
    events = _service(args).relationship_history(args.character_id)
    payload = [
        {"kind": e.kind, "title": getattr(e, "title", ""), "occurred_at": getattr(e, "occurred_at", ""), "message_id": getattr(e, "message_id", "")}
        for e in events
    ]
    text = "\n".join(f"{e['occurred_at']}  {e['title'] or e['kind']}" for e in payload)
    _emit(args, payload, text or "(no milestones yet)")
    return EXIT_OK


def run_reset_relationship(args: argparse.Namespace) -> int:
    snapshot = _service(args).reset_relationship(args.character_id)
    _emit(args, {"stage": snapshot.stage}, f"Relationship reset to {snapshot.stage_title}.")
    return EXIT_OK


def run_memories(args: argparse.Namespace) -> int:
    memories = _service(args).memories(args.character_id)
    payload = [
        {"memory_id": m.record_id, "kind": m.kind, "content": m.content, "importance": m.importance, "created_at": m.created_at}
        for m in memories
    ]
    text = "\n".join(f"{m['memory_id']}  [{m['kind']}]  {m['content']}" for m in payload)
    _emit(args, payload, text or "(no memories)")
    return EXIT_OK


def run_recall(args: argparse.Namespace) -> int:
    recalled = _service(args).recall(args.character_id, args.query, limit=args.limit)
    payload = [
        {"memory_id": m.memory_id, "kind": m.kind, "content": m.content, "score": m.score}
        for m in recalled
    ]
    text = "\n".join(f"{m['score']:.3f}  [{m['kind']}]  {m['content']}" for m in payload)
    _emit(args, payload, text or "(nothing relevant)")
    return EXIT_OK


def run_remember(args: argparse.Namespace) -> int:
    memory = _service(args).add_memory(
        args.character_id, args.kind, args.content, importance=args.importance
    )
    _emit(args, {"memory_id": memory.record_id}, f"Remembered ({memory.record_id}).")
    return EXIT_OK


def run_forget(args: argparse.Namespace) -> int:
    _service(args).forget_memory(args.memory_id)
    _emit(args, {"memory_id": args.memory_id}, "Forgotten.")
    return EXIT_OK


def run_export_memories(args: argparse.Namespace) -> int:
    export = _service(args).export_memories(args.character_id)
    payload = export.to_primitive() if hasattr(export, "to_primitive") else {"memories": []}
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return EXIT_OK


def run_scenarios(args: argparse.Namespace) -> int:
    rows = _service(args).scenarios()
    payload = [
        {"scenario_id": r.scenario_id, "title": r.title, "category": r.category, "category_label": r.category_label, "content_level": r.content_level, "participants": r.participant_count}
        for r in rows
    ]
    text = "\n".join(f"{r['scenario_id']}  {r['title']}  [{r['category_label']}]" for r in payload)
    _emit(args, payload, text or "(no scenarios)")
    return EXIT_OK


def run_scenario(args: argparse.Namespace) -> int:
    service = _service(args)
    scenario = service.create_scenario(
        args.title,
        category=args.category,
        description=args.description,
        location=args.location,
    )
    scenario_id = scenario.record_id
    if args.character:
        service.roleplay.add_participant(scenario_id, args.character)
    _emit(args, {"scenario_id": scenario_id}, f"Created scenario {scenario_id}.")
    return EXIT_OK


def run_voices(args: argparse.Namespace) -> int:
    options = _service(args).voices(
        engine=args.engine or None, language=args.language or None
    )
    payload = [
        {"key": o.key, "label": o.label, "engine": o.engine, "language": o.language, "source": o.source}
        for o in options
    ]
    text = "\n".join(f"{o['key']}  {o['label']}  [{o['engine']}/{o['language']}]" for o in payload)
    _emit(args, payload, text or "(no voices installed — install espeak-ng, Piper, or Qwen3-TTS)")
    return EXIT_OK


def run_set_voice(args: argparse.Namespace) -> int:
    changes: dict[str, Any] = {}
    if args.engine:
        changes["engine"] = args.engine
    if args.voice_key:
        changes["voice_key"] = args.voice_key
    if args.language:
        changes["language"] = args.language
    if args.speed is not None:
        changes["speed"] = args.speed
    if args.pitch is not None:
        changes["pitch"] = args.pitch
    if args.volume is not None:
        changes["volume"] = args.volume
    if args.mood:
        changes["mood"] = args.mood
    if args.enable:
        changes["enabled"] = True
    if args.disable:
        changes["enabled"] = False
    _service(args).set_voice(args.character_id, **changes)
    _emit(args, {"character_id": args.character_id, "changes": changes}, "Voice updated.")
    return EXIT_OK


def run_safety(args: argparse.Namespace) -> int:
    status = _service(args).safety_status()
    text = "\n".join(f"{k}: {v}" for k, v in status.items())
    _emit(args, status, text)
    return EXIT_OK


def run_adult(args: argparse.Namespace) -> int:
    service = _service(args)
    if args.adult_off:
        enabled = service.set_adult_mode(False)
        _emit(args, {"adult_mode": enabled}, "Adult mode is off.")
        return EXIT_OK
    if not args.adult_on:
        _emit(args, {"adult_mode": service.safety_status().get("adult_mode")}, "Use --on or --off.")
        return EXIT_USAGE
    try:
        enabled = service.set_adult_mode(True, confirmed=args.confirm)
    except Exception as error:
        _emit(args, {"adult_mode": False, "reason": str(error)}, f"Refused: {error}")
        return EXIT_REFUSED
    _emit(args, {"adult_mode": enabled}, "Adult mode is on." if enabled else "Adult mode stayed off.")
    return EXIT_OK


def run_boundary(args: argparse.Namespace) -> int:
    _service(args).add_boundary(args.character_id, args.value)
    _emit(args, {"character_id": args.character_id, "value": args.value}, "Boundary added.")
    return EXIT_OK


def run_files(args: argparse.Namespace) -> int:
    service = _service(args)
    summary = service.character_file_summary(args.character_id)
    payload = {
        "character_id": summary.character_id,
        "directory": str(summary.directory),
        "profile": summary.profile_exists,
        "knowledge_chunks": summary.knowledge_chunks,
        "knowledge_bytes": summary.knowledge_bytes,
        "facts": summary.facts,
        "exchanges": summary.exchanges,
    }
    _emit(args, payload, summary.describe())
    return EXIT_OK


def run_knowledge(args: argparse.Namespace) -> int:
    written = _service(args).add_character_knowledge(args.character_id, args.title, args.text)
    _emit(
        args,
        {"character_id": args.character_id, "chunks": written},
        f"Added {written} knowledge chunk(s) to {args.character_id}.",
    )
    return EXIT_OK


def run_knowledge_pack(args: argparse.Namespace) -> int:
    service = _service(args)
    languages = tuple(args.lang) if args.lang else None
    report = service.build_character_knowledge_pack(
        args.character_id,
        target_mb=args.target_mb,
        languages=languages,
        reset=args.reset,
    )
    _emit(args, report.as_dict(), report.describe())
    return EXIT_OK


def run_knowledge_status(args: argparse.Namespace) -> int:
    stats = _service(args).character_knowledge_pack_stats(args.character_id)
    if not stats.get("present"):
        _emit(
            args,
            {"present": False, "character_id": args.character_id},
            f"{args.character_id}: no knowledge base yet.",
        )
        return EXIT_OK
    sections = ", ".join(f"{k} {v}" for k, v in sorted((stats.get("sections") or {}).items()))
    text = (
        f"{args.character_id}: {stats.get('size_mb', 0)} MB, "
        f"{stats.get('chunks', 0)} chunk(s), {stats.get('documents', 0)} document(s)"
        f"{' (indexed)' if stats.get('indexed') else ''}\n"
        f"  Languages: {', '.join(stats.get('languages', ())) or '(none)'}\n"
        f"  Sections: {sections}\n"
        f"  Folder: {stats.get('dir', '')}"
    )
    _emit(args, stats, text)
    return EXIT_OK


def run_facts(args: argparse.Namespace) -> int:
    facts = _service(args).character_facts(args.character_id)
    _emit(args, list(facts), "\n".join(f"- {fact}" for fact in facts) or "No facts yet.")
    return EXIT_OK


def run_remember_fact(args: argparse.Namespace) -> int:
    added = _service(args).remember_character_fact(args.character_id, args.text)
    note = "Remembered." if added else "Already known."
    _emit(args, {"character_id": args.character_id, "added": added}, note)
    return EXIT_OK


def run_forget_fact(args: argparse.Namespace) -> int:
    removed = _service(args).forget_character_fact(args.character_id, args.text)
    note = "Forgotten." if removed else "No such fact."
    _emit(args, {"character_id": args.character_id, "removed": removed}, note)
    return EXIT_OK


def run_recall_facts(args: argparse.Namespace) -> int:
    recall = _service(args).character_recall(args.character_id)
    _emit(args, list(recall), "\n".join(f"- {line}" for line in recall) or "Nothing remembered yet.")
    return EXIT_OK


_HANDLERS = {
    "status": run_status,
    "modes": run_modes,
    "model": run_model,
    "personas": run_personas,
    "new-persona": run_new_persona,
    "use-persona": run_use_persona,
    "avatar": run_avatar,
    "body": run_body,
    "characters": run_characters,
    "new": run_new,
    "show": run_show,
    "discover": run_discover,
    "add-example": run_add_example,
    "library-categories": run_library_categories,
    "library": run_library,
    "add-library": run_add_library,
    "open-library": run_open_library,
    "seed-library": run_seed_library,
    "persona-categories": run_persona_categories,
    "persona-library": run_persona_library,
    "add-persona-library": run_add_persona_library,
    "seed-persona-library": run_seed_persona_library,
    "favorite": run_favorite,
    "unfavorite": run_unfavorite,
    "archive": run_archive,
    "restore": run_restore,
    "delete": run_delete,
    "export": run_export,
    "import": run_import,
    "chat": run_chat,
    "send": run_send,
    "history": run_history,
    "conversations": run_conversations,
    "recent": run_recent,
    "relationship": run_relationship,
    "milestones": run_milestones,
    "reset-relationship": run_reset_relationship,
    "memories": run_memories,
    "recall": run_recall,
    "remember": run_remember,
    "forget": run_forget,
    "export-memories": run_export_memories,
    "scenarios": run_scenarios,
    "scenario": run_scenario,
    "voices": run_voices,
    "set-voice": run_set_voice,
    "safety": run_safety,
    "adult": run_adult,
    "boundary": run_boundary,
    "files": run_files,
    "knowledge": run_knowledge,
    "knowledge-pack": run_knowledge_pack,
    "knowledge-status": run_knowledge_status,
    "facts": run_facts,
    "remember-fact": run_remember_fact,
    "forget-fact": run_forget_fact,
    "recall-facts": run_recall_facts,
}


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(list(argv) if argv is not None else sys.argv[1:])
    handler = _HANDLERS.get(args.command)
    if handler is None:
        print(f"unknown command: {args.command}", file=sys.stderr)
        return EXIT_USAGE
    try:
        return handler(args)
    except _DOMAIN_ERRORS as error:
        if getattr(args, "as_json", False):
            print(json.dumps({"error": str(error)}, ensure_ascii=False))
        else:
            print(f"error: {error}", file=sys.stderr)
        return EXIT_REFUSED
    except FileNotFoundError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except Exception as error:  # pragma: no cover - unexpected
        print(f"unexpected failure: {type(error).__name__}: {error}", file=sys.stderr)
        return EXIT_FAILURE


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
