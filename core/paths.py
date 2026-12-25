"""Resolve where Fayd Al-Ruh reads bundled assets and writes its data.

Two modes matter:

- **Source checkout** (development): code and bundled assets stay in the
  repository, while learned data (artifacts, checkpoints, knowledge base,
  learned documents) is kept in a ``data/`` folder beside the code. That folder
  is git-ignored, so retraining never dirties the working tree and a program
  update can fast-forward without disturbing what the user has learned.
- **Frozen build** (portable): assets ship inside the bundle (PyInstaller
  ``_MEIPASS``) and data is written next to the executable, so the folder can be
  copied to a USB stick and keep its state.

``FAYD_DATA_DIR`` overrides the data location in either mode.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ENV_DATA_DIR = "FAYD_DATA_DIR"


def is_frozen() -> bool:
    """True when running from a PyInstaller-style bundle rather than source."""
    return bool(getattr(sys, "frozen", False))


def _source_root() -> Path:
    return Path(__file__).resolve().parents[1]


def bundle_root() -> Path:
    """Read-only assets: the source tree, or the bundle's extraction directory."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return _source_root()


def executable_dir() -> Path:
    """Folder of the running program: the executable's folder, or the repo root."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return _source_root()


def data_dir() -> Path:
    """Writable folder for state, artifacts, and trained checkpoints.

    A frozen build is portable: data sits next to the executable. A source
    checkout keeps its learned data in a ``data/`` folder beside the code (which
    git ignores), so retraining never dirties the working tree and a program
    update can fast-forward without touching what the user has learned.
    ``FAYD_DATA_DIR`` overrides the location in either mode.
    """
    override = os.environ.get(ENV_DATA_DIR)
    if override:
        return Path(override).expanduser().resolve()
    if is_frozen():
        return executable_dir() / "data"
    return _source_root() / "data"


def artifacts_dir() -> Path:
    """Where ``python -m ml`` writes learned artifacts by default."""
    return data_dir() / "ml" / "artifacts"


def checkpoints_dir() -> Path:
    """Where ``python -m ml.llm`` writes the trained language-model checkpoint."""
    return data_dir() / "ml" / "llm" / "checkpoints"


def semantic_space_path() -> Path:
    """Where the trained distributional semantic space is cached.

    The space is learned from the project's own corpus (see
    :mod:`core.embeddings`) and is deterministic, so it is written once under the
    git-ignored data folder and reloaded on the next run rather than rebuilt.
    ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "ml" / "semantic_space.json"


def models_dir() -> Path:
    """Where optional learned models (e.g. a diffusion checkpoint) are cached.

    Kept under the writable data folder (git-ignored), never in the repository, so
    a downloaded model never dirties the working tree or bloats a program update.
    """
    return data_dir() / "models"


def model_downloads_dir() -> Path:
    """Where the Model Manager puts models it downloaded (``data/model_downloads``).

    Git-ignored and ``FAYD_DATA_DIR``-aware like every other writable folder. Kept
    separate from :func:`models_dir` (the engines' own caches) so a downloaded
    model's partial files, sidecars, and provenance live in one place and can be
    cleaned up without touching what an engine cached.
    """
    return data_dir() / "model_downloads"


def ultron_models_dir() -> Path:
    """Where the Ultron general-language models (GGUF files) live.

    Ultron's model is *not* an in-project checkpoint: it is a general, advanced
    model the user drops into ``data/ultron`` (or downloads there with
    ``python -m cli ultron download --approve``). The folder is git-ignored, so a
    multi-gigabyte model never dirties the working tree or bloats a program
    update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "ultron"


def vision_models_dir() -> Path:
    """Where the Vision petroleum-engineering models (GGUF files) live.

    Vision is the project's *petroleum* local model (built on the OGAI Reasoner
    weights): like Ultron it is *not* an in-project checkpoint, but a GGUF file
    the user drops into ``data/vision`` (or downloads there with
    ``python -m cli vision download --approve``). The folder is git-ignored, so a
    multi-gigabyte model never dirties the working tree or bloats a program
    update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "vision"


def coder_models_dir() -> Path:
    """Where the Code Studio's in-process coding models (GGUF files) live.

    Like Ultron's models, these are *not* in-project checkpoints: they are GGUF
    files the user drops into ``data/coder`` (or downloads there with
    ``python -m cli studio download --approve``). Running the model in-process
    means no ``ollama serve`` daemon has to sit in the background holding RAM.
    The folder is git-ignored, so a multi-gigabyte model never dirties the
    working tree or bloats a program update.
    """
    return data_dir() / "coder"


def presentation_models_dir() -> Path:
    """Where the Presentation Studio's in-process authoring models live.

    The Studio drafts outlines and slide content with a GGUF file the user drops
    into ``data/presentation`` (or downloads there with
    ``python -m cli presentation model-download --approve``). Like Ultron's and
    the Code Studio's models these are *not* in-project checkpoints, so the
    folder is git-ignored and a multi-gigabyte model never dirties the working
    tree or bloats a program update. ``FAYD_DATA_DIR`` moves it with the rest of
    the data.
    """
    return data_dir() / "presentation"


def shared_models_dir() -> Path:
    """Where the **shared language models** every character may use live.

    Besides each character's own model folder, the project keeps one **public**
    folder of general-purpose GGUF models that *any* character may run: Jarvis,
    Ultron, Vision, Banner, Natasha, Hakeem, and Cloud all reach it through the
    project's one in-process runtime (``llama-cpp-python``), so a model downloaded
    once can answer in any mouth. ``python -m cli shared-models download --approve``
    fetches a known-good model here. The folder is git-ignored, so a
    multi-gigabyte model never dirties the working tree or bloats a program
    update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "shared_models"


def natasha_models_dir() -> Path:
    """Where Natasha's in-process GGUF models live.

    Natasha, the project's companion, speaks through a **GGUF file loaded into
    this process** with ``llama-cpp-python`` by default -- the same runtime
    Ultron, Vision, Banner, and the two Studios use -- so no ``ollama serve``
    daemon has to sit in the background holding RAM. The file lives under
    ``data/natasha`` (or is downloaded there with
    ``python -m cli natasha download --approve``); an existing Ollama setup is
    still honoured as a fallback, and a model that is not in her own folder is
    still found in the project's :func:`shared_models_dir`. The folder is
    git-ignored, so a multi-gigabyte model never dirties the working tree or
    bloats a program update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "natasha"


def hakeem_models_dir() -> Path:
    """Where Hakeem's own in-process GGUF models live (``data/hakeem``).

    Hakeem, the project's scholar of religion and history, is a character in his
    own right, so he has his **own** model folder -- separate from Natasha's, just
    as his database is a separate file. His default model (``qwen3.5-4b``) is
    downloaded here with ``python -m cli hakeem download --approve``; a model that
    is not in his own folder is still found in the project's
    :func:`shared_models_dir`, so a shared download works for him too. The folder
    is git-ignored, so a multi-gigabyte model never dirties the working tree or
    bloats a program update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "hakeem"


def qwen_speech_models_dir() -> Path:
    """Where the Qwen3 speech models (ASR and TTS) live.

    Qwen3-ASR and Qwen3-TTS are *not* in-project checkpoints: they are
    ``transformers`` model folders the user drops into ``data/qwen-speech`` (or
    downloads there with ``python -m cli qwen-asr download --approve`` and
    ``python -m cli qwen-tts download --approve``). One folder holds both
    families, keyed by a registry, so a machine that installs one can install the
    other beside it. The folder is git-ignored, so a multi-gigabyte model never
    dirties the working tree or bloats a program update.
    """
    return data_dir() / "qwen-speech"


def piper_models_dir() -> Path:
    """Where the Piper text-to-speech voices live.

    Piper is a local neural TTS engine: each voice is an ONNX model the user drops
    into ``data/piper`` (or downloads there with ``python -m cli piper download
    --approve``). The folder is git-ignored, so a downloaded voice never dirties
    the working tree or bloats a program update.
    """
    return data_dir() / "piper"


def audiocpp_models_dir() -> Path:
    """Where the audio.cpp text-to-speech models live.

    audio.cpp is a local C++ (ggml) audio engine; each model is a GGUF file the
    user drops into ``data/audio.cpp`` (or downloads there with ``python -m cli
    audio download --approve``). The folder is git-ignored, so a multi-gigabyte
    model never dirties the working tree or bloats a program update.
    """
    return data_dir() / "audio.cpp"


def docs_models_dir() -> Path:
    """Where Doc's Studio's in-process vision-language models live.

    Doc's Studio reads documents -- including scanned ones -- with a local
    **Qwen3-VL** model: a GGUF file plus its ``mmproj`` projector, loaded
    straight into this process with ``llama-cpp-python``. Like Ultron's and the
    Presentation Studio's models these are *not* in-project checkpoints, so the
    folder is git-ignored and a multi-gigabyte model never dirties the working
    tree or bloats a program update. ``FAYD_DATA_DIR`` moves it with the rest of
    the data.
    """
    return data_dir() / "docs"


def docs_pages_dir() -> Path:
    """Where Doc's Studio keeps the page images it renders for a document.

    A scanned PDF page has no text layer, so the Studio rasterises it to a PNG
    and hands the *image* to the vision model. The rendered pages are a cache --
    reproducible from the source document at any time -- so they live under the
    git-ignored data folder rather than beside the document.
    """
    return docs_models_dir() / "pages"


def scene_studio_dir() -> Path:
    """Where the Scene Studio keeps its scenes, renders, and imported models.

    The Studio (the local DAZ-style 3D figure studio) writes everything it makes
    under this folder: saved scenes (``scenes/``), rendered PNGs (``renders/``),
    and any models the user imports (``library/``). It is git-ignored, so a saved
    scene or a multi-megabyte imported mesh never dirties the working tree or
    bloats a program update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "scene3d"


def scene_studio_scenes_dir() -> Path:
    """Where the Scene Studio saves its scenes."""
    return scene_studio_dir() / "scenes"


def scene_studio_renders_dir() -> Path:
    """Where the Scene Studio writes rendered images."""
    return scene_studio_dir() / "renders"


def scene_studio_library_dir() -> Path:
    """Where the Scene Studio keeps models the user imported or saved."""
    return scene_studio_dir() / "library"


def workplace_dir() -> Path:
    """Where the Workplace (the institute's digital office) keeps its data.

    The Workplace module (see :mod:`core.workplace`) stores its relational
    database, the documents it registers, and its backups under this folder. It is
    git-ignored, so institutional records and uploaded documents never dirty the
    working tree or bloat a program update. ``FAYD_DATA_DIR`` moves it with the
    rest of the data.
    """
    return data_dir() / "workplace"


def workplace_db_path() -> Path:
    """The Workplace relational database file (``data/workplace/workplace.db``)."""
    return workplace_dir() / "workplace.db"


def workplace_documents_dir() -> Path:
    """Where the Workplace keeps copies of the documents it registers.

    A registered document's *text* is indexed through the project's existing
    ingestion pipeline (never a second store); this folder holds the source files
    the Workplace itself copies in, so a project's document repository is
    self-contained and a later revision can be compared against the original.
    """
    return workplace_dir() / "documents"


def workplace_backups_dir() -> Path:
    """Where the Workplace writes database backups (``data/workplace/backups``)."""
    return workplace_dir() / "backups"


def characters_dir() -> Path:
    """Where the per-mouth logos live (``data/characters``, git-ignored).

    Each answering mouth -- Jarvis, Ultron, Vision, Banner, Natasha, Hakeem, and
    Cloud -- has its own dedicated chat window (see :mod:`gui.model_chat`), and
    each window shows a logo the user may replace with any picture. The copies
    are kept here, beside the rest of the user's own data, so replacing a logo
    never dirties the working tree and a program update never overwrites it.
    ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "characters"


def character_learning_dir() -> Path:
    """Where each character's own learning data is written (``data/characters/learning``).

    The seven answering mouths (Jarvis, Ultron, Vision, Banner, Natasha, Hakeem,
    and Cloud) each keep a small, file-backed learning record here: the trait
    profile that shapes their replies, the durable facts they were told, and the
    exchanges they took part in. The folder is git-ignored, so a character's
    learning never dirties the working tree and a program update never overwrites
    it -- and the main Fayd Al-Ruh model trains on the same files, so what a
    character learns reaches the project's own model. ``FAYD_DATA_DIR`` moves it
    with the rest of the data. It is a subfolder of :func:`characters_dir` so a
    learning file can never collide with a character's logo image.
    """
    return characters_dir() / "learning"


def romance_dir() -> Path:
    """Where the Romance & Companion Studio keeps its data (``data/romance``).

    The Studio (see :mod:`core.romance`) stores its relational database and its
    backups under this folder. It is git-ignored, so private conversations,
    character libraries, and relationship records never dirty the working tree or
    bloat a program update. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "romance"


def romance_db_path() -> Path:
    """The Studio relational database file (``data/romance/romance.db``)."""
    return romance_dir() / "romance.db"


def romance_backups_dir() -> Path:
    """Where the Studio writes database backups (``data/romance/backups``)."""
    return romance_dir() / "backups"


def romance_characters_dir() -> Path:
    """Where each companion keeps its **own** files (``data/romance/characters``).

    One sub-folder per companion holds its attributes (``profile.json``), its
    knowledge bank (``knowledge_base/``), and its learning record
    (``learning.json``) -- see :mod:`core.romance.character_files`. Keeping them
    together under the Studio's git-ignored data means a companion's private
    material never dirties the working tree, and one companion's folder can never
    reach another's. ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return romance_dir() / "characters"


def config_dir() -> Path:
    """Where the user's saved character configuration lives (``data/config``).

    The *shipped* defaults live in the repository's ``config/`` folder (read-only,
    tracked, so an update refreshes them); the configuration the user actually
    edited and applied lives here, under the git-ignored data folder, so a program
    update can fast-forward without overwriting a character's settings. The folder
    is git-ignored and ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "config"


def character_config_dir() -> Path:
    """Where each character's applied configuration is saved (``data/config/characters``)."""
    return config_dir() / "characters"


def romance_figures_dir() -> Path:
    """Where the Body & shape studio keeps **imported** human models.

    One sub-folder per figure slot (``woman`` / ``girl`` / ``man`` / ``boy``) holds
    a ready-made human model the user imported -- a DAZ 3D export, a MakeHuman OBJ,
    or any OBJ/STL/PLY mesh -- together with a small ``figure.json`` naming the file
    and where it came from. It is git-ignored like the rest of the Studio's data, so
    a large mesh never dirties the working tree, and ``FAYD_DATA_DIR`` moves it with
    the rest of the data. A slot with nothing imported is simply absent, and the
    studio shows that slot's own built-in figure instead.
    """
    return romance_dir() / "figures"


def character_bodies_dir() -> Path:
    """Where each character's **own body configuration** is saved (``data/bodies``).

    The FR-CCE character engine (see :mod:`core.character_generation`) stores one
    small JSON document per character here -- its template id, its body parameters,
    its morph values, its skeleton and material settings, the preset it came from,
    the last-modified time, and the engine version -- under a stable character id.
    It is git-ignored like the rest of the user's data, so a character's body never
    dirties the working tree, a program update never overwrites it, and
    ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "bodies"


def character_presets_dir() -> Path:
    """Where saved body presets live (``data/bodies/presets``, git-ignored).

    A *preset* is a named set of body parameters a user saved to return to later
    (``Save custom preset`` in the Body & shape window). One JSON document per
    preset lives here, beside the per-character body configurations, so a preset
    survives a program update and never dirties the working tree.
    """
    return character_bodies_dir() / "presets"


def _asset_roots() -> tuple[Path, ...]:
    """Every place a bundled read-only asset may live, most specific first.

    In a source checkout there is exactly one root (the repository). A wheel
    installs the *code* into ``site-packages`` but places the ``data-files``
    assets (``config/``, ``weights/``, ``knowledge/``) under the **install
    prefix** -- ``sys.prefix`` for a venv, the base prefix for a user/system
    install -- which is *not* :func:`bundle_root`. Both are therefore searched,
    so an asset is found whether the program runs from source, from a wheel, or
    from a PyInstaller bundle. A root that does not exist is still returned
    (callers fall back to the built-in default), and duplicates are dropped so a
    prefix that equals the source root is searched once.
    """
    roots: list[Path] = [bundle_root()]
    prefix = Path(sys.prefix)
    if prefix not in roots:
        roots.append(prefix)
    # A venv's `data/` sits beside the code but its assets are one level up at
    # the prefix; also honour the base prefix for a `--user` install.
    base_prefix = Path(getattr(sys, "base_prefix", sys.prefix))
    if base_prefix not in roots:
        roots.append(base_prefix)
    return tuple(roots)


def _first_asset(*relative: str) -> Path:
    """The first existing ``root/relative`` across :func:`_asset_roots`.

    Falls back to the source/bundle root when nothing exists yet, so a caller
    that only *writes* to the returned path (or checks ``.exists()``) sees an
    honest, canonical location rather than ``None``.
    """
    roots = _asset_roots()
    for root in roots:
        candidate = root.joinpath(*relative)
        if candidate.exists():
            return candidate
    return roots[0].joinpath(*relative)


def bundled_config_dir() -> Path:
    """The shipped, read-only character configuration inside the code or bundle.

    Resolved across the source/bundle root *and* the install prefix, because a
    wheel puts ``config/`` at the prefix while the code sits in ``site-packages``.
    """
    return _first_asset("config")


def learning_root_dir() -> Path:
    """The root of every independent learning store (``data/learning``).

    Inside it live the project model's own learning directory
    (``fayd_al_ruh/``) and one strictly isolated directory per character
    (``characters/<key>/``). It is git-ignored, so a character's learning never
    dirties the working tree and a program update never overwrites it.
    ``FAYD_DATA_DIR`` moves it with the rest of the data.
    """
    return data_dir() / "learning"


def memory_root_dir() -> Path:
    """The root of the durable long-term memory stores (``data/memory``).

    Phase 2 keeps each personality's memory database in its own folder under
    this root -- ``data/memory/<owner>/memory.sqlite3`` -- so the memory is
    git-ignored, local-only, and as isolated as the learning stores. The path is
    resolved by :mod:`core.learning_isolation` in the memory registry, so this
    helper only names the root; it is provided for documentation and tooling.
    """
    return data_dir() / "memory"


def main_model_learning_dir() -> Path:
    """The **project model's** own independent learning directory.

    The main Fayd Al-Ruh model learns independently here -- from its own
    interactions, the language-model answers it produced, verified internet
    information, and (through the controlled sharing interface) the permitted
    knowledge of six characters. It is a *separate* directory from every
    character's, and every record it acquires from a character is written here as
    its **own** record, never into the source character's folder.
    """
    return learning_root_dir() / "fayd_al_ruh"


def character_learning_store_dir(key: str) -> Path:
    """One character's strictly isolated learning directory.

    ``data/learning/fayd_al_ruh/characters/<key>``. A
    :class:`~core.character_learning_store.CharacterLearningStore` is built for
    exactly one owner and resolves exactly this path, so a character can only ever
    read and write its own store -- the isolation is structural, not a flag.
    """
    return main_model_learning_dir() / "characters" / key


def learning_audit_dir() -> Path:
    """Where the append-only learning audit lives (``data/learning/fayd_al_ruh/audit``).

    Every learning operation and every *refused* cross-character access is written
    here, so the isolation rules are auditable rather than merely intended.
    """
    return main_model_learning_dir() / "audit"


def studio_dir() -> Path:
    """Where the Code Studio keeps its own state (git worktrees, run logs).

    The Studio edits the project through *git worktrees* under this folder: one
    branch per change, checked out beside the code so it can be tested in
    isolation and merged back with a button. The folder is git-ignored, so a
    half-finished change never dirties the working tree and a program update
    (which only fast-forwards tracked files) never touches it.
    """
    return data_dir() / "studio"


def studio_workspaces_dir() -> Path:
    """The parent folder of every Studio worktree (one directory per change)."""
    return studio_dir() / "workspaces"


def self_improvement_dir() -> Path:
    """Where the controlled self-improvement loop keeps its own state.

    Everything the loop produces lives under this git-ignored folder: the
    metric samples, the weakness and proposal records, the experiment and
    deployment history, the approval decisions, and the audit log. Nothing here
    is committed, and nothing here is a production source, model weight, or
    dataset -- the loop only *records* what it observed and proposed.
    """
    return data_dir() / "self_improvement"


def self_improvement_metrics_dir() -> Path:
    """Where the performance monitor's bounded metric samples are stored."""
    return self_improvement_dir() / "metrics"


def self_improvement_experiments_dir() -> Path:
    """Where one folder per experiment (its sandbox artifacts) is kept."""
    return self_improvement_dir() / "experiments"


def self_improvement_backups_dir() -> Path:
    """Where a pre-deployment checkpoint/backup of tracked state is written."""
    return self_improvement_dir() / "backups"


def backups_dir() -> Path:
    """Where the Maintenance page writes a user-requested backup (``data/backups``).

    Git-ignored and ``FAYD_DATA_DIR``-aware like every other writable folder, so a
    backup never dirties the working tree. It holds the memory/learning database
    copies and the knowledge-base backup the Settings hub's Maintenance section
    offers; the copies are the user's own data, never committed.
    """
    return data_dir() / "backups"


def checkpoint_import_dir() -> Path:
    """Where a fetched weight file is staged before it is installed (``data/checkpoint_import``).

    Git-ignored and ``FAYD_DATA_DIR``-aware like every other writable folder, so a
    downloaded ``.npz`` never dirties the working tree. It is a *staging* folder
    only: :func:`core.checkpoint_import.install_weights` then copies the file into
    the exact folder the trainer reads from.
    """
    return data_dir() / "checkpoint_import"


def weights_pack_dir() -> Path:
    """The committed, ready-made weight pack that ships with a clone (``weights/``).

    Unlike the git-ignored ``data/`` folder, this one is *tracked*: it holds the
    curated, resumable ``.npz`` weights the project ships on purpose (a stronger
    language-model checkpoint and the petroleum policies), so a fresh clone can
    install them and continue training instead of starting from nothing. It is
    read-only at run time -- installing a pack entry copies it into ``data/``
    through :mod:`core.weights_pack`.

    Resolved across the source/bundle root *and* the install prefix, because a
    wheel places ``weights/`` at the prefix while the code sits in
    ``site-packages``.
    """
    return _first_asset("weights")


def bundled_artifacts_dir() -> Path:
    """Read-only artifacts inside the code or bundle, used as a fallback."""
    return _first_asset("ml", "artifacts")


def bundled_knowledge_dir() -> Path:
    """The committed, read-only learned knowledge the project ships (``knowledge/``).

    Resolved across the source/bundle root *and* the install prefix, because a
    wheel places ``knowledge/`` at the prefix while the code sits in
    ``site-packages``.
    """
    return _first_asset("knowledge")


def desktop_ui_dir() -> Path:
    """The built React desktop workspace (``ui/dist``).

    A source checkout builds it beside the frontend source; a wheel places the
    ``ui/dist`` data files at the install prefix; a PyInstaller bundle carries
    them in its extraction directory. :func:`_first_asset` searches all three,
    so the launcher resolves the same delivered files however the program was
    installed.
    """
    return _first_asset("ui", "dist")


def bundled_checkpoints_dir() -> Path:
    """Read-only language-model checkpoints inside the code or bundle.

    ``ml/llm/checkpoints`` ships as *package data* inside the ``ml`` package, so
    the source/bundle root finds it directly and no prefix search is needed.
    """
    return bundle_root() / "ml" / "llm" / "checkpoints"


def default_checkpoint() -> Path:
    """Prefer a user-retrained checkpoint, then fall back to the bundled one."""
    candidate = checkpoints_dir() / "fayd-llm.npz"
    if candidate.exists():
        return candidate
    return bundled_checkpoints_dir() / "fayd-llm.npz"


def model_registry_dir() -> Path:
    """Where the Model Manager's registry records live (``data/model_registry``).

    Git-ignored and ``FAYD_DATA_DIR``-aware, like every other writable folder, so
    a registry never dirties the working tree and no machine-specific path is
    ever baked into the code.
    """
    return data_dir() / "model_registry"


def model_manager_dir() -> Path:
    """Where the Model Manager's operation log lives (``data/model_manager``)."""
    return data_dir() / "model_manager"


def local_api_dir() -> Path:
    """Where the local HTTP API keeps its private runtime state (``data/local_api``).

    The bearer token is written here with owner-only permissions. The folder is
    git-ignored and ``FAYD_DATA_DIR``-aware, like every other writable folder, so
    a token never dirties the working tree or travels with a source update.
    """
    return data_dir() / "local_api"


def training_dir() -> Path:
    """The root of everything Phase 6 writes (``data/training``).

    Git-ignored and ``FAYD_DATA_DIR``-aware like every other writable folder, so a
    dataset snapshot, a training run record, or a LoRA adapter never dirties the
    working tree and no machine-specific path is ever baked into the code.
    """
    return data_dir() / "training"


def training_datasets_dir() -> Path:
    """Where versioned dataset snapshots and their manifests live."""
    return training_dir() / "datasets"


def training_runs_dir() -> Path:
    """Where one directory per training run is written."""
    return training_dir() / "runs"


def training_adapters_dir() -> Path:
    """Where a trained LoRA/PEFT adapter is stored (never the base weights)."""
    return training_dir() / "adapters"


def training_registry_dir() -> Path:
    """Where the training model/adapter registry records live."""
    return training_dir() / "registry"


def ensure_data_layout() -> None:
    """One-time upgrade step: gather pre-existing source data under ``data/``.

    Before this, a source build wrote ML artifacts, the knowledge base, learned
    documents, and the learning cursor straight into the repository. Those still
    exist on an upgrading machine, so on first run we copy them into ``data/``
    once; git-updated copies of the tracked artifacts keep working, and nothing
    the user trained is lost. Best-effort and silent: any failure simply leaves
    the old locations in place.
    """
    if is_frozen() or os.environ.get(ENV_DATA_DIR):
        return
    _copy_preexisting_data()
    _gather_legacy_models()


def _copy_preexisting_data() -> None:
    """Copy the pre-``data/`` source folders into ``data/`` once (best-effort)."""
    root = _source_root()
    data = root / "data"
    if data.exists():
        return

    pairs = (
        (root / "ml" / "artifacts", data / "ml" / "artifacts"),
        (root / "ml" / "llm" / "checkpoints", data / "ml" / "llm" / "checkpoints"),
        (root / "knowledge_base", data / "knowledge_base"),
        (root / "documents", data / "documents"),
    )
    if not any(source.exists() for source, _target in pairs):
        return
    try:
        for source, target in pairs:
            if source.exists() and not target.exists():
                shutil.copytree(source, target)
        cursor = root / "learned_cursor.json"
        if cursor.exists() and not (data / "learned_cursor.json").exists():
            data.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cursor, data / "learned_cursor.json")
    except OSError:
        pass


def _gather_legacy_models() -> None:
    """One-time upgrade step: gather a legacy general model into the shared folder.

    ``qwen3-1.7b`` used to live in ``data/natasha``; it is a general model every
    character may run, so it belongs in the public ``data/shared_models`` folder
    (see :mod:`core.shared_models`). Best-effort and silent -- a read-only data
    folder must not crash a run, and a machine with nothing to move is a no-op.
    """
    try:
        from core.shared_models import migrate_legacy_models

        migrate_legacy_models()
    except Exception:
        pass


__all__ = [
    "ENV_DATA_DIR",
    "artifacts_dir",
    "audiocpp_models_dir",
    "backups_dir",
    "bundle_root",
    "bundled_artifacts_dir",
    "bundled_checkpoints_dir",
    "bundled_config_dir",
    "bundled_knowledge_dir",
    "character_bodies_dir",
    "character_config_dir",
    "character_learning_dir",
    "character_learning_store_dir",
    "character_presets_dir",
    "characters_dir",
    "checkpoint_import_dir",
    "checkpoints_dir",
    "coder_models_dir",
    "config_dir",
    "data_dir",
    "default_checkpoint",
    "docs_models_dir",
    "docs_pages_dir",
    "ensure_data_layout",
    "executable_dir",
    "hakeem_models_dir",
    "is_frozen",
    "learning_audit_dir",
    "learning_root_dir",
    "main_model_learning_dir",
    "memory_root_dir",
    "model_downloads_dir",
    "model_manager_dir",
    "model_registry_dir",
    "models_dir",
    "natasha_models_dir",
    "piper_models_dir",
    "presentation_models_dir",
    "qwen_speech_models_dir",
    "romance_backups_dir",
    "romance_db_path",
    "romance_dir",
    "self_improvement_backups_dir",
    "self_improvement_dir",
    "self_improvement_experiments_dir",
    "self_improvement_metrics_dir",
    "shared_models_dir",
    "studio_dir",
    "studio_workspaces_dir",
    "training_adapters_dir",
    "training_datasets_dir",
    "training_dir",
    "training_registry_dir",
    "training_runs_dir",
    "ultron_models_dir",
    "vision_models_dir",
    "weights_pack_dir",
    "workplace_backups_dir",
    "workplace_db_path",
    "workplace_dir",
    "workplace_documents_dir",
]
