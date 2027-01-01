"""Menu-driven front end used by the portable build and by developers alike.

Each action delegates to the module that already owns the behaviour
(``main`` demo, ``ml`` pipeline, ``ml.llm`` trainer, ``evaluation`` suite), so
the menu adds a friendly entry point without duplicating logic.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Sequence

from core.paths import artifacts_dir, data_dir, default_checkpoint

Action = Callable[[Sequence[str]], int]


def _run_module(module_name: str, argv: Sequence[str]) -> int:
    """Import ``module_name`` and run its ``main(argv)``."""
    module = importlib.import_module(module_name)
    main = module.main
    return int(main(list(argv)))


def missing_dependency_message(error: ModuleNotFoundError) -> str:
    """An actionable message for a missing third-party import."""
    name = (error.name or "").split(".")[0]
    lines = [f"Missing dependency: {name!r}."]
    if name in {"numpy", "requests"}:
        lines.append("Install the runtime requirements first:")
        lines.append("    python -m pip install -r requirements.txt")
    return "\n".join(lines)


def run_demo(argv: Sequence[str] = ()) -> int:
    """Run the small local cognitive-loop demonstration."""
    if argv:
        print("The demo takes no arguments.")
        return 1
    module = importlib.import_module("main")
    module.main()
    return 0


def run_ml(argv: Sequence[str] = ()) -> int:
    """Run the machine-learning pipeline, saving artifacts to the data folder."""
    args = list(argv)
    if "--save-dir" not in args:
        args += ["--save-dir", str(artifacts_dir())]
    return _run_module("ml.__main__", args)


def run_llm(argv: Sequence[str] = ()) -> int:
    """Train the in-project language model -- now through the Training Center.

    The scattered trainer commands were consolidated: every language-model
    option lives in the Training Center, so this is a thin alias that maps the
    old flags onto ``training-center lm-train``. ``--resume`` is the engine's
    own default (``--fresh`` is the opt-out).
    """
    args = list(argv)
    fresh = "--fresh" in args
    args = [a for a in args if a != "--fresh"]
    if "--resume" in args:
        args = [a for a in args if a != "--resume"]
    mapped = _llm_args_to_training_center(args)
    if fresh:
        mapped.append("--fresh")
    return run_training_center(["lm-train", *mapped])


#: Old language-model flags mapped onto the Training Center's ``lm-train`` parser.
_LLM_FLAG_MAP = {
    "--steps": "--steps",
    "--preset": "--preset",
    "--tokenizer-kind": "--tokenizer-kind",
    "--repeats": "--repeats",
    "--seed": "--seed",
    "--weight-decay": "--weight-decay",
    "--lr-schedule": "--lr-schedule",
    "--accum-steps": "--accum-steps",
    "--kb-max-chunks": "--kb-max-chunks",
    "--llm-shards": "--shards",
    "--llm-sessions": "--sessions",
    "--llm-characters": "--include-characters",
    "--llm-character-corpus": "--include-character-corpus",
}


def _llm_args_to_training_center(argv: Sequence[str]) -> list[str]:
    """Translate the old ``ml.llm`` flags onto ``training-center lm-train``."""
    out: list[str] = []
    for arg in argv:
        name, sep, value = arg.partition("=")
        if name in _LLM_FLAG_MAP:
            mapped = _LLM_FLAG_MAP[name]
            out.append(f"{mapped}{sep}{value}" if sep else mapped)
        else:
            out.append(arg)
    return out


def run_petroleum(argv: Sequence[str] = ()) -> int:
    """Train the policy and brain on every petroleum-engineering discipline."""
    args = list(argv)
    if "--save-dir" not in args:
        args += ["--save-dir", str(artifacts_dir() / "petroleum")]
    return _run_module("ml.petroleum", args)


def run_release(argv: Sequence[str] = ()) -> int:
    """Train every learning layer for a release -- through the Training Center.

    The release run is a Training Center capability now, so the old flags map
    onto ``training-center lm-release``. ``--save-dir`` is the Training Center's
    own resolved destination, so it is accepted and ignored here.
    """
    args = [a for a in argv if a not in ("--save-dir",) and not a.startswith("--save-dir=")]
    if "--llm-sessions" in args:
        args = [a for a in args if a != "--llm-sessions"]
        return run_training_center(["lm-release", "--sessions", *args])
    return run_training_center(["lm-release", *args])


def run_evaluation(argv: Sequence[str] = ()) -> int:
    """Run the scientific evaluation suite."""
    return _run_module("evaluation.__main__", argv)


def run_selfcheck(argv: Sequence[str] = ()) -> int:
    """Verify the install can load the bundled language model."""
    if argv:
        print("The self-check takes no arguments.")
        return 1
    from ai.local_model import LocalLanguageModel

    model = LocalLanguageModel(temperature=0.0)
    response = model.generator.generate("water", max_new_tokens=24)
    print(f"Checkpoint: {default_checkpoint()}")
    print(f"Sample    : {response.strip()[:120]}")
    return 0


def run_api(argv: Sequence[str] = ()) -> int:
    """Manage the loopback-only local API lifecycle (status, start, token)."""
    return _run_module("cli.api", argv)


def run_gui(argv: Sequence[str] = ()) -> int:
    """Open the ChatGPT-style graphical interface (an alternative to the CLI)."""
    from gui.app import main as gui_main

    return gui_main(list(argv))


def run_desktop_ui(argv: Sequence[str] = ()) -> int:
    """Serve the built React desktop workspace on loopback and open it."""
    from cli.desktop_ui import main as desktop_ui_main

    return desktop_ui_main(list(argv))


def run_launcher(argv: Sequence[str] = ()) -> int:
    """Run the three interfaces side by side, each independently."""
    from cli.launcher import main as launcher_main

    return launcher_main(list(argv))


def run_react_desktop(argv: Sequence[str] = ()) -> int:
    """Check the React Desktop runtime and prove its native window."""
    from cli.react_desktop import main as react_desktop_main

    return react_desktop_main(list(argv))


def run_three_surface(argv: Sequence[str] = ()) -> int:
    """Prove the three surfaces run concurrently and independently."""
    from cli.three_surface import main as three_surface_main

    return three_surface_main(list(argv))


def run_voice(argv: Sequence[str] = ()) -> int:
    """Run one voice turn through the assistant (transcript in, WAV out)."""
    return _run_module("ai.voice", argv)


def run_speak(argv: Sequence[str] = ()) -> int:
    """Read text aloud with a chosen voice (men, women, boys, girls)."""
    return _run_module("ai.speak", argv)


def run_qwen_speech(argv: Sequence[str] = ()) -> int:
    """Manage the local Qwen3 speech models: Qwen3-ASR and Qwen3-TTS."""
    return _run_module("cli.qwen_speech", argv)


def run_piper_speech(argv: Sequence[str] = ()) -> int:
    """Manage the local Piper neural voices (natural, Arabic + English)."""
    return _run_module("cli.piper_speech", argv)


def run_audio_speech(argv: Sequence[str] = ()) -> int:
    """Manage the local VoiceTut-TTS Arabic voice (over the audio.cpp engine)."""
    return _run_module("cli.audio", argv)


def run_agent(argv: Sequence[str] = ()) -> int:
    """Run a tool plan inside the safety sandbox."""
    return _run_module("ai.agent_demo", argv)


def run_jarvis(argv: Sequence[str] = ()) -> int:
    """Run Jarvis mode: listen, understand, act, and speak."""
    return _run_module("ai.jarvis", argv)


def run_ultron(argv: Sequence[str] = ()) -> int:
    """Run Ultron: a general, advanced local model that speaks on any subject."""
    return _run_module("ai.ultron", argv)


def run_vision(argv: Sequence[str] = ()) -> int:
    """Run Vision: a petroleum-engineering local model that answers on oil and gas."""
    return _run_module("ai.vision_model", argv)


def run_banner(argv: Sequence[str] = ()) -> int:
    """Run Banner: the Presentation Studio's own local model."""
    return _run_module("ai.banner", argv)


def run_cloud(argv: Sequence[str] = ()) -> int:
    """Run Cloud: a remote, OpenAI-compatible model (ChatGPT, Claude, Gemini, ...)."""
    return _run_module("ai.cloud", argv)


def run_natasha(argv: Sequence[str] = ()) -> int:
    """Run Natasha: the companion with a lasting memory and a simulated tone."""
    return _run_module("ai.natasha", argv)


def run_hakeem(argv: Sequence[str] = ()) -> int:
    """Run Hakeem: the scholar of religion and history (his own local model)."""
    return _run_module("ai.hakeem", argv)


def run_shared_models(argv: Sequence[str] = ()) -> int:
    """Manage the shared language models every character may run."""
    return _run_module("cli.shared_models", argv)


def run_checkpoints(argv: Sequence[str] = ()) -> int:
    """Import ready-made .npz weights so the project's trainers continue them."""
    return _run_module("cli.checkpoints", argv)


def run_weights(argv: Sequence[str] = ()) -> int:
    """The committed weights pack: verify and install what the project ships."""
    return _run_module("cli.weights", argv)


def run_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, like Jarvis without the voice."""
    return _run_module("ai.chat", argv)


def run_mind_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering from the trained model itself."""
    args = list(argv)
    if "--mind" not in args:
        args.insert(0, "--mind")
    return _run_module("ai.chat", args)


def run_ultron_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering from Ultron (the general local model)."""
    args = list(argv)
    if "--ultron" not in args:
        args.insert(0, "--ultron")
    return _run_module("ai.chat", args)


def run_vision_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering from Vision (the petroleum local model)."""
    args = list(argv)
    if "--vision" not in args:
        args.insert(0, "--vision")
    return _run_module("ai.chat", args)


def run_banner_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering from Banner (the presentation local model)."""
    args = list(argv)
    if "--banner" not in args:
        args.insert(0, "--banner")
    return _run_module("ai.chat", args)


def run_cloud_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering from a remote cloud model."""
    args = list(argv)
    if "--cloud" not in args:
        args.insert(0, "--cloud")
    return _run_module("ai.chat", args)


def run_natasha_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering as Natasha (the companion)."""
    args = list(argv)
    if "--natasha" not in args:
        args.insert(0, "--natasha")
    return _run_module("ai.chat", args)


def run_hakeem_chat(argv: Sequence[str] = ()) -> int:
    """Talk with the AI in text, answering as Hakeem (the scholar)."""
    args = list(argv)
    if "--hakeem" not in args:
        args.insert(0, "--hakeem")
    return _run_module("ai.chat", args)


def run_learn(argv: Sequence[str] = ()) -> int:
    """Demonstrate continuous learning and the regression gate."""
    return _run_module("ai.learn_demo", argv)


def run_insight(argv: Sequence[str] = ()) -> int:
    """Ask the AI what it can do and what it has learned (report or question)."""
    return _run_module("ai.insight", argv)


def run_internet_learner(argv: Sequence[str] = ()) -> int:
    """Learn petroleum knowledge from trusted internet sites into the data store."""
    return _run_module("ai.internet_learner", argv)


def run_web(argv: Sequence[str] = ()) -> int:
    """Answer from the web, rate trust, and learn trusted answers."""
    return _run_module("ai.web_verify", argv)


def run_update(argv: Sequence[str] = ()) -> int:
    """Check the project on GitHub for updates and optionally pull them in place."""
    import argparse
    import json

    from core.updater import UpdateError, apply_update, check_for_updates, format_status

    parser = argparse.ArgumentParser(
        prog="update",
        description="Check the project on GitHub for program updates.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="download and apply any available update (fast-forward only).",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="repository URL to check (defaults to the configured git remote).",
    )
    parser.add_argument("--json", action="store_true", help="print a JSON report.")
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="print only the one-line summary.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="show the git commands that were run.",
    )
    args = parser.parse_args(list(argv))

    try:
        from core.updater import DEFAULT_REPOSITORY_URL

        url = args.repo or DEFAULT_REPOSITORY_URL
        status = check_for_updates(url)
        if args.apply and status.available:
            status = apply_update(url, status=status)
    except UpdateError as error:
        print(f"Update check failed: {error}")
        return 1

    if args.json:
        print(
            json.dumps(
                {
                    "available": status.available,
                    "applied": status.applied,
                    "installed_version": status.current_version,
                    "installed_revision": status.current_revision,
                    "latest_revision": status.latest_revision,
                    "branch": status.branch,
                    "checked_out_branch": status.head_branch,
                    "behind": status.behind,
                    "ahead": status.ahead,
                    "local_changes": status.dirty,
                    "shallow_clone": status.shallow,
                    "shared_history": status.shared_history,
                    "repository": status.repository_url,
                    "changed_files": list(status.changed_files),
                    "training_files_changed": list(status.learned_files_changed),
                    "reason": status.reason,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.quiet:
        print(status.summary())
    else:
        print(format_status(status, verbose=args.verbose))
        print(f"\n{status.summary()}")
    if status.applied:
        print("Restart the program to run the updated code.")
    return 0


def run_knowledge(argv: Sequence[str] = ()) -> int:
    """Build, inspect, or search the bulk knowledge base."""
    return _run_module("cli.knowledge", argv)


def run_ingest(argv: Sequence[str] = ()) -> int:
    """Add, inspect, or search ingested sources (files, SQL, authorized web)."""
    return _run_module("cli.ingest", argv)


def run_import_center(argv: Sequence[str] = ()) -> int:
    """Import files and folders into the knowledge base (the Import Center)."""
    return _run_module("cli.import_center", argv)


def run_kb_manager(argv: Sequence[str] = ()) -> int:
    """Fill one character's own knowledge base (the Knowledge Base Manager)."""
    return _run_module("cli.kb_manager", argv)


def run_code_studio(argv: Sequence[str] = ()) -> int:
    """Edit, test, and merge the project's own code in isolated workspaces."""
    return _run_module("cli.studio", argv)


def run_training_center(argv: Sequence[str] = ()) -> int:
    """Learn, build governed datasets, train, and evaluate (the Training Center)."""
    return _run_module("cli.training_center", argv)


def run_presentation(argv: Sequence[str] = ()) -> int:
    """Build a PowerPoint deck from a discussion, slide by slide (Presentation Studio)."""
    return _run_module("cli.presentation", argv)


def run_cognition(argv: Sequence[str] = ()) -> int:
    """The autonomous cognitive system: proactive mind, learning, and staged training."""
    return _run_module("cli.cognition", argv)


def run_image(argv: Sequence[str] = ()) -> int:
    """Generate an image from a text prompt (optional, dependency-free backend)."""
    return _run_module("cli.image", argv)


def run_docs(argv: Sequence[str] = ()) -> int:
    """Read any document -- including scanned PDFs -- with the local vision model."""
    return _run_module("cli.docs", argv)


def run_scene3d(argv: Sequence[str] = ()) -> int:
    """Build, pose, and render a 3D figure locally (the Scene Studio)."""
    return _run_module("cli.scene3d", argv)


def run_workplace(argv: Sequence[str] = ()) -> int:
    """The Workplace: EPRI/TSTC's digital office (projects, staff, documents)."""
    return _run_module("cli.workplace", argv)


def run_romance(argv: Sequence[str] = ()) -> int:
    """The Romance & Companion Studio: local AI companions, dating, roleplay."""
    return _run_module("cli.romance", argv)


def run_model_chat(argv: Sequence[str] = ()) -> int:
    """Inspect and set a model's own chat profile: name, logo, voice, model."""
    return _run_module("cli.model_chat", argv)


def run_models(argv: Sequence[str] = ()) -> int:
    """Discover, register, inspect, load, and test the project's language models."""
    return _run_module("cli.models", argv)


def run_voice_studio(argv: Sequence[str] = ()) -> int:
    """Read a document aloud with a speech engine's own voice and mood."""
    return _run_module("cli.voice_studio", argv)


def run_characters(argv: Sequence[str] = ()) -> int:
    """Manage the seven characters and the project's own model."""
    return _run_module("cli.characters", argv)


def run_analogy(argv: Sequence[str] = ()) -> int:
    """Reason by analogy over the project's own concept graph."""
    return _run_module("cli.analogy", argv)


def run_polish(argv: Sequence[str] = ()) -> int:
    """Polish text with the project's shared rules and (optionally) vocalize Arabic.

    A bare ``python -m cli polish "..."`` is the ``polish`` subcommand, so the
    text does not have to be preceded by a subcommand name.
    """
    args = list(argv)
    if not args or args[0] not in {"polish", "tashkeel"}:
        args = ["polish", *args]
    return _run_module("cli.text_polish", args)


def run_tashkeel(argv: Sequence[str] = ()) -> int:
    """Fully vocalize Arabic text (the ``tashkeel`` CLI alias)."""
    return _run_module("cli.text_polish", ["tashkeel", *argv])


def run_embeddings(argv: Sequence[str] = ()) -> int:
    """Inspect or train the project's learned distributional semantic space."""
    return _run_module("cli.embeddings", argv)


def run_relations(argv: Sequence[str] = ()) -> int:
    """Read typed relations out of text and fold them into the ontology."""
    return _run_module("cli.relations", argv)


def run_learning(argv: Sequence[str] = ()) -> int:
    """Cognitive and experience-based learning (Phase 3): learn, measure, roll back."""
    return _run_module("cli.learning", argv)


def run_reasoning(argv: Sequence[str] = ()) -> int:
    """The reasoning and inference engine (Phase 4): decompose, reason, verify."""
    return _run_module("cli.reasoning", argv)


def run_agents(argv: Sequence[str] = ()) -> int:
    """The seven personalities as independent agents in one system (Phase 5)."""
    return _run_module("cli.agents", argv)


def run_maintenance(argv: Sequence[str] = ()) -> int:
    """Backup/restore, diagnostics, and keyboard shortcuts (Phase 5 UI)."""
    return _run_module("cli.maintenance", argv)


def run_integration(argv: Sequence[str] = ()) -> int:
    """Check the application's services and workflows end to end."""
    return _run_module("cli.integration", argv)


def run_train(argv: Sequence[str] = ()) -> int:
    """Controlled model-weight training (Phase 6): datasets, LoRA, promotion."""
    return _run_module("cli.train", argv)


def run_ask_teacher(argv: Sequence[str] = ()) -> int:
    """Fayd Al-Ruh the learner asks Fayd Al-Ruh the teacher, endlessly."""
    return _run_module("cli.asking", argv)


def run_deps(argv: Sequence[str] = ()) -> int:
    """Show or install the optional PDF/OCR features (``python -m cli deps``)."""
    return _run_module("cli.deps", argv)


def run_perception(argv: Sequence[str] = ()) -> int:
    """Local multimodal perception: documents, images, audio, and speech (Phase 7)."""
    return _run_module("cli.perception", argv)


def run_autonomy(argv: Sequence[str] = ()) -> int:
    """Autonomous planning and task execution (Phase 8)."""
    return _run_module("cli.autonomy", argv)


def run_improve(argv: Sequence[str] = ()) -> int:
    """Controlled self-improvement (Phase 9): monitor, propose, isolate, approve."""
    return _run_module("cli.improve", argv)


def run_curriculum(argv: Sequence[str] = ()) -> int:
    """Show the seeded petroleum-engineering curriculum and its coverage."""
    if argv:
        print("The curriculum view takes no arguments.")
        return 1
    from collections import defaultdict

    from core.curriculum_knowledge import (
        course_categories,
        course_labels,
        curriculum_coverage,
        seed_curriculum,
    )
    from core.domain_knowledge import seed_ontology
    from core.ontology import Ontology
    from core.petroleum_corpus import corpus_coverage, seed_petroleum_corpus

    ontology = Ontology()
    seed_ontology(ontology)
    seed_curriculum(ontology)
    seed_petroleum_corpus(ontology)
    coverage = curriculum_coverage(ontology)
    labels = course_labels()
    categories = course_categories()

    grouped: dict[str, list[str]] = defaultdict(list)
    for key, counts in coverage.items():
        grouped[categories[key]].append(
            f"  {labels[key]:32s} "
            f"concepts={counts['concepts']}/{counts['expected_concepts']} "
            f"relations={counts['relations']}/{counts['expected_relations']}"
        )

    print("Seeded petroleum-engineering curriculum")
    for category in ("Foundations", "Earth Sciences", "Engineering Science", "Petroleum Disciplines"):
        if category in grouped:
            print(f"\n[{category}]")
            print("\n".join(grouped[category]))

    corpus = corpus_coverage(ontology)
    corpus_concepts = sum(counts["concepts"] for counts in corpus.values())
    corpus_concepts_expected = sum(counts["expected_concepts"] for counts in corpus.values())
    corpus_relations = sum(counts["relations"] for counts in corpus.values())
    corpus_relations_expected = sum(counts["expected_relations"] for counts in corpus.values())
    print("\n[Petroleum corpus]")
    for key, counts in corpus.items():
        print(
            f"  {key:22s} "
            f"concepts={counts['concepts']}/{counts['expected_concepts']} "
            f"relations={counts['relations']}/{counts['expected_relations']}"
        )
    print(
        f"\nCourses: {len(coverage)}  "
        f"Concepts: {len(ontology.concepts)}  "
        f"Relations: {len(ontology.relations)}"
    )
    print(
        f"Corpus entries: {len(corpus)} disciplines  "
        f"concepts={corpus_concepts}/{corpus_concepts_expected}  "
        f"relations={corpus_relations}/{corpus_relations_expected}"
    )
    return 0


MENU: tuple[tuple[str, Action, Sequence[str]], ...] = (
    ("Open the graphical interface (ChatGPT-style)", run_gui, ()),
    (
        "Open the new React desktop workspace (browser UI, distinct from Tkinter)",
        run_desktop_ui,
        (),
    ),
    (
        "Unified Launcher: run Tkinter, React Web, and React Desktop independently",
        run_launcher,
        ("status",),
    ),
    (
        "React Desktop: check Windows readiness and prove the native window",
        run_react_desktop,
        ("status",),
    ),
    (
        "Three-surface acceptance: prove Tkinter, React Web, and React Desktop run together",
        run_three_surface,
        ("--timeout", "120"),
    ),
    ("Local API: status, start/stop, configuration, and token lifecycle", run_api, ("status",)),
    ("One voice turn", run_voice, ("--write-wav", "voice-turn.wav", "water")),
    ("Read text aloud: choose a voice (men, women, boys, girls)", run_speak, ("list",)),
    ("Qwen3 speech: status of the local ASR + TTS models", run_qwen_speech, ("qwen-asr", "status")),
    (
        "Qwen3 speech: download the local ASR model (~3.4 GB)",
        run_qwen_speech,
        ("qwen-asr", "download", "--approve"),
    ),
    (
        "Qwen3 speech: download the local TTS model (~3.4 GB)",
        run_qwen_speech,
        ("qwen-tts", "download", "--approve"),
    ),
    ("Piper: status of the natural local voices (Arabic + English)", run_piper_speech, ("status",)),
    (
        "Piper: download the natural local voice (~63 MB)",
        run_piper_speech,
        ("download", "--approve"),
    ),
    ("audio.cpp: status of the natural Arabic voice (VoiceTut-TTS)", run_audio_speech, ("status",)),
    ("audio.cpp: the local model's own voices", run_audio_speech, ("voices",)),
    (
        "audio.cpp: download the natural Arabic voice model (~1.3 GB)",
        run_audio_speech,
        ("download", "--approve"),
    ),
    ("Tool agent demo (sandbox)", run_agent, ()),
    ("Jarvis mode (listen, act, speak)", run_jarvis, ()),
    ("Ultron (general local model, any subject)", run_ultron, ()),
    ("Vision (petroleum local model: reservoir, drilling, PVT)", run_vision, ()),
    ("Banner (presentation local model: outlines and slide content)", run_banner, ()),
    ("Cloud (remote model: ChatGPT, Claude, Gemini; needs an API key)", run_cloud, ("status",)),
    ("Cloud: free providers (no card) and how to start", run_cloud, ("free",)),
    ("Natasha (companion: lasting memory, tone, and relationship)", run_natasha, ("status",)),
    (
        "Natasha: her standing character traits (the realism settings)",
        run_natasha,
        ("traits",),
    ),
    (
        "Natasha: her emotional state (named mood for the moment)",
        run_natasha,
        ("mood",),
    ),
    (
        "Natasha: the initiatives she may take (never repeated)",
        run_natasha,
        ("initiative",),
    ),
    (
        "Natasha: the structured relationship memory (facts, story, preferences)",
        run_natasha,
        ("relationship-memory",),
    ),
    ("Hakeem (scholar of religion and history: compares the Abrahamic faiths)", run_hakeem, ("status",)),
    ("Shared models: one public folder every character may run", run_shared_models, ("status",)),
    (
        "Shared models: download the small general models (~1.7 GB)",
        run_shared_models,
        ("download-all", "--approve"),
    ),
    (
        "Shared models: move a legacy model from Natasha's folder",
        run_shared_models,
        ("migrate",),
    ),
    (
        "Import ready-made .npz weights (continue training from them)",
        run_checkpoints,
        ("status",),
    ),
    (
        "The weight kinds an import accepts, and the trainer for each",
        run_checkpoints,
        ("kinds",),
    ),
    (
        "Weights pack: what the project ships and can continue",
        run_weights,
        ("status",),
    ),
    (
        "Weights pack: check that the whole pack is intact and ready",
        run_weights,
        ("integrity",),
    ),
    (
        "Weights pack: install the shipped weights into the trainer's folder",
        run_training_center,
        ("lm-weights", "--install", "fayd-llm"),
    ),
    (
        "Weights pack: continue the shipped model (install, then name the trainer)",
        run_training_center,
        ("lm-weights", "--install", "fayd-llm"),
    ),
    (
        "Learned weights: the larger capacity tiers this build can train",
        run_training_center,
        ("lm-weights", "--list"),
    ),
    (
        "Learned weights: the learned checkpoints already built",
        run_training_center,
        ("lm-weights", "--list"),
    ),
    (
        "Learned weights: train the large tier into the pack folder",
        run_training_center,
        ("lm-weights", "--build", "learned-large"),
    ),
    ("Chat with the AI (text, like Jarvis without voice)", run_chat, ()),
    ("Chat with the AI (trained model, no sources)", run_mind_chat, ()),
    ("Continuous learning and regression gate", run_learn, ()),
    ("Ask the AI: what can it do and what has it learned", run_insight, ()),
    (
        "Continuous Internet Learner",
        run_internet_learner,
        ("--interactive", "--approve", "--promote"),
    ),
    ("Ask the web and verify the answer", run_web, ("--approve",)),
    ("Build the bulk knowledge base (100 MB)", run_knowledge, ("build", "--target-mb", "100")),
    ("Show the bulk knowledge base status", run_knowledge, ("stats",)),
    ("Ingest sources: files, SQL, authorized web", run_ingest, ("list-connectors",)),
    ("Import files and folders (Knowledge Import Center)", run_import_center, ("interactive",)),
    (
        "Knowledge Base Manager: fill one character's own knowledge base",
        run_kb_manager,
        ("characters",),
    ),
    ("Code Studio: edit and merge the project's own code", run_code_studio, ("status",)),
    ("Code Studio: show the project's own development tasks", run_code_studio, ("tasks",)),
    ("Training Center: learn, build datasets, train, and evaluate", run_training_center, ("dashboard",)),
    ("Training Center: what every learning and training control does", run_training_center, ("catalog",)),
    (
        "Training Center: the complete guide (Arabic and English)",
        run_training_center,
        ("help",),
    ),
    (
        "Training Center: train or continue the language model (فيض الروح)",
        run_training_center,
        ("lm-train",),
    ),
    (
        "Training Center: the language-model training settings (all options)",
        run_training_center,
        ("lm-settings",),
    ),
    (
        "Training Center: the language-model training corpus",
        run_training_center,
        ("lm-corpus",),
    ),
    (
        "Training Center: measure the language model on held-out data",
        run_training_center,
        ("lm-evaluate",),
    ),
    (
        "Training Center: sample from the trained language model",
        run_training_center,
        ("lm-generate",),
    ),
    (
        "Training Center: train everything for a release",
        run_training_center,
        ("lm-release",),
    ),
    (
        "Training Center: the language-model weights (install, build, list)",
        run_training_center,
        ("lm-weights", "--list"),
    ),
    ("Training Center: turn the internet on or off (cloud, URLs, KB build)", run_training_center, ("web",)),
    ("Training Center: the answer providers to choose from", run_training_center, ("providers",)),
    ("Training Center: the learning pipelines", run_training_center, ("pipeline", "--list")),
    ("Training Center: this machine's own resources", run_training_center, ("resources",)),
    ("Presentation Studio: build a PowerPoint deck from a discussion", run_presentation, ("list",)),
    (
        "Presentation Studio: build a whole deck from a pasted training schedule",
        run_presentation,
        ("from-schedule", "Example training deck", "--example", "--parse-only"),
    ),
    ("Doc's Studio: read any document (incl. scanned) with the local vision model", run_docs, ("status",)),
    (
        "Doc's Studio: download the local vision model (~3.4 GB)",
        run_docs,
        ("download", "--approve"),
    ),
    ("Scene Studio: build, pose, and render a 3D figure locally", run_scene3d, ("status",)),
    ("Scene Studio: render the built-in figure to a PNG", run_scene3d, ("render",)),
    ("Workplace: EPRI/TSTC's digital office (projects, staff, documents)", run_workplace, ("status",)),
    ("Workplace: the dashboard figures (real records)", run_workplace, ("dashboard",)),
    ("Workplace: the institution tree and its divisions", run_workplace, ("hierarchy",)),
    ("Workplace: the professional knowledge taxonomy", run_workplace, ("taxonomy",)),
    ("Workplace: list a domain entity (people, projects, standards, ...)", run_workplace, ("list", "projects")),
    ("Workplace: the projects and their own real figures", run_workplace, ("projects",)),
    ("Workplace: the personnel directory (staff and their qualifications)", run_workplace, ("people",)),
    ("Workplace: the competency matrix (people × qualifications)", run_workplace, ("matrix",)),
    ("Workplace: the technical library of standards and references", run_workplace, ("library",)),
    ("Workplace: the project document registry", run_workplace, ("documents",)),
    ("Workplace: the append-only audit trail", run_workplace, ("audit",)),
    ("Workplace: the eleven specialised assistant profiles (§10)", run_workplace, ("profiles",)),
    ("Workplace: search every record kind (§14)", run_workplace, ("search", "welding")),
    ("Workplace: the assistant's status (knowledge corpus)", run_workplace, ("assistant-status",)),
    ("Workplace: rebuild the assistant's knowledge corpus", run_workplace, ("corpus",)),
    ("Workplace: the report kinds the Workplace drafts (§9)", run_workplace, ("report-kinds",)),
    ("Workplace: a project's reports and their lifecycle", run_workplace, ("reports", "projects")),
    ("Workplace: issue an approved report as a deliverable (§13)", run_workplace, ("deliverables", "projects")),
    ("Workplace: what could still be captured as institutional knowledge", run_workplace, ("knowledge-status",)),
    ("Workplace: the finished sources that yield institutional knowledge", run_workplace, ("knowledge-candidates",)),
    ("Workplace: capture every finished source as knowledge (cumulative)", run_workplace, ("capture-all-knowledge",)),
    ("Workplace: the captured institutional knowledge records", run_workplace, ("knowledge",)),
    ("Model chat windows: each model's own name, logo, voice, and model", run_model_chat, ("mouths",)),
    ("Model Manager: every language model the program can run", run_models, ("list",)),
    ("Model Manager: what the local runtimes can do here", run_models, ("runtimes",)),
    ("Model Manager: scan the project's folders for model files", run_models, ("discover",)),
    ("Model Manager: which models suit a task (chat, petroleum, ...)", run_models, ("select",)),
    (
        "Model Manager: rank the models for a task, with the reasons",
        run_models,
        ("rank", "chat"),
    ),
    ("Model Manager: the trusted model sources (local, URL, Hugging Face)", run_models, ("sources",)),
    (
        "Model Manager: this machine's memory and GPU figures",
        run_models,
        ("resources",),
    ),
    ("Model Manager: the partial downloads that can be resumed", run_models, ("downloads",)),
    (
        "Model Manager: the project's own trained language model",
        run_models,
        ("trained",),
    ),
    ("Model Manager: the models loaded right now", run_models, ("active",)),
    (
        "Model Manager: machine, runtimes, active models, and recent errors",
        run_models,
        ("diagnostics",),
    ),
    ("Characters: manage the seven characters and the project's own model", run_characters, ("list",)),
    (
        "Speech-engine studios: read a document aloud per engine (voice + mood)",
        run_voice_studio,
        ("list",),
    ),
    (
        "Speech-engine studios: the moods a voice can take (happy, sad, excited, …)",
        run_voice_studio,
        ("moods",),
    ),
    ("Reason by analogy: what a concept is structurally like", run_analogy, ("like", "porosity")),
    (
        "Polish a reply and fully vocalize Arabic (tashkeel, formal or colloquial)",
        run_polish,
        ("polish", "--tashkeel", "المسامية في الصخر , وهي مهمة ؟"),
    ),
    ("Semantic space: what a word is used with (learned, local)", run_embeddings, ("status",)),
    ("Extract typed relations from text (preview, then learn)", run_relations, ("read", "Porosity increases permeability.")),
    ("Reasoning: decompose a question and route each part to its engine", run_reasoning, ("reason", "how do I measure porosity?")),
    ("Agents: the seven personalities as independent agents (Phase 5)", run_agents, ("list",)),
    ("Agents: which personality should answer a question, and why", run_agents, ("route", "how do I measure porosity?")),
    ("Agents: the memory and learning isolation policy", run_agents, ("isolation",)),
    ("Training: the controlled model-weight training status (Phase 6)", run_train, ("status",)),
    ("Training: is this model trainable here? (compatibility)", run_train, ("compat",)),
    ("Training: the pre-training feasibility report (no run)", run_train, ("feasibility",)),
    ("Training: the Phase-6 held-out gate report", run_train, ("gate",)),
    ("Learning: what the system has learned, and how to teach it", run_learning, ("status",)),
    ("Generate an image from text", run_image, ("backends",)),
    ("Download the learned image model (optional, ~4 GB)", run_image, ("download", "--approve")),
    ("Install optional PDF/OCR/image support", run_deps, ()),
    ("Perception: what this build can read (documents, images, audio, speech)", run_perception, ("status",)),
    ("Perception: read a document, PDF, Word, or text file locally", run_perception, ("read",)),
    ("Perception: OCR an image, or describe it with the local vision model", run_perception, ("ocr",)),
    ("Perception: read audio and transcribe it with a local speech engine", run_perception, ("audio",)),
    ("Perception: read a file and submit it to the Cognitive Core", run_perception, ("ingest",)),
    ("Autonomy: plan a goal into a validated task plan", run_autonomy, ("plan",)),
    ("Autonomy: run a goal under the permission and approval gate", run_autonomy, ("run",)),
    ("Autonomy: list the tools the planner may choose", run_autonomy, ("tools",)),
    ("Autonomy: the execution audit trail", run_autonomy, ("history",)),
    ("Autonomy: the held-out planning/execution gate", run_autonomy, ("gate",)),
    ("Self-improvement: what the loop can do, and its security invariants", run_improve, ("status",)),
    ("Self-improvement: the metric catalogue it monitors", run_improve, ("metrics",)),
    ("Self-improvement: the system health report", run_improve, ("health",)),
    ("Self-improvement: detect weaknesses from the metrics", run_improve, ("detect",)),
    ("Self-improvement: generate and rank improvement proposals", run_improve, ("propose",)),
    ("Self-improvement: the security invariants, checked live", run_improve, ("security",)),
    ("Self-improvement: the held-out self-improvement gate", run_improve, ("gate",)),
    ("Show the ingestion status (store + ledger)", run_ingest, ("stats",)),
    ("Run the local cognitive demo", run_demo, ()),
    ("Train the ML pipeline", run_ml, ("--resume", "--episodes", "60")),
    # Every language-model training surface now lives in the Training Center. The
    # entries below stay reachable (a caller or a script may still resolve them)
    # but are hidden and route into the Training Center, so there is one trainer,
    # one settings store, and one history rather than several scattered commands.
    (
        "Train the language model from all repositories",
        run_training_center,
        ("lm-train",),
    ),
    (
        "Train the language model on the local mouths' own chats",
        run_training_center,
        ("lm-train", "--sessions"),
    ),
    (
        "Train the language model on the characters' own learning",
        run_training_center,
        ("lm-train",),
    ),
    (
        "Train petroleum-engineering tasks (with procedures)",
        run_petroleum,
        ("--episodes", "120", "--procedural"),
    ),
    ("Show the petroleum-engineering curriculum", run_curriculum, ()),
    (
        "Train everything for a release",
        run_training_center,
        ("lm-release",),
    ),
    (
        "Train everything for a release (including the local mouths' chats)",
        run_training_center,
        ("lm-release", "--sessions"),
    ),
    (
        "Check that training resumes instead of restarting (held-out gate)",
        run_train,
        ("resume-gate",),
    ),
    ("Autonomous mind: run one thinking cycle now", run_cognition, ("think",)),
    ("Autonomous mind: the ideas awaiting review", run_cognition, ("ideas",)),
    ("Autonomous mind: which of its strategies pay off (metacognition)", run_cognition, ("metacognition",)),
    ("Autonomous mind: how it intends to search next", run_cognition, ("plan",)),
    ("Autonomous mind: consolidate experience into knowledge", run_cognition, ("consolidate",)),
    ("Autonomous mind: the patterns it has extracted", run_cognition, ("patterns",)),
    ("Autonomous mind: review what is due (spaced review)", run_cognition, ("review",)),
    ("Autonomous mind: the skills it has practised", run_cognition, ("skills",)),
    ("Autonomous mind: the ten cognitive indicators", run_cognition, ("evaluate",)),
    ("Autonomous mind: train the model in stages (rollback-safe)", run_cognition, ("train", "--stage", "quick", "--approve")),
    ("Autonomous mind: gradual training (advance one stage at a time)", run_cognition, ("train", "--gradual", "--up-to", "quick", "--approve")),
    ("Autonomous mind: the adaptive curriculum (chooses and adapts its own steps)", run_cognition, ("train", "--autonomous", "--approve")),
    ("Autonomous mind: how far gradual training has come", run_cognition, ("progression",)),
    ("Autonomous mind: the adaptive curriculum's training memory", run_cognition, ("curriculum",)),
    ("Autonomous mind: how much of the project's knowledge it holds (depth)", run_cognition, ("depth",)),
    ("Autonomous mind: the disciplines and courses the graph covers", run_cognition, ("coverage",)),
    ("Autonomous mind: read typed relations from imported text (preview)", run_cognition, ("harvest",)),
    ("Autonomous mind: the chains that connect one discipline to another", run_cognition, ("bridges",)),
    ("Autonomous mind: how far it reaches in Arabic", run_cognition, ("arabic",)),
    ("Autonomous mind: what every control does (the catalogue)", run_cognition, ("catalog",)),
    ("Autonomous mind: evaluate the eight characters", run_cognition, ("characters",)),
    (
        "Fayd Al-Ruh learns: ask the linked teacher model endless new questions",
        run_ask_teacher,
        ("status",),
    ),
    ("Run the evaluation suite", run_evaluation, ()),
    (
        "Application integration: are the services and workflows wired together?",
        run_integration,
        ("verify",),
    ),
    (
        "Application integration: the service status table",
        run_integration,
        ("services",),
    ),
    (
        "Application integration: run the real workflows",
        run_integration,
        ("workflows",),
    ),
    ("Self-check the install", run_selfcheck, ()),
    ("Maintenance: the stores, diagnostics, and keyboard shortcuts", run_maintenance, ("status",)),
    ("Maintenance: back up the long-term memory", run_maintenance, ("backup", "memory")),
    ("Maintenance: back up the bulk knowledge base", run_maintenance, ("backup", "knowledge")),
    ("Maintenance: the machine and model diagnostics", run_maintenance, ("diagnostics",)),
    ("Maintenance: the keyboard shortcuts the program binds", run_maintenance, ("shortcuts",)),
    ("Maintenance: show one personality's memory (read-only)", run_maintenance, ("memory", "fayd_al_ruh")),
    ("Maintenance: search the bulk knowledge base (read-only)", run_maintenance, ("knowledge", "porosity")),
    ("Search for program updates (GitHub)", run_update, ("--apply",)),
)

# Entries kept callable but not shown in the numbered menu. They remain reachable
# from the command line (`python -m cli <command>`) and the public functions above.
HIDDEN_MENU_LABELS: frozenset[str] = frozenset(
    {
        "One voice turn",
        "Tool agent demo (sandbox)",
        "Continuous learning and regression gate",
        "Run the local cognitive demo",
        "Train the ML pipeline",
        # Every language-model surface now lives in the Training Center; these
        # aliases stay callable but are not listed a second time.
        "Train the language model from all repositories",
        "Train the language model on the local mouths' own chats",
        "Train the language model on the characters' own learning",
        "Train everything for a release",
        "Train everything for a release (including the local mouths' chats)",
        "Weights pack: install the shipped weights into the trainer's folder",
        "Weights pack: continue the shipped model (install, then name the trainer)",
        "Learned weights: the larger capacity tiers this build can train",
        "Learned weights: the learned checkpoints already built",
        "Learned weights: train the large tier into the pack folder",
        "Train petroleum-engineering tasks (with procedures)",
        "Show the petroleum-engineering curriculum",
        "Self-check the install",
        "Ingest sources: files, SQL, authorized web",
        "Show the ingestion status (store + ledger)",
    }
)


def visible_menu() -> tuple[tuple[str, Action, Sequence[str]], ...]:
    """The menu entries shown to the user, in order, without the hidden ones."""
    return tuple(entry for entry in MENU if entry[0] not in HIDDEN_MENU_LABELS)


def describe_paths() -> str:
    """A short report of where the build keeps its assets and data."""
    checkpoint = default_checkpoint()
    lines = [
        f"Data folder     : {data_dir()}",
        f"Artifacts folder: {artifacts_dir()}",
        f"Checkpoint      : {checkpoint}",
    ]
    from core.knowledge_base import KnowledgeBaseStore, default_knowledge_base_dir

    kb_dir = default_knowledge_base_dir()
    stats = KnowledgeBaseStore(kb_dir).stats()
    if stats["shards"]:
        lines.append(f"Knowledge base  : {kb_dir} ({stats['size_mb']:.1f} MB, {stats['chunks']} chunks)")
    else:
        lines.append("Knowledge base  : absent (run `python -m cli knowledge build`)")
    return "\n".join(lines)


def run_choice(choice: str) -> int:
    """Run the action numbered ``choice`` (1-based). Returns 0 for 'quit'."""
    text = choice.strip().lower()
    if text in {"q", "quit", "exit", ""}:
        return 0
    if not text.isdigit():
        print(f"Unrecognised choice: {choice!r}")
        return 1
    index = int(text) - 1
    entries = visible_menu()
    if not 0 <= index < len(entries):
        print(f"Choice out of range: {choice!r}")
        return 1
    _title, action, args = entries[index]
    try:
        return action(args)
    except ModuleNotFoundError as error:
        print(missing_dependency_message(error))
        return 1


def _print_menu() -> None:
    print()
    print("Fayd Al-Ruh — portable menu")
    for number, (title, _action, _args) in enumerate(visible_menu(), start=1):
        print(f"  {number}) {title}")
    print("  q) Quit")
    print(describe_paths())


def menu_loop(reader: Callable[[str], str] = input) -> int:
    """Interactive loop; returns the last non-zero exit code seen, else 0."""
    while True:
        _print_menu()
        try:
            choice = reader("Choose: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice.strip().lower() in {"q", "quit", "exit", ""}:
            return 0
        code = run_choice(choice)
        if code != 0:
            print(f"(action exited with code {code})")


__all__ = [
    "HIDDEN_MENU_LABELS",
    "MENU",
    "describe_paths",
    "menu_loop",
    "missing_dependency_message",
    "run_agent",
    "run_agents",
    "run_analogy",
    "run_api",
    "run_ask_teacher",
    "run_autonomy",
    "run_banner",
    "run_banner_chat",
    "run_characters",
    "run_chat",
    "run_checkpoints",
    "run_choice",
    "run_cloud",
    "run_cloud_chat",
    "run_cognition",
    "run_curriculum",
    "run_demo",
    "run_deps",
    "run_desktop_ui",
    "run_docs",
    "run_embeddings",
    "run_evaluation",
    "run_gui",
    "run_hakeem",
    "run_hakeem_chat",
    "run_import_center",
    "run_improve",
    "run_insight",
    "run_integration",
    "run_internet_learner",
    "run_jarvis",
    "run_kb_manager",
    "run_launcher",
    "run_learn",
    "run_learning",
    "run_llm",
    "run_maintenance",
    "run_mind_chat",
    "run_ml",
    "run_model_chat",
    "run_models",
    "run_perception",
    "run_petroleum",
    "run_polish",
    "run_presentation",
    "run_react_desktop",
    "run_reasoning",
    "run_relations",
    "run_release",
    "run_scene3d",
    "run_selfcheck",
    "run_shared_models",
    "run_tashkeel",
    "run_three_surface",
    "run_train",
    "run_ultron",
    "run_ultron_chat",
    "run_update",
    "run_vision",
    "run_vision_chat",
    "run_voice",
    "run_voice_studio",
    "run_web",
    "run_weights",
    "run_workplace",
    "visible_menu",
]
