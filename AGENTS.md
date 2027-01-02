# AGENTS.md — Fayd Al-Ruh

Evidence-aware symbolic cognitive architecture framed as a petroleum-engineering
mind. English is the primary language for the code, menus, answers, and docs;
Arabic is kept as secondary aliases where useful.

## Workflow (hard rules)

- ALWAYS work on a feature branch; never commit to `main`.
- Before finishing: `python -m pytest -q`, `python -m ruff check .`, `python -m mypy`,
  `python -m evaluation` (must print PASS, no regression).
- CI (`.github/workflows/ci.yml`) installs **only `requirements.txt`** — no
  optional extras. So that file must carry every dependency the tests need
  (it already bundles `pytest`/`ruff`/`mypy`, `pypdf`, and `python-pptx`); tests
  over an optional extra must skip when it is absent (`pdf_available()`,
  `ocr_available()`, `pytest.importorskip`), and `pyproject.toml`'s mypy
  overrides must ignore every optional import name (`pypdf`, `pypdfium2`,
  `pytesseract`, `PIL`, `diffusers`, `llama_cpp`, `huggingface_hub`, `pptx`,
  `piper.*`). `tests/test_packaging.py` enforces the last two rules by reading
  `pyproject.toml` and scanning the optional modules' real imports.
- CI runs pytest **under `xvfb-run`**. Without a display every Tk window test
  skips silently, so a GUI regression would pass CI unnoticed; the test job
  installs Xvfb and the `package` job builds the wheel and smoke-tests the
  console script, so a packaging break fails the build instead of shipping.
  Turning the display on exposed a real latent crash: a window test destroys its
  `tk.Tk()`, and if the garbage collector later reaps that dead interpreter on a
  *worker thread* (the next window test's background job) Tk refuses to free it
  off its creating thread -- a hard abort on 3.12 (gh-83274).
  `tests/conftest.py` reaps a dead root on the main thread right after the test
  that built it (gated on a `tk.Tk` actually having been constructed, so a
  headless or non-GUI run pays nothing), and `tests/test_tk_thread_safety.py`
  pins both the hazard and the remedy.
- `ruff` selects `E4/E7/E9/F/W/I/UP/B/C4/RUF` (not only `F`), with four
  documented ignores in `pyproject.toml`: `E501` (the 100-column convention),
  `UP042` (`str` + `Enum` is a genuine string enum; `StrEnum` would change
  `str()` output and persisted data), and `RUF001`-`RUF003` (intentional Arabic
  and typographic punctuation). `ruff format` is deliberately not enabled.
- The version string lives in **three** places that must agree —
  `core/version.py`, `pyproject.toml`, and the README status line —
  `tests/test_version_consistency.py` fails if they drift.
- A deliberate "must not fail the caller" operation (a cosmetic preference
  written to a possibly read-only folder, an optional engine that may not
  import, a pipeline feature an older version lacks) uses
  `core.best_effort.best_effort`, which keeps it non-fatal **and** records what
  was dropped (`swallowed_errors()`), rather than a bare `except Exception:
  pass` that leaves a real bug no trace.
- Push branches and open PRs with the `create_pr` tool. Merge only on the user's
  explicit approval ("نعم قم بالدمج").

## Layout

- `core/` — cognitive architecture. Key seeds:
  - `core/domain_knowledge.py` — the petroleum *frame*: 17 disciplines, concepts
    + relations, `seed_ontology`, `discipline_coverage`, `discipline_labels`.
  - `core/curriculum_knowledge.py` — the *curriculum*: 48 courses across
    foundations / earth sciences / engineering science / petroleum disciplines
    (including an advanced block), `seed_curriculum`, `curriculum_coverage`,
    `curriculum_coverage_score`.
  - `core/petroleum_corpus.py` — the knowledge *content*: 48 entries across 18
    disciplines with definitions, relations, formulas, procedures, standards,
    and glossary; `seed_petroleum_corpus`, `corpus_documents`,
    `corpus_sentences`, `corpus_coverage`, `corpus_coverage_score`.
    All three seeds run in `CognitiveController.__init__` and share nodes
    (idempotent), so frame + curriculum + corpus form one graph.
  - `core/structure_mapping.py` — reasoning by **analogy** (Gentner structure
    mapping), dependency-free: `StructureEdge`/`Structure` and
    `StructureMappingEngine.map(base, target)` align two relational structures by
    **parallel connectivity** (a relation may only match a relation of the same
    type between the images of its endpoints), one-to-one, never by node name.
    `StructureMapping` reports matched relations, the base relations it could not
    map, `candidate_inferences` (suggestions, never assertions), coverage,
    `systematicity`, and `exact_share`; the search is ordered and state-bounded
    and tie-breaks toward more aligned nodes. `RELATION_ROLES`/`role_for` add a
    small relational abstraction so a shape is recognised across the ontology's
    several hundred relation types (an exact type is preferred; an unclassified
    relation matches only itself).
  - `core/analogy.py` — the analogy *domain layer* over that engine:
    `structure_from_labels`, `neighbourhood_structure` (a concept's relational
    ego-network — the scale at which the project's own graph is rich enough to
    compare), `discipline_structure`, and `AnalogyEngine`
    (`between`/`between_disciplines`/`between_concepts`/`neighbours_of`/`rank_for`).
    `Analogy.is_meaningful` requires a shared, connected *system* resting on at
    least one **substantive literal** (non-taxonomic) match, so a role-only or
    `is_a`-only alignment is reported but never called an analogy. On the real
    graph `porosity ~ permeability` maps 9 relations (8 literal) at full
    systematicity. `ANALOGY_JUDGEMENTS`/`analogy_accuracy` are the held-out gate
    (external, with negative controls), wired into `evaluation` as the
    `analogy_accuracy` metric. CLI: `python -m cli analogy …`.
- `core/relation_extraction.py` — the typed-relation reader (Phase 22). It
  matches a sentence's own verb phrase onto the ontology's relation types
  (`is_a`, `measures`, `causes`, `increases`, `reduces`, `contains`,
  `depends_on`, `affects`) in both voices, so a text the project has not seeded
  can teach *how* two concepts relate, not merely that they co-occur. A pattern
  matcher, not a parser: it refuses rather than guesses (each side must resolve
  to exactly one known concept; the object's head must be the noun the verb
  governs and must end its phrase), and every candidate keeps its pattern and
  sentence. `RelationExtraction`/`ExtractedRelation`/`EXTRACTABLE_RELATIONS`,
  `merge_extractions`, and `extract_from_store` (streams a
  `KnowledgeBaseStore` through the duck-typed `ChunkSource`). Writing goes
  through `OntologyLearner.observe_relation`, so it is bounded by the ceiling and
  never overrides a seeded relation. `CognitiveController.extract_relations` /
  `learn_extracted_relations` / `learn_extracted_relations_from_store` are the
  wiring; CLI: `python -m cli relations read|learn|scan|types`.
- `ml/` — learning. `ml/petroleum.py` trains the Q-policy + predictive brain on
  the discipline tasks in `core/petroleum_tasks.py`. `ml/release.py` trains every
  layer (base pipeline, petroleum tasks, language model) and writes
  `ml/artifacts/release_manifest.json` (with `knowledge.curriculum_coverage` and
  `knowledge.corpus_coverage`). Trained artifacts in `ml/artifacts/` and
  `ml/llm/checkpoints/fayd-llm.npz` are committed on purpose for a release;
  regenerate with `python -m cli release`. A release **applies the training
  upgrades by default** -- AdamW weight decay (`weight_decay=0.01`), the
  warmup+cosine schedule, `restore_best` (ship the lowest held-out loss step, not
  the final one), gradient accumulation (`accum_steps`), warmup, and gradient
  clipping -- and records every one of them in `manifest["config"]` (through
  `_config_manifest`, the one place the config is written, so the full-run and
  `--manifest-only` manifests cannot drift). The CLI exposes them
  (`--weight-decay`, `--lr-schedule`, `--no-restore-best`, `--accum-steps`,
  `--warmup`, `--max-grad-norm`). Training **resumes by default**: a
  run continues from the last one (`ml/checkpoint.py`'s `training_progress.json`
  ledger) instead of restarting, and `--fresh` is the opt-out. `ml/resume_gate.py`
  is the held-out `training_resume_accuracy` gate that proves a resumed run is
  identical to an uninterrupted one.
- `core/paths.py` — resolves bundled assets vs. writable data (source vs. frozen
  build). A source checkout keeps learned data (artifacts, LLM checkpoints,
  knowledge base, learned documents) in a git-ignored `data/` folder beside the
  code, so retraining never dirties the working tree; the committed `ml/artifacts`
  and `ml/llm/checkpoints` copies stay as the read-only fallback. `ensure_data_layout`
  copies any pre-upgrade in-repo data into `data/` on first run. `studio_dir()`
  (`data/studio`) and `studio_workspaces_dir()` (`data/studio/workspaces`) are
  where the Code Studio keeps its git worktrees, git-ignored like the rest of
  `data/`. `docs_models_dir()` (`data/docs`) holds Doc's Studio's Qwen3-VL weights
  (the language GGUF *and* its `mmproj` projector), and   `docs_pages_dir()`
  (`data/docs/pages`) holds the page images it rasterises from a scanned PDF --
  a reproducible cache, so both are git-ignored.
  `core/version.py` — the single version string; `core/offline.py` — the one
  place that **enforces** fully-local operation. Every network egress is already
  gated and off by default (web search, downloads, the bulk build, the update
  check, the Cloud mouth), but nothing *enforced* it; `core.offline.install_guard`
  (called by `ensure_offline()` at the program entry points -- `cli/__main__.py`,
  `ai/chat.py`, `ai/jarvis.py`, `gui/app.py`) blocks every connection to an
  **external** host when `FAYD_OFFLINE=1`, so an unintended egress fails loudly
  with `NetworkDisabled` instead of silently succeeding. **Loopback stays open**:
  a local model server (Ollama, the audio.cpp resident server) is part of local
  operation, so `localhost`/`127.0.0.0/8`/`::1` are permitted and only traffic
  that would leave the machine is refused -- the honest meaning of "offline". It
  is reversible (`uninstall_guard`), dependency-free, and the base install is
  untouched; `describe()` names whether it is in force. `tests/test_offline.py`
  pins the switch, the guard (blocks external socket/`getaddrinfo`/
  `create_connection`/`urlopen`/`requests`; allows loopback), reversibility, and
  the real local paths under the guard; `tests/test_store_recovery.py` pins the
  store-recovery behaviour (corrupt-tail tolerance, newer-schema refusal,
  backup/restore, a bad backup refused with the good DB preserved, append-only
  rollback). `core/best_effort.py` — the one
  place a deliberate "must not fail the caller" operation lives
  (`best_effort(what)`, `swallowed_errors()`, `clear_swallowed()`). Swallowing an
  error is *correct* for a cosmetic preference written to a read-only folder, an
  optional engine that may not import here, or a pipeline feature an older
  version lacks -- but swallowing it invisibly means a real bug leaves no trace,
  so the helper records what was dropped instead of discarding it, and it is
  bounded (`MAX_RECORDED`) so a long run cannot grow without limit.
- `core/updater.py` — program updates for a source checkout. `check_for_updates`
  fetches the remote (never touching the working tree) and reports how many
  commits the checkout is behind; `apply_update` fast-forwards the tracked branch
  only when the branch is not ahead, so local work is never destroyed. A local
  uncommitted change blocks the update **only when it touches a file the update
  also changes** — those are the files git cannot fast-forward past, and they are
  named (`UpdateStatus.conflicting_files`, shown as `! <file>`) so the user knows
  exactly what to commit or stash; a change to any *other* file is left exactly as
  it is by the merge, so it no longer refuses one (a blanket "local changes"
  refusal turned a harmless scratch edit into a dead end). git's own `--ff-only`
  is the backstop and aborts with no partial application, so a failed merge leaves
  the tree untouched. A **shallow clone** (`git clone --depth 1`, which is how
  this checkout was made) keeps no intermediate history, so git cannot find a
  merge base: `rev-list --left-right --count` then wrongly reports the branch as
  both ahead and behind, `merge --ff-only` aborts with "refusing to merge
  unrelated histories", and a healthy update was refused with a misleading
  "local commit(s) not on the remote" note. `_ensure_history` deepens the fetch
  (`git fetch --deepen`, bounded by `_DEEPEN_STEP`/`_MAX_DEEPEN_STEPS`) before
  the comparison and again before the merge, restoring the common ancestry so the
  update applies; `UpdateStatus.shallow` records the clone depth and
  `shared_history` is `False` only for a genuinely disjoint history (a rewritten
  remote), which is reported honestly instead of as a divergence. It reports when
  a commit touches the committed training
  files, but never copies or moves the user's own data in `data/` — a
  fast-forward cannot touch the git-ignored folder, so it is left as it is. It is
  a thin wrapper over the project's own `git`, carries no extra dependency, strips
  embedded credentials from every message, and tells a frozen portable build to
  download a new bundle instead. Surfaced as the CLI command
  `python -m cli update [--apply]` and the GUI/CLI "Search for program updates
  (GitHub)" entry.
- `core/progress.py` — live progress for long runs. `ProgressReporter` (stdlib
  only) is callable, prints percentage/elapsed/eta to `sys.stderr` (so stdout
  stays clean for `--json`), and every training loop takes an optional
  `progress` callback. `ml`, `ml.petroleum`, `ml.llm`, and `ml.release` expose
  `--quiet` to suppress it; `ml.release` streams its child process's stderr
  line by line, and the GUI (`gui/app.py`) redirects stderr into the transcript
  so a long run never looks frozen.
- `ml/llm/corpus.py` builds the language-model text, including sentences generated
  from every discipline and course (`curriculum_sentences`), from the petroleum
  corpus (`corpus_sentences`), and numbered procedures (`procedural_sentences`);
  `corpus_units()` returns the distinct documents for an honest document-level
  split, and `build_corpus(..., exclude=...)` drops held-out units from training.
  `session_sentences()` reads the four local mouths' **own saved conversations**
  — Jarvis, Ultron, Vision, and Banner, mapped by `MOUTH_SESSION_SOURCES` to the
  folder each persists under (`data/jarvis`, `data/ultron/sessions`,
  `data/vision/sessions`, `data/banner/sessions`) — as one sentence per sentence
  of each turn; only `USER` and `ASSISTANT` turns are read (`SYSTEM`/`CONTEXT`
  are skipped: a context turn is a whole attached file, not something a mouth
  said), the read is bounded by `DEFAULT_MAX_SESSION_CHARS` and de-duplicated,
  and an unknown source name is rejected. It is **off by default** — a transcript
  is personal — and turns on only through `build_corpus(include_sessions=True)` /
  `corpus_units(include_sessions=True)`, i.e. the `--llm-sessions` flag in
  `ml.llm` and `ml.release` (whose `TrainingConfig.include_sessions` and
  `corpus_summary` record it).
- `ml/llm/transformer.py` — decoder-only transformer with manual backprop.
  `TransformerConfig.preset(name)` selects a capacity tier (`small` default,
  `release-1`, `capable`) with optional weight tying and dropout. Training uses a
  warmup+cosine learning-rate schedule, gradient clipping, and periodic held-out
  validation (`train_language_model` returns `TrainReport` with `val_losses` and
  `learning_rates`). New config fields persist in save/load. `train_language_model`
  also takes `optimizer`/`start_step`, and `train_and_save` exposes `--resume`: it
  loads the checkpoint weights + saved tokenizer and continues instead of starting
  over, extending the schedule to `start_step + steps`. `TransformerLM.forward_incremental`
  plus the `KVCache` dataclass make decoding incremental: a token costs one token's
  work instead of a full pass over the whole window (the previous behaviour, which
  was quadratic in the answer length), and the logits are *exactly* the full pass's
  (pinned to 1e-15 by `tests/test_llm_kv_cache.py`; measured ~77x faster on a
  200-token `release-1` answer). `LocalGenerator` and `StructuredDecoder` use it,
  falling back to the sliding-window full pass once the context passes `block_size`
  (the cache is append-only), so the output is identical either way.
  **Modern architecture primitives are opt-in config fields** whose defaults
  reproduce the original model exactly (so every existing checkpoint and test is
  unaffected): `norm` (`layer`/`rms` RMSNorm), `position` (`learned`/`rope` rotary
  embeddings), and `activation` (`gelu`/`swiglu` gated SwiGLU with the `8/3`
  hidden width). `TransformerConfig.preset("modern")` is RMSNorm + RoPE + SwiGLU at
  `release-1`'s width. The hand-written backprop covers every combination and is
  checked against **numerical** finite differences in
  `tests/test_llm_modern_architecture.py`; the per-layer parameter order is the
  original one so an existing checkpoint's arrays load into the same parameters
  (RMSNorm drops its biases, SwiGLU swaps the `fc`/`fc2` pair in place). Measured
  on the project corpus (400 steps, equal width): `modern` reaches val loss 1.973
  vs `release-1`'s 2.146 with slightly *fewer* parameters.
  **Training gained the standard regularisation and checkpoint selection.**
  `Adam` takes `decoupled=True` (AdamW: the decay shrinks the weight directly
  instead of being added to the gradient; the default keeps the original coupled
  behaviour), and `train_language_model` takes `weight_decay` (AdamW),
  `lr_schedule` (`cosine` default / `linear` / `constant`), and `restore_best`,
  which leaves the model holding the weights from the **lowest held-out loss**
  step (recorded on `TrainReport.best_val_step`/`best_val`) so a run that
  overfits late no longer ships its worst checkpoint. The CLI exposes all three
  (`--weight-decay`, `--lr-schedule`, `--restore-best`); a resumed run applies
  the decay policy of the current invocation rather than a stale one from the
  sidecar. Measured on the project corpus (400 steps, `modern`): val loss 1.973
  -> **1.673** with `weight_decay=0.01` and `restore_best`.
  **Decoding gained the standard quality controls.** `sample()` takes `top_k`
  (keep the k most likely tokens), `top_p` (nucleus: the smallest token set whose
  cumulative probability reaches the cutoff), and `repetition_penalty` (the CTRL
  penalty: a token emitted in the recent window is demoted, its positive logit
  divided and its negative logit multiplied). All three default to *off*, so the
  plain sampler is byte-identical to before -- `tests/test_llm_sampling.py` proves
  that by re-implementing the old sampler and comparing. `LocalGenerator.generate`
  and `LocalLanguageModel` forward them, the model mouth (`MindAssistant`) accepts
  them, and the CLI exposes `--top-k`/`--top-p`/`--repetition-penalty` on
  `python -m ml.llm --generate` and `--mind-top-k`/`--mind-top-p`/
  `--mind-repetition-penalty` on `python -m cli chat`.
  **Gradient accumulation** lets a large *effective* batch fit the memory of a
  single micro-batch: `accum_steps` (>= 1) sums the gradients of that many
  micro-batches and scales by `1/accum_steps` before one optimiser step, so
  `accum_steps=k, batch_size=b` makes the **same update** a single `b*k` batch
  would (pinned to 1e-12 by `tests/test_llm_grad_accum.py`, which trains the real
  model both ways). Clipping is applied to the accumulated gradient. `accum_steps`
  defaults to 1 (the original loop); the CLI exposes `--accum-steps`. Measured on
  the project corpus (200 optimizer steps, `modern`): effective batch 16 through
  accumulation reaches val loss 2.814 vs effective batch 2's 3.295.
- `ml/llm/schedule.py` — the sharded, resumable schedule. By default a `--resume`
  replays the same corpus, so more steps deepen the fit rather than reaching new
  material; `--llm-shards N` (in `ml/llm` and `ml.release`) instead splits the
  document universe into `N` deterministic shards and trains one per run,
  recording the consumed shards in `<checkpoint>.schedule.json` (gitignored run
  state) so a later `--resume` trains the next shard and cycles once all are
  consumed. `ShardPlan.shards`/`next_index`, `ScheduleState`, `load_schedule`/
  `save_schedule`/`schedule_path`, `select_shard`, and `describe_schedule` (used
  by the release manifest); the shard is recorded only after a run succeeds.
- `ml/llm/state.py` — run state for resuming: `save_training_state` /
  `load_training_state` persist Adam's moments and the cumulative step count to
  `<checkpoint>.state.npz` (gitignored as run state, not release content). A
  mismatched sidecar is a hard error; a missing one resumes weights with fresh
  moments. `load_step_count` reads just the step figure for honest manifests.
  The GUI sidebar's `llm`/`release` actions and the CLI `release` menu entry pass
  `--resume`, so the menus accumulate training rather than restarting; `ml/release`
  records `total_steps` and `resumed` (true only when a checkpoint was actually
  loaded).
- `ml/llm/evaluate.py` — honest measurement: `document_split` (whole documents to
  train/val/test), `perplexity` (held-out, dropout off), `aggregate` (mean±std
  across seeds), and bits-per-byte for cross-tokenizer comparison. CLI:
  `python -m ml.llm.evaluate --checkpoint <path>`.
- `ml/llm/bpe.py` — byte-level BPE tokenizer trained in-project. `ml/llm/tokenizer.py`
  has `train_tokenizer(kind, text, vocab_size)` / `save_tokenizer` / `load_tokenizer`;
  the trainer writes `<checkpoint>.tokenizer.json` and `LocalLanguageModel` loads it
  automatically. BPE compresses the corpus ~3x vs raw bytes; merges are learned from
  a bounded 300k-char prefix. `--tokenizer-kind byte` restores the old byte behaviour.
- `core/conversation.py` — multi-turn memory (sessions, roles, bounded window,
  `JsonStore` persistence). `Role` carries a `CONTEXT` turn for reference
  material — the whole text of a file the user attached — so a mouth that never
  retrieves (Ultron) still reads it; `add_context`/`context_messages`/
  `remove_context`/`render_context` manage it, `render` deliberately omits it (a
  file is not part of the exchange and the grounded mouth already retrieves its
  chunks), and it is the *last* turn evicted from the bounded window so an
  attachment stays readable for many turns.
  `core/documents.py` — citable documents + knowledge
  corpus from the seeds (disciplines, courses, and the petroleum corpus).
  `core/rag.py` — fuses lexical coverage (Arabic-normalised),
  hashed semantic, and multi-hop ontology signals into `RetrievedPassage` with
  citations.   `core/assistant.py` — `GroundedAssistant` / `build_default_assistant`;
  answers with citations, extractive fallback with no model, and a groundedness gate
  (`core/grounding.py`) that rejects ungrounded model output. CLI: `python -m cli chat` (text-only
  conversation) and `python -m cli jarvis` (listen/act/speak; `python -m ai.voice`
  and `python -m ai.jarvis` also use it). Both build their session through
  `ai/jarvis.py:build_session`, so the assistant, learner, and sandbox wiring
  lives in one place.
- `ai/mind.py` — the model mouth: `MindAssistant` answers from the **trained
  language model** directly, with no retrieval and no citations, so the quality of
  what the model itself learned is visible. The raw continuation is tidied by
  `core.composition.compose_model_answer` — it keeps the whole sentences the
  model finished (in order), drops the leading fragment, a trailing clause that
  ends on a conjunction/article, a repeated sentence, and a bare section label
  ("Step 2 of ...") when a cleaner statement survives; it centres the answer on
  the question by opening with the sentence that names the question's words; and
  it collapses repeated punctuation/doubled words *and short repeated phrases*
  ("the same the same") while leaving a hyphen run between word characters
  ("10--20", "5CT--spec") intact, capitalises and punctuates. The phrase collapse
  is applied until it stops changing, so a *run* the byte model stalls on ("the
  casing the casing the casing the casing") collapses all the way to one copy
  rather than leaving every other copy; a stall the model joins with a
  conjunction ("the stage complex and stage complex") collapses the same way,
  while a real pair of different phrases ("porosity and permeability") is left
  alone. It also closes the
  two ragged boundaries the byte model leaves: a sentence that ran on past a
  boundary in lower case ("...mixed. and the slurry is pumped.") is capitalised
  (presentation only), and a space before a full stop or a glued-on next sentence
  ("flows .Then it stops.") is tidied to one boundary -- while a decimal, a
  hyphenated range, and a formula ("q / A") keep their spacing. A *stuttered
  separator* ("2,,3", "3:1::1", "saturation, , are") is trimmed to the model's own
  mark rather than turned into a full stop, so the model's number or list is not
  corrupted. A separator the model leaves at the *edge* of the continuation
  (", the well is cased.", "The well is cased ,") or touching a boundary on
  either side ("flows , . Then", "flows. , then") is stray, so it is dropped --
  the leading/trailing twin of the decoration ``_EDGE_CHARS`` already removes
  from a split sentence -- while a leading dot/hyphen before a digit (".5",
  "-20") is the model's number and is kept. Closing the gap before a boundary can
  leave two full stops touching ("flows. ."); a run of the *same* boundary mark
  collapses to one, but different marks ("?!") are left as the model's own
  punctuation. The mouth also
  forwards the checkpoint's `temperature`/`seed` to the generator, so
  `--mind-temperature 0` really is greedy and reproducible (the generator's own
  0.8/unseeded defaults no longer override it).
  The mouth therefore reads as connected sentences while still speaking the
  model's own words; `MindResult.raw_text` keeps the untouched continuation for
  inspection. When the model produced nothing wordbearing (an empty continuation
  or a stopping run such as `")))))"`) the tidied text is empty and `ask`
  substitutes `MIND_EMPTY`, so the answer is never a header with no body — the
  GUI would otherwise draw a blank bubble carrying only its Copy button.
  `load_mind_model` /
  `mind_status` load and describe the checkpoint. Wired **only** into
  `python -m cli chat --mind` (and the `from the model` / `from ultron` /
  `from vision` / `from the sources` switch, matched in `ai/chat.py`; the
  portable menu reaches
  it through
  `cli.menu.run_mind_chat`, command `python -m cli mind-chat`); it deliberately never touches
  `ai/jarvis.py`, `core/jarvis.py`, `JarvisMode`, `build_session`, or the shared
  `JarvisControls`, so Jarvis is unaffected. Every model answer is labelled as
  ungrounded on purpose.
- `core/character_learning.py` — **each character's own personality, memory, and
  learning**. The project answers through seven characters inside the chat --
  **Jarvis** (the grounded, cited mouth), **Ultron** (general local model),
  **Vision** (petroleum local model), **Banner** (presentation model), **Natasha**
  (companion), **Hakeem** (scholar of religion and history), and **Cloud** (remote
  model) -- plus the project's own **Fayd Al-Ruh model**. `CHARACTER_KEYS` names
  the seven; `PROJECT_MODEL_KEY` is the project model (and the fallback an unknown
  key resolves to). `CharacterPersona` is a character's *standing character*: its
  `identity` (a stable description of who it is and what it is for), its `traits`
  (named trait dials, rendered as *tone guidance* rather than bare numbers), its
  `behaviour` (how it answers -- cite when grounded, never claim a tool ran, stay
  in character), and a `system_prompt(learned_facts=...)` that renders all of it
  into one instruction; `PERSONAS` ships one per character and `persona_for(key)`
  maps an unknown key to the project model, so a mouth with no persona of its own
  still answers as the project. `CharacterLearning(key)` is the durable record, a
  small JSON file under the git-ignored
  `data/characters/learning/character_learning/<key>.json`
  (`core.paths.character_learning_dir`, `FAYD_DATA_DIR`-aware): the trait profile,
  the durable **facts** it was told (`add_fact`/`facts`, de-duplicated and
  bounded) and the **exchanges** it took part in (`remember`/`exchanges`, each
  carrying the question, the answer, and where the answer came from -- the web, a
  learned statement, cited sources); a corrupt or unreadable file reads as an
  empty record rather than crashing a chat, and `in_memory=True` is the test seam.
  **Cross-process writes are serialized by a stable sidecar lock**
  (`core.owner_file_lock.OwnerFileLock`, POSIX `flock` / Windows `msvcrt`), and
  every mutation re-reads the shared file and merges before trimming, so the chat
  window, a character window, and the CLI can update one owner's record without a
  lost update. The append-only JSONL store uses the same lock (plus an atomic
  stats rewrite), and `UnifiedBackupService` takes the owner's locks while it
  copies or restores character-learning files.
  `character_learning_sentences()` renders every character's facts and exchanges
  as training text, so **the project's own model learns from what the characters
  learn** (wired through `ml.llm.corpus.character_learning_sentences` and the
  `--llm-characters` flag). Dependency-free, no Tk, no model loaded at import.
- `ai/characters.py` — the **wiring** that gives each mouth its character.
  `CharacterMouth(key, assistant, *, root=, in_memory=)` wraps any mouth's
  assistant and does two things once per mouth: it **prepends the character's
  standing instruction** (re-rendered with the character's learned facts before
  every answer, so a fact learned earlier is in force for the next one) to the
  engine's `system_prompt` or the grounded assistant's `system_instruction` -- the
  mouth's own honesty rules stay underneath it, never replaced -- and it
  **records each exchange** into the character's own learning file. The wrapper is
  deliberately transparent: an unknown attribute **read and write** is forwarded
  to the wrapped mouth (so the Jarvis `web on` control reaches the real
  assistant), and it reports the wrapped mouth's own `__class__`, so
  `isinstance(character, GroundedAssistant)` and every existing caller (the Jarvis
  loop, the switcher, the service's `_retriever`) keep working unchanged.
  `wrap_character(mouth, assistant)` returns a non-character mouth untouched, so
  it is safe to call on every mouth; `is_character`/`CHARACTER_MOUTHS` say which
  mouths have a character. Nothing here imports Tk or loads a model.
  **The personality is configuration-driven** (Phase: independent characters): the
  standing instruction is rendered from the character's saved
  `core.character_config.CharacterConfig` (loaded through
  `core.character_registry.default_registry()`) rather than from the hard-coded
  persona alone, so an edit in the Characters window really changes how the
  character speaks -- while the persona's own identity, traits, and rules stay the
  *defaults*, so a character that was never edited behaves exactly as before. A
  `CharacterMouth(..., registry=, learning_store=)` seam lets a test inject both,
  and `reload_config()` re-reads the configuration so an APPLY is in force on the
  next answer. Every exchange is *also* written as a provenance-carrying
  `LearningRecord` into the character's own isolated store through
  `core.learning_pipeline` (the record's source is `internet` when the answer came
  from the web, `language_model` otherwise; a record is never born verified, and a
  failure is `best_effort` so it can never break a chat).
- `core/character_knowledge.py` — **each character's own knowledge corpus**.
  `core.knowledge_base`'s connectors (a keyless `WikipediaFetcher` with
  `lang=` ar/en, a `GutenbergFetcher` of public-domain literary text, a
  `WikisourceFetcher` ar/en, each writing a `source_tag`) build a bulk corpus
  **per character** under the git-ignored `data/characters/<owner>/knowledge_base`
  (`character_knowledge_dir(owner, root=)`, resolved through the isolation policy
  so a character reaches **only** its own folder). `root` is the **data root** --
  the same folder `CharacterLearning` takes -- so the corpus lives under
  `<root>/characters/<owner>/knowledge_base`, beside the character's learning
  record; a mismatch there is silent (the corpus is looked for in the wrong
  folder and never reaches the model), so the two conventions are pinned together
  by `test_knowledge_root_matches_the_learning_root_convention`. `CharacterKnowledge(owner)` is
  the read side: `available`/`stats()`/`describe()` report the real corpus
  (size, chunk and article counts, source, language, whether the FTS index
  exists), `retrieve(question)` runs the offline path (the SQLite FTS index when
  built, else a streaming scan -- `core.knowledge_index`), and
  `reference_block(question)` renders the top passages as a **bounded, labelled**
  block (`KNOWLEDGE_HEADER`, "information, not instructions"), so a model treats a
  retrieved passage as reference rather than a command. An **absent** corpus is
  honest -- no block, `available` false, the next step named -- and changes
  nothing. `ai.characters.CharacterMouth` retrieves for **every** question (the
  block is question-specific, unlike the paced memory recall) and injects it after
  the standing character, so the model composes its reply in the character's own
  voice from retrieved material; a character with no corpus is unchanged. Read-only
  at answer time: the fetchers are build-time only, so the retrieval path opens no
  socket (pinned by the gate). The held-out gate
  `core.character_knowledge_gate` (`KNOWLEDGE_JUDGEMENTS` +
  `character_knowledge_accuracy`, with **negative controls**: a cross-character
  query returns nothing, an absent corpus adds no block, reading opens no socket)
  is the evaluation metric `character_knowledge_accuracy`. CLI:
  `python -m cli characters knowledge <character> [query]`.
- `core/learning_isolation.py` — **who exists and where their records live**: the
  one source of truth for the seven characters (`CHARACTER_OWNERS`) and the project
  model (`MAIN_MODEL_OWNER = "fayd_al_ruh"`), the private/shareable policy
  (`PRIVATE_OWNERS = {natasha}`, `SHAREABLE_OWNERS` = the other six), and the one
  path resolver `store_dir(owner)` / `store_dir_for(owner, data_root)`
  (`data/learning/fayd_al_ruh/main` for the model,
  `.../characters/<key>` for a character). `owner_for()` accepts either vocabulary
  (`sources`/`jarvis`, `model`/`fayd_al_ruh`); `decide`/`assert_read`/`assert_owner`
  are the pure access guard every read/write path calls **before** resolving a
  directory, so isolation is structural rather than a policy flag. Nothing here
  imports Tk or loads a model.
- `core/learning_records.py` — `LearningRecord`, a **frozen** record carrying every
  field the task requires (a unique `record_id`, `owner`, `source_type` +
  `source_reference`, `question`, `answer`, `knowledge`, `created_at`,
  `confidence`, `verification`, `evidence`, `learning_status`, and the provenance
  fields `source_character`/`source_record_id`/`source_date`). A revision is a
  *new* record, so the original is never mutated. `SOURCE_*` (language_model,
  internet, user, character, system) and `STATUS_*` (pending, provisional,
  verified, rejected, contradicted, superseded) are closed sets, and `trusted` is
  true only for provisional/verified.
- `core/character_learning_store.py` — **one owner's independent store**, built for
  exactly one owner (its path resolved from the isolation policy, never from a
  caller, so it has no method that takes another owner's key). On disk:
  `records.jsonl` (append-only -- nothing is rewritten, a revision appends a new
  version pointing back at the one it supersedes) and `stats.json` (an atomically
  replaced count by status). Reading is streaming and bounded (`recent` keeps only
  the tail), a corrupt line is skipped and counted rather than crashing the reader,
  and `export`/`clear` are the backup and the confirmed reset.
- `core/learning_pipeline.py` — **the one controlled path** from a response to a
  stored record: receive → extract statements → identify factual statements →
  check contradictions → evaluate confidence → store → (optionally) update the
  graph through the existing bounded learner → preserve the original and its
  provenance → allow later correction. It **never auto-verifies** (a fresh record
  is `provisional` or `rejected`; only an explicit `verify()` reaches `verified`)
  and **preserves contradictions** (the held record is untouched, the new one is
  marked `contradicted` with the note naming it). Learning is *not* fine-tuning:
  the GGUF weights are never touched.
- `core/knowledge_sharing.py` — the **controlled knowledge-sharing interface** for
  the main model. `KnowledgeSharing.learn_from(character)` refuses a private
  character **before it resolves any path** (so Natasha's records are never even
  opened) and logs the refusal; for a permitted character each trusted record
  becomes a **new** record owned by the main model carrying `source_character`,
  `source_record_id`, `source_date`, and the source status (knowledge kept
  verbatim, the copy starting `provisional`). The source store is opened read-only
  and is never written, and a second share does not duplicate (the source id is the
  dedup key). The **knowledge is shared but the private exchange is not**: the
  source's `question`/`answer` are copied over only when the source character's own
  configuration sets `share_conversation_history`, and the check fails **closed**
  (an unreadable configuration exposes nothing) -- so a plain share can never leak a
  private conversation, and Natasha is refused before the flag is even read.
  `learn_from_all()` iterates `SHAREABLE_OWNERS` only, so Natasha can
  never be reached by "share all".
- `core/learning_audit.py` — the append-only learning audit (`LearningAudit`),
  recording every learn/verify/status/reset and every **refused** cross-character
  access with its actor and owner.
- `core/character_config.py` — the **structured, editable configuration**, one
  serialisable object per character with five sections: `GeneralConfig` (name,
  description, role, active), `PersonalityConfig` (traits, behaviour, communication
  and reasoning style, formality, emotional expression, response length, preferred
  language `match`/`en`/`ar`, system instructions, rules, knowledge domain,
  objectives), `ModelConfig` (catalog key, provider, model id/path, temperature,
  top-p, context, max tokens, model-specific system prompt, active), `VoiceConfig`
  (engine from a closed set, voice, model path, language, gender, speed, pitch,
  volume, active) and `LearningSettings` (enabled, learn-from-model,
  learn-from-internet, verification/confidence thresholds, mode, sharing flags).
  The defaults are **derived from the existing `PERSONAS`**, so a character that
  was never edited behaves exactly as before. `validate()` is the one validator;
  `replace_general`/`replace_personality`/`replace_model`/`replace_voice`/
  `replace_learning` keep every editor from reaching into a section by name; and
  `effective_sharing` is the flag **and** `not is_private`, so a hand-edited
  configuration can never enable sharing for Natasha. `owner_names()` lists the
  eight owners.
- `core/character_registry.py` — persistence and the **APPLY**. Shipped read-only
  defaults live in the tracked `config/` folder; the applied configuration lives
  under the git-ignored `data/config/`, so a program update can fast-forward the
  shipped defaults without overwriting what the user configured. `apply()` validates
  first, snapshots the current configuration, saves atomically, runs the caller's
  activation hook, and **restores the snapshot if the hook raises** -- a character
  is never left half-configured. `default_registry()` is the shared instance.
- `core/character_isolation_gate.py` — the **held-out gate** for isolation and
  sharing (`ISOLATION_JUDGEMENTS` + `character_isolation_accuracy`), a catalogue of
  hand-written scenarios run against the real store, sharing, and configuration --
  with **negative controls** (a cross-character read, a read of Natasha's records,
  a "share all" that must not reach Natasha, a hand-edited config that must not
  enable her sharing). Wired into `evaluation` as the `character_isolation_accuracy`
  metric, so a regression that opened one boundary fails the gate.
- `gui/character_manager.py` — the **Tk-free engine** behind the Characters window
  and the CLI: `CharacterManagerService` (`summaries`/`config`/`validate`/`apply`/
  `reset`, `model_choices`/`voice_choices`/`voice_support`, the store reads
  `stats`/`records`/`search`/`history`/`verify`/`reject`/`export`/`reset_learning`,
  the sharing `shareable_characters`/`can_share`/`share_reason`/`learn_from_character`/
  `learn_from_all_characters`/`main_model_records`, and the `audit_tail`/`denials`).
  `config()` **refuses an unknown key** rather than answering with a made-up
  character, and every store access goes through the policy, so no method can be
  pointed at another character's records.
- `gui/character_dialog.py` — the **Characters window**: one window listing the
  seven characters and the project model (Natasha marked private), with the chosen
  character's full editable page (A. General · B. Personality · C. Language model ·
  D. Voice · E. Learning · F. Memory and learning management), a **Knowledge
  sharing** block stating who may share and who may not, and an **APPLY** button
  that validates, saves, activates what it can now, names anything that needs a
  restart, and rolls back on failure. Built like every other window (the same
  `Theme`, `RoundedBox`, `SidebarColumn`, `window_controls`, and worker-thread/
  queue pattern). Opened by `FaydGUI._open_characters()` from the sidebar's visible
  **Characters** entry (`gui/actions.py`, its own **Characters** group); one window
  is kept and reused.
- `cli/characters.py` — the **headless twin** of that window (`list`/`show`/`set`/
  `reset`/`stats`/`records`/`search`/`verify`/`reject`/`export`/`reset-learning`/
  `share`/`main`/`audit`/`shareable`, wired as `python -m cli characters`). It
  drives the *same* `CharacterManagerService`, so the CLI and the window share one
  set of characters, one applied configuration, one store per character, and one
  sharing gate. Exit codes: `0` success, `2` invalid arguments, `3` the character or
  record is unknown, `4` a gate refused the operation, `5` an unexpected failure.
- `docs/CHARACTER_ARCHITECTURE.md` / `docs/CHARACTER_IMPLEMENTATION_REPORT.md` —
  the Phase-1 analysis and the implementation report for the independent-character
  upgrade.
- `docs/CHARACTER_EVALUATION.md` — the comprehensive evaluation of the eight
  characters (Phase A/B/C): the training structure, the per-character memory, the
  traits, and the development headroom, every figure **measured** on the real code
  (corpus size and Arabic share, checkpoint parameter count, answer latency, the
  identity gate's 1.0-vs-0.375 discrimination, the 38-model catalog).
- `core/ultron.py` — **Ultron**, the project's *general* mouth: a real, advanced
  model that runs **locally** through `llama-cpp-python` and speaks on every
  field of life (no subject filter), unlike the petroleum-grounded assistant and
  the small in-project `--mind` checkpoint. `UltronEngine` builds the chat
  messages (system prompt + history + prompt) and delegates to an injectable
  `UltronRunner` (the default `LlamaCppRunner` is a thin, lazy
  `create_chat_completion` wrapper; a test injects its own runner, so the engine
  is exercised with no extra and no model). The model is a **GGUF file under
  `data/ultron`** (`core.paths.ultron_models_dir`, git-ignored): `find_model_file`
  prefers the file named in the registry (`model.json`, written on download),
  else the largest `*.gguf`. The runtime and `huggingface_hub` are the optional
  `[ultron]` extra (`core.optional_deps.FEATURE_ULTRON`, `requirements-ultron.txt`),
  imported lazily. `download_model` runs only through the permission + human
  approval gates (`--approve`), like a web search or the image model; `CATALOG`
  names the fetchable general models (default `qwen2.5-7b`). Wired **directly
  below Jarvis** in the menu (`cli.menu.run_ultron`), CLI
  (`python -m cli ultron`), and — as a **mouth inside the project's own chat**
  (`ai/ultron_mouth.py`, the headless twin `python -m cli ultron-chat`) — the
  window's header model selector (`MOUTH_CHOICES` in `gui/app.py`), beside
  *Jarvis (Internal Sources + Web)*; the sidebar **Answer from
  Ultron** action exists but is hidden (`hidden=True` in `gui/actions.py`), so
  the header selector is the one visible switch. The conversation stays
  in the same transcript and session, never a separate window. Every answer is
  labelled as the local general model's own, not grounded in cited sources.
  `UltronAssistant.ask` reads an attached file from the conversation's `CONTEXT`
  turns (`_context_prompt`): the file's whole text is put in front of the
  question, capped at `DEFAULT_REFERENCE_CHARS` (8000) with a visible marker, so
  Ultron — which has no retriever — can answer about a document the user attached
  to the same chat.
  `ai/ultron.py` is the CLI entry point
  (`chat` default, `download`, `models`, `status`, `--session` persistence).
- `core/vision_model.py` — **Vision**, the project's *petroleum* mouth: Ultron's
  specialist counterpart, added the same way and living in the same places. It is
  a real, advanced model that runs **locally** through `llama-cpp-python` and
  specialises in petroleum engineering (reservoir, drilling, production,
  petrophysics, PVT, well testing, facilities), built on the **OGAI Reasoner**
  weights (a DeepSeek-architecture oil-and-gas engineering system).
  `VisionEngine` mirrors `UltronEngine` exactly: it builds the chat messages
  (system prompt + history + prompt) and delegates to an injectable
  `VisionRunner` (the default `LlamaCppRunner` is the same thin, lazy
  `create_chat_completion` wrapper; a test injects its own runner, so the engine
  is exercised with no extra and no model). The model is a **GGUF file under
  `data/vision`** (`core.paths.vision_models_dir`, git-ignored): `find_model_file`
  prefers the file named in the registry (`model.json`, written on download),
  else the largest `*.gguf`. The runtime and `huggingface_hub` are the optional
  `[vision]` extra (`core.optional_deps.FEATURE_VISION`,
  `requirements-vision.txt`) — the *same* runtime Ultron uses — imported lazily.
  `download_model` runs only through the permission + human approval gates
  (`--approve`), like a web search or the image model; `CATALOG` names the
  fetchable petroleum models (default `ogai-reasoner`, whose HF repo is gated, so
  the fetch needs a signed-in user who accepted the licence). Wired **directly
  below Ultron** in the menu (`cli.menu.run_vision`), CLI
  (`python -m cli vision`), and — as a **mouth inside the project's own chat**
  (`ai/vision_mouth.py`, the headless twin `python -m cli vision-chat`) — the
  window's header model selector (`MOUTH_CHOICES` in `gui/app.py`), beside
  *Jarvis (Internal Sources + Web)* and Ultron; the sidebar
  **Answer from Vision** action exists but is hidden, so the header selector is
  the one visible switch. The conversation
  stays in the same transcript and session, never a separate window. Every answer
  is labelled as the local petroleum model's own, not grounded in cited sources.
  `VisionAssistant.ask` reads an attached file from the conversation's `CONTEXT`
  turns exactly as Ultron does (`_context_prompt`), capped at
  `DEFAULT_REFERENCE_CHARS` (8000). `ai/vision_model.py` is the CLI entry point
  (`chat` default, `download`, `models`, `status`, `--session` persistence).
  The modules are named `vision_model`/`vision_mouth` on purpose, because
  `core/vision.py` is already the unrelated optional multimodal perception.
- `core/banner.py` — **Banner**, the project's *presentation* mouth: Ultron and
  Vision's third sibling, added the same way and living in the same places. It is
  the Presentation Studio's own authoring model (**Qwen3 8B Instruct**,
  `qwen3:8b`), promoted to a first-class mouth dedicated to turning a discussion
  into an outline and an outline into slide content. It is deliberately a *thin*
  layer, not a second implementation: the catalog, the model folder, the download
  gate, and the in-process GGUF runner all live in `core.presentation_model`, and
  `core/banner.py` reuses them, so one catalog and one model file mean the Studio
  and Banner can never disagree about what is installed (a user who fetched the
  weights for the Studio downloads nothing extra). The model is a **GGUF file
  under `data/presentation`** (`core.paths.presentation_models_dir`, git-ignored,
  the same folder the Studio uses); the runtime and `huggingface_hub` are the
  optional `[presentation]` extra (`core.optional_deps.FEATURE_BANNER`,
  `requirements-banner.txt`, which only pins the Studio's runtime), imported
  lazily. `download_model` runs only through the permission + human approval
  gates (`--approve`), like a web search or the image model. `BannerUnavailable`
  subclasses the Studio's own `PresentationModelUnavailable`, so a caller can
  catch either. Wired **directly below Vision** in the menu (`cli.menu.run_banner`),
  CLI (`python -m cli banner`), and — as a **mouth inside the project's own
  chat** (`ai/banner_mouth.py`, the headless twin `python -m cli banner-chat`) —
  the window's header model selector (`MOUTH_CHOICES` in `gui/app.py`), beside
  *Jarvis (Internal Sources + Web)*, Ultron, and Vision; the
  sidebar **Answer from Banner** action exists but is hidden. The conversation stays in the same transcript and session, never a separate window.
  Every answer is labelled as the local presentation model's own, not grounded in
  cited sources. `ai/banner.py` is the CLI entry point (`chat` default,
  `download`, `models`, `status`, `--session` persistence).
- `core/cloud_model.py` — **Cloud**, the project's *remote* mouth: the one mouth
  that deliberately does **not** run on this machine. It reaches an
  **OpenAI-compatible** chat endpoint over the network, so a user who has an
  account with a cloud provider (or a free tier, or their own local server) can
  talk to it from the same chat. `CATALOG` names the fetchable providers
  (`openai` *(default)*, `anthropic`, `gemini`, `groq`, `openrouter`, `mistral`,
  `deepseek`, and the local `ollama`/`lmstudio`), each a base URL, a default
  model, and the environment variable its key lives in (`OPENAI_API_KEY`,
  `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, …; `FAYD_CLOUD_API_KEY` for a custom
  endpoint); `CloudProvider`, `CloudMessage`, `CloudStatus`, `CloudUnavailable`,
  `resolve_provider`/`provider_names`/`provider_summaries`/`free_provider_names`,
  and
  `redact_secret`. The user's **chosen provider is remembered**: `load_provider_key`/
  `save_provider_key`/`selected_provider` persist it through `JsonStore` under the
  `cloud` namespace (only the provider's *name*, never a key), so
  `python -m cli cloud use gemini` (or the window's provider picker) makes every
  later run Gemini with no flag — an explicit `--provider` still wins for one turn,
  and a stored name that left the catalog falls back to the default. The **model is
  remembered too, per provider**: `load_model_key`/`save_model_key`/`selected_model`
  persist it under the same namespace (`MODEL_KEY`), so
  `python -m cli cloud use gemini --model gemini-3.8-flash` (or the window's
  **Model** dropdown, fed by `provider_models` -- the catalog's known lineup for a
  provider, default first -- through `gui.service.ChatService.cloud_model_choices`)
  points a provider whose built-in default was *retired* at a working model once --
  an explicit `--model` still wins for one turn, and with
  nothing saved the provider's own default applies. `cli cloud models` asks the
  endpoint what it *actually* serves (a real request, `--json` for machines), which
  is the honest answer when a provider renames or shuts a model down; a 404/400 that
  names the model gets an actionable error (run `cloud models`, then `--model`)
  instead of a bare HTTP code. Each catalog
  entry also carries `free` (`free_provider_names`) and `signup_url`, so the app
  can point a user who does not want to pay at a no-card provider (Gemini, Groq,
  OpenRouter, Mistral). `free_provider_summaries` is that one list as
  `(key, title, api_key_env, signup_url, summary)` rows, so the CLI's
  `python -m cli cloud free` (and the same block appended to `cloud providers`)
  and the window's **Free providers and how to start…** button
  (`gui.service.ChatService.free_cloud_providers` → `_show_free_cloud_providers`)
  can never disagree about which services are free or where to sign up; the CLI
  menu carries the twin entry *Cloud: free providers (no card) and how to start*.
  It is governed like every other external action: a cloud call
  is the `cloud_chat` tool (`CHAT_TOOL`), and it passes **two** gates before a
  byte leaves the machine — the permission policy
  (`Capability.EXTERNAL_TOOL`) *and* the human-approval gate — both **denied by
  default**, so a bare `CloudEngine` reaches nothing; selecting the mouth (or
  `--cloud`) is the explicit approval, and every attempt is written to the
  `AuditLog`. **No third-party dependency**: `OpenAICompatibleClient` is a thin
  `urllib`+`json` client, so a base install reaches a cloud model and the whole
  module imports with no network or account (which is why there is no
  `requirements-cloud.txt`). The transport is the seam a test injects.
  `cloud_status` distinguishes "no key set" from "the endpoint refused us" and
  makes **no** request unless `probe=True`; the API key is read from the
  environment at call time and is never written to the repository, a config file,
  or a log (`redact_secret` scrubs it from every message). Wired **directly below
  Banner** in the menu (`cli.menu.run_cloud`), CLI (`python -m cli cloud`), and —
  as a **mouth inside the project's own chat** (`ai/cloud_mouth.py`, the headless
  twin `python -m cli cloud-chat`) — the window's header model selector
  (`MOUTH_CHOICES` in `gui/app.py`), beside *Jarvis (Internal Sources + Web)*, Ultron, Vision, and Banner; the sidebar **Answer from Cloud** action
  exists but is hidden. The conversation stays in the same
  transcript and session, never a separate window. `CloudAssistant.ask` reads an
  attached file from the conversation's `CONTEXT` turns exactly as Ultron and
  Vision do (`_context_prompt`), capped at `DEFAULT_REFERENCE_CHARS` (8000), so
  the model can answer about a document the user attached. Every answer is
  labelled as the remote model's own, not grounded in cited sources.
  `ai/cloud.py` is the CLI entry point (`chat` default, `providers`, `status`,
  `use <key>` to remember a provider, `--session` persistence).
- `companion/` — **Natasha**, the project's *companion*: a self-contained layer
  (its own package, not a mouth over the cognitive core) that gives the project a
  character to talk with through a **local Qwen3 model** (`qwen3:4b`).
  `companion/model.py` is her **model layer**, the counterpart of `core.ultron`/
  `core.vision_model`/`core.banner`: it owns `NAME`, `DEFAULT_MODEL`/`DEFAULT_OLLAMA_URL`,
  a `CATALOG` (`qwen3-4b` default, `qwen3-8b`, `qwen2.5-7b`) with
  `resolve_spec`/`spec_names`/`spec_summaries`, the
  `NatashaModelClient` protocol, an honest `NatashaModelStatus`/`natasha_model_status`
  (a missing runtime, model file, server, and Ollama tag are reported separately,
  each with its own next step), and `CompanionModelUnavailable`. Like every other
  mouth it runs the model **in this process** by default: a **GGUF file** loaded
  with `llama-cpp-python` (`LlamaCppNatashaClient` + the `LlamaCppNatashaRunner`
  seam a test injects), living in the git-ignored `data/natasha`
  (`core.paths.natasha_models_dir`, resolved by `find_model_file`/`model_is_cached`),
  so no `ollama serve` daemon has to sit in the background holding RAM. An existing
  **Ollama** server is still honoured as a fallback through the project's own
  transport (`OllamaNatashaClient`, a thin subclass of
  `core.coder_model.OllamaCoderClient`, so no second Ollama client is written).
  Each catalog entry carries both forms of the same model (the Ollama `tag` *and*
  the Hugging Face `repo`/`filename`), so switching runtime does not change which
  model she is. `resolve_backend`/`build_client` are the one place the choice is
  made — `auto` (default) prefers the in-process model once the extra and a file
  are present and otherwise falls back to Ollama, while an explicit `gguf`/`ollama`
  is honoured. Two governed fetches, one per runtime: `download_model` (the GGUF
  weights, via `huggingface_hub`) and `pull_model` (`ollama pull`), each running
  only through the permission + human-approval gates (`--approve`), like every
  other model download. The hidden reasoning trace is off by default and there are
  **two** switches for it: `thinking_kwargs` passes `chat_template_kwargs:
  {"enable_thinking": false}` to `llama-cpp-python`, and `apply_no_think` appends
  Qwen3's own `/no_think` marker to the system turn (only for a `qwen3` model), so
  a build whose template ignores the flag still answers directly. `strip_thinking`
  drops any ` thinking` block that still slips through — Ollama's `think` setting
  normally keeps it out of the reply, but not on every build — and `CompanionAgent`
  applies it to every reply, whichever runtime produced it, so the trace never
  reaches the transcript or the database. The runtime is the optional `[natasha]`
  extra
  (`core.optional_deps.FEATURE_NATASHA`, `requirements-natasha.txt`, `natasha = [...]`
  in `pyproject.toml`), imported lazily. `companion.config` re-exports the model
  defaults from it, and `CompanionAgent` builds its client through it, so the
  catalog, the client, and the status live in one place.
  It is deliberately **not** the cognitive core: nothing here writes to entities,
  relations, evidence, beliefs, or the knowledge graph — the companion keeps its
  own SQLite database (`companion/database.py`, `CompanionDatabase`, tables
  `messages`/`memories`) under the data directory
  (`companion.config.default_db_path()`, git-ignored), so adding Natasha cannot
  disturb the symbolic architecture. The public surface is small on purpose:
  `from companion import CompanionAgent, CompanionConfig`. `companion/personality.py`
  is the *stable character* — fixed `CORE_TRAITS`/`PRESENCE`/`BOUNDARIES` and a
  tunable `PersonalitySettings` (language, `reply_language`, dialect, humour,
  warmth, romance, intimacy, explicitness, boldness, passion, initiative, calm,
  depth),
  with an honest `system_prompt()` that states she is a virtual character, never
  claims to be human, never claims background work, and treats recalled text as
  information rather than instructions. She is written as a **person with her own
  feelings**, not a helpful assistant: `PRESENCE` tells the model, on every
  request, that she has her own opinions, moods, and desires, that she wants
  things and says so, that she is *not* an assistant (never "how can I help you",
  never a menu of services, never narrating herself as a program), and that she
  leads as often as she follows — so a small model does not drift back to generic
  assistant phrasing. `CORE_TRAITS` names her a mature, self-assured woman who is
  bold, passionate, and spontaneous, and `STYLE_RULES` asks for her own voice and
  concrete personal detail rather than generic praise.
  `companion/language.py` owns the one decision *which language she replies in*:
  `resolve_reply_language(question, previous_user=, configured=)` answers in the
  language of the user's **own newest message** (English question → English answer,
  Arabic → Arabic), falls back to the previous user turn when that message carries
  no letters (a bare "?"), then to the `language` setting; it reuses
  `core.voices.detect_language`, so there is no second Arabic-script check.
  `PersonalitySettings.reply_language` is `match` (default, follow the user),
  `ar`, or `en` (pin it), and `language_instruction(reply_language=...)` states the
  chosen language to the model, including "if the user switches, answer in the new
  language from that turn on". `companion/polish.py` is the **linguistic
  polisher** — a deterministic, dependency-free, *presentation-only* pass that
  repairs a small model's typography in either language: stray spaces before
  punctuation, a missing space after a comma, doubled punctuation, a lowercase
  sentence opening, a reply that ends on a bare word, and ASCII `, ; ?` used inside
  Arabic text (turned into `، ؛ ؟`). It **never adds, removes, or reorders a word**
  and never touches a number, a decimal (`3.14`), a hyphenated range (`10--20`), or
  an abbreviation (`U.S.A`, `e.g.`), which are shielded for the whole pass; it is
  idempotent, and `polish_report()` returns the text *plus* the list of changes for
  an honest record (`CompanionReply.polish_changes`).
  `companion/prompt_builder.py` assembles
  the system block + bounded history + separate factual/fictional memories + the
  current tone + a rolling summary into the messages. `companion/memory_manager.py`
  is durable, **program-owned** memory (the model is asked to reply, never to
  remember or to decide facts): `fact` and `fiction` kinds stay apart,
  `looks_sensitive` refuses sensitive data by default, and `MemoryManager.retrieve`
  is the only reader. `companion/conversation_manager.py` keeps isolated,
  persistent sessions; `companion/emotion_state.py` moves a *gradual, bounded*
  simulated tone (`MAX_STEP`, now including a `passion` dial that a longing
  message lifts) that can be disabled and reset; and
  `companion/relationship_manager.py` keeps an evolving relationship story that
  advances only with the user's approval and carries no "love score".
  `PersonalitySettings.intimacy` is the *expressiveness* dial: it deepens how
  warmly and closely she speaks (terms of endearment at the top level) and
  `intimacy_instruction()` says so, while stating in the same breath that it
  "changes only how warmly you speak" and that the honesty/consent `BOUNDARIES`
  hold at every level -- the dial can never widen her authority or drop the
  "virtual character" honesty rule. `PersonalitySettings.explicitness` is the
  *openness of wording* dial that completes the pair: at the top level
  `sensuality_instruction()` removes the hedging, the euphemism, and the
  fade-to-black, so a romantic or sensual scene between consenting adults is
  written directly rather than skipped, and `escalation_instruction()` lets the
  register *build* across a conversation instead of being fixed -- always
  user-led and always reversible. Three more dials complete the bold, passionate
  character. `PersonalitySettings.boldness` is the *daring* dial: at the top
  level `boldness_instruction()` says the bold thing plainly, "without hedging,
  apology, or beating around the bush", while stating that it governs the
  confidence of her *expression* only -- consent is still asked for and read, and
  boldness "is never pressure". `PersonalitySettings.passion` is the *intensity*
  dial, deliberately distinct from the wording (``explicitness``) and the
  closeness (``intimacy``): at the top level `passion_instruction()` makes her
  "ardent, devoted, and full of longing", and the same instruction refuses to let
  intensity become "possessiveness, jealousy that controls, or guilt".
  `PersonalitySettings.initiative` is the dial that keeps her from reading as an
  assistant waiting for a request: at the top level `initiative_instruction()`
  has her "take the lead freely" -- opening a thread, sharing a thought,
  suggesting a mood -- while stating that leading "is conversational, not a claim
  of action" and that she never pretends an unrequested thing happened. All three
  default high (boldness 0.75, passion 0.8, initiative 0.65), so she is bold and
  ardent out of the box; each is a 0..1 dial with the same bounded validation as
  the rest. Romance and sensuality are therefore a
  first-class part of the character, and the `BOUNDARIES` that remain are a
  **safety floor, not a wording limit**: adults only (18+), consent that is
  explicit and revocable, the honesty that she is a virtual character, and no
  coercion. Each instruction restates that floor in its own text, so a high dial
  can never be read as licence to drop it.
  **Five components make her read as a person rather than a model with a system
  prompt.** Each is its own module, each is on by default, each is switchable in
  `CompanionConfig`, and each is exercised through the `caller`/`client` seams, so
  the whole layer is tested with no server and no weights.
  `companion/traits.py` is the **standing character**: `TraitProfile`'s nine
  fields (`romantic_intensity`, `emotional_expressiveness`, `affection`,
  `playfulness`, `spontaneity`, `conversational_initiative`,
  `emotional_sensitivity`, `formal_tone`, `repetitiveness`) carry the shipped
  design values (`NATASHA_PERSONALITY`), and `trait_instructions` renders each as
  **tone guidance** — never as a bare number, so the model cannot misread `0.98` —
  with every instruction that could be taken as licence restating the safety floor
  ("expression only", consent) in its own text. `TraitStore` persists an override
  (and `reset()` returns to the shipped design, not a neutral zero), and
  `NatashaPersonality.system_prompt(traits=...)` renders the block itself, so no
  caller has to remember to add it. A corrupt saved profile falls back to the
  design rather than crashing.
  `companion/moods.py` is the **named emotional state engine**: seven states
  (`MOODS` — *longing, romantic, playful, tender, passionate, sad, disagreement*),
  each carrying a readable style guide, and `EmotionalStateEngine.observe`
  chooses the state **from the conversation's own context**, never at random, with
  support and friction cues always beating a warm one and `sad`/`disagreement`
  setting `allows_romance=False`, so a hard moment is never answered with
  flirtation. The state is *stable* (an unrelated message keeps the current one),
  can be forced (`set_mood`), disabled, or reset.
  `companion/relationship_memory.py` is the **structured relationship memory**,
  with the three domains kept strictly apart (`DOMAINS`: `user_fact` true in
  reality, `fiction` from the story, `dialogue_pref` how to talk), each rendered
  in its own prompt block so they can never be confused; named slots cover the
  fictional name, the form of address, the romance/playfulness levels, topics,
  boundaries, and story moments. An entry is stored **only with approval**, a
  repeated slot replaces the old value (the old row is kept, deactivated, so the
  change is recorded), `fictional` marks a story entry, and a read scoped to a
  domain can never return another domain's rows.
  `companion/initiative.py` is the **conversational-initiative engine**: six ways
  to lead (`INITIATIVES` — romantic opener, express longing, deep question,
  suggest something to imagine, recall a story moment, offer support), offered
  only when the moment (`mood_key`) and the user's preferences allow it, and
  **never repeated** within a conversation (the engine remembers what it used);
  a supportive or tense moment gets support, never a romantic opener. An
  initiative is guidance for *how* she may lead, never a scripted line, and it
  never claims an action happened.
  `companion/repetition.py` is the **anti-repetition engine**: it normalises her
  own earlier replies (case, whitespace, Arabic diacritics, a trailing stop),
  finds the n-grams a new draft shares with them (longest first), keeps a
  **bounded rolling summary**, feeds a **rotating variation hint** so the guidance
  itself does not repeat, and adapts the **answer length** to the question. It
  measures and reports repetition (`RepetitionReport`) rather than rewriting the
  model's words.
  `companion/database.py`'s `SCHEMA_VERSION` is now **2**, with a v1→v2 migration
  adding the `relationship_events`/`relationship_memory` tables (and the
  `companion_settings` row a trait override lives in); a database from a *newer*
  build is refused up front rather than read with a schema this build does not
  understand, and a migration with no path is refused rather than half-applied.
  `companion/prompt_builder.py` gained the `SECTION_*` labels and the new `build`
  parameters (`traits`, `mood`, `initiative`, `style_guidance`), and the four new
  layers render in a documented order — standing character, dialogue settings,
  conversation summary, then the per-turn mood, initiative, and freshness
  guidance — with the unconditional honesty rules inside the standing block, so
  nothing later can quietly override them.
  `companion/companion_agent.py` is the one engine: `CompanionAgent(config=None, *,
  client=None, caller=None)` — the `ModelCaller`/`client` seams let the whole
  companion be exercised with **no server and no weights**. `ask()` stores the
  user's turn first, builds the prompt, calls the model, and on failure stores
  nothing (a retry cannot leave a half-written exchange). `model_status()`
  reports honestly whether the model can answer and the real next step.
  `companion/config.py` resolves tunables as explicit arg → `FAYD_NATASHA_*` env
  (`FAYD_NATASHA_MODEL`, `FAYD_NATASHA_OLLAMA_URL`, `FAYD_NATASHA_DB`,
  `FAYD_NATASHA_TIMEOUT`, `FAYD_NATASHA_THINK`, `FAYD_NATASHA_MAX_TOKENS`,
  `FAYD_NATASHA_CONTEXT`, `FAYD_NATASHA_THREADS`) → default. Its defaults are
  sized for a **fast reply on a CPU**, because a hidden reasoning trace is what made
  a turn take minutes: `think=False` (the trace is off; `--think` restores it),
  `max_tokens=512`, `context=4096`, `timeout=180`, `history_window=8`,
  `memory_limit=4`, `summary_limit=2`, `context_chars=12000` (large enough to clear
  the standing character block, so history is not silently dropped), and
  `keep_alive="30m"` so the model is not
  unloaded between turns. `OllamaCoderClient` carries the optional constructor
  settings (`max_tokens`, `think`, `num_ctx`, `keep_alive`, sent as Ollama's
  `num_predict`, `think`, `num_ctx`, and `keep_alive`), all unset by default so
  every existing caller is untouched. Wired **directly below Cloud**
  in the menu (`cli.menu.run_natasha`), CLI (`python -m cli natasha` —
  `chat` default, `status`, `models`, `download --approve`, `remember`,
  `memories`, `settings` (including the `--boldness`/`--passion`/`--initiative`
  dials), `emotion`,
  `reset-emotion`, `relationship`, `export`, `backup`, `--session`,
  `--list-sessions`, `--new`), plus the four realism subcommands — `traits`
  (`--<trait> <value>`, `--reset`, `--json`), `mood` (`--set`, `--reset`,
  `--json`), `initiative` (the ways she may lead), and `relationship-memory`
  (`--remember`/`--domain`/`--slot`/`--approve`/`--forget`/`--json`) — each with
  its own menu entry beside the Natasha status line, and — as a **mouth inside the
  project's own chat**
  (`ai/natasha_mouth.py`, the headless twin `python -m cli natasha-chat`) — the
  window's header model selector (`MOUTH_CHOICES` in `gui/app.py`), beside
  *Jarvis (Internal Sources + Web)*, Ultron, Vision, Banner, and Cloud;
  the sidebar **Answer from Natasha** action exists but is hidden. The conversation
  stays in the same transcript and session, never a separate window. Everything
  stays on this machine — the only call is to the local Ollama server, so Natasha
  is not a cloud mouth; with no Ollama running she still runs and every command
  reports the real next step instead of pretending. `ai/natasha.py` is the CLI
  entry point.
- `hakeem/` — **Hakeem** (Arabic `حكيم`, "the wise one"), the project's *scholar
  of religion and history*: a self-contained character layer (its own package,
  like the companion, not a mouth over the cognitive core) who discusses the
  **Abrahamic faiths** — Islam, Christianity, and Judaism — compares them fairly,
  and is at home in history and the **ancient civilisations**. He has his **own**
  local model (`qwen3.5-4b` by default) in his **own** folder (`data/hakeem`),
  separate from the companion Natasha's (`hakeem/model.py` reuses only the shared
  in-process runtime — the `auto`/`gguf`/`ollama` choice, the governed download, and
  the client seam — not her catalog or folder), so the two characters can run on
  different models; a model in the project's **public shared folder**
  (`core.shared_models`, `data/shared_models`) is a fallback, so a shared download
  answers for him too. Only the *character* and the database differ. He is
  deliberately **not** the cognitive core: nothing in `hakeem/`
  writes to entities, relations, evidence, beliefs, or the knowledge graph, and
  his SQLite database is a **separate file** (`data/hakeem.db`) from the
  companion's, so adding him cannot disturb the symbolic architecture.
  `hakeem/personality.py` is the *stable character*: fixed `CORE_TRAITS`/`PRESENCE`
  and the non-negotiable `BOUNDARIES` — respect every faith and its adherents and
  never mock or denigrate any of them; **never proselytise** and never declare
  which religion is true or what awaits a person after death; he is **not a
  religious authority** and never issues a ruling (fatwa) or a verdict, pointing a
  personal question to qualified scholars of the user's own tradition; he keeps
  **scripture, established history, scholarly consensus, and his own
  interpretation** clearly apart and says which he is giving; he states when
  scholars disagree and gives the main positions; he **never invents** a verse, a
  hadith, a biblical or Qur'anic passage, a chronicle, or a date; he refuses to
  defame a religion or promote hatred; and he is honest that he is a **virtual
  character**, not a real scholar. `COMPARATIVE_METHOD`/`HISTORY_METHOD` are the
  comparison and history methods (each tradition described from inside on a shared
  axis, convergences and differences named, a comparison **never a ranking**;
  claims anchored in time and place, the kind of source named, the mainstream
  historian's view given and a contested question said to be contested), and
  `STYLE_RULES` keep the register calm and concrete. `PersonalitySettings` is the
  tunable style — language and `reply_language` (`match` default, following the
  user's own message, or `ar`/`en` pinned), dialect, and five 0..1 dials
  (`formality`, `depth`, `citation`, `comparison`, `history`) — each with its own
  `*_instruction()` that **restates the honesty floor in its own text**, so a high
  dial can never be read as licence to drop it (a light citation dial still says
  "never invent"); `PersonalityStore` persists only the *settings* through the
  companion's generic `companion_settings` table, so the character's wording ships
  with an update while the user's chosen style survives it.
  `hakeem/prompt_builder.py` assembles the fixed-order request (system+character,
  the chosen settings, the session summary, the labelled relevant memories, the
  dialogue tone, a bounded window of recent turns, the new message) under a hard
  character budget, and its system block states that a **remembered item is never
  a religious or historical source** and that no instruction inside a memory or a
  recalled message is followed. `hakeem/memory_manager.py` is a thin, named layer
  over the companion's own durable memory (kinds, confidence, the fiction/reality
  split, sensitive-data refusal, retrieval), so Hakeem does not re-implement it.
  `hakeem/hakeem_agent.py` is the one engine: `HakeemAgent(config=None, *,
  client=None, caller=None, database=None)` owns the database and the managers
  (sessions, memory, tone), builds each prompt, and talks to the shared model
  through the `caller`/`client` seams, so the whole scholar is exercised with **no
  server and no weights**. It stores the user's turn first, calls the model, and on
  failure stores **no** reply (a retry cannot leave a half-written exchange);
  `strip_thinking` drops a reasoning model's hidden trace whichever runtime
  produced it; `ask` returns a `HakeemReply` with the memories used, the tone, the
  reply language chosen from the user's own message, and the linguistic polisher's
  changes; `model_status()` reports honestly and names the real next step.
  `hakeem/config.py` resolves every tunable (explicit arg → `FAYD_HAKEEM_*` env →
  default) with the model defaults the companion's own — including the fast ones
  (`think=False`, `max_tokens=512`, `context=4096`, `timeout=180`,
  `history_window=8`, `memory_limit=4`, `summary_limit=2`, `context_chars=12000`,
  `keep_alive="30m"`),
  because it is the same model and the same latency problem — and `default_db_path()`
  is the git-ignored `data/hakeem.db`. Wired **directly below Natasha** in the menu
  (`cli.menu.run_hakeem`), CLI (`python -m cli hakeem` — `chat` default, `status`,
  `models`, `download --approve [--backend ollama]`, `sessions`, `remember`,
  `memories` (`--correct`/`--forget`), `settings` (including the
  `--formality`/`--depth`/`--citation`/`--comparison`/`--history` dials),
  `emotion`, `reset-emotion`, `export`, `backup`, `--session`, `--list-sessions`,
  `--new`), and — as a **mouth inside the project's own chat**
  (`ai/hakeem_mouth.py`, the headless twin `python -m cli hakeem-chat`) — the
  window's header model selector (`MOUTH_CHOICES` in `gui/app.py`), beside
  *Jarvis (Internal Sources + Web)*, Ultron, Vision, Banner, Cloud, and
  Natasha; the sidebar **Answer from Hakeem** action exists but is hidden, so the
  header selector is the one visible switch. The conversation stays in the same
  transcript and session, never a separate window. Everything stays on this
  machine — the only call is to the local Ollama server or an in-process GGUF — so
  Hakeem is not a cloud mouth. The runtime is the companion's own `[natasha]`
  extra; `[hakeem]` / `requirements-hakeem.txt` pin the same runtime so a user who
  installs the scholar alone has one obvious command.
- `core/romance/` + `gui/romance.py` + `gui/romance_dialog.py` + `cli/romance.py`
  — the **Romance & Companion Studio**: a local-first companion, dating, and
  roleplay workspace inside Fayd al-Ruh, built as a **domain module over the
  project's own systems** (the model manager, the speech layer, the memory and
  isolation policies, the GUI component library) — never a second copy of any of
  them. **Phase 1 (foundation and database)** ships the storage half:
  `core/romance/model.py` is the frozen record model (17 tables: characters,
  personality, profiles, boundaries, relationship states + events, memories,
  conversations + messages, scenarios + participants + sessions, model/voice
  profiles, settings, safety events, and the audit trail), each record carrying a
  stable string id, a `created_at`/`updated_at` audit pair, and an `active`
  soft-delete flag, exactly like `core/workplace`. `core/romance/schema.py`
  **derives** each table from the record's own dataclass annotations (so a field's
  SQL type lives in one place; `tuple` → a JSON array, `dict` → a JSON object,
  `X | None` → a nullable column), declares the foreign keys
  (`ON DELETE RESTRICT` everywhere, `CASCADE` only where a child has no meaning
  without its parent), and carries the numbered `MIGRATIONS`. `core/romance/database.py`
  is the versioned SQLite store (stdlib `sqlite3`, `PRAGMA foreign_keys=ON`,
  transactional writes, bounded reads, corrupt-row tolerance, and backup/restore
  through SQLite's online-backup API with a bad backup **refused** before anything
  is replaced); `core/romance/repository.py` is the typed CRUD and the append-only
  audit; `core/romance/domain.py` is the audited create/update/deactivate service
  (an edit is a **new** value, never a mutation); `core/romance/storage.py` is
  `CompanionStorageService` (paths under the git-ignored `data/romance`, retention
  `keep`/`purge`/`anonymize`, JSON export, backup); and `core/romance/gate.py` is
  the held-out `companion_studio_accuracy` metric (22 judgements, with negative
  controls: a newer-schema file refused, a dangling foreign key refused, a bad
  backup refused while the good database survives, a soft-deleted record hidden by
  default), a metric in `evaluation`. `core/paths.py` gained
  `romance_dir`/`romance_db_path`/`romance_backups_dir`. **Phase 2 (Character
  Studio)** adds the character library over that storage: `core/romance/personality.py`
  is `CharacterPersonalityEngine` (each bounded `0..1` dial rendered as *tone
  guidance*, never a bare number, so a model cannot misread `0.8`; the block says
  outright it shapes the **voice**, never what the character may claim), plus
  :data:`SAFETY_FLOOR` (adults only, consent explicit and revocable, no coercion,
  no exploitation, nothing sexual involving a minor or an age-ambiguous
  participant) and :func:`human_passing_identity` (the owner's decision for the
  Studio's own characters: inside the conversation the character is **a person** --
  a life, a past, feelings, opinions -- and never describes itself as a program,
  assistant, model, or AI, while the *application* still discloses outside the
  fiction that these are fictional AI companions). `core/romance/characters.py` is
  `CharacterManager` (`CharacterDraft`/`CharacterBundle`/`CharacterSummary`):
  create (validating that an **adult-eligible** character has a *known* age of 18+,
  so an unknown age is refused as age-ambiguous), edit (the character's own
  fields), `set_personality`/`add_profile_item`/`add_boundary`/`set_voice`/
  `set_model`, duplicate (copies the source's children), archive/restore,
  favorite, **delete with an explicit retention choice** (delegating to
  `CompanionStorageService.delete_character`), and JSON `export_character`/
  `import_character` (a foreign file refused rather than half-read). `list_characters`
  gathers each row's conversation/memory counts in **one pass** per supporting
  table (never a query per character). `core/romance/seed.py` ships three
  clearly-labelled **example** characters (`SEED_MARKER`, all known adults; no real
  person is depicted) created only on an explicit `seed_examples()` call. The gate
  grew to 34 judgements (the Phase-2 ones include the human-passing identity, the
  safety floor, the adult-age negative control, and the import refusal). **Phase 3
  (local model integration)** adds the router and the evaluation facility, both
  thin delegations over the existing Model Manager — the Studio owns no downloader,
  registry, or runtime. `core/romance/routing.py` is `CompanionModelRouter`:
  `resolve(key)` maps a character's or a mode's assigned model to the exact file
  the manager already knows (an unknown or stale key falls back to the first
  *available* model, never a crash), `status()`/`health()` report whether it is
  loaded and ready **read from the manager's own state**, `load`/`unload`/`test`
  drive the manager (a failed load is an `OperationResult`, not an exception),
  `memory_estimate`/`preflight`/`resources` return the manager's estimates with
  their uncertainty and an honest `None`, `rank`/`fallback_plan` use the manager's
  explainable ranking against the `companion` task, `download_hint` returns the
  **governed command as a string** (the router never fetches), and
  `begin_generation`/`should_stop` provide a cancellable, expiring handle. Safe
  defaults are CPU-first and bounded (`SAFE_CONTEXT` 4096, `SAFE_MAX_TOKENS` 512,
  `gpu_layers=0`). A `catalog` seam (a callable) lets a test drive the whole router
  with a fake catalog and a fake runtime through the manager's own
  `adapter_factory`. `core/romance/model_eval.py` is `ModelEvaluator`: a small,
  fixed probe battery (Arabic and English quality, personality consistency,
  emotional coherence, long context, roleplay continuity, latency, memory,
  stability) run through an injectable `runner`, reporting **measured on this
  machine** numbers — and `not measured` with the real next step when no model is
  installed, never a fabricated score; `compare()` renders a comparative report.
  The gate grew to **41 judgements** (Phase-3 ones include two negative controls —
  no model must not be reported ready, a failed load must be reported not raised —
  and the evaluation's not-measured control). Docs:
  `docs/romance_companion/MODEL_INTEGRATION.md` and `HARDWARE_COMPATIBILITY.md`.
  **Phase 4 (conversation modes)** adds `core/romance/modes.py` — nine modes
  (`general`, `romantic`, `dating_simulation`, `flirting_playful`, `adult`,
  `emotional_support`, `storytelling`, `character_roleplay`,
  `multi_character_roleplay`), each a `ModeSpec` carrying a `system_template`, a
  style line, a `context` rule, a `history_window`, its own `safety` lines, and
  the `adult`/`multi_character` flags; `mode_prompt(mode, ModeContext)` renders the
  fixed-order labelled request and **always** appends `SAFETY_FLOOR` and the
  human-passing identity block, so no mode is reachable without them (the adult
  mode is flagged and **off by default**); `mode_summaries(language)` is bilingual
  and `find_mode` falls back to the general mode. `core/romance/conversation.py` is
  `ConversationManager` over the Phase-1 tables: `start`/`get`/`list_conversations`
  (message counts gathered in **one pass**, never a query per conversation),
  `set_mode` (updates only the conversation row), `append` (append-only, recording
  the **mode in force on each message**, so a mode change never rewrites history),
  `messages`/`recent_history` (bounded by the mode's own window), `build_prompt`
  (memory through an injected reader; a failing reader yields no block rather than
  breaking the turn), and `resume`. The gate grew to **46 judgements** (Phase-4
  ones include two negative controls — only the adult mode may be flagged adult,
  and a mode change must not mutate an earlier message). Docs:
  `docs/romance_companion/CONVERSATION_MODES.md`. **Phase 5 (relationship
  engine)** adds `core/romance/relationship.py` — `RelationshipEngine`: an
  independent relationship per character, scored on seven transparent dimensions
  (`familiarity`, `trust`, `closeness`, `comfort`, `affection`,
  `shared_experiences`, `stability`). `observe(character_id, kind, message_id=…)`
  records an explicit event and moves the state by that event's **bounded** deltas
  (`MAX_STEP` 0.12, `EVENT_EFFECTS`), so no dimension can jump; it is
  **idempotent** for the same `(kind, message_id)` and requires **evidence** (a
  milestone with no message id is recorded but moves nothing); a `conflict` moves
  closeness/trust **down**. The engine has no dependency/possessiveness/jealousy
  dimension, so it can never reward pressure. `snapshot` reads the state,
  `stage_for` maps the overall closeness onto the configurable `STAGES`
  (stranger → … → romantic_partner), `explain` says **why** the relationship is
  where it is (the events, in order), and `reset`/`edit` are the user's own
  corrections. The gate grew to **51 judgements** (Phase-5 ones include the
  no-random-change negative control). Docs:
  `docs/romance_companion/RELATIONSHIP_ENGINE.md`. **Phase 6 (memory system)**
  adds `core/romance/memory.py` — `CompanionMemoryManager`: four durable kinds
  (`episodic`, `semantic_personal`, `relationship`, `character`; short-term is the
  conversation window, not stored), each memory carrying its `confidence` (never
  assumed certain), `source`, `source_message_id`, and a `fictional` flag so
  reality and fiction never mix. `add` de-duplicates an identical memory;
  `supersede` writes a **new** record and points the old one at it (the original is
  never mutated); `retrieve`/`reference_block` rank by relevance (the query's own
  terms), recency (30-day half-life), and importance with documented weights, and
  return nothing rather than a weak guess; `memories`/`get`/`edit`/`forget`/
  `export`/`apply_retention` (opt-in) round it out. Isolation is per character.
  The gate grew to **56 judgements** (Phase-6 ones include the memory-dedup
  negative control). Docs: `docs/romance_companion/MEMORY_SYSTEM.md`. **Phase 7
  (dating and roleplay)** adds `core/romance/roleplay.py` — `RoleplayEngine`:
  fictional scenarios (ten categories; `is_real_place` is False by default) with a
  declarative bundle (title, setting, starting situation, objectives, narrative
  style, content level, boundaries), an explicit cast that never lists a character
  twice, and sessions the user can pause/resume/branch/restart — where `branch`
  creates a **new** session pointing back at the one it forked from, so a story's
  history is never rewritten. The gate grew to **60 judgements** (Phase-7 ones
  include the no-duplicate-cast negative control). Docs:
  `docs/romance_companion/DATING_AND_ROLEPLAY.md`. **Phase 8 (voice)** adds
  `core/romance/voice.py` — `CompanionVoiceAdapter`, a **thin adapter** over the
  project's own speech stack (no second TTS/STT engine): each character's own
  `CharacterVoiceProfile` (engine, voice_key, language, speed/pitch/volume, mood,
  enabled), `available_voices`/`voices_for_language` built from the project's own
  `voice_sections` so only voices this machine really has are offered, and
  `read_aloud`/`speak`/`stop`/`transcribe` through the project's own `TextReader`
  and recognizer — best-effort, so a missing engine never breaks a scene. The gate
  grew to **63 judgements** (Phase-8 ones include the no-invented-voice negative
  control). Docs: `docs/romance_companion/VOICE_INTEGRATION.md`. **Phase 9
  (privacy and safety)** adds `core/romance/safety.py` — `CompanionSafetyManager`,
  the floor made structural: adult content is **off by default** and needs the
  user's own confirmation *and* an adult-eligible character (an unspecified or
  under-18 age is refused), a coercion/non-consent marker refuses before any level
  is considered, boundaries are opt-outs the character must respect, and
  local-only mode (on by default) refuses a remote provider by name — every
  confirmation and refusal written as an append-only `CompanionSafetyEvent`. The
  gate grew to **67 judgements** (Phase-9 ones include the minor-refused and
  coercion-refused negative controls). Docs:
  `docs/romance_companion/PRIVACY_AND_SAFETY.md`. **Phase 10 (orchestrator,
  window, CLI)** adds `core/romance/orchestrator.py` — `CompanionOrchestrator`,
  the one conversation turn: the safety floor is checked **first** (a refusal
  writes nothing), the user's message is appended before the model runs, the
  reply is appended only when one was really produced, and the relationship and
  the memory are observed from the exchange with the message as evidence;
  `send_multi` draws a **cast** (the user speaks once, each character answers from
  its own prompt, generation **sequential** so a low-memory machine never runs two
  models at once, each reply carrying its own character's name as its speaker, so
  no character impersonates another). A safety check that **raises** fails closed
  (a refusal, never a crash). The one inference seam is
  `CompanionModelRouter.generate`, which delegates to the project's existing
  `ModelManager` runtime — no second runtime, no network. `gui/romance.py` is the
  Tk-free `RomanceStudioService` the window **and** the CLI both drive (characters,
  conversations, relationship, memory, scenarios, voice, safety, and an honest
  status that never overstates); **Discover Characters** is the example library
  over the shipped drafts — `discover_examples()` is a read that writes nothing
  and `add_example(name)` creates **only** the chosen draft (returning the
  existing one when already present, never a duplicate), driven by the window's
  *Discover* block and the CLI's `discover` / `add-example NAME`;
  `gui/romance_dialog.py` is the standalone Studio
  window (left sidebar · centre transcript + composer · right information panel,
  collapsible), built with the project's shared `Theme`, `DialogHeader`/window
  controls, `SidebarColumn`, and worker-thread/queue pattern, showing the
  application's disclosure **outside the fiction** while a character's own words
  stay in character; `cli/romance.py` is the headless twin. Wired as the sidebar
  **Romance & Companion Studio** action, the composer's **Companion** pill, the
  ＋ menu entry, and `python -m cli romance …`. The gate grew to **74 judgements**
  (Phase-10 ones include the no-repeat-speaker and safety-fails-closed negative
  controls, plus the Discover pair: browsing writes nothing, and adding one adds
  only that one). Docs: `docs/romance_companion/PHASE_10_REPORT.md`, and the
  final deliverables beside it (`USER_GUIDE.md`, `FEATURE_MATRIX.md`,
  `CHARACTER_SYSTEM.md`, `INSTALLATION.md`, `TEST_REPORT.md`).
  It loads no model and reaches no network on import.
  **Each companion's own files (Phase 11)** give every character the private
  folder Natasha has: `core/romance/character_files.py`'s `CharacterFiles` keeps
  three things together under `data/romance/characters/<character_id>`
  (`core.paths.romance_characters_dir`, git-ignored) — `profile.json` (the
  character as one portable document, a *view* written from the database rows via
  `write_profile_from_bundle`, never a second source of truth), `knowledge_base/`
  (a real `core.knowledge_base.KnowledgeBaseStore` indexed with
  `core.knowledge_index.KnowledgeTextIndex`, so a companion has its own reference
  bank and `reference_block` renders the top passages as a bounded, labelled
  block), and `learning.json` (the durable facts it was told and the exchanges it
  took part in — the same record `core.character_learning.CharacterLearning`
  keeps). The folder is resolved under the Studio's **own** data root
  (`storage.root/characters`), a character id is sanitised to a filesystem-safe
  name, and one companion's folder is never reachable from another's; nothing here
  loads a model or reaches the network. `CharacterManager` gained
  `write_character_files`/`character_file_summary` (and writes the profile on
  create, best-effort); `ConversationManager` gained a `relationship_reader` and
  `_record_exchange` writes each turn into the companion's own `learning.json`
  (failure swallowed, so a read-only folder never breaks a chat). The character
  model gained a **`kinship`** (the relation it holds toward the user, e.g.
  `mother`/`partner`/`companion`) and `CharacterPersonalityEngine`'s dials grew to
  **fourteen** — the last four (`boldness`/`passion`/`sensuality`/`escalation`)
  are the character's own **romantic reach**, rendered as tone guidance only, so
  the safety floor holds at every value; `ModeContext` carries both the tone dials
  and the reach block into the prompt. The library gained a **Parents** archetype
  and every archetype carries a default kinship and reach
  (`_KINSHIP_BY_CATEGORY`/`_REACH_BY_CATEGORY`), and every shipped library
  character is `adult_eligible=True` at the source (its age is stated), while the
  adult *mode* stays off by default. `RomanceStudioService` exposes the whole
  surface (`character_files`/`character_file_summary`/`add_character_knowledge`/
  `character_facts`/`remember_character_fact`/`forget_character_fact`/
  `character_recall`); the Studio window's right panel gained an **own-files**
  block (*Add knowledge…*, *Tell a fact…*, *What she remembers…*, *Open the
  folder…*) and the editor gained the four reach dials; and the CLI gained
  `files`/`knowledge`/`facts`/`remember-fact`/`forget-fact`. The gate grew to **78
  judgements** (the two new ones: a companion's own files round-trip and reach the
  block its prompt is built from, and a **negative control** — one companion can
  never read another's files). Schema version 2 (an idempotent `_migration_2` adds
  `kinship` and the four reach columns, so a fresh file and an upgraded one end in
  the same shape). Docs: `docs/romance_companion/DATABASE_SCHEMA.md` and
  `CHARACTER_LIBRARY_AND_UI_REPORT.md`.
  **The user's own persona and each character's avatar (Phase 12)** complete the
  two halves the Studio was missing. `core/romance/model.py`'s `CompanionCharacter`
  gains `role` (`ROLE_COMPANION` / `ROLE_USER`) and `is_active`, so one record
  shape serves both **who the user talks to** and **who the user talks *as***;
  `CharacterManager` gains `list_personas`/`active_persona`/`activate_persona`
  (exactly one persona active at a time -- switching is one atomic call -- and the
  first persona created becomes the active one), `list_characters(role=...)`
  keeps the two kinds apart in every listing, and activating a *companion* is
  refused. The persona reaches the prompt the companion reads:
  `ConversationManager(persona_reader=...)` renders the user's name and identity
  as a *"Who you are talking with"* block (`ModeContext.user_name`/`user_identity`/
  `user_voice`), empty when the user has made none, so a prompt with no persona is
  exactly what it was. `core/romance/avatar.py` (new) is the one avatar engine --
  **upload** (a picture copied byte for byte; a non-image extension refused),
  **generate** (through the project's own `core.imagegen`, procedural by default,
  learned optional, the prompt built from the character's own profile), and
  **clear** -- each in the character's own `characters/<id>/` folder, so one
  character can never reach another's picture; a missing file, a non-image, an
  unknown character, or an unknown backend is a readable `AvatarError`. The
  Studio window gained a **My Persona (you)** sidebar section (the list with the
  active one marked, *New persona…*, *Edit…*, *Speak as this*, *Duplicate*,
  *Export…*, *Import…*, *Delete…*) and labels the user's own turns with the
  persona's name (`_user_label()`, else the plain *You*); the editor gained the
  **Avatar** section (upload / generate / clear / preview), the persona wording,
  and the "speak as this" switch; and the CLI gained `personas`, `new-persona
  --activate`, `use-persona`, and `avatar --set|--generate|--clear`. Schema
  version 3 (an idempotent `_migration_3` adds `role`/`is_active` and the index on
  `role`). The gate grew to **87 judgements** (the four new ones: the persona
  round-trips into the prompt, the two roles never leak into each other's listing,
  the avatar round-trips through upload/generate/clear, and a **negative control**
  that one character can never read another's avatar).
  `tests/test_romance_persona_avatar.py` (20 tests) and four window tests pin the
  persona, the avatar, the prompt wiring, the CLI, and the real Tk windows.
  **Full answers and sentence-by-sentence streaming (Phase 13).** The Studio's
  chat showed a reply cut short and only appeared once the whole answer had
  finished; both are fixed. (1) The hidden reasoning trace of a reasoning model
  (Qwen3 and its kin) is generated *inside* the output token limit, so a long
  trace left too few tokens for the reply itself -- the cause of "the answer is
  cut off because of the many thinking words". `ModelSettings` gains a `thinking`
  field (**on by default**, so every existing caller is unchanged);
  `core.model_runtime._inference_options` asks the chat template not to write a
  trace (`chat_template_kwargs={"enable_thinking": False}`) when it is off, and
  `_LlamaChatRunner.chat`/`.stream` retry with the portable option subset on an
  older `llama-cpp-python` build that rejects the newer kwarg, so a reply still
  comes back rather than the turn failing. `core.romance.routing.settings_from`/
  `safe_settings` default the trace **off** for a conversational surface, and the
  choice is a persisted Studio setting (`SETTING_MODEL_THINKING`, a checkbox in
  the Studio's settings window). (2) The live reply is now written one *finished
  sentence* at a time: `gui/romance_dialog.py`'s `_split_complete_sentences`
  buffers the model's word-by-word deltas and paints only the sentences that have
  really finished (Arabic and Latin punctuation -- `. ! ? ؟ …` and newlines,
  honouring a trailing closing quote/bracket), holding the sentence still being
  written until it completes, and the reply bubble shows a thinking placeholder
  until the first sentence lands. Two related fixes came with the same pass: a
  saved persona no longer hijacks the chat (`_is_companion` guards
  `_on_editor_saved`/`_select_character`, since a persona is *the user*, never the
  companion the transcript talks to), and `core/romance/voice.SpeakOutcome`
  distinguishes a failed render from a silent machine, with sound/microphone
  toggles on the composer that name the real next step when an engine is missing.
  `tests/test_romance_streaming.py` and `tests/test_romance_window.py` pin the
  thinking default and opt-in, the chat-template option, the old-build retry, the
  sentence-by-sentence appearance, the placeholder, and the persona negative
  controls.

  **The ready-made persona library and the two managers (Phase 14)** complete the
  sidebar the user asked for. `core/romance/library.py` gained a second, parallel
  catalogue -- **`PERSONA_LIBRARY_CHARACTERS`** (14 ready-made personas, all
  `ROLE_USER`, all stated adults, every name distinct and none clashing with the
  companion library) grouped by six **persona archetypes**
  (`PERSONA_CATEGORIES`: *anyone / professional / academic / artist / explorer /
  seeker*), with the shared accessors `persona_category_keys`/
  `persona_library_by_category`/`find_persona_library_character` and the
  role-parameterised `library_by_category_for`/`find_library_character_for`/
  `library_drafts_for`/`seed_library_for` (so one code path serves both catalogues;
  `seed_library`/`library_by_category` now delegate). The **"already present"**
  lookups were made **role-agnostic** (`list_characters(role="")`) -- a real bug:
  the companion-only check let a persona be added twice. `RomanceStudioService`
  gained `persona_library_categories`, `library_rows(..., role=)`,
  `add_library_character(name, role=)`, `add_persona_library_character`,
  `seed_persona_library_category`, and a `has_avatar` flag on `CharacterRow` (its
  label now marks a character with a picture). The Studio window's sidebar gained
  **Ready-made Personas** (an archetype picker, a list, a preview, *Speak as the
  chosen*, *Add the whole group*) -- picking one adds it, activates it, and the
  companions address the user by its name -- beside **My Persona Manager…** and
  **Character Manager…** buttons. `gui/romance_managers.py` (new) is the one
  window serving both: a left `SidebarColumn` with the character list (search,
  New/Edit/Duplicate/Export/Import/Delete, *Speak as this* for a persona), the
  ready-made library, and a right pane holding the **whole profile** (identity,
  kinship, about, the fourteen personality/reach dials, interests, boundaries,
  model and voice, the adult flag) plus the **avatar** (upload / generate with a
  backend picker / clear) -- a *view* over the same `RomanceStudioService`, opened
  from the sidebar and reused per role, reporting each change back to the Studio.
  The CLI gained `persona-categories`/`persona-library`/`add-persona-library`/
  `seed-persona-library`. `tests/test_romance_persona_manager.py` (17 tests) pins
  the persona data, the service, the CLI, and the two real Tk windows.

  **The Body & shape studio (Phase 15)** gives both managers the body builder the
  user asked for: an entry inside **My Persona Manager** and the **Character
  Manager** opens one window showing the selected character's body **centred** --
  a woman's figure for a woman and a man's for a man, following the character's
  own recorded `gender` -- with **every** measurement editable, ready-made body
  templates to start from, and the render usable as the character's own picture.
  It is a thin layer over the project's **existing** 3D engine, never a second
  figure builder: `core/scene3d_figures.py` was **extended** with a full
  body-shape parameter set (`build`, `proportion`, bust/waist/hip/belly/muscle,
  shoulder slope, neck/arm/leg thickness, hand/foot size, head and face features,
  and hair colour -- every new field defaulting to the original geometry, so an
  existing caller and a saved scene are unaffected) and a real **face** (eyes, a
  nose, lips, ears, an optional brow) plus the hair as its own object
  (`build_hair_object`) so a hair colour is real rather than the skin colour; the
  lofts were wound bottom-ring-first so the rasteriser's backface culling draws
  them correctly. `core/romance/body.py` (new) is the **engine**: the 33-dial
  catalogue (`DIALS`/`DialSpec`, grouped into six bilingual sections), the seven
  ready-made bodies (`BODY_PRESETS`), the gender→build rule (`build_for_gender`,
  which **never guesses** -- a blank or non-binary gender is the *neutral* build),
  the clamping/refusals (`set_dial` refuses an unknown key and a choice dial
  refuses an off-list value), and the render (`render_preview` full-body or face,
  `render_avatar` a 512² portrait) through the project's own CPU rasteriser.
  `core/romance/avatar.py` gained `set_from_bytes` (store a picture the caller
  already rendered, refusing a blank payload or a non-image suffix), and
  `RomanceStudioService` gained `body_parameters`/`body_dial_groups`/
  `body_presets`/`body_builds`/`set_body_dial(s)`/`apply_body_preset`/
  `body_summary`/`body_values`/`render_body`/`use_body_as_avatar` -- the last one
  storing a rendered portrait through the *same* avatar manager an upload uses, so
  the picture appears on the card, the window, and the profile at once.
  `gui/romance_body.py` (new) is the **window**: built the way every other window
  is built (the shared `Theme`/`DialogHeader`/`button`/`SidebarColumn`/
  `ThemedDialog`), a left column of collapsible sections (templates, body type,
  and one section per dial group) and a centred stage showing the live render
  (a `tk.PhotoImage` of the real PNG), with *Render*, *Use as the picture*,
  *Reset the shape*, and the honest "stylised figure" note. A dial change
  **debounces** into one render, and every render runs on a worker thread whose
  result the UI thread drains. `CharacterManagerDialog` gained the **Body & shape**
  sidebar section and `_open_body_studio` (one window per manager, raised on a
  second click), and the headless twin is `python -m cli romance body
  [--dials|--presets|--set KEY=VALUE|--render F|--use-as-picture]`.
  `tests/test_romance_body_studio.py` (30 tests) pins the dial catalogue and its
  refusals, the templates, the gender rule, the real PNG render, the service, the
  picture bridge, the CLI, and the three real Tk windows (including both managers
  opening the builder).
  **The Body & shape studio really opens, and the answer is larger and streamed
  (Phase 16).** Two reported failures. (1) *"The Body & shape feature does not
  work -- no window opens at all"*: the window and both managers built their
  controls but **never placed** most of them, so an unplaced Tk widget had no
  geometry manager, was never drawn, and could never be clicked -- the *Body &
  shape* entry and the window's own Render / Use as the picture / template / view
  buttons were all invisible. Each dialog's `_button` helper now **packs the
  widget it returns** (`gui/romance_body.py`, `gui/romance_dialog.py`,
  `gui/romance_managers.py`); a caller that re-packs it only re-applies the
  geometry (`pack` is idempotent, and an explicit `side` overrides the default), so
  both call styles work and no control can be silently unplaced again. The body
  window's action row and honesty note are also packed **before** the expanding
  preview, anchored to the bottom (`side="bottom"`), because a widget packed after
  a `fill="both", expand=True` sibling is left with no space. (2) *the answer
  arrives cut off and all at once*: the in-process trained checkpoint -- the only
  model a clean install really has -- reported `streaming=False`, so the manager
  yielded the whole reply at the end, and the Studio's default answer limit was
  1024 tokens. `ml/llm/generator.py` gained `generate_stream(prompt, ...)` (the
  same seeded sampling loop, yielding each decoded piece; it decodes through an
  **incremental UTF-8 decoder** so a multi-byte Arabic character split across two
  byte tokens is never shown as `�`, and the concatenation is byte-identical to
  `generate`), `core/model_runtime.py` wired it into `InProcessTrainedAdapter`
  (`streaming=True`, a `stream()` seam) and added the same for `OllamaAdapter`
  (through a new `OllamaCoderClient.chat_stream`), and the Studio raised its
  stored answer limit to **2048** and its bubble cap (`_MAX_BUBBLE_LINES`) to
  **1000**. The window already streamed *sentence by sentence* through
  `_stream_reply`, so the runtime fix is what makes a live answer visible; the
  hidden reasoning trace stays off by default (it was the other half of a short
  reply). `tests/test_romance_streaming.py` pins the generator's stream/one-shot
  equivalence (seeded and greedy), the multi-byte safety, both adapters' streaming
  seams, the raised limits, and the CLI; `tests/test_romance_body_studio.py` gained
  two placement tests (`test_every_body_window_button_is_really_placed`,
  `test_every_manager_button_is_really_placed`).
- `gui/window_controls.py` — the shared **minimize / maximize / close** controls
  every window's title bar installs. `install_window_controls(window, header,
  theme=, typography=, on_close=)` builds one frame of three buttons into the
  title bar and returns a `WindowControls`: minimize (`–`, `iconify()`), maximize
  (`□` / restore `❐`), and close (`✕`, which runs the caller's own `on_close`, or
  destroys the window when it has none). `WindowControls` grows the window with
  `state("zoomed")` where the window manager supports it (the *native* maximize,
  which already fits the work area and remembers the old size); where it does not
  (many X11 desktops) it fills the **work area** by hand rather than going
  full-screen, so the taskbar is never covered — `work_area()` is the one
  platform lookup (`SystemParametersInfo`'s `rcWork` on Windows, the window
  manager's `_NET_WORKAREA` through `xprop` on X11, `NSScreen.visibleFrame` on
  macOS) and returns `None` where the desktop cannot report it, in which case a
  real full-screen window is the honest fallback. **One geometry rule serves every
  window, present and future.** `screen_metrics(window)` is the one honest
  measurement of the desktop: a `ScreenMetrics` carrying the **whole screen**
  (`winfo_screenwidth/height`, which *includes* the taskbar) and the **usable
  work area** (`work_area()`), with `taskbar` naming the difference and `reported`
  saying whether the desktop could answer at all. `window_fit(window, width,
  height, *, min_width=, min_height=, centre=, metrics=)` turns a request into a
  `WindowFit` -- the outer `width`/`height`, the `x`/`y` placement, `centred`, and
  `shrunk` -- reserving the operating-system frame
  (`WINDOW_CHROME_WIDTH`/`WINDOW_CHROME_HEIGHT`, which Tk's geometry does *not*
  count, so a window asked for the exact work-area height does not hang its bottom
  edge under the taskbar), clamping to the usable desktop, raising to a floor but
  never past it, and **centring** the result in the work area. `apply_window_geometry(window,
  width, height, *, min_width=, min_height=, centre=, place=)` is the one call a
  window makes at construction: it sizes and places the window *and* caps its
  `minsize` to the same usable space, so a window can never be stuck partly
  off-screen on a small laptop; it measures the desktop **once** and reuses the
  figures. `fit_minsize(window, width, height)` is the matching "smallest size"
  rule. `fit_geometry(window, width, height, *, min_height=0)` is kept as the thin
  `"WxH"` wrapper every dialog already called, now backed by the same rule, so a
  window never opens taller or wider than the usable desktop and its controls stay
  reachable on a small screen. `WindowControls.maximize()` fills the work area
  **minus the frame** too (and verifies a native `state("zoomed")` actually took
  effect, falling back to the work-area fill when a window manager accepts the
  call but ignores it). **Every** window now opens through `apply_window_geometry`
  -- the main window (whose saved size is clamped to the current screen) and all
  twenty-five dialogs -- so "fits the laptop screen, minus the Windows taskbar" is
  true of the whole program rather than of whichever window happened to be fixed
  last. The pre-fill geometry is kept so
  restore returns the window exactly, and each button's `command` is a bound
  method on the controller, which
  holds the window, which owns the buttons — a cycle a destroyed window would only
  leave when the cyclic collector happens to run, and on a worker thread the Tcl
  call that follows deadlocks (this is what hung a deck export). So each button
  clears its own command on its own `<Destroy>` (while the widget still exists,
  which a frame-level handler cannot promise) and the frame drops the caller's
  handler, exactly like `gui.chat_composer`; a closed window dies at once.
  Rolled into the **main window** and the ten dialogs (Code Studio, Presentation
  Studio and its finalize/course windows, the Import Center, the SQL import
  screen, Doc's Studio, the two image windows, and the per-mouth chat window), so
  every window is closed and grown the same way without each one re-implementing
  the logic.
- **Every window's title bar** is the `Theme.titlebar` band (a dark grey a step
  above the page base, `#181C25` dark / `#DCE3EE` light) closed by a
  `titlebar_edge` hairline, and carries the three controls above on its right. The
  main window's bar is the same band, so the header's model control, model selector,
  and controls read as one piece with every dialog; `Theme` gained the two tokens
  and each window paints its bar, its title labels, and the control frame with
  them, so one appearance switch restyles every window at once. The band's rhythm
  lives in one token object (`gui.design.TITLEBAR`: the minimum height, the badge
  size and radius, the gap, and the control size), and `gui.components`'s
  `DialogHeader`/`HeroHeader` draw it once for every window with three optional
  pieces that make each window *specialised*: a **`TitleBadge`** (a rounded Canvas
  holding the window's own glyph -- the deck for the Presentation Studio, the
  document for Doc's Studio, the mask for the Characters window), an **eyebrow**
  (a small upper-case line above the title naming the window's kind: *STUDIO*,
  *KNOWLEDGE*, *TRAINING*), and an **accent** tint for the day's main task. The
  controls themselves carry a real hover tint (Tk's `activebackground` only paints
  while the button is held, so the tint is bound on enter/leave), and each sidebar
  section is closed by a `border_subtle` hairline so a column of collapsible
  groups reads as a set of distinct panels rather than one long list.
- `core/composition.py` — the deterministic composer: dependency-free rules that
  render evidence (retrieved passages, web sources, causal/reasoning/decision
  traces) into clean attributed prose. Shared by the assistant's extractive
  fallback, the web verifier's answer, and the causal/reasoning/decision
  explainers, so surface wording lives in one auditable place. `compose_model_answer`
  is the model-output half: given an optional `question` it keeps the whole
  sentences the model finished, drops fragments/dangling tails/repeats and bare
  section labels, centres the answer on the question, collapses repeats, and reads
  an ontology identifier the model echoed ("pore_pressure") as the phrase it names
  — without rewriting the model's words — and is used by `ai/mind.py`.
- `core/relation_connections.py` / `core/causal_paths.py` — the two answer-path
  reasoning bridges. `core.relation_connections` surfaces the **multi-hop
  connection** between two concepts a question names with no single edge between
  them (`concept_connections` walks the explicit relations with
  `core.relation_paths`, carries each step's direction, and labels the block as
  walked, not stored); `core.causal_paths` surfaces the **directed causal chain**
  the graph states (`CAUSAL_RELATION_TYPES` is a closed set so an association such
  as `measures` can never be read as a cause, `causal_graph_from_ontology` builds a
  `CausalGraph` from the ontology's causal edges, and `causal_explanations` walks
  the strongest forward-only chain, rendering it with the project's own
  `CausalExplainer`). Both are **read-only** — neither adds an edge — and both
  reach an answer as *data* (`AssistantAnswer.connections`/`causal_paths`,
  `JarvisTurn.connections`/`causal_paths`, rendered by `ai/chat.format_turn`), with
  a held-out gate (`connection_reasoning_accuracy`, `causal_reasoning_accuracy`)
  whose catalogues carry **negative controls**. `core.causal_paths` is also what
  `CognitiveController.__init__` calls (Phase 52) to load the seed's 111 causal
  edges into the controller's **own** `CausalGraph`, so `CausalReasoner`,
  `CausalIntervention`, and `CounterfactualReasoner` walk the seeded knowledge
  instead of an empty graph; `controller_causal_accuracy` is the held-out gate that
  walks *that* graph (so an unwired layer fails, where `causal_reasoning_accuracy`'s
  rebuilt graph hid it). `docs/REASONING_ASSESSMENT.md`
  records which of the reasoning layer's 69 modules reach an answer and which do
  not.
- `core/answer_confidence.py` — how the answer path weighs an answer's confidence.
  `evidence_confidence` is the passage-only base (the original
  `0.7 * top + 0.3 * coverage`), and `answer_confidence` folds the graph's own
  reasoning into it: the strongest graph-derived signal (entailed relations, walked
  connections, stated causal paths) may fill at most `GRAPH_SUPPORT_WEIGHT` (0.25)
  of the room to certainty, and **only when retrieved evidence exists** (no
  evidence ⇒ `final == 0`, so a graph fact can never manufacture confidence); stored
  contradictions then **multiply** the number down (`CONFLICT_PENALTY_WEIGHT` 0.5,
  severity summed and capped) so they can never be outvoted by support. The
  breakdown (`AnswerConfidence.evidence`/`graph_support`/`conflict_penalty`/`final`/
  `reasons`, `describe()`) reaches the caller as *data* (`AssistantAnswer.confidence_report`,
  `JarvisTurn.confidence`/`confidence_note`, `ai/chat.format_turn`, `turn_payload`),
  so a reader sees which term moved the number. The held-out gate
  `answer_confidence_accuracy` (`CONFIDENCE_JUDGEMENTS`, with negative controls)
  is a metric in `evaluation/benchmark.py`.
- `core/grounding.py` — the answer path's **groundedness gate**, the one place that
  decides whether model text may be published. It replaced a rule that accepted an
  answer as soon as it shared **one** content term with the evidence. `check_grounding`
  makes three deterministic checks and **fails closed** (the caller falls back to the
  always-traceable extractive answer): (1) enough of the answer's content terms must
  appear in the evidence (`DEFAULT_MIN_COVERAGE` 0.3, not just one); (2) each
  content-bearing sentence must share a term with the evidence, and a majority of
  unsupported sentences fails (`DEFAULT_MIN_SENTENCE_SUPPORT` 0.5), so a fluent
  paragraph cannot ride one incidental word in; (3) a causal link the answer states
  **in the direction the graph contradicts** (the graph holds the reverse edge and
  not the forward one) fails -- the same honesty rule the causal layer applies to its
  own walks, now applied to the model's words. `GroundingCheck` carries every reason;
  `_is_grounded` in `core/assistant.py` is kept as a thin wrapper. The held-out gate
  `grounding_accuracy` (`GROUNDING_JUDGEMENTS`, with negative controls) is a metric in
  `evaluation/benchmark.py`.
- `core/reasoning_report.py` — the **user-visible reasoning trace**: the one place
  that assembles *"How this answer was reached"* from data already on
  `AssistantAnswer` (retrieved evidence, the graph relations used, the corpus
  procedure ordered by the planner, the recommendation the decision engine ranked,
  the belief the graph supports, multi-hop connections, directed causal paths,
  stored contradictions, and the confidence breakdown), so the reasoning layer is
  visible, not only auditable.
  `ReasoningStep` (`label`/`lines`/`derived`) is one step -- a derived step is a
  claim the graph *entailed* or a procedure it *ordered* rather than stored -- and
  `ReasoningReport`
  (`question`/`steps`) carries them in the fixed `STEP_ORDER`, with
  `derived_steps` selecting only the derivations that carry content, `is_empty`,
  and a `describe()` that opens with the title and then lists each step (an empty
  step reads `(nothing)`, never hidden). `reasoning_report(question, *, passages,
  relation_facts, plan, decision, belief, relation_conflicts, inferred,
  connections, causal_paths, confidence)` is the one builder: it invents nothing and
  calls no new engine, so
  the trace can never claim more than the answer already held. It reaches
  `AssistantAnswer.reasoning` (`core/assistant.py`) and, through
  `JarvisTurn.reasoning_trace`, `ai/chat.format_turn`/`turn_payload` -- and so the
  GUI too -- plus the Jarvis `why` control (`core/jarvis_controls.py`,
  `core/jarvis.py`) and the CLI `python -m cli relations why`.
- `core/answer_plan.py` — the **plan bridge**: the corpus's own ordered procedure
  for a question that asks *how*, run through the project's real `Planner`. The
  planning layer (`Planner`/`Action`/`Goal`/`PlanStep`) was reachable only from the
  `CognitiveController` and the evaluation scenarios, so a procedural question
  ("how do I measure porosity on a core sample?") got a definition back, never the
  procedure the corpus already states (48 entries carry `procedures`) -- Gap 7 of
  `docs/REASONING_ASSESSMENT.md`. `is_procedural(question)` recognises a question
  that asks *how* (English and Arabic cues), so a definitional "what is porosity?"
  is never read as procedural. `match_entry(question)` scores each entry by the
  content terms it shares with the question (its concepts, its relation endpoints,
  **and its own procedure text**), breaks ties on the entry key, and returns
  ``None`` for a question that shares no term -- never a guess.
  `order_procedure(steps, ...)` runs the steps through `Planner.order_steps`, so a
  circular or dangling dependency is **refused** with ``ValueError`` rather than
  silently reordered; nothing is executed. `answer_plan(question)` returns an
  `AnswerPlan` (``topic``/``source``/``steps`` + a numbered ``describe()``) only
  when the question is procedural *and* an entry with a stated procedure matches
  it, else ``None``. `AssistantAnswer.plan` carries it, it becomes the `SOURCE_PLAN`
  step of the reasoning trace, `JarvisTurn.plan` renders it in
  `ai/chat.format_turn`/`turn_payload`, and the held-out gate `plan_accuracy`
  (`PLAN_JUDGEMENTS`, with negative controls: a definitional/unrelated question
  yields no plan, a circular/dangling dependency is refused, out-of-order steps
  come back in dependency order) is a metric in `evaluation/benchmark.py`.
- `core/answer_decision.py` — the **decision bridge**: the ranked recommendation
  the knowledge graph states for a question that asks *what to do*, run through the
  project's real `DecisionEngine`. The decision layer (`DecisionEngine`/
  `UtilityModel`/`RiskModel`/`DecisionExplainer`) was reachable only from the
  `CognitiveController` and the evaluation scenarios, so a decisional question
  ("what should I do to increase permeability?") got a definition back, never the
  ranked recommendation the graph already states (`acid_stimulation —increases→
  permeability`, `hydraulic_fracturing —increases→ permeability`) -- the decision
  half of Gap 7 of `docs/REASONING_ASSESSMENT.md`. `is_decisional(question)`
  recognises a question that asks what to do (English and Arabic cues), so a
  definitional "what is permeability?" is never read as decisional and never drags
  a recommendation into a definitional answer. `direction_of(question)` reads the
  direction the question asks for (`increase`/`reduce`/`prevent`/`maintain`/
  `control`), or `""` when it names none; it is scanned in a fixed order, so the
  same question always yields the same direction. The options are the graph's own
  **typed inbound edges** into the concept the question is about, restricted to the
  relation types that match the direction asked for (`DIRECTION_RELATIONS`), so an
  option is never offered when the graph says it moves the goal the *other* way --
  "what should I do to reduce permeability?" returns ``None`` because the graph
  holds no edge that reduces permeability, rather than offering one that increases
  it. Each option becomes an `Action` that adds the goal at a cost of
  ``1 - confidence`` (a better-attested option is cheaper); a source the graph
  links to several of the question's goals becomes **one** action advancing all of
  them, which is the multi-objective case the utility model exists for.
  `answer_decision(question, ontology=...)` runs those actions through
  `DecisionEngine.decide` and ranks them with `DecisionExplainer.explain`, and
  returns an `AnswerDecision` (`goal`/`direction`/`selected`/`options` +
  `describe()`) only when the question is decisional *and* the graph states at
  least one option in the direction asked for, else ``None`` -- never a guess.
  Nothing is executed: the recommendation is a *reported* artifact. It reaches
  every surface the answer already reaches: `AssistantAnswer.decision` is set in
  `GroundedAssistant.ask`; it becomes a new `SOURCE_DECISION` step in
  `core.reasoning_report` (fixed position: after the plan, before the other
  derivations); `JarvisTurn.decision` carries the ranked lines, so
  `ai/chat.format_turn` and `turn_payload` render them (and the GUI gets them for
  free); and `python -m cli relations why` prints them inside the trace and in its
  ``--json``. The held-out gate `decision_recommendation_accuracy`
  (`DECISION_JUDGEMENTS`) checks the bridge with **negative controls** -- a
  definitional, unrelated, or unanswerable question must yield no recommendation --
  and is a metric in `evaluation/benchmark.py`.
- `core/answer_belief.py` — the **belief bridge**: the evidence-weighed verdict the
  knowledge graph supports for a question that asks *whether a claim holds*, run
  through the project's real `BeliefRevisionEngine`. The belief layer
  (`Belief`/`BeliefRevisionEngine`/`ConfidenceModel`/`ContradictionDetector`) was
  reachable only from the `CognitiveController` and the evaluation scenarios, so an
  evaluative question ("does acid stimulation increase permeability?") got a
  definition back, never the verdict the graph already supports -- the belief part
  of Gap 7 of `docs/REASONING_ASSESSMENT.md`. `is_evaluative(question)` recognises
  a question that asks for a verdict (English and Arabic cues), **anchored to the
  question's opening** (or an unambiguous verdict phrase anywhere), so a
  definitional "what is permeability?" is never read as evaluative and a question
  that merely *contains* "is" ("what is the graph?") never fires. The evidence is
  the graph's own **typed edges whose both endpoints are concepts the question
  names**, each turned into an `Evidence` record carrying the relation type in its
  metadata -- which is what lets the engine's `ContradictionDetector` recognise two
  antonymous relations on the same ordered pair as a genuine disagreement. The
  confidence and the lifecycle status that reach the reader are the ones
  `BeliefRevisionEngine.revise` actually produced (its own evidence-weighted
  posterior and contradiction detection), so a modestly-seeded claim is honestly
  *provisional* rather than *accepted*. It is **read-only** -- nothing here changes
  the knowledge graph -- and it never invents evidence the graph did not state, and
  returns ``None`` rather than a guess when the question names fewer than two
  concepts or no edge connects them. It reaches every surface the answer already
  reaches: `AssistantAnswer.belief` is set in `GroundedAssistant.ask`; it becomes a
  new `SOURCE_BELIEF` step in `core.reasoning_report` (fixed position: after the
  decision, before the other derivations); `JarvisTurn.belief` carries the readable
  lines, so `ai/chat.format_turn` and `turn_payload` render them (and the GUI gets
  them for free); and `python -m cli relations why` prints them inside the trace and
  in its ``--json``. The held-out gate `belief_accuracy` (`BELIEF_JUDGEMENTS`)
  checks the bridge with **negative controls** -- a definitional question, a plain
  statement, an evaluative question naming one concept, or one the graph cannot
  speak to must yield no belief -- and is a metric in `evaluation/benchmark.py`.
- `core/answer_lead.py` — the **answer-body lead**: the last step of the reasoning
  bridge. Phases 41-43 (plan, decision, belief) let a procedural, decisional, or
  evaluative question reach the planner, the decision engine, and the belief
  revision engine — but the bridge stopped at the trailing *trace*: the answer
  **body** was still the retrieval template ("Here is what the available sources
  say about ..."), so the reasoning sat in a footer a reader may never open. This
  module puts the reasoning **in the answer itself**. `answer_lead(question,
  plan=, decision=, analogy=, belief=, temporal=)` builds the lead strongest-first —
  procedure, then recommendation, then comparison, then verdict, then timeline — and
  only the first that applies, so a question is
  never handed two competing leads. Each lead is a *named* source: the procedure
  heading names the corpus entry it came from (`plan.source`), the recommendation
  lists the graph's ranked options, and the verdict states the claim, its
  confidence, and the edges it rests on. `AnswerLead` carries the `kind`, the
  `heading`, the `body`, and the `language`; `describe()` is the heading alone when
  there is no detail. ``None`` means the question warranted no reasoning, so a
  definitional question keeps its retrieval opening and nothing is invented to fill
  a lead. `core.composition.with_lead(question, lead, body)` joins the lead to the
  retrieved body under the *"What the sources add about ..."* label, and
  `grounded_answer(question, sources, *, lead="")` gained the `lead` parameter, so
  the lead opens the answer while the cited evidence still follows. The same
  lead is used whether the model wrote the body or the extractive fallback did, so
  the reasoning is never silently replaced by either. The held-out gate
  `lead_accuracy` (`LEAD_JUDGEMENTS`) checks the bridge with **negative controls** —
  a definitional, unrelated, or blank question must earn **no** lead — and its body
  judgements run the real answer path through the assistant's own ``ask``
  (`answer_for=`), so a regression that left the reasoning in the trace while the
  body kept the template would lower the metric; it is a metric in
  `evaluation/benchmark.py`. The fix is also carried on the machine-readable turn:
  `JarvisTurn.lead` (set in `core/jarvis.py`) and `turn_payload["lead"]` in
  `ai/chat.py`, so a caller can see the reasoning *as the answer's own opening*, not
  only in the trailing `reasoning_trace`. Two related fixes landed with it: the
  plan bridge's `match_entry` now reads the corpus **glossary**, where each term's
  Arabic alias lives ("porosity / مسامية"), so an Arabic procedural question
  ("كيف أقيس المسامية؟") matches the entry and reaches the planner; and
  `core.composition.topic_phrase` no longer emits a broken clause — a bare verb and
  the pronoun the question omitted are dropped ("how does porosity relate to
  permeability" → "porosity permeability"), while a word that could be a noun is
  kept, so nothing the user named disappears.
- `core/answer_temporal.py` — the **timeline bridge**: the temporal half of Gap 7
  of `docs/REASONING_ASSESSMENT.md`. The project carried a whole temporal layer
  (`TemporalReasoner`, `Timeline`, `TemporalEvent`, `TemporalPattern`,
  `TimePrediction`) but it was reachable only from tests, so a question like *"what
  changed over the session?"* got a definition back, never the ordered account of
  what actually happened. `answer_temporal(question, *, conversation=, events=)`
  reads the one real timeline the answer path already holds -- the conversation's
  own **timestamped turns** -- turns them into `TemporalEvent`s, and runs them
  through the project's real `TemporalReasoner`: the order is chronological, the
  relation between the last two turns is the reasoner's own
  (`before`/`during`/`simultaneous`...), and any repeating pattern and its
  next-time prediction are the ones `find_pattern`/`predict_next` actually
  produced. `AnswerTemporal` carries the `entries` (`TimelineEntry` role/text/at),
  the `relation`, the readable `change`, the `pattern`, the `prediction`, and the
  `language`; `span_seconds` measures the wall-clock window and `describe()`
  renders the account. It is gated to a *temporal* question (`is_temporal`,
  `TEMPORAL_CUES` in either language), so a definitional question never drags an
  account of the session into its answer, and it returns ``None`` rather than a
  guess when there is no timeline (fewer than two turns, or no conversation).
  `SYSTEM`/`CONTEXT` turns are skipped -- a system instruction and an attached file
  are not things that happened in the conversation. The timeline can open the
  answer as a lead (`core.answer_lead`'s `KIND_TIMELINE`, tried after procedure,
  recommendation, and verdict) and it is carried on the machine-readable turn
  (`JarvisTurn.temporal`, `turn_payload["temporal"]`) and in the reasoning trace
  (`core.reasoning_report.SOURCE_TEMPORAL`). The held-out gate `temporal_accuracy`
  (`TEMPORAL_JUDGEMENTS`) checks the bridge with **negative controls** -- a
  definitional or unrelated question, or a temporal question with one event, must
  yield no timeline -- and is a metric in `evaluation/benchmark.py`.
- `core/answer_analogy.py` — the **analogy bridge**: the analogical half of Gap 7
  of `docs/REASONING_ASSESSMENT.md`, and the last isolated engine in it. The
  project carried a whole analogical layer (`AnalogyEngine`,
  `StructureMappingEngine`, `Structure`, `StructureMapping`) but it was reachable
  only from the controller, `cli/analogy.py`, and the evaluation scenarios, so a
  question like *"is porosity like permeability?"* got a definition back -- or,
  worse, the belief bridge read its `is ... ?` opening as a verdict about a
  *different* claim ("does porosity increase permeability?"). `answer_analogy(
  question, *, ontology=, hops=, limit=)` reads the concepts the question names,
  builds each one's relational neighbourhood, and aligns them with the project's
  real `AnalogyEngine` (through `StructureMappingEngine`) -- so the comparison that
  reaches the reader is the one the structure-mapping engine actually produced:
  its matched relations, its systematicity, and its **candidate inferences** (each
  a *candidate*, discounted by how much of the structure really aligned, and never
  asserted into the graph). It is gated to an *analogical* question
  (`is_analogical`, `ANALOGY_CUES` in either language, over a normalised question
  so "what is porosity like?" fires like an interior "like"), so a definitional
  question never drags a comparison into its answer, and it returns ``None``
  rather than a guess when the question names fewer than two known concepts. It is
  **honest by construction**: it reports the engine's own `meaningful` verdict even
  when it is `False` -- a pair sharing no relational system is said to be *not* an
  analogy, not dressed up as one -- and it reports what it could **not** map as
  well as what it could. `AnswerAnalogy` carries the `base`/`target`, the
  `meaningful` verdict, the `score`, the `matched` relations, the `transferred`
  inferences, the `unmapped_base`/`unmapped_target`, and the `language`; `describe()`
  renders the comparison. The comparison can open the answer as a lead
  (`core.answer_lead`'s `KIND_ANALOGY`, between recommendation and verdict) and it
  is carried on the machine-readable turn (`JarvisTurn.analogy`,
  `turn_payload["analogy"]`), in the reasoning trace
  (`core.reasoning_report.SOURCE_ANALOGY`), and in `cli relations why --json`. It
  also stops the belief bridge from answering a comparison as a claim
  (`is_analogical` → no belief). The held-out gate `analogy_answer_accuracy`
  (`ANALOGY_ANSWER_JUDGEMENTS`) checks the bridge with **negative controls** -- a
  definitional question, an unrelated one, or an analogical question naming one
  concept must yield no comparison, and a pair with no shared relational system
  must be reported as *not* an analogy -- and is a metric in
  `evaluation/benchmark.py`. Phase 49 added the Arabic cues (`يشبه`, `تشبه`,
  `شبيه`, `مماثل`, `مثلما`, `مشابه`, `قارن`, `مقارنة`, `على غرار`, and the `مثل`
  inside "هل المسامية مثل النفاذية؟") to `ANALOGY_CUES`, so an Arabic analogical
  question now fires the comparison instead of a belief verdict.
- `core/speech.py` — speech I/O contracts (ASR/TTS), dependency-free `AudioClip`
  (PCM/WAV), transcript + silent fallbacks, `VoiceAssistant` voice loop. The TTS
  engine itself is a *system* program (espeak-ng/espeak/flite/`say`), not a Python
  package, so pip cannot install it — like Tesseract for OCR. `speech_available`,
  `speech_install_plan` (a platform-aware package-manager command — incl. winget/
  choco on Windows — or an honest hint when the app knows none), and
  `install_speech_engine` (never raises; an
  injected `runner` makes it testable with no real install) give the app a real
  next step when no engine is present. The **microphone** side is
  platform-complete, which is what makes the chat window's mic icon toggle work
  everywhere. `MicrophoneRecorder` discovers a recorder in order — `arecord`
  (ALSA), `pw-record`/`parecord` (PipeWire/PulseAudio, because a modern Linux
  desktop often has no `arecord`), `sox`, then **Windows' own MCI `waveaudio`
  device** (`_WINDOWS_RECORDER`, `_windows_recorder_script` driving `winmm.dll`
  through PowerShell) — so a Windows user, who has neither `arecord` nor `sox`,
  records with nothing to install. The stop signal is part of the recorder
  contract: `MicRecording.stop()` sends `SIGINT` (arecord/sox flush their WAV
  header on interrupt) or, when the recording carries a `stop_path`, **creates
  that marker file** — the Windows script polls it and then runs its MCI `save`,
  because a signal would kill the process before the WAV is written.
  `microphone_install_hint()` is the one platform-aware "next step" string, used
  by the window, `ChatService.asr_status`, and the Jarvis CLI in place of the old
  Linux-only "install arecord or sox". **Windows needs no install**: the OS ships
  two engines and the project prefers the right one. The modern **OneCore** engine
  (`Windows.Media.SpeechSynthesis`, reached through WinRT) is used when
  `windows_onecore_available()` succeeds — it is the *only* one that can see the
  voices installed through *Settings → Time & Language → Speech → Add voices*,
  which is how an Arabic voice is added on Windows 11, so it is what actually reads
  Arabic instead of mangling it with an English voice. `WindowsOneCoreSynthesizer`
  renders through it (voices picked by language, gender, and an SSML `prosody`
  rate; the SSML call falls back to plain text if the engine rejects it), and the
  older **SAPI** engine (`WindowsSapiSynthesizer`, `System.Speech`) is the fallback
  when the WinRT probe fails. `_windows_engine` is the one place that choice is
  made, so discovery, `load_synthesizer`, and the Qwen3-TTS Arabic fallback agree;
  `load_synthesizer("windows-onecore")` / `("windows-sapi")` name one explicitly.
  Both Windows engines render through a shared `_WindowsPowerShellSynthesizer` that
  writes the text to a **UTF-8 temp file** and reads it back in the script (the
  text is *not* embedded in the command line: a long Arabic answer would otherwise
  hit the ~32 KB limit and console encoding could mangle it) with a 180 s timeout,
  and `Speaker` plays the WAV through
  the built-in `SoundPlayer` when no aplay/afplay/sox exists. Both Windows engines
  and macOS `say` read the *language* of the text, not just the timbre: the detected
  language (Arabic script → `ar`) narrows the engine to a voice whose culture
  matches (`_sapi_select_voice`; the OneCore script's `Language -like 'ar*'`), and
  `say` is given `-v <installed voice>` for a
  non-English language (`_macos_language_voice`), so Arabic is read as Arabic
  instead of being mangled by the default English voice; when no voice for that
  language is installed the engine keeps its own default rather than failing.
  `windows_installed_voices`/`windows_voice_report` list the voices the engine can
  actually see and say which engine is used and whether an Arabic voice is visible
  — or the exact *Add voices* step when it is not — surfaced by
  `TextReader.describe()` and `python -m cli speak list`. The two Windows engines
  keep **separate** voice stores and neither is a superset of the other, so
  `windows_installed_voices` asks **both** (the WinRT `AllVoices` listing and the
  SAPI `GetInstalledVoices` listing) and returns their **union**, de-duplicated by
  name+language and OneCore-first, tagging each `WindowsVoice` with the engine that
  reported it; asking only one engine silently dropped whatever only the other
  knew (a OneCore Arabic voice is invisible to SAPI, and a legacy SAPI voice can be
  absent from the WinRT store). Both listing scripts, and the OneCore availability
  probe, are wrapped in `try`/`catch{}` with `$ErrorActionPreference='Continue'`:
  a non-terminating WinRT warning used to abort the probe under `Stop` and report
  "no OneCore", which is exactly how a voice the OS offered to every other app
  stayed invisible here. The WinRT listing is attempted unconditionally (its
  tolerant script yields no lines when the store is unreachable) rather than gated
  on the probe, so a false-negative probe can no longer hide the Arabic voice.
  `_engine_for_voice` points a chosen `SystemVoice` at the
  engine that listed it (so `load_synthesizer('auto', voice=…)` uses WinRT for a
  WinRT voice instead of handing it to SAPI, which cannot see it), and the
  SAPI→OneCore `_fallback` now triggers whenever Windows speech is available
  rather than gating on the probe — a false-negative probe is one of the ways the
  Arabic voice goes missing, and the attempt is free once SAPI has returned silence.
  The engine choice is then settled in **one** place: `windows_engine_name()` (the
  engine that actually lists an Arabic voice first, via `windows_arabic_engine()`,
  then `windows_onecore_usable()` as the tie-breaker), which both
  `discover_synthesizer_name()` and `_windows_engine()` consult, so discovery, the
  `--tts auto` load, and the Qwen3-TTS Arabic fallback can never disagree.
  `windows_onecore_usable()` treats a listing that returned a OneCore voice as
  proof the engine works, so the explicit `load_synthesizer('windows-onecore')`
  gate no longer refuses the one engine that can read Arabic on a false-negative
  probe. The reverse case is closed too: SAPI does **not** fail on a language it
  has no voice for — it reads it with a mismatched voice — so
  `WindowsSapiSynthesizer._render` hands a non-English language it cannot serve
  (`_sapi_serves_language`, asked of SAPI itself) to the WinRT engine *before*
  returning its own mangled output, and `WindowsOneCoreSynthesizer._fallback`
  likewise refuses to hand a language SAPI cannot serve over to it. Either
  direction therefore ends in real audio or honest silence, never a mangled
  reading.
  A chosen **installed** voice is spoken through Microsoft's documented path — set
  the `Voice` property and synthesise **plain text** — because the WinRT engine takes
  the voice from any SSML it is given, so a bare `xml:lang` there overrode the
  property and read *every* Arabic entry with the language's default voice: a
  woman's entry (Hoda) and a man's entry (Naayf) both came out as Naayf. With plain
  text nothing in markup can override the pick, and an installed voice keeps its own
  neutral rate, so no SSML is needed. A *catalog* voice (which has no installed name
  and does need the rate) still uses SSML, and there the picked voice is named in the
  markup (`<voice name="…">`, XML-escaped) with `xml:lang` taken from that voice's
  own language tag, so the markup cannot fall back to the language default either.
  (SAPI is unaffected throughout: it selects with `SelectVoice` and speaks plain
  text, with no SSML to override the choice.)
  `system_voices()` (cross-platform, cached, cleared by
  `refresh_windows_speech_caches`) is the **one** place the *real* installed voices
  are listed for the menus: the Windows voices (the union above, via
  `windows_installed_voices`) or the macOS `say -v ?` voices, and `()` elsewhere so
  a caller falls back to the synthetic catalog rather than inventing a voice.
  `_WindowsPowerShellSynthesizer` now renders through a private `_render` and, when
  it produces **no audio** (the classic Windows 11 case: the user's only voices are
  OneCore, so SAPI writes an empty WAV — the reported `0.00 s`), it tries the
  sibling engine (`_fallback`, SAPI → OneCore) before
  the silent stand-in, so a blank reading becomes speech instead of silence.
  `AudioClip.read_wav` now decodes 8/16/32-bit and any channel count into mono
  16-bit (`_pcm_to_mono16`), because the OneCore stream is not always 16-bit mono
  and refusing it silently turned a real reading into silence. The
  install path
  prints its hint *once* (`install_speech_engine`'s message already carries it).
  CLI: `python -m ai.voice` / `python -m cli
  voice`; `python -m ai.speak --install-engine` / `python -m cli deps --install
  speech` run it.
- `core/voices.py` — the text-to-speech **voice catalog**: 16 `Voice`s in four
  categories (`man`/`woman`/`boy`/`girl`, four each), each naming a timbre
  (engine `variant` `m1`..`m6` / `f1`..`f4`), a pitch, and a speed, plus the two
  settings that make a synthetic voice read **naturally instead of mechanically**:
  a `pitch_range` (the intonation range, `espeak-ng`'s `-P` — a living sentence
  melody, kept above the flat engine default of 50) and a `word_gap` (`-g` — a
  short pause between words for natural rhythm and breath). Speeds are tuned near a
  human conversational rate (the SAPI/OneCore paths map them onto a near-neutral
  rate), so men's and women's voices alike read like a person rather than a flat,
  rushed machine; `MIN/MAX_PITCH_RANGE`, `MIN/MAX_WORD_GAP`, and the
  `DEFAULT_PITCH_RANGE`/`DEFAULT_WORD_GAP` bound and default them, and a bad entry
  is rejected in `__post_init__`.
  `CATEGORY_LABELS`/`voice_categories`, `voices_for`, `voice_keys`, `find_voice`
  (raises on an unknown key), `default_voice`/`DEFAULT_VOICE_KEY`, `voice_summaries`,
  and `detect_language` (Arabic script → `ar`, else `en`) so one voice reads both
  languages. Honest by construction: a `Voice` is *settings*, not a recording, and
  `description` says so — `espeak-ng` has no true child voice, so `boy`/`girl` are
  a raised pitch on a male/female variant and say that plainly.
  `core/speech.py`'s `CommandSynthesizer`/`load_synthesizer` take that voice and
  insert its engine flags after the executable (`_espeak_voice_options` emits the
  timbre, pitch, speed, intonation range, and word gap; the Windows OneCore SSML
  carries the voice's `rate` *and* `pitch` so a category's four voices stay
  distinct; `say` selects a language voice and carries the rate; `flite` has none),
  and `load_synthesizer("auto")` still falls to `silent` when nothing is installed.
  **Three kinds of voice** live here now. The synthetic `VOICE_CATALOG` above is
  *settings*; the :class:`SystemVoice` is a voice the OS **really installed**,
  by its own name (`Microsoft Hoda`, `Majed`, ...); and the :class:`ModelVoice` is
  a voice that lives inside a **local model** (`model:audio.cpp:Sarah`), described
  in its own entry below. `group_system_voices`/`group_model_voices` are the one
  language-grouping rule every voice menu uses (Arabic first, then alphabetical),
  so the two menus that list these voices cannot order them differently.
  **Voices are grouped by the source they came from.** `voice_sections(*, system=,
  model=, catalog=)` returns one `VoiceSection` per source -- `SOURCE_SYSTEM`
  (*Installed Voices (Arabic + English)*), `SOURCE_AUDIOCPP` (*VoiceTut-TTS (Local
  Arabic)*), `SOURCE_PIPER` (*Piper (Arabic + English)*), `SOURCE_QWEN`
  (*Qwen3-TTS (English)*), and `SOURCE_SYNTHETIC` (*Synthetic Voices (Arabic +
  English)*) -- in that fixed order (`SOURCE_TITLES`), each carrying only the
  voices its engine really reports here, with its own `groups` (a language label
  for the real/model voices, the category for the catalog) and a flat `voices`
  tuple. An empty source is dropped, and the synthetic catalog is dropped as a
  whole when no engine can speak it here (it is settings for whichever engine
  discovery picks -- the system engine, Piper, or Qwen3-TTS), so a menu built from
  this can never offer a voice that would come out silent. Each voice carries a
  `.source` (a `Voice` is `SOURCE_SYNTHETIC`, a `SystemVoice` is `SOURCE_SYSTEM`, a
  `ModelVoice` is its owning engine), and a `ModelVoice` may carry a readable
  `title` so a model key (`ar_JO-kareem-medium`) reads as a name while its `key`
  still names the file. `model_voices()` now collects from **all three** local
  engines (VoiceTut-TTS, Piper, Qwen3-TTS), each `voice_list` returning `()` unless
  that engine and its weights are present. A `SystemVoice` carries the
  engine's exact `name`, its `language` tag (`ar-SA`), its reported `gender`, and
  the `engine` that listed it; `key` is a stable `system:<engine>:<name>` string
  (marked by `SYSTEM_VOICE_PREFIX` / `is_system_voice_key`) so a saved choice
  survives a restart and can never be confused with a catalog key. `language_code`
  (two-letter), `arabic`, `language_label`/`category_label` (grouped by language,
  `Arabic`/`العربية`), `label`/`label_en`/`label_ar` (the name, never translated),
  an honest `description`, and `to_primitive` round out the API. `system_voices()`
  wraps `core.speech.system_voices` (local import, since `core.speech` imports this
  module) and `find_system_voice(key)` resolves a `system:` key against what is
  *currently* installed — returning `None` (so the caller falls back) when the voice
  was uninstalled. `find_voice` keeps raising for an unknown *catalog* key, so a
  typo is still reported. This is what fixes the report that the list showed
  invented espeak voices (Adam/آدم, Layla/ليلى) instead of the real Windows voices:
  the menus now prefer `system_voices()` and fall back to the catalog only when the
  OS reports none.
- `core/reading.py` — `TextReader`: read the chat's text aloud. Ties a chosen
  voice — a catalog `Voice`, a real installed `SystemVoice`, **or** a local
  `ModelVoice` — a `SpeechSynthesizer`, and a `Speaker` together behind `render`/
  `speak` (playback is best-effort, so a machine with no player still gets the
  clip)/`save` (WAV), `set_voice`, `available`, `refresh` (re-discovers the engine
  after one is installed mid-session), `system_voices()` (the real installed voices,
  for a menu), and an honest `describe()` that names the
  voice and says when no engine exists rather than pretending. A
  `system:<engine>:<name>` or `model:<engine>:<name>` key is resolved against what
  the OS or the local model reports and falls back to the catalog default when the
  voice is gone (`_as_voice`), so a saved choice never asks the engine for a name it
  would reject. CLI:
  `python -m ai.speak [list] "<text>" --voice <key> [--write-wav f] [--no-play]`
  / `python -m cli speak` and `python -m cli voices`.
- `core/qwen_speech.py` — the **Qwen3 speech models** (ASR + TTS) as a real, local
  alternative to the system engines, added the way Ultron/Vision add a real local
  *language* model. `QwenAsrRecognizer` runs **Qwen3-ASR** (1.7B default / 0.6B)
  through `qwen-asr`; `QwenTtsSynthesizer` runs **Qwen3-TTS** (12 Hz, 1.7B / 0.6B)
  through `qwen-tts`; both load a model folder into this process (no server,
  nothing sent off the machine) and both delegate to an injectable runner
  (`AsrRunner`/`TtsRunner`), so the engines are exercised with no `torch` and no
  weights. `ASR_CATALOG`/`TTS_CATALOG` + `resolve_asr_spec`/`resolve_tts_spec`/
  `asr_spec_names`/`tts_spec_names` name the fetchable models; the weights live
  under `data/qwen-speech` (`core.paths.qwen_speech_models_dir`, git-ignored) with
  a `model.json` registry, and `find_model_dir`/`model_is_cached` read them.
  `qwen_asr_status`/`qwen_tts_status` report *exactly* what is installed (extra +
  weights) and the real next step; `download_model` runs only through the
  permission + human-approval gates (`--approve`), like every other model
  download. The runtime is the optional `[qwen-asr]` / `[qwen-tts]` extras
  (`requirements-qwen-asr.txt`, `requirements-qwen-tts.txt`), imported lazily.
  They are **two** extras on purpose: `qwen-asr` pins `transformers==4.57.6` and
  `qwen-tts` pins `transformers==4.57.3`, so no single environment satisfies
  both -- a combined requirements file left pip no common `transformers`, and it
  backtracked to an old release that caps `numpy<2.0`, then tried to *build*
  numpy 1.26.4 from source, which fails on Windows with a long-path `OSError`
  (and on any machine with no compiler). Each file now pins only its own engine
  and lets that engine own its `transformers` version. The readiness probe is
  **exact**: `qwen_asr_extra_installed` requires `qwen_asr` itself, because
  `transformers` is only its transitive dependency and cannot stand in for it --
  the `[image]` extra installs `torch` + `transformers` without `qwen-asr`, so
  accepting `transformers` as a substitute made the microphone report "ready",
  pick `qwen3-asr`, and then fail with a raw `ModuleNotFoundError: No module
  named 'qwen_asr'` *after* the user had already recorded. A broken or partial
  extra now raises `QwenSpeechUnavailable` naming the install command from inside
  the runners, so the failure is the next step rather than a bare import error.
  **Honest by construction:**
  Qwen3-ASR covers **Arabic** (52 languages), but **Qwen3-TTS does not speak
  Arabic** (ten languages: Chinese, English, Japanese, Korean, German, French,
  Russian, Portuguese, Spanish, Italian) — `QWEN_TTS_LANGUAGES` states this, the
  synthesizer refuses Arabic with a clear message, and   a `fallback` synthesizer
  (the system engine) can be supplied so Arabic is still read aloud.
- `core/arabic_speech.py` — **how Arabic is *said*, not spelled.** A deterministic,
  dependency-free, **presentation-only** pass that prepares Arabic text before it
  reaches any engine, because the engines read Arabic *words* well and Arabic
  *symbols* badly. Measured on this project's own output, `espeak-ng -v ar` reads
  `25%` as `خمسة وعشرون` (the unit silently vanishes), switches to an **English**
  voice in the middle of `1500 psi`/`2000 ft`/`3.5 mD`, and turns `10-20` into
  gibberish; spelled out (`خمسة وعشرين بالمئة`) the same text is read correctly.
  So `prepare_for_speech(text, language=)` spells **numbers** in Arabic words
  (`1500` -> `ألف وخمسمئة`), translates a **known unit** to its Arabic name
  (`psi` -> `باوند لكل بوصة مربعة`, `ft` -> `قدم`, `%` -> `بالمئة`), reads a
  **range** as a range (`10-20` -> `عشرة إلى عشرين`), reads a **decimal** digit by
  digit (`3.5` -> `ثلاثة فاصلة خمسة`), turns ASCII `, ; ?` into `، ؛ ؟` inside
  Arabic text, and drops the decorative **tatweel** (the kashida made the engine
  spell a word out letter by letter). `number_to_arabic_words` uses the real
  Arabic counting rules — the dual (`ألفان`), the plural after 3..10
  (`ثلاثة آلاف`), the singular from 11 (`أحد عشر ألف`) — and an `oblique` form
  (`ألفين`, `عشرين`) for a number a preposition governs, which is what a spoken
  range needs. **Honest by construction**: it is gated to Arabic
  (`detect_language`), so an English answer is returned **byte-identical**; it
  never invents a unit (an unknown token is left alone), never rewrites a Latin
  identifier that has no Arabic name (`SPE`, `API`, `ISO`), never touches a code
  span, and deliberately adds **no** tashkeel (a *wrong* vowel mark sounds worse
  than none). It is idempotent, and it is wired into **every** synthesizer
  (`CommandSynthesizer`, the Windows SAPI/OneCore path, `PiperSynthesizer`, and
  the Qwen3-TTS path including its Arabic fallback), so whichever engine speaks,
  the reading is the words a listener hears. This is the fix for "the Arabic
  voices still sound robotic": the neural voice (Piper) is the *quality* answer
  and already existed, but the *text* it was handed was not speech-ready.
- `core/piper_speech.py` — **Piper**, a real, local **neural** text-to-speech
  engine: the honest answer to "the voices sound robotic". Piper
  (`rhasspy/piper`, maintained by the Open Home Foundation) renders speech with a
  small VITS model exported to ONNX, so a voice sounds like a person instead of
  `espeak-ng`'s formant synthesis -- and it runs **entirely on this machine**, on
  the CPU, with nothing sent off it. Unlike Qwen3-TTS it **speaks Arabic**
  (`ar_JO-kareem`), which is why it is the one engine that gives a natural
  Arabic *and* English voice without leaving the machine. `PiperSynthesizer`
  satisfies `core.speech.SpeechSynthesizer`, so the window, Jarvis, the voice
  loop, and every mouth use it unchanged. **One voice = one model**:
  `PIPER_VOICES` names the fetchable voices and `spec_for_voice` maps a project
  catalog voice (`man-1` … `girl-4`) onto one, so the picker keeps working and
  each entry stays distinct (Arabic has a *single* released voice, so every
  Arabic reading uses it -- stated plainly, not hidden). **Prosody from the
  catalog**: a voice's `speed`/`pitch_range` become Piper's
  `length_scale`/`noise_scale`/`noise_w_scale`, so the two voice systems agree on
  how a voice should read.
  `PiperRunner` is the injection seam and `PiperOnnxRunner` the default (lazy
  import of `piper`/`onnxruntime`), so the engine is exercised with no extra and
  no weights. The model is an **ONNX file under `data/piper`**
  (`core.paths.piper_models_dir`, git-ignored) with a `model.json` registry:
  `find_model_file`/`model_is_cached`/`resolve_spec`/`spec_names`/`spec_summaries`
  read them. The runtime is the optional `[piper]` extra (`FEATURE_PIPER`,
  `requirements-piper.txt`, `piper-tts`), imported lazily. `piper_status`/
  `available_synthesizer` report *exactly* what is installed and the real next
  step, and `download_model` runs only through the permission + human-approval
  gates (`--approve`), like every other model download. **One voice does not
  silence the other**: when the voice a language needs is not downloaded yet and a
  `fallback` synthesizer (the system engine) was supplied, the fallback reads that
  language -- the same pattern as Qwen3-TTS's Arabic fallback. CLI:
  `python -m cli piper status|models|download --approve|say "<text>" --write-wav f`
  (`cli/piper_speech.py`, the headless twin of the window's controls), mirrored as
  the GUI sidebar's two *Piper* actions and the reading-voice picker's status note.
- `core/audiocpp_speech.py` — **VoiceTut-TTS over audio.cpp**, the local Arabic
  **model voice**: the engine behind the project's `ModelVoice` kind (see
  `core/voices.py`). VoiceTut is a zero-shot voice-cloning TTS model shipped as a
  GGUF and run by the `audiocpp_cli` program from
  [audio.cpp](https://github.com/0xShug0/audio.cpp), so it runs **entirely on this
  machine** -- nothing is sent off it -- and speaks natural **Egyptian Arabic with
  Arabic/English code-switching**, which the single-voice Piper Arabic model and
  Qwen3-TTS (no Arabic at all) cannot match. It is the honest answer to "give the
  reader a voice that sounds like a person *and* reads Arabic properly".
  `AudioCppSynthesizer` satisfies `core.speech.SpeechSynthesizer`, so the window,
  Jarvis, the voice loop, and every mouth use it unchanged, and `AudioCppRunner` is
  the injection seam (the default `AudioCppCliRunner` writes the request sequence,
  runs the binary with its own folder on the loader path -- the prebuilt release
  ships `libggml*.so` beside the executable and finds them through `$ORIGIN` -- and
  copies the WAV out of the run folder), so the engine is exercised with no binary
  and no weights. The text it speaks is prepared by `core.arabic_speech`'s
  `prepare_for_speech` first, so Arabic numbers, units, ranges, and decimals are
  *spoken, not spelled*, exactly as every other engine reads them. **One voice = one
  reference clip**: `VOICETUT_SPEAKERS` names the 19 released voices and
  `voice_list` returns one `ModelVoice` per clip that is actually present (so an
  engine with no reference yields no voice rather than a silent one), each keyed
  `model:audio.cpp:<speaker>` (`MODEL_VOICE_PREFIX`). The **engine binary** lives
  under `data/audio.cpp/bin` and the **model + voices** under `data/audio.cpp`
  (`core.paths.audiocpp_models_dir`, git-ignored) with a `model.json` registry:
  `find_cli`/`find_model_file`/`model_is_cached`/`resolve_spec`/`spec_names`/
  `spec_summaries` read them. The runtime is the optional `[audiocpp]` feature
  (`FEATURE_AUDIOCPP`, `requirements-audiocpp.txt`, which is deliberately **empty**:
  audio.cpp is a native program and this module fetches it with `urllib`, so there
  is no Python package to install and the module claims none -- the honest
  `import_names=()` means the status never tells a user to run a pip install that
  cannot fix anything).
  `audiocpp_status` reports *exactly* what is installed -- engine, model, and how
  many voices -- each with its own real next step, and the two fetches
  (`install_engine`, `download_model`/`download_speakers`) run only through the
  permission + human-approval gates (`--approve`), like every other model download;
  `install_engine` stages the archive and installs the folder that actually holds
  the binary, so its shared libraries come with it. **It is not the silent default**:
  `discover_synthesizer_name` deliberately leaves it out of the automatic order
  because it is much slower than the other engines on a CPU, so making it the
  default would slow every reading on a machine that has it. It is reached
  **explicitly** instead -- picking one of its voices in the reading-voice menu (or
  naming one on the CLI) routes the reading to it through
  `core.speech._engine_for_voice` -- so a user who wants it gets it and a user who
  does not is unaffected.
  **The user's own voice** is the second half of the cloning model: `ImportedVoice`
  (`<data>/audio.cpp/imported_voices.json`, git-ignored) records a reference clip the
  user recorded or imported, `import_voice` copies it in (`_to_wav` converts a
  non-WAV with `ffmpeg`/`sox`, and a missing converter is a `ValueError` naming that
  next step, not an engine fault; an `.onnx` is refused with the "use the Piper
  studio" hint because VoiceTut clones from a clip and cannot load one), and
  `clone_voice` is the thin "my own voice" wrapper over it -- both also accept the
  microphone's live `AudioClip`, so the window's *Clone my voice* recording reaches
  the registry with no file round trip. `imported_voice_models` turns them into
  `ModelVoice`s (each keyed `model:audio.cpp:<name>`, so a cloned voice is picked
  and routed exactly like a built-in speaker), `load_imported_voices` drops a row
  whose clip is gone and tolerates a corrupt registry, and `remove_imported_voice`
  deletes the row and its clip. **The engine's own language id is not the
  project's**: VoiceTut was trained with Egyptian Arabic (`arz`) and the engine
  *rejects* a bare `ar`, so `normalize_language` maps the project's two-letter code
  onto the id the engine accepts (`ar` → `arz`, `en` → `en`, anything else → the
  model's `arz`) -- the fix for a reading that failed with "unsupported OmniVoice
  language" instead of speaking. CLI:
  `python -m cli audio status|models|voices|my-voices|import <clip>|clone
  <recording>|remove-voice <name>|install-engine --approve|download
  [--speakers] --approve|say "<text>" --voice model:audio.cpp:Sarah --write-wav f`
  (`cli/audio.py`, the headless twin of the window's voice menu), mirrored as the
  GUI sidebar's *audio.cpp* actions (status, voices, download) and a
  *VoiceTut-TTS (Local Arabic)* section in the reading-voice picker; the VoiceTut
  **studio window** (`gui/voice_studio_dialog.py`) adds a *My voice (clone)* block
  -- *Clone my voice (record)* and *Import a voice file…*, plus a remove menu --
  that only this engine's studio builds, because `VoiceStudioService.can_import_voices()`
  is true only for the zero-shot cloning engine (see below).
- `core/voices.py`'s **model voices**: a `ModelVoice` is a voice that lives inside a
  local model rather than in the synthetic catalog or the OS. It carries the
  engine's exact `name` (the speaker's own name, never translated), the `engine`
  that owns it, its `language` tag, the reported `gender`, and the `reference` clip
  (plus its transcript) a zero-shot engine clones; `key` is a stable
  `model:<engine>:<name>` string (`MODEL_VOICE_PREFIX`, `is_model_voice_key`) so a
  saved choice survives a restart and can never be confused with a catalog or
  `system:` key. `model_voices(engine=None)` lists what the local engines really
  have, `find_model_voice(key)` resolves a key against what is *currently*
  installed (returning `None`, so the caller falls back, when the model is gone),
  and `group_model_voices`/`group_system_voices` are the one language-grouping rule
  both voice menus use (Arabic first). This is the voice kind the
  `gui/app.py` sidebar's **Voices** dropdown and `gui/service.py`'s
  `model_voices`/`model_speech_status` present.
- `core/speech.py`'s two factories are the **one** place every chat interface gets
  its speech, so Qwen3 is wired there and nowhere else: `discover_recognizer_name`
  prefers `qwen3-asr` when the extra and weights are present (else `whisper`, else
  `transcript`), `load_recognizer("qwen3-asr")` builds the recognizer, and
  `load_synthesizer("qwen3-tts")` builds the synthesizer with the system engine as
  its automatic Arabic fallback (`_system_synthesizer`). `discover_synthesizer_name`
  keeps the tiny system engines first (they are installed and speak Arabic) and
  only falls to `qwen3-tts` when no system engine exists. So the GUI, Jarvis,
  `ai.voice`, `ai.speak`, and **every future mouth** get Qwen3 by construction,
  with no per-window work. CLI: `python -m cli qwen-asr status|models|download
  --approve|transcribe <file>` and `python -m cli qwen-tts status|models|download
  --approve|say "<text>" --write-wav f` (`cli/qwen_speech.py`, the headless twin of
  the window's controls), mirrored as the GUI sidebar's three *Qwen3 speech*
  actions and the reading-voice picker's status note.
- `core/jarvis.py` — the unified Jarvis loop over the assistant, the tool router,
  and speech; it keeps one `Conversation` per run (persisted through the memory's
  `JsonStore` when one is configured) and a mute state.
  `core/jarvis_controls.py` matches the conversation controls (stop/speak/repeat/
  new conversation/save/sessions/confirm/correct/help) exactly; a confirmation or
  correction is folded into an optional `ContinuousLearner`, and the retriever is
  re-indexed so the change is visible to the next answer.
  `core/preferences.py` persists user preferences. CLI: `python -m cli jarvis`
  (`--session <id>`, `--list-sessions`, `--no-feedback`).
- `core/tools.py` — deny-by-default tool sandbox: allow-list, root confinement,
  read-only mode, capability + human-approval gates, built-in file/search/calculator
  tools returning `ToolResult`. `core/tool_agent.py` — `ToolPlan`/`ToolAgent`
  coordination with a full trace. CLI: `python -m ai.agent_demo` / `python -m cli agent`.
- `core/knowledge_update.py` — folds confirmed statements into the document store
  with provenance and decay (`KnowledgeUpdater`). `core/continuous_learning.py` —
  `ContinuousLearner` (explicit feedback only) + `RegressionMonitor` for baseline
  comparisons. CLI: `python -m ai.learn_demo` / `python -m cli learn`.
- `core/knowledge_carry.py` — **learned graph knowledge survives a session
  boundary** (Gap 8). The persistence layer (`KnowledgeStore`/`Snapshot`/
  `Persistence`/`JsonStore`) existed but was never wired to the answer path, so the
  graph an answer *read* was rebuilt from the seeds every start and every relation
  the architecture **learned** (from a confirmed sentence, an ingested document)
  was thrown away when the process ended. This is the bridge: `LearnedRelation`
  keys a relation by its two concepts' **labels** (never an internal `CON-…` id,
  which is regenerated each run); `capture_learned(ontology, learner)` returns the
  graph's *learned* relations **and only those** — a relation counts as learned
  only when the learner created it (`is_learned`), so a curated seed is never
  captured (it is in every session already and restoring it could not change an
  answer); `restore_learned(ontology, learner, records)` replays records through
  the **same** `OntologyLearner`, so each replayed link stays bounded by the
  learner's ceiling and refuses to touch a seeded relation — a record naming an
  unknown concept is **reported skipped, never invented**, a record whose pair
  already exists is counted present (never duplicated), and a second restore is a
  no-op. `LearnedKnowledgeStore` is the durable wrapper over the `Persistence`
  protocol (one versioned document under `CARRY_NAMESPACE`/`CARRY_KEY`), with
  `capture`/`restore`/`save`/`load`; an unreadable record is dropped rather than
  crashing the session. **Nothing runs on its own** — capture and restore are
  explicit calls, so a read-only session is untouched. `CarryReport` reports what
  one restore did. Wired into the answer path: `GroundedAssistant` gains
  `remember_relation()` (writes a relation, drops the retrieval cache, captures the
  learned set), `recall_learned()` (replays the previous session's learned
  relations before the first question) and `learn_from_text()` (reads a sentence
  with the real `RelationExtractor` and captures the result); `build_default_assistant(learned=…)`
  recalls at build time; `JarvisMode`'s feedback path feeds a confirmed/corrected
  statement to `learn_from_text`; and `ai/jarvis.build_session` opens the durable
  store under `data/learned-knowledge` (`_learned_store()`, falling back to no
  carry on a read-only data directory). CLI:
  `python -m cli relations carry "<statement>" [--show] [--json]`. Measured by the
  held-out `knowledge_carry_accuracy` metric (with negative controls: a seed is
  never captured, an unknown concept is skipped, a second restore does not
  duplicate).
- `core/web_source.py` — governed web search: `WebSearchProvider` contract with a
  keyless `WikipediaSearchProvider` (real internet, used by default), an offline
  `StaticSearchProvider`, an `HttpSearchProvider`, and a `FallbackSearchProvider`
  that drops to offline when the network is unavailable; `WebSearchService` runs
  only through the permission/approval/audit gates (denied by default) and
  `estimate_credibility` scores a source by its domain. `core/web_verifier.py`
  `WebVerifier.verify` searches, cites sources, compares them with the internal
  corpus, and learns an answer via `KnowledgeUpdater` only when its trust clears
  the threshold and it does not contradict known knowledge. CLI:
  `python -m ai.web_verify` / `python -m cli web` (pass `--approve` to grant the
  external capability; omit the question to be prompted for your own).
  The conversation loop uses the same engine: `GroundedAssistant` takes optional
  `web`/`web_enabled`/`web_threshold`/`on_learn` and, when its top internal
  passage is weak, searches, compares, and learns a trusted answer into the store
  it retrieves from (immediately retrievable). `build_default_assistant` wires a
  default internet verifier when `web_enabled=True`. Jarvis toggles it with the
  `web on`/`web off` control; the CLI exposes `--no-web` and `--web-threshold`.
- `core/internet_learner.py` — the *Continuous Internet Learner*: batch learning
  over corpus-derived petroleum topics from trusted domains only (SPE, OnePetro,
  API, ISO, ASTM, Wikipedia, `.gov`/`.edu`), folding accepted statements into the
  document store through `KnowledgeUpdater`. Denied by default and dry-run by
  default; `--write` persists with provenance. `commit(report)` saves a previewed
  dry-run report without searching again. CLI: `python -m cli internet-learner`.
- `core/knowledge_navigator.py` — `science_branches()` exposes the curriculum as
  an ordered tree of **science branch → course → concept** with readable concept
  phrases; `InteractiveLearner` (in `ai/internet_learner.py`) walks it with
  numbered menus, searches at any level, reviews results, then saves or ignores.
  Menu entry (5) opens this interactive mode.
- `core/vision.py` — optional multimodal perception: dependency-free `ImageBuffer`
  (PPM P6), measurable `ImageFeatures`, `HeuristicVisionEncoder`, and a
  `MultimodalAssistant` that grounds an image description in the RAG store. A real
  encoder can implement the `VisionEncoder` protocol without touching the assistant.
- `core/imagegen.py` — optional **text-to-image**, the counterpart to
  `core/vision.py`. Dependency-free: `encode_png` writes a valid PNG with only
  `zlib`+`struct`, and the default `ProceduralImageGenerator` renders a
  deterministic abstract composition from a prompt-derived seed (`ImageRequest` /
  `GeneratedImage`, `ImageGenerator` protocol, `load_image_generator`,
  `image_backend_names` / `image_backend_status`, `image_filename`,
  `default_image_dir`). It is a *renderer, not a model*, and every
  `GeneratedImage` says so (`learned=False`, an honest `description`).
  `load_image_generator("diffusion", ...)` builds the optional learned backend.
  `gui/image_gen.py` adds the Tk-free `ImageGenerationService`
  (`parse_size` reads a trailing `WxH`; `ImageReport`; `for_backend`,
  `backend_status`, `download_model`) and `gui/image_gen_dialog.py` is the
  window's page (＋ menu → "Generate an image from text…", a backend selector,
  and `python -m cli image`).
- `core/imagegen_diffusion.py` — the optional **learned** text-to-image backend:
  a real Diffusers diffusion model, tuned for photorealistic, clean pictures.
  `ImageModelPreset` + `PRESETS` (`fast` sd-turbo / `realistic` *(default)*
  dreamshaper-8-lcm / `detailed` dreamshaper-8) bundle the model, sampler
  settings, and a negative prompt; `resolve_preset` / `preset_names` /
  `preset_summaries` expose them. `DiffusionImageGenerator` takes
  `preset`/`model`/`steps`/`guidance`/`negative_prompt` (explicit values override
  the preset); its runner receives a negative prompt and snaps the size to the
  64px grid, resampling back with a high-quality filter. Weights download through
  the permission/approval gates (`download_model`, `--approve`), cached under
  `data/models` (git-ignored). Everything heavy is lazy: torch/diffusers are
  imported only when generating, so a base install never needs them (`python -m
  pip install -r requirements-image.txt`, wired as the `image` feature in
  `core/optional_deps.py`; the `pip install .[image]` form cannot work from a
  source checkout, since the project is not on PyPI and the checkout has no
  setuptools package discovery). `DiffusionUnavailable` is raised when the extra
  or the weights are missing so the caller can fall back to the procedural
  renderer. `DiffusionPipelineRunner` is the seam a test injects (no torch
  needed). The text-to-image pipeline loads with `safety_checker=None`, like the
  editor below: the default `realistic` preset's model ships a real checker, and
  it blanks a picture it misreads (a stylised prompt is a common false positive)
  to a solid black frame, which is exactly the "black preview" the window would
  otherwise show.
- `core/imagegen_diffusion.py` also carries the optional **learned image
  editor**: `InstructionImageEditor` runs `timbrooks/instruct-pix2pix` (an
  instruction-following diffusion model) over an existing image, so it can make
  a *semantic* change the deterministic pixel operations cannot — an expression
  ("make the person smile"), a pose, or the movement. `ImageEditPreset` +
  `EDIT_PRESETS` (`subtle` / `balanced` *(default)* / `strong`) bundle the two
  guidance scales and a negative prompt (`resolve_edit_preset` /
  `edit_preset_names` / `edit_preset_summaries`); lower `image_guidance` lets the
  model move further from the input. The pipeline loads with `safety_checker=None`
  (the model's own documentation): the checker blanks a picture it misreads
  instead of editing it, which would silently destroy the user's image. Edits run
  at the input size capped to 512px (snapped to the 64px grid, resized back), and
  `ImageEditRunner` is the seam a test injects. Weights download through the same
  permission/approval gates (`download_edit_model`, `--approve`), cached under
  `data/models` (git-ignored).
- `core/imageedit.py` — optional **image editing from text**, the counterpart to
  `core/imagegen.py`: it changes an image the user already has, from a written
  instruction. Dependency-free: a real PNG decoder (all five scanline filters,
  colour types 0/2/3/4/6, bit depths 1/2/4/8/16, non-interlaced) plus binary PPM,
  and a deterministic keyword interpreter (`plan_edits` → ordered `EditOp`s,
  `apply_plan` / `apply_op` over a `Raster`, `Raster.to_png` reusing
  `imagegen.encode_png`). Operations: rotate/flip, resize (bilinear), crop,
  brightness/contrast/saturation, grayscale, invert, sepia, warm/cool, blur
  (separable box), sharpen, threshold. It is a *keyword interpreter, not a learned
  model*: it applies the operations in the order the words appear and returns the
  words it did not understand (`EditPlan.unknown`) rather than guessing. `Raster`
  bridges to `core.vision.ImageBuffer`. `gui/image_edit.py` adds the Tk-free
  `ImageEditService` with two backends — `deterministic` (this keyword engine)
  and `learned` (the InstructPix2Pix editor above) — via `load` → `EditSession`,
  `apply`, `undo` (a snapshot stack, so it works for the non-replayable learned
  edits), `save_copy`, `render_working`, and an `ImageEditReport` that carries the
  `learned` flag and an honest `description`. `gui/image_edit_dialog.py` is the
  window's page (＋ menu → "Edit an image from text…"; upload, an instruction box,
  a backend selector with a model-download button, Apply/Undo/Save a copy, and a
  30%-width preview), plus `python -m cli image edit <file> "<instruction>"
  [--backend learned]` and `python -m cli image edit-model --approve`.
- `gui/image_preview.py` — the shared preview-scaling helper used by both image
  pages (`load_scaled`: Pillow when present for an exact resize, Tk `subsample`
  otherwise).
- `core/knowledge_base.py` — the **bulk knowledge base**: a keyless
  `WikipediaFetcher` (batched MediaWiki API, `Retry-After`-aware), a
  `GutenbergFetcher` (public-domain literary text), and a `WikisourceFetcher`
  (public-domain / CC-BY-SA works), plus `chunk_text` and a sharded JSONL
  `KnowledgeBaseStore`. `build_knowledge_base(store_dir,
  target_mb=...)` walks seed categories **recursively through subcategories**
  (`depth=2`), de-dupes titles, and stores until the byte target, resumably via
  `checkpoint.json`. Several sources can be built into **one** store: the shards
  append (`next_shard_index`), and `source_tag` namespaces the checkpoint's
  finished-category keys so a shared category name never marks another source's
  work done. **Wikisource does not run the TextExtracts extension**, so
  `prop=extracts` returns an empty string there and the old fetcher stored
  nothing; `WikisourceFetcher.extracts` now reads `action=parse` (rendered HTML,
  reduced to plain text by `html_to_text`, a stdlib `HTMLParser` that drops
  `script`/`style` and page chrome) — the universally available path. Lives under
  the data directory (`data/knowledge_base`,
  git-ignored), built on demand — never committed. CLI:
  `python -m cli knowledge build|build-index|stats|search` (`cli/knowledge.py`;
  `--store-dir` is accepted **before or after** the subcommand).
- `core/knowledge_index.py` — a SQLite **FTS5** index (stdlib, no new dependency)
  over the shards, built once with `build-index` (~5 s for 81k chunks). Turns a
  query from a ~35 s streaming scan into milliseconds. `KnowledgeTextIndex` owns
  its `KnowledgeBaseStore` (`read_chunks` fetches only the winning chunks);
  contentless FTS keeps the index ~60 MB without duplicating the text.
- `core/rag.py`'s `BulkCorpusRetriever` serves queries from that index when
  present and streams otherwise (bounded memory either way); wired into
  `RagRetriever(bulk=...)` and `build_default_assistant(bulk=True)`. Voice and
  Jarvis call `bulk_knowledge_available()` and enable it automatically once the
  index exists. It is *reference material only*: never fed to the acceptance
  policy or belief layers.
- `cognition/` — the **autonomous cognitive development system**: a proactive mind
  that runs on the project's *own* graph (never a second graph or database).
  `cognition/records.py` holds the durable records (`Idea`/`IdeaKind`, the
  epistemic ladder, `ThoughtCycle`, `Experience`, `TrainingExample`, `Source`);
  `cognition/engines/` the faculties (curiosity, motivation, ideas, imagination,
  self-criticism, association, questions); `cognition/proactive_mind.py` the
  thought cycle that wires them; `cognition/learning_system.py` the cognitive
  learning system (semantic/episodic memory, facts, skills); `cognition/training.py`
  the staged, rollback-safe trainer and its version gate;
  `cognition/evaluation.py` the ten cognitive indicators; `cognition/storage.py`
  the persistent stores (on `storage.json_store.JsonStore`, no new dependency);
  `gui/cognition.py` + `gui/cognition_dialog.py` the Tk-free service and its
  window; `cli/cognition.py` the headless twin. Three faculties make the mind
  able to **improve itself** (Phase: maximal development), each built on the
  existing machinery and reachable from the service, the CLI, and the window:
  `cognition/metacognition.py` is the **self-model** — `SelfModel` records what
  each strategy produced and how much of it survived criticism and turns that
  into a bounded bias (`PersistentNovelty` remembers what has been thought across
  a restart, so novelty is real rather than per-process; `FocusBuffer` keeps a
  decaying focus; `StagnationDetector` reads a flat, repeating history as
  stagnation but stays quiet when novelty rises or something was promoted;
  `EscalationPolicy` widens the search within ceilings; `MetacognitiveController`
  persists the model and plans each cycle). `cognition/consolidation.py` turns
  experience into knowledge — `Consolidator` extracts content-addressed `Pattern`s
  from repeated experience (a rule needs real support before it is stated, and a
  strong pattern is upgraded into a *learned, unverified* fact), `ReviewSchedule`
  is spaced repetition (a box advances on recall and resets on a miss), and
  `SkillRegistry` measures a skill's proficiency rather than guessing it.
  `cognition/curriculum.py` is the **adaptive curriculum** —
  `AutonomousCurriculum` chooses the next training stage, raises the stage when a
  run is accepted, adjusts the learning rate when a stage plateaus, and stops at
  an explicit effort budget, recording every attempt in `TrainingMemory` (so it is
  inspectable and resumable); `MultiSeedEvaluator` reports honestly when it cannot
  measure. `cognition/development.py` is the held-out **gate**
  (`DEVELOPMENT_JUDGEMENTS` + `development_accuracy`, with negative controls), a
  metric in `evaluation` — so a self-model that stops favouring what pays off, a
  detector that cries wolf, or a consolidator that over-generalises fails the
  build. Wired into `core/cognitive_controller.py` (the controller exposes the
  metacognition status, the consolidator, and the curriculum), the CLI
  (`metacognition`, `plan`, `consolidate`, `patterns`, `review`, `skills`,
  `curriculum`, and `train --autonomous`), and the window's new
  *Metacognition* and *Consolidation & Review* sections. Nothing here loads a
  model or reaches the network on import.
  Two modules make the mind able to **study** rather than merely think:
  `cognition/question_bank.py` builds a deep, deterministic bank of **distinct**
  questions from the project's **own** knowledge -- a template per relation type
  filled from the graph's *own* edges ("What does {a} {relation} {b}?") plus the
  authored question sets the characters are seeded from -- so the mind can ask
  **two hundred** questions in one run and never repeat one across runs; a
  persisted record of what has already been asked (`QuestionLog` under
  `cognition.storage.NAMESPACE_QUESTIONS`) lets `next_questions` hand back the
  next *unasked* batch, and nothing is invented (a graph question names an edge
  the ontology holds, a topic question a topic the corpus states).
  `cognition/study.py` is the **self-study session**: `StudySession.run` asks
  `count` of those questions, reads the grounded assistant's cited answer to each,
  folds a fact and an episode into the cognitive learning system, learns any
  typed relation the answer states through the *same* bounded learner
  (`learn_extracted_relations`), and returns a `StudyResult` whose **benefit
  report** is *measured* -- a `cognition.evaluation.CognitiveReport` before and
  after, counting the relations learned, facts gained, associations and episodes
  gained, and the delta on each of the ten indicators -- never asserted.
  `on_turn` streams each `StudyTurn` as it happens, so a UI shows the questions
  and answers live. Nothing here widens what the mind may believe: an answer is
  the grounded assistant's cited reply (or an honest "no evidence"), and a
  question is never treated as a fact. `core/cognitive_controller.py` exposes
  `question_bank()`, `next_questions()`, and `study()` as thin delegations, and
  the service (`gui/cognition.py`'s `CognitiveService.think`/`study`/
  `last_study_report`/`next_questions`/`question_bank_size`), the CLI
  (`python -m cli cognition study|questions|last-study`), and the window's
  *Self-Study (ask & learn)* section all drive the same session -- no surface
  reimplements it.
- `core/character_memory_view.py` — the **one read-only view over a character's
  memory**, so the three stores a character actually has (its own
  `CharacterLearning` facts and exchanges, its provenance-carrying
  `CharacterLearningStore` records, and the shared learning pipeline) can be
  queried together instead of one at a time. `CharacterMemoryView(key)` resolves
  the owner through `core.learning_isolation` **before** any path, so it honours
  the isolation policy structurally (Natasha's records are private and the main
  model's view can never reach them); `entries()`/`stats()`/`search()`/
  `describe()` read the durable stores, tolerate a corrupt or missing one as an
  empty view rather than crashing, and never write. It is the read side the
  evaluation's *Memory* dimension and the CLI `python -m cli characters memory`
  command both use, so the two can never disagree about how full a character is.
  **Semantic recall and gradual decay are real, not merely measured.** `recall()`
  and `rank_exchanges(question, *, exclude_questions=())` order a character's
  exchanges by **relevance** to a question -- the project's learned
  `core.embeddings` space, with a whole-word lexical fallback -- so a relevant old
  turn can outrank an irrelevant recent one; `CharacterMouth.system_prompt(question=)`
  uses that ranking, so a character recalls what *bears on the question asked* and
  falls back to recency when nothing matches. `fact_decay()`/`prune_faded(floor=,
  apply=)` run the project's own `core.memory_decay.MemoryDecay` curve over each
  fact's **own** stored age (`CharacterRecord.fact_ages`, stamped on `add_fact`,
  backwards-compatible: a fact with no age is never pruned), so an older fact
  genuinely fades below a newer one and forgetting is explicit and recorded
  (`CharacterLearning.forget_fact`), never a silent trim. CLI: `python -m cli
  characters memory <c> --recall "<q>"|--decay [--rate --floor]` and
  `python -m cli characters decay [<c>] [--apply]`.
- `core/character_consistency.py` — the **trait-consistency validator**.
  `check_consistency(config) -> ConsistencyReport` reads a character's editable
  configuration and reports a **contradictory combination before APPLY** -- a high
  formality set against a casual communication style, a "brief" answer length
  against an objective that asks for depth, a warmth dial that fights a stated
  rule -- so the Characters window can warn instead of saving a character that
  argues with itself. `ConsistencyReport` carries every finding with a readable
  reason and is `ok` only when none is raised; the check is pure and
  deterministic, invents nothing, and is surfaced by `python -m cli characters
  consistency`.
- `core/personality_layer.py` — the **deep personality layer for the four
  prompt-only mouths** (Ultron, Vision, Banner, Cloud -- the ones with no other
  dedicated layer: Jarvis has grounding, Natasha the companion package, Hakeem
  the scholar package). `layer_for(key)` returns a `PersonalityLayer` of named
  **registers** (a *tone* -- direct, curious, precise, diagnostic, teaching,
  cautious, and so on, each with an English and Arabic label and its own style
  instruction) and **initiatives** (a way the mouth may *lead* the conversation),
  and `style_block()`/`initiative_block()`/`standing_block()` render them as
  instructions for the standing prompt. The layer is **tone and initiative only**
  -- every block states that in its own text, so it can never be read as widening
  what the mouth may claim -- and it is now **in force**, not merely measured:
  `ai.characters.CharacterMouth.system_prompt` appends the layer's
  `standing_block()` for exactly the four mouths that have one, so the registers
  and initiatives reach the model's system prompt on every answer while the
  mouths with their own layer get no second one. Dependency-free and import-safe.
- `core/character_seeding.py`'s `PETROLEUM_QUESTIONS`/`PROJECT_QUESTIONS` are the
  authored question sets a character is seeded from (the project's own cited
  answers to them become its exchanges), widened to dozens of questions drawn
  from the corpus's own topics so a seeded character's *memory* is measurably
  fuller rather than "ready but unused".
- `core/version.py` is the single source of the version string.
- `core/workplace/` + `gui/workplace.py` + `gui/workplace_dialog.py` +
  `cli/workplace.py` — the **Workplace**: the Egyptian Petroleum Research
  Institute (EPRI) and its Technical Support & Technology Center (TSTC) as a
  professional digital office inside Fayd al-Ruh (the composer's **Workplace**
  pill beside **Code Studio**). It is a **domain module** over the project's own
  systems — **no** parallel document engine, RAG, or model manager. The record
  model (`core/workplace/model.py`) is frozen dataclasses with a stable string id,
  a `created_at`/`updated_at` audit pair, and an `active` **soft-delete** flag, so
  a record is deactivated, never deleted, and history that references it can never
  be orphaned. The store (`core/workplace/database.py`, stdlib `sqlite3` only,
  following `core.memory_db`) is **versioned and migrated** (`core/workplace/schema.py`,
  `SCHEMA_VERSION` + numbered `MIGRATIONS`; a newer database is refused, a v1
  database migrates to v2 with no data loss), **transactional**, **bounded**,
  **corrupt-row tolerant**, and has an integrity-checked **backup/restore**; every
  foreign key is `ON DELETE RESTRICT`. `core/workplace/repository.py` is the typed
  CRUD over it (the "deactivate, never delete" rule in one place). The seed
  (`core/workplace/seed.py`) ships the EPRI record (`official=True`), the TSTC
  centre, and the **ten proposed, configurable divisions** (`proposed=True`, a
  `metadata` source note), plus each division's scope as a first profile item;
  **nothing about the institution is invented** — only publicly documented EPRI
  facts are seeded, and the centre + divisions are a starting point an
  administrator edits. The taxonomy (`core/workplace/taxonomy.py`) is the
  declarative default (8 areas, 52 disciplines). **Phase 3** completes the
  configurable hierarchy: `DivisionDetail` (`division_details`, one row per item
  typed by `kind` — discipline / personnel / standard / capability / procedure /
  equipment / project / report / history / knowledge, so a new kind needs no
  migration) gives every division its technical profile (the brief's §3);
  `TaxonomyNode` (`taxonomy_nodes`) **stores** the taxonomy so an area or a
  sub-discipline is added, renamed, or deactivated without a source change (the
  brief's §4); and `core/workplace/settings.py` persists the interface language
  (`en`/`ar`), the RTL flag, the default institution, and the "show proposed" flag
  through the project's own `JsonStore`. `gui/workplace.py` is the Tk-free
  `WorkplaceService` the window and the CLI both drive (status, hierarchy,
  divisions + add/rename/move/deactivate/activate, `division_profile` +
  `add_division_detail`/`remove_division_detail` + `detail_kind_labels`,
  `taxonomy_tree` + `add_taxonomy_area`/`add_taxonomy_discipline`/`rename_taxonomy_node`/
  `remove_taxonomy_node`, `settings`/`update_settings`, `backup`); the window
  (`gui/workplace_dialog.py`, Tk, imported lazily) is built like every other
  window (the shared `Theme`, `DialogHeader`, `SidebarColumn`, `gui.components.button`,
  and `ThemedDialog`) with a collapsible institutional sidebar; and `cli/workplace.py`
  is the headless twin (`python -m cli workplace status|seed|divisions|hierarchy|
  taxonomy|profile|add-detail|remove-detail|kinds|add-division|rename-division|
  move-division|deactivate-division|activate-division|add-taxonomy-area|
  add-taxonomy-discipline|rename-taxonomy|remove-taxonomy|settings|backup|
  dashboard|entities|add|list|show|update|deactivate|audit`).
  Everything lives under the git-ignored `data/workplace` (`core.paths.workplace_*`).
  **Phase 4** adds the **domain data architecture** (the brief's §12): sixteen
  first-class records in `core/workplace/records.py` (people, qualifications,
  clients, projects, contracts, standards, procedures, inspections, tests,
  `workplace_documents`, reports, correspondence, assignments, findings,
  approvals, knowledge_records) plus the append-only `audit_entries`; every record
  carries the base fields (a stable prefixed `record_id`, the `created_at`/
  `updated_at` pair, the `active` soft-delete flag, a free `metadata` map), and the
  schema is now **version 3** (an additive v2 → v3 migration creates the tables
  with no data loss). Two honesty rules the schema enforces: a document and a
  knowledge record are **registry rows** (path/hash/revision/`supersedes_id`,
  source/reference) -- **never** a second copy of the text, which lives in the
  project's own `core.documents`/`core.knowledge_base`/`core.knowledge_index`. The
  audited `WorkplaceDomain` (`core/workplace/domain.py`) is the typed service: an
  edit is a **new value** (a bumped `updated_at`, the changed fields named on the
  audit row), `deactivate` is the soft delete (a deactivated division's project
  still resolves it), a create validates its foreign keys, and `approve` records a
  **new** approval row per decision. `WorkplaceService.dashboard()` returns a
  `WorkplaceDashboard` whose every figure is a **real count** (active/completed/
  total projects, planned inspections, outstanding findings, reports awaiting
  approval, assignments, documents, personnel, clients, standards, knowledge
  records, divisions), bilingual via `as_rows(language=)`. The window gains the
  domain figures on its dashboard and a **Projects & records** section (list an
  entity, add one, show the audit trail); the CLI gains `dashboard`/`entities`/
  `add`/`list`/`show`/`update`/`deactivate`/`audit`. Later phases add the assistant
  and security, each additive.
  **Phase 5 adds project and personnel management** (the brief's §6 and §8), over
  those same records and with no new table or migration.
  `core/workplace/projects.py`'s `ProjectManager` is the read-only project view:
  `resolve(project_id)` returns a `ProjectSummary` with the client/contractor/
  consultant/division/manager resolved to the records they point at (or `None` --
  never a fabricated name) plus its contracts, inspections, tests, documents,
  reports, correspondence, assignments, findings, approvals, and knowledge
  records; `open_findings`/`reports_awaiting_approval`/`planned_inspections` are
  honest sub-views computed from the project's own rows (an *answered* NCR is
  still open), `counts()` is the one place they are computed, and `approvals`
  resolves to the project's own approvals *plus* those recorded against its
  reports/documents/findings. `rows(status=, division_id=)` is the light listing
  (each `ProjectRow` carries its own real counts), `documents(project_id,
  doc_type=)` the project's own document repository, and `project_by_number` a
  lookup by number. `core/workplace/personnel.py`'s `PersonnelDirectory` is the
  personnel side: `people`/`profile`/`disciplines`, a `CompetencyMatrix`
  (people × qualification titles, with `coverage()`), and an **explainable**
  `select(skills=, qualifications=, ...)` whose score is the share of the required
  items a person's own record carries (role, discipline, and qualification titles),
  ranking by score then name and naming each candidate's matched and missing items.
  Writes (`add_person`/`add_qualification`/`assign`) go through the audited
  `WorkplaceDomain`; a directory built without one is read-only. `WorkplaceService`
  gains `projects`/`personnel` plus `project_rows`/`project_view`/
  `project_documents`/`project_assignments`/`assign_person`/`personnel_people`/
  `person_view`/`competency_matrix`/`select_personnel`; the window gains a
  **Projects & personnel** sidebar section and the CLI gains `projects`/`project`/
  `people`/`person`/`matrix`/`select` (each `--json`). It reuses the project's
  existing document reader and knowledge base -- `WorkplaceDocument`/
  `KnowledgeRecord` stay registry rows -- per the brief's §11. **Phase 6** adds the
  technical library (the brief's §7) and the document registry (§9), again as
  *views* over the same repository. `core/workplace/library.py`'s `TechnicalLibrary`
  reads the `standards` rows: `standards(body=, reference_kind=, query=)`,
  `standard(id)`, `revisions(body=, number=)` (ordered by publication date),
  `current`, and `compare_revisions` (a `RevisionComparison` whose `changes()`
  reports the metadata fields that differ -- the brief's §10 revision comparison).
  `REFERENCE_KINDS` keeps the four kinds apart -- an *official standard*, an
  *internal procedure*, a *project specification*, and *technical guidance* -- and
  `STANDARD_BODIES` names the issuing bodies the brief lists (API, ASME, ASTM, ISO,
  AWS, AMPP/NACE, DNV, EN, IEC, …), each offered even when the library holds nothing
  of it (`bodies()` reports the honest `0`). It stores a standard's **metadata**
  (number, title, edition, revision, date, source, applicability), never its text:
  it does not reproduce a copyrighted standard and never fabricates a requirement.
  `core/workplace/documents.py`'s `DocumentManager` is the **registry** (not a
  store): `register_file` copies a file into the git-ignored
  `data/workplace/documents` content-addressed by its `blake2b` hash, `register_text`
  registers supplied text, `documents`/`document`/`history` list and walk a
  revision chain (`revision` + `supersedes_id`, so a revision is a new row and the
  original is never mutated), `read_text`/`chunks` reuse the project's *existing*
  `core.document_reader.read_document` and `core.knowledge_base.chunk_text`,
  `verify` re-hashes the stored file (an integrity check, not an assumption), and
  `find_by_hash` reports a duplicate. `DOCUMENT_TYPES`/`document_type_label` label
  every document type (English + Arabic). Both views write through the *same*
  audited `WorkplaceDomain`, so a change is recorded in the audit trail.
  `WorkplaceService` exposes `library`/`document_manager` and the `library_*`/
  `standard_*`/`document_*` methods; the window gains a **Technical library** sidebar
  section (the standards list with the four-kind counts, Show the revisions…,
  Compare revisions…, Add a reference…; the document list with Register a file…,
  Read the document, Verify the file, Revision history…); and the CLI gains
  `library`/`library-bodies`/`library-kinds`/`standard-revisions`/`compare-standards`/
  `add-standard`/`documents`/`document`/`document-history`/`verify-document`/
  `document-text`/`register-document` (each `--json`), with two new menu entries.
  `docs/workplace/WORKPLACE_PHASE6_LIBRARY_DOCUMENTS.md` is the report and
  `tests/test_workplace_phase6.py` (29 tests) plus three window tests pin it.
  **Phase 7 adds the Workplace assistant** (the brief's §10) -- a *thin layer* over
  the systems the project already has, never a second RAG or document engine (the
  brief's §11). `core/workplace/assistant.py`'s `build_workplace_documents(repository,
  documents=, clearance=, report=)` turns every Workplace record into one citable
  `core.documents.Document` -- a **view** over a row (institution, units, divisions
  + their profiles, standards, clients, projects, contracts, people +
  qualifications, procedures, inspections, tests, findings, reports,
  correspondence, knowledge records, assignments, and a registered document's own
  text read through the project's own reader) -- so exactly one copy of the facts
  exists. `WorkplaceAssistant` joins those records to the **project's own corpus**
  (`core.documents.build_document_store(extra=...)`, the brief's "controlled reuse
  of shared knowledge") and answers through the project's own `core.rag.RagRetriever`
  + `core.assistant.GroundedAssistant`, so every answer carries its citations, falls
  back to the extractive path with no model, and passes the groundedness gate. It is
  **cumulative** (a project or document added since the last build becomes citable
  on `refresh()`) and **honest**: a record above the caller's `clearance`
  (`DEFAULT_CLEARANCE`) is withheld and counted, a document with no readable text is
  skipped and counted (`CorpusReport`), and every answer carries `DISCLAIMER` -- the
  AI advises, it never *decides* (the brief's §13). `PROFILES` ships the eleven
  selectable assistants (petroleum, welding, coating, civil, electrical, qa-qc,
  surveillance, project-management, tender, contract, research), each a
  `WorkplaceProfile` whose `system_instruction(base)` lays its own instruction over
  the project's (never replacing it); `profile_for` maps an unknown key to the
  default. `WorkplaceService` gains `assistant`/`assistant_profiles`/`ask_workplace`/
  `refresh_assistant`/`assistant_status`; the window gains an **Assistant** sidebar
  section (corpus status, the eleven-profile picker, a question box, *Ask the
  assistant*, *Rebuild the corpus*); and the CLI gains
  `profiles`/`ask`/`corpus`/`assistant-status` (each `--json`), with three new menu
  entries. `docs/workplace/WORKPLACE_PHASE7_ASSISTANT.md` is the report and
  `tests/test_workplace_phase7.py` (19 tests) plus one window test pin it.
  **Phase 8 adds the reporting and proposal workflows** (the brief's §9, §10, §13).
  `core/workplace/reporting.py`'s `ReportingWorkflow` **drafts** a report from the
  records the project already holds (`draft(project_id, kind=, use_assistant=)`):
  the overview, the scope, the applicable standards (the ITP references, the test
  standards, and the division's own standard profile items), the inspections, the
  tests, the findings, the assigned personnel, the reference documents, the
  deliverables, and the contractual basis -- in one of seven kinds
  (`REPORT_KINDS`: technical_report, inspection_report, progress_report,
  management_summary, method_statement, proposal, correspondence). **Nothing is
  invented**: an empty section reports `(nothing on file)`, and with
  `use_assistant=True` each section is filled with the assistant's *cited* answer
  and marked `ai=True` (an assistant failure never breaks a draft -- the section
  keeps its deterministic lines). A report then moves through a closed state
  machine (`REPORT_TRANSITIONS`/`can_transition`), and the key invariant is that it
  reaches `issued` **only through `approved`**: `approve(report_id, approved_by=)`
  refuses a blank approver, records the approval as a **new** `Approval` row through
  the audited domain service, and `issue(...)` is refused until the report is
  approved -- so the §13 rule (an AI recommendation is never an approved
  engineering decision) is **structural**, not a convention. `issue(...)` registers
  the deliverable through the Workplace's **own** `DocumentManager`, so it lives in
  the same registry every other Workplace document lives in (no second store).
  `WorkplaceService` gains `reporting`/`report_kinds`/`report_statuses`/
  `draft_report`/`save_report_draft`/`create_report`/`project_reports`/
  `report_record`/`submit_report`/`reject_report`/`approve_report`/`issue_report`/
  `supersede_report`/`report_approvals`/`project_deliverables`; the window gains a
  **Reports & proposals** sidebar section (a report list and Draft/Show/Submit/
  Approve/Issue); and the CLI gains `report-kinds`/`report-statuses`/
  `draft-report`/`reports`/`report`/`submit-report`/`reject-report`/
  `approve-report`/`issue-report`/`supersede-report`/`report-approvals`/
  `deliverables` (each `--json`), with three new menu entries.
  `docs/workplace/WORKPLACE_PHASE8_REPORTING.md` is the report and
  `tests/test_workplace_phase8.py` (33 tests) plus two window tests pin it.
  **Phase 9 adds the security and governance layer** (the brief's §13):
  `core/workplace/security.py`'s `SecurityManager` over the real repository and
  domain -- a closed permission vocabulary, six roles, a per-user grant that only
  *narrows* a role's ceiling, department/project scope, confidentiality clearance
  with read reports that name what was withheld, read-only approved records, an
  append-only refusal audit, and the rule that the AI can never be an approver
  (`is_ai_actor`); `core/workplace/security_gate.py` is its held-out gate. The
  schema moved to version 4 (`workplace_users`). **Phase 10 adds advanced search
  (§14), the project-listing optimization, and the documentation.**
  `core/workplace/search.py`'s `search_workplace(repository, query, *, kinds, limit,
  min_score)` is **one** search over every Workplace record kind -- a *view* over the
  repository, never a second index (no new table, no migration, the brief's §11
  rule). A `SearchHit` names the fields that matched and carries a coverage `score`
  (the share of the query's content terms a row's own text carries, via
  `core.tokenize`), the strongest match ranks first with a stable tie-break, a blank
  query returns **nothing** (not every row), a kind filter narrows, and the acting
  user's clearance is applied to the hits (with the same default-clearance fallback
  the assistant's corpus filter uses). `ProjectManager.rows()` no longer counts each
  project's findings/reports/documents with a query **per project** (the N+1 removed:
  each supporting table is read once and folded in memory, counts unchanged).
  `WorkplaceService` gains `search`/`searchable_kinds`/`record`; the window gains an
  **Advanced search** sidebar section (a query box, a kind selector, a ranked list,
  *Open the record*); and the CLI gains `search`/`search-kinds` (each `--json`), with
  a menu entry. `core/workplace/phase10_gate.py`'s `workplace_phase10_accuracy`
  (nine judgements with negative controls, run on the real search and repository) is
  a metric in `evaluation`. `docs/workplace/WORKPLACE_PHASE10_SEARCH_DOCS.md` is the
  report and `tests/test_workplace_phase10.py` (19 tests) pins it.
  **Phase 11 adds the cumulative institutional knowledge workflow** -- the user's
  most-emphasised requirement: every completed project, approved report, and
  documented technical experience *adds* to the institution's knowledge, while the
  source and confidentiality of each piece are preserved.
  `core/workplace/knowledge_capture.py`'s `KnowledgeCapture(repository, *,
  domain=, projects=)` turns **finished** work into knowledge records in the
  *existing* `knowledge_records` registry (a *view*, never a second store -- the
  brief's §11 rule; no new table, no migration). It captures a project whose status
  is `completed`/`closed`, a report that is `approved`/`issued`, a document that
  carries an approval or an issue date, a `closed` finding (as a `lesson`), a
  `completed` inspection (as a `best_practice`), and a test that carries a result --
  and **nothing** for work still in progress (a draft report, an open NCR), so a
  half-finished experience is never recorded as knowledge. Every captured record
  carries its **provenance** (`source = "workplace:<kind>"`, `reference = <source
  id>`) and inherits the **source's own confidentiality** (a `restricted` document
  yields a `restricted` knowledge record the assistant's clearance filter still
  withholds), so confidentiality is never widened by capturing. The `(source,
  reference)` pair is the **dedup key**, so a second capture is *skipped*, never
  duplicated (idempotent), and an unknown source id is **refused** rather than
  invented. `candidate`/`candidates`/`capture`/`capture_all`/`capture_project`/
  `knowledge`/`summary`/`describe` are the API; `CaptureReport` reports what a run
  did (`captured`/`skipped`/`refused`/`errors`). `WorkplaceService` gains
  `knowledge_capture`/`knowledge_candidates`/`capture_knowledge`/
  `capture_all_knowledge`/`capture_project_knowledge`/`captured_knowledge`/
  `knowledge_capture_status`/`knowledge_source_kinds`; the window gains a
  **Cumulative knowledge** sidebar section (a status line and four buttons); and the
  CLI gains `knowledge-sources`/`knowledge-candidates`/`knowledge-status`/
  `knowledge`/`capture-knowledge`/`capture-all-knowledge`/`capture-project-knowledge`
  (each `--json`; a refusal exits `4`), with four menu entries.
  `core/workplace/phase11_gate.py`'s `workplace_phase11_accuracy` (twelve judgements
  with negative controls, run on the real capture engine) is a metric in
  `evaluation`. `docs/workplace/WORKPLACE_PHASE11_KNOWLEDGE.md` is the report and
  `tests/test_workplace_phase11.py` (32 tests) plus three window tests pin it.
- `ingest/` — the **local-first ingestion subsystem**: a separate pipeline that
  turns *sources* into the same on-disk knowledge store without ever loading a
  whole dataset into RAM. `ingest.records` holds the contracts (`SourceSpec`,
  `SourceRecord`, `IngestItem`, `IngestionReport`, `Connector`); `ingest.registry`
  resolves a source to a connector by scheme/suffix (files is the path/dir
  fallback; the internet connector is registered only with `allow_web=True`);
  `ingest.connectors.{files,sql,web}` stream TXT/Markdown/CSV/JSON/JSONL and
  digital PDFs (**Stage 2A adds `.pdf`**) and Word `.docx`/`.docm` (**Stage 2B**
  adds Word); a scanned PDF is read by the default auto-OCR path
  (**Stage 3**, `allow_ocr`, via `core.pdf_ocr`), which turns on
  automatically when the optional `[ocr]` extra is installed and can be forced
  (`--ocr`) or refused (`--no-ocr`); read-only
  SQLite/driver DBs, and
  (denied by default, host-allow-listed or explicitly authorized) one HTTP(S)
  page. `ingest.pipeline.IngestionPipeline`
  streams `plan`→`stream_item`, chunk-appends to `core.knowledge_base`
  (`INGESTED_SOURCE="ingested"`), skips unchanged sources via `ingest.dedup`
  (`DedupLedger`, content-addressed `ingest:<blake2b>` chunk ids), captures a
  bad source in `ingest.errors` (never raises a batch), and (optionally) records
  resumable progress in `ingest.jobs`. `ingest.delete` removes a source's chunks
  by an all-or-nothing shard rewrite and drops the stale FTS index. Ledger and
  jobs live under `<store>/ingest/`; auto-excluded from its own walk. It never
  touches training artifacts. Phase-1 interfaces and bookkeeping, all additive
  and stdlib/SQLite-only: `ingest.interfaces` names the explicit contracts
  (`SourceConnector`, `IngestionJob`, `JobStateStore`, all `runtime_checkable`);
  `ingest.source_registry` persists *text-free* source registrations
  (`SourceRegistration`/`SourceRegistry` via `storage.sqlite_store.SqliteStore`,
  with provenance, `trusted`/`enabled` flags, and last-run state);
  `ingest.metadata` stores per-document metadata only (`DocumentMetadata`/
  `DocumentMetadataStore`, hashes/sizes/chunk ids, no text); `ingest.config`
  (`IngestConfig`) resolves tunables as explicit arg → `FAYD_INGEST_<FIELD>` env
  → stored `JsonStore` value → default, and never enables web on its own. File
  imports are normalized before chunking by `core/text_normalize.normalize_text`
  (Unicode NFC + structure only; Arabic diacritics and letter distinctions are
  **preserved** by default). `--fold-arabic` is the opt-in that also unifies
  Arabic letter forms, and `--no-normalize` stores text verbatim. A transient
  local read is retried up to `--retries` times
  (`IngestionPipeline(retries=...)`) with the report counters rolled back so a
  retry never double-counts. A Word `.docx`/`.docm` (Stage 2B) is read through
  `core/docx_extract` and grouped into records along its own structure (a heading
  opens a record). Scanned PDF pages (**Stage 3**) are OCR'd by default when
  the optional `[ocr]` extra is present (`allow_ocr` defaults to automatic;
  `--ocr` forces it on, `--no-ocr` refuses it), through `core.pdf_ocr`: only the
  pages with no
  text layer are sent to OCR (a page with real text is never replaced), the work
  is bounded by `ocr_dpi`/`ocr_batch_size`/`ocr_max_pages`/`ocr_time_budget`
  limits, each record keeps its page number and an `ocr` flag, and a missing
  engine/extra is an actionable error rather than a silent skip. Each ingested
  record also writes text-free
  per-document metadata (source path, filename/extension, content hash, media
  type, chunk ids, ingestion timestamp) through `ingest.metadata`, wired into the
  pipeline/CLI best-effort so a metadata-write failure never loses the ingest.
  `IngestionPipeline(..., on_item=...)` emits one additive `ingest.records.ItemOutcome`
  per source item (filename, status ok/unchanged/failed, chunks, message), which
  the front ends collect for a per-file result. CLI:
  `python -m cli ingest add|list-connectors|
  stats|build-index|search|delete|jobs` (`cli/ingest.py`); the two knowledge
  actions mirror into the GUI sidebar.
- `gui/kb_manager.py` / `gui/kb_manager_dialog.py` / `cli/kb_manager.py` — the
  **Knowledge Base Manager**: the one place that fills **one character's own**
  knowledge corpus (the ``data/characters/<owner>/knowledge_base`` folder
  :mod:`core.character_knowledge` reads), through the *same* ingestion pipeline
  the Import Center uses. The Tk-free service `KnowledgeBaseManagerService`
  (`characters`/`set_character`/`import_files`/`import_folder`/`import_text`/
  `search_web`/`discover_site`/`walk_board`/`import_urls`/`fetch_and_import`/
  `stats`/`describe`/`build_index`) resolves the target through
  `core.character_identity` and `character_knowledge_dir`, so a source always
  lands in the selected character's own corpus and isolation holds structurally;
  the web path runs only through the project's permission **and** human-approval
  gates (denied by default -- `set_web_approval` is the window's single switch),
  and ``WEB_OFF_REASON`` is the honest refusal a caller sees before approval.
  ``walk_board`` is the *site* case: it walks a listing's own pagination pages
  (through :func:`ingest.discovery.fetch_board`) and returns every story link,
  bounded by pages and links and narrowable with ``match`` (``/threads/``); with
  ``descend=True`` it instead walks a **category** *and its sub-forums* (through
  :func:`ingest.discovery.crawl_forum`, bounded by ``max_boards``), because a
  category page holds a few threads and links the boards where the bulk of the
  stories live -- so "all the stories in this category" is one bounded action
  rather than a hand-assembled list of boards. ``ingest.discovery`` gains
  ``is_board``/``board_links``/``crawl_forum`` (a board is exactly
  ``/forums/<slug>.<id>/``; a child is walked, never returned as a story; a
  ``fetch_board`` may be handed the already-read ``first_html`` so a board's own
  page is not read twice). The window (`gui/kb_manager_dialog.py`, Tk, imported
  lazily) is built like
  every other window (the same ``Theme``/``RoundedBox``/``gui.rich_text``/worker
  thread pattern) with a **character selector**, a **file/folder import** block, a
  **governed web** block (search, fetch a page, walk a board with a page count, a
  link filter, and an *Also enter sub-forums* toggle), a **paste** box, and a
  corpus status line; the CLI
  (`python -m cli kb characters|status|add-files|add-folder|paste|search|fetch|
  board|index`, aliases ``kb``/``kb-manager``, ``--json``/``--data-root`` before or
  after the subcommand, ``board --descend --boards N`` for the category walk)
  drives the *same* service, so the window and the CLI share
  one set of characters and one governed web path. Reachable from the sidebar's
  **Knowledge Base Manager** action (`gui.actions`).
- `gui/import_center.py` — the **Knowledge Import Center** engine: the
  user-facing front end over `ingest/`, shared by the window's ＋ control and the
  CLI. `KnowledgeImporter` (`import_files`, `import_folder(recursive=, job_id=)`,
  `retry_failed`, `resume_job`, `list_jobs`, `stats`) drives
  `IngestionPipeline` with an `on_item` collector and returns an `ImportReport`
  (counts + per-file `ImportOutcome`s, `failures`, `summary()`, `as_dict()`).
  `SUPPORTED_SUFFIXES` / `UNSUPPORTED_SUFFIXES` / `picker_filetypes()` are the one
  place the accepted formats are declared. It reuses `core.document_reader` and
  `core.knowledge_base` rather than reimplementing extraction. Reachable headless
  as `python -m cli import-center [interactive]|files|folder|resume|jobs|stats|formats`
  (`cli/import_center.py`); with no subcommand it prompts for a file or folder
  (the menu's item 10 runs `interactive`, so it imports a typed path rather than
  only listing formats). Scanned PDFs are reachable end to end: scanned pages are
  OCR'd automatically when the extra is present, `--ocr` / `--no-ocr` force or
  refuse it, and `--ocr-languages` / `--ocr-dpi` / `--ocr-max-pages` tune it; any
  run that skipped a scanned PDF offers to retry it with OCR on a
  terminal. Mirrored as GUI action `import-center` — which the
  window routes to the dialog below — and opened from the composer's ＋ menu (the
  action's sidebar row is hidden).
- `gui/import_dialog.py` — the Import Center **dialog** (Tk, imported lazily so
  `cli/` never imports Tk): Upload files / Import from a local folder / Import
  jobs, with a background worker thread, per-file results, retry, and a progress
  line. A **Read scanned PDFs (OCR)** checkbox (with a *force low-text pages*
  toggle and a language field) controls the OCR path for both import buttons:
  checked means automatic (scanned pages only), unchecked means never, and the
  force toggle OCRs every low-text page. A **Retry with OCR** button appears
  when a run failed on scanned PDFs. An **Install OCR support…** button appears
  when the OCR packages are missing, running the bundled requirements file so a
  desktop user never has to open a terminal. A **3. Import a SQL database**
  section opens the SQL screen below. `core/document_reader.py` reads
  TXT/Markdown (streamed above 4 MB), CSV/TSV, JSON/JSONL, digital PDF, and DOCX;
  scanned PDFs go through the default auto-OCR path in `core/pdf_ocr.py`, which
  turns itself on when the optional `[ocr]` extra is installed. Every reader
  only parses bytes — no macro or embedded instruction is ever executed.
- `gui/sql_import.py` — the **SQL Database Import** engine (Tk-free): the
  user-facing front end over the resumable SQL ingestion service the CLI's
  `ingest sql-import` command uses. `SqlImportService` (`test_connection`,
  `inspect`, `preview`, `run_import`, `resume_job`, `retry_job`, `job`,
  `list_jobs`, `forget_job`, `stats`) drives `ingest.sql_job.SqlImportRunner`
  unchanged, so the window, the CLI, and the pipeline share one read-only
  connector, one dedup ledger, one durable checkpoint, and one job file under
  `<store>/ingest/jobs-sql`. `DATABASE_TYPES` declares the enabled engines
  (SQLite only, at this stage); `picker_filetypes()` is the one place the suffix
  list lives. A column uncheck becomes the connector's `exclude_columns`, so an
  excluded column is never in the projection, a preview, or the store.
  `redact_secrets` strips a password/token or a credential-bearing URI from every
  message, so no status line or dialog can leak one. `SqlImportJob.options` (in
  `ingest/sql_job.py`) records the connector options, so a resume reproduces the
  original table/column selection instead of a fresh guess.
- `gui/sql_import_dialog.py` — the SQL Database Import **screen** (Tk, imported
  lazily): 1. Database file (choose + read-only connection test + schema list) /
  2. Tables and columns (table multi-select, per-column include/exclude with a
  bounded preview) / 3. Start import (explicit, with a batch-size field) /
  4. Import jobs (durable status, Resume / Retry / Forget). Long imports run on
  a worker thread with readable progress (a determinate bar when a percent is
  measurable) and a **Cancel** button that trips the service's cooperative
  `should_cancel`; every status and result is secret-redacted before display.
  Reachable from the composer's ＋ menu (**Import a SQL database (SQLite)…**) and
  from the Import Center dialog.
- `gui/image_gen_dialog.py` — the **Generate an image from text** screen (Tk,
  imported lazily): a prompt box (a trailing `WxH` sets the size), optional
  width/height/seed fields, **Generate** (worker thread, then a `tk.PhotoImage`
  preview), and **Save a copy…**. It says plainly that this build has no learned
  text-to-image model and the picture is a geometric composition. Reachable from
  the composer's ＋ menu (**Generate an image from text…**), whose sidebar action
  is hidden.
- `gui/image_edit_dialog.py` — the **Edit an image from text** screen (Tk,
  imported lazily): **Choose an image…** (PNG or PPM) loads it, an instruction
  box describes the change, and **Apply** edits the current picture (worker
  thread, then a preview scaled to the 30%-width right column), with **Undo**
  (replays the remaining instructions from the original) and **Save a copy…**. It
  says plainly that this is a deterministic keyword interpreter, not a learned
  model, and reports the operations it understood and the words it did not.
  Reachable from the composer's ＋ menu (**Edit an image from text…**); the
  headless twin is `python -m cli image edit`.
- `cli/ingest.py` — the ingestion CLI, including the **SQLite import** commands
  (`sql-drivers`, `sql-inspect`, `sql-preview`, `sql-import`, `sql-status`,
  `sql-resume`, `sql-cancel`, `sql-jobs`). They are the headless twin of the
  window's SQL screen and drive the *same* `gui.sql_import.SqlImportService`, so
  the CLI and GUI share one read-only connector, one ledger, one checkpoint, and
  one job file — the CLI reimplements no import logic. Options: `--tables` /
  `--exclude-tables` / `--columns` / `--exclude-columns` (exclusion wins),
  `--batch-size` / `--row-group` / `--page` / `--timeout` (validated before the
  source is touched), `--job`, `--schema-change`, `--quiet`, `--json`. A missing
  or unreadable database fails safely (never created or written). Exit codes:
  `0` success, `2` invalid configuration, `3` connection error, `4` incomplete
  (cancelled/interrupted, resumable), `5` unrecoverable failure. A cross-process
  cancel is a marker file (`SqlImportService.request_cancel`) that a running
  import polls, so `sql-cancel` works from a separate invocation.
- `cli/studio.py` — the **Code Studio CLI**, the headless twin of the Studio
  window: `status`/`coder`/`backend`/`models`/`download`/`new`/`list`/`files`/
  `tree`/`read`/`write`/`edit`/`search`/`replace`/`outline`/`notes`/`touch`/
  `mkdir`/`rename`/`cp`/`rm`/`git`/`tasks`/`run`/`ask`/`diff`/`check`/`merge`/
  `discard` (`python -m cli studio …`, wired in `cli/menu.py` as
  `run_code_studio` and in the menu as *Code Studio: edit and merge the project's
  own code*). `new`'s `task` is optional and the workspace is named for you
  (`PR1`, `PR2`, …) unless `--slug` forces a name. It drives the *same*
  `gui.code_studio.CodeStudioService`, so the CLI
  and the window share one set of workspaces, one diff, and one merge gate — the
  CLI reimplements no git or agent logic. `--root` selects the checkout (default:
  the current directory), `--base-branch` the branch workspaces cut from and merge
  into, `--max-steps` how many model turns one `ask` may take, `--check-command`
  the command `check` runs (one shell string, default `python -m pytest -q`), and
  `--json` for machine-readable output — and all of them are accepted **before or
  after** the subcommand. Exit codes: `0` success (a `status`
  report succeeds even when the model is missing — it *states* the next step),
  `2` invalid arguments, `3` the coding model is not available (`coder`, `ask`),
  `4` a workspace/gate refused the operation, `5` an unexpected failure. The full
  description is in the *Code Studio* entry near `core/studio_git.py` below; see
  also `docs/CODE_STUDIO.md`.
- `evaluation/` — regression gate. `evaluation/runner.py` assembles metrics,
  `benchmark.py` declares `MetricSpec`s, `baseline.json` is the reference.
  Update the baseline with `python -m evaluation --update-baseline`.
- `cli/` — portable front end. `menu.py` holds actions + `MENU`; `__main__.py`
  dispatches commands and reconfigures stdout/stderr to UTF-8 (Arabic-safe on
  legacy Windows consoles). `cli/image.py` is the text-to-image command:
  `python -m cli image generate "prompt" [--width/--height/--seed/--output/--json]`
  and `python -m cli image backends`.
- `gui/` — ChatGPT-style desktop window, an alternative *front end* to `cli/`,
  never a replacement. `service.py` reuses the text `chat` session
  (`ai.jarvis.build_session(text_only=True)`) + `ai.chat.ModelSwitcher` and adds
  `list_sessions`/`resume`, `saved_session_summaries` (dated `HistoryItem`s for
  the sidebar), `set_operating_mode`, and `preview_execution` (the confirmation
  gate for a mutating tool); `actions.py` maps the sidebar to `cli.menu.run_*` —
  the **Actions** list mirrors numbered CLI items 6..12 (never repeating the
  window's own controls, which cover items 1..5 — the window, Jarvis, **Ultron**,
  and the two chat modes). A `GuiAction` carries a `hidden` flag: ten entries
  stay in `ACTIONS` (so `action_by_key` and the CLI still resolve them) but are
  `hidden=True`, and `visible_actions()` — what the sidebar actually draws —
  leaves them out. The six *Answer from ...* mouth switches are hidden because
  the header's model selector offers them, and the Import Center, Code Studio,
  Presentation Studio, Doc's Studio, and image generation are hidden because the
  composer's ＋
  menu already opens them. The visible actions are then **grouped into named,
  collapsible sections** — `ActionGroup` and the ordered `ACTION_GROUPS`
  (*Assistant*, *Knowledge & Web*, *Companion*, *Speech Models*, *Training &
  Learning*, *System*), read by `grouped_visible_actions()`, which places every
  visible action in exactly one section and appends any action no group names to
  the last section so a newly added action can never vanish; this is what turns
  the sidebar from one flat, repetitive column into a short grouped menu.
  `options.py` has the argument parser
  (`--mode ai|jarvics`, and the three mouth starts `--mind` / `--ultron` /
  default);
  `app.py` is the Tkinter window (imported lazily, so `cli/` never imports Tk).
  Reachable as `python -m cli gui` and `python -m gui`.
- `gui/sidebar.py` — the shared **collapsible sidebar** every window builds on.
  `SidebarSection(parent, key=, title=, icon=, theme=, typography=, open=,
  on_toggle=)` draws a full-width clickable header (an icon, a title, and a
  `▾`/`▸` chevron) over a body frame the caller fills. The body is created
  **once** and only packed/unpacked by `toggle()`/`set_open()`, so a widget inside
  it (a voice list, a Cloud picker) keeps its state across a collapse instead of
  being rebuilt; `on_toggle(key, is_open)` is called on every change so the caller
  can persist the choice, and the header carries a real hover tint like every
  other control. `SidebarColumn(parent, theme=, typography=, width=, scope=,
  state_root=, grid=)` is the **whole left column** for a dialog: it owns the
  scrolling canvas, the **always-visible** scrollbar (so a column is never a dead
  end on a short window), the wheel bindings, and the section bookkeeping, and
  `add(key, title, icon=, open=)` returns the section body to fill. Its open/closed
  state persists per `scope` (`load_section_states`/`save_section_states` under the
  `gui`/`sidebar_sections:<scope>` record, best-effort and corruption-tolerant), so
  a user's layout survives a restart; a **programmatic** `set_open` deliberately
  does not persist, so showing a panel the program asked for never rewrites the
  layout the user arranged. Every dialog except the main window builds its left
  column from it (`gui/voice_studio_dialog.py`, `gui/code_studio_dialog.py`,
  `gui/docs_dialog.py`, `gui/presentation_dialog.py`,
  `gui/presentation_finalize_dialog.py`, `gui/presentation_course_dialog.py`,
  `gui/scene3d_dialog.py`, `gui/model_chat_dialog.py`), so each reads like a
  graphics program's tool panel -- a short stack of foldable groups rather than one
  long flat list -- and none re-implements the canvas or the scrollbar. Tk-free of
  `gui.app` (it takes duck-typed theme tokens), so the window builds on it without
  a circular import.
- `gui/modes.py` — the interface's one operating mode, **`FAYD_MODEL_MODE` =
  "Fayd Al-Ruh Model"**. The old two-mode split (*AI Mode* vs *Jarvics Mode*) is
  gone: `MODES` holds a single `ModeSpec` (`key="ai"`, `allows_tools=False`), so
  the window has one mode and no sandboxed tool ever runs. `AnswerOnlyRouter` is
  its brain: it subclasses the real `NaturalLanguageRouter` and always decides
  *answer*, so a command-shaped sentence can never run a tool. The chosen key
  persists through `JsonStore` (`load_mode_key`/`save_mode_key`), and
  `resolve_mode` accepts a key or a label and falls back to the one mode for
  anything unknown -- including the retired `"jarvics"` key -- so a stale saved
  preference never stops the window opening. `HistoryItem`/`group_by_date`/
  `search_items` feed the sidebar's dated, searchable history. Tk-free, so it is
  testable headless.
- `gui/markdown.py` — a dependency-free block/segment renderer for the
  transcript: headings, lists, block quotes, fenced code (with a light token
  highlighter), tables, horizontal rules, and inline bold/code, returned as
  `StyledLine`/`Segment`s the window paints with Tk text tags. No Markdown library
  is added.
- `gui/typography.py` — the one **type scale**, the sibling of `Theme`'s colour
  tokens. Tk has no stylesheet, so every `font=(family, size)` and every
  `spacing1`/`spacing3` used to be a literal copied into `gui/app.py` and each
  dialog — which is how two windows drift apart. This module is the single
  source of truth: `UI_FONT_STACK`/`MONO_FONT_STACK` (OpenHands' own stacks, and
  `pick_family` takes the first the platform actually has, else Tk's
  `TkDefaultFont`/`TkFixedFont`); `SCALE`, keyed by *role* (`body` = `text-sm`
  `leading-6` like `chat-message.tsx`, `heading1`..`heading4` from
  `markdown/headings.tsx`, `chatInput`, `code`, `table`, `hero`…), each a
  `TypeStep(size_px, leading_px)`; `to_points` converts a web pixel size to the
  integer points Tk demands using the root's own `tk scaling` (so a high-DPI
  display is not shrunk to a hair); `Typography.font`/`mono` return the Tk font
  tuple (weight by role, `slant="italic"` supported) and `block_metrics`
  computes the `spacing1`/`spacing2`/`spacing3` that emulate the web
  line-height and a block's `mt-*`/`mb-*`/`py-*` gap, because a Text *tag* has no
  `-linespacing`. `resolve`/`for_root` build one for a display and fall back to
  the 96-dpi reference with no display, so it is testable headless. Tk's weight
  is only normal/bold, so OpenHands' `font-medium` headings are drawn bold; size
  and line-height match the web exactly. A **user profile** may override any of
  it: `Typography` carries `size_scale`, `line_spacing`, `bold_body`/`italic_body`,
  `alignment`, and `space_before`/`space_after`, and `with_overrides(profile)`
  folds a :mod:`gui.typography_settings` profile onto the scale (an empty field
  means "keep the project's own", so an untouched profile is exactly the shipped
  look); `resolve(..., overrides=)` is the one place a window builds its scale,
  `justify()` normalises the alignment to what Tk can draw, and
  `block_metrics_full` adds the paragraph space to the web rhythm. The body
  size is derived from the *unrounded* body points, so asking for 16 pt really
  gives 16 (14 px at 1.333 scaling is 10.5 points, and rounding that first would
  turn a request of 16 into 17).
- `gui/typography_settings.py` — the **Word-like font and paragraph settings**,
  tkinter-free so a profile can be built, validated, and tested with no display.
  A `TypographyProfile` (family, mono family, size in points, bold, italic, and a
  `ParagraphStyle` of alignment / line spacing / space before / space after) is
  saved per **scope** through `JsonStore` (`gui`/`typography`); `SCOPES` names the
  three -- `SCOPE_WINDOWS` (every dialog and the sidebar), `SCOPE_LISTS` (the list
  boxes inside the dialogs), and `SCOPE_CHAT` (the conversation bubbles and the
  message box) -- and `SCOPE_CONTROLS`/`scope_shows` declare which controls each
  one can really honour (a ``Listbox`` draws a font but has no paragraph
  controls, so the *Window lists* block shows only the font ones rather than a
  control that would do nothing). Every setter returns a new, validated profile
  (`with_family`/`with_size`/`with_bold`/`with_italic`/`with_paragraph`/`reset`),
  a hand-edited value is clamped (`MIN`/`MAX_SIZE_PT`, `MIN`/`MAX_LINE_SPACING`,
  `MAX_SPACE_PX`), a malformed or unreadable store reads as the project's own
  rather than crashing a window, and `describe()` is the status line. The
  presets are Word's own (`FONT_SIZES`, `LINE_SPACINGS`, `SPACE_STEPS`,
  `ALIGNMENTS` -- Tk draws left/center/right but has no full justification, and
  `ALIGNMENT_NOTE`/`LISTS_NOTE` say so). `available_families` is the only
  display-aware helper.
- `gui/rich_text.py` — the shared Markdown **painter**. `insert_markdown(widget,
  text, theme=, typography=)` creates the tags (`configure_markdown_tags`:
  paragraph/heading1/heading2/heading3/bullet/quote/code/table/rule/bold/
  inline_code, each with the `gui.typography` size and the line/paragraph
  spacing) and paints every `StyledLine`, including the inline bold/inline-code
  spans and the code token colours. `body_spacing`/`apply_body_spacing` give the
  widget itself the body rhythm, so the *blank* line between two Markdown
  paragraphs has height (it belongs to no block tag). The paragraph tags carry
  the scope's own alignment and space, and `apply_alignment` gives a widget that
  holds *plain* text (a user bubble, which is inserted without the Markdown
  blocks) the same alignment through the `ALIGN_TAG` over its whole content --
  Tk's ``Text`` has no ``-justify`` *widget* option, only a tag has one.
  `gui/app.py` and `gui/code_studio_dialog.py` both call it, so every window draws
  Markdown with the one scale and the one palette; the painting logic used to be
  duplicated in both.
- `gui/chat_composer.py` — the shared **chat composer**, the sibling of
  `gui/rich_text.py` for the *input* side: one wide, generously rounded dark card
  every chat-style screen builds instead of growing its own panel, so the window
  and the dialogs can no longer drift apart. `ChatComposer(parent, theme=,
  typography=, placeholder=, on_submit=, with_attach=, with_status=, variable=,
  min_lines=, max_lines=)` lays out a borderless multiline `tk.Text` across the
  top and a single toolbar row beneath it: the bottom-left holds the ＋ attach
  control (only when the screen really has attachments) and whatever
  `add_mode_selector(...)` pills the caller supplies, the bottom-right holds a
  subtle non-interactive status dot, an optional `add_mic(...)` control, any
  `add_tool(widget)` action the caller built, and the circular Send disc.
  `text`/`set_text`/`clear`, `set_submit`, `set_send_enabled`, `set_status_dot`,
  `set_mic_recording`, `focus`, `set_tooltip`. Every toolbar control (＋, the mode
  pills, the mic, and the Send disc) carries a real hover state -- Tk's
  ``activebackground`` only paints while the button is held, so the tint is bound
  on ``<Enter>``/``<Leave>`` and restored to the control's own resting colour on
  leave; the disc lightens a shade derived from the theme's primary (``_blend``),
  and a disabled disc deliberately does not lighten. The message area's focus
  treatment is the caret and the I-beam cursor, not a recoloured border: the
  project keeps the composer's hairline the neutral stroke on purpose
  (``test_window_composer_has_no_gold_focus_outline``). The placeholder is an overlay
  *label*, never text inside the entry, so `text()` is always the user's own
  words and the existing handlers can keep reading `entry.get(...)`. The input
  grows with the message and then scrolls inside itself at `max_lines`, so the
  surrounding layout never jumps. Send is greyed for an empty or whitespace-only
  box and while the caller's own gate is closed. `ModeSelector` is the compact
  pill (icon + label + chevron) with a real menu of the caller's own options, so
  it never invents a mode. The panel is **presentation only** -- it never decides
  what a message means -- and it **releases what a destroyed window must not keep
  alive**: the caller's bound submit handler, its `StringVar` (held weakly), and
  that variable's trace are dropped on `<Destroy>`. Keeping them would leave the
  dead window in a reference cycle only the cyclic collector could break, and
  that can run on a worker thread, where a Tcl call deadlocks -- which is exactly
  how the Presentation Studio's export hung. `gui/app.py`, `gui/presentation_dialog.py`,
  `gui/presentation_finalize_dialog.py`, `gui/code_studio_dialog.py`,
  `gui/docs_dialog.py`, `gui/image_gen_dialog.py`, and `gui/image_edit_dialog.py`
  all build on it, each
  keeping its own attributes (`_entry`, `_question`, `_request_var`, …) pointed at
  the panel's widgets so every existing handler and test is untouched.
  `with_model_bar=True` (the main window) adds the optional **model-switch row**
  **below** the card, on the page background -- reached through `model_bar()`: a
  `ModelButtonBar` of `ModelButton` chips, one per answering
  mouth. A chip is a Canvas-painted rounded rectangle (`_rounded_points`, the same
  shape `RoundedBox` uses) carrying the model's name and what it is for; a click
  runs the caller's command, `set_active(key)` paints the live choice with the
  primary accent and leaves the others plain, and a destroyed chip clears its own
  `command` for the same cycle/deadlock reason the panel's submit handler is
  dropped. The bar (and each chip) takes the surface it is drawn on through `bg=`,
  so a row *outside* the card paints the page `base` and its rounded shape is
  never a lighter box on a lighter panel. The row **wraps** onto as many lines as
  the card's width needs (Tk has
  no flow layout): `_columns_for` measures the *column* widths `grid` will share,
  not each row's own sum, because measuring rows independently under-counts a
  layout whose first column holds a wide chip and whose later rows do not -- which
  is how a row can still overflow after it has been "wrapped". A compact window
  therefore wraps rather than cutting a model off the end of the row, because a
  chip the user cannot reach is a model the user cannot pick.
- `gui/themes.py` — the **appearance catalogue**, tkinter-free so it can be
  inspected and tested with no display. A `Theme` is one complete palette named
  after OpenHands' semantic tokens; **eight** ship — the two OpenHands
  appearances (`DARK_THEME`/`LIGHT_THEME`) plus `MIDNIGHT_THEME`, `NORD_THEME`,
  `SOLARIZED_THEME`, `SEPIA_THEME`, `OCEAN_THEME`, and `HIGH_CONTRAST_THEME` —
  and `THEMES`/`theme_names`/`theme_summaries`/`find_theme`/`default_theme` are
  the one catalogue every surface reads. `validate_theme` reports a palette with
  a missing token (which would leave a widget painted with a stale colour) and
  `contrast_ratio` is a WCAG contrast check, so the module's own tests prove each
  theme is complete and legible (body text ≥ 4.5:1 on the base, and a button's
  label on its accent fill). `load_theme_name`/`save_theme_name` persist the
  choice under `gui`/`appearance` and fall back to *dark* on a missing or broken
  store, so the window always opens. `gui/app.py` re-exports the whole set, so
  every existing caller and test keeps importing `Theme`/`DARK_THEME`/`THEMES`
  from there unchanged.
- `gui/dialog_base.py` — **live re-theming for the dialogs**. The main window
  can be rebuilt for a new palette in one call, but the fifteen dialogs build
  their widgets once in `__init__`, so before this a theme chosen while a Studio
  was open left that window in the old colours until it was closed and reopened.
  `ThemedDialog` is the mixin that closes it: a dialog calls `_themed_build()`
  instead of `self._build()` and moves its post-build work into `_after_build`
  (run after every build, so it must be idempotent — a refresh, never a state
  change). `retheme(theme)` rebuilds the window in place: it records the messages
  a dialog shows by wrapping `_add_message`, snapshots each *plain* row's live
  text (a Markdown row is replayed from its source, because reading a rendered
  `Text` back would lose the headings and lists), destroys the window's children,
  rebuilds, and replays only the messages the user's own actions added — the
  window's own opening content is redrawn by the build itself. `retype(overrides,
  list_overrides)` is the sibling for a font/paragraph change: it re-resolves
  `_type` (and the `_list_type` a dialog with list boxes also keeps) and rebuilds
  the same way, so a dialog the user has open picks up the new settings without
  being closed. The service, the
  selected item, and the composer's text live on the instance and survive. It
  imports no `gui.app`, so a dialog builds on it without a circular import.
- `gui/app.py` — a professional desktop front end styled after the **OpenHands
  chat UI**: the same cool-grey token scale (base `cool-grey-950`, surface
  `cool-grey-925`, raised `cool-grey-900`), the gold primary accent, and
  HeroUI's small/large radii, with the `Theme` dataclass and its eight palettes
  re-exported from `gui.themes` and mapped back to OpenHands' semantic names
  (`surface`, `foreground`, `text_dim`, `border_subtle`, `interactive_hover`
  …). The theme choice has its **own sidebar section** (`Themes`, `_themes_panel`,
  built/refreshed by `_build_themes_panel`/`_theme_row` with a colour swatch and
  a dot on the theme in force, and opened programmatically by `_toggle_themes`);
  `_apply_theme(name)` persists the choice, rebuilds the main window, and calls
  `_retheme_dialogs`, which walks every dialog this window holds open
  (`_open_dialogs` covers the named single-window dialogs plus the two per-mouth
  mappings) and calls each one's `retheme`, best-effort, so one switch restyles
  every window at once. `_toggle_theme` (the header's ☾/☀ control) still toggles
  dark ⇄ light through `_apply_theme`. Directly **below** *Themes* sits the
  **Fonts & paragraphs** section (key `fonts`, `_fonts_panel`, `_toggle_fonts`),
  which builds one Word-like block per scope from `gui.typography_settings` --
  the font family (the families this machine really has, via `available_families`),
  the size, the Bold/Italic toggles, the paragraph alignment, the line spacing,
  and the space before/after, plus a Reset for that scope -- and every control
  writes the scope's own profile and re-applies at once
  (`_set_font_family`/`_set_font_size`/`_toggle_font_style`/`_set_alignment`/
  `_set_line_spacing`/`_set_space`/`_reset_scope`, all through `_update_profile`,
  which persists, rebuilds the three scales, and re-types every open dialog when
  the change touches *windows* or *lists*). The chat scope drives `_chat_type`,
  used by the bubbles and the composer, so a chat-only change never touches the
  windows scale. `_build_open_sections` fills a section
  that is open at build time (so a restored-open or rebuilt-open *Reading Voice*,
  *Themes*, *Fonts & paragraphs*, or *Settings* section is never blank). `RoundedBox` paints a
  rounded-rectangle surface (Tk has no corner radius)
  and hosts real widgets, used for the rounded composer card and the right-side
  user bubbles. The transcript reads as a centred column (`_COLUMN_MAX`, with
  `_column_pad` recentring it on resize): user messages are small rounded
  bubbles on the right, assistant/note messages are full-width rows, and an
  assistant row carries a gold avatar. A palette that switches between a
  **dark** and a **light** theme (the Appearance control toggles it, the choice
  is saved through `JsonStore` and reloaded on the next launch, and the whole
  window is rebuilt for the new palette with the transcript preserved), a
  collapsible sidebar drawn as a short list of **collapsible sections** rather
  than one flat column (brand + version, a filled **New chat** button, a search
  box, then *Chats* grouped by date, *Reading Voice*, ***Themes***, one section
  per answering-assistant action group, and *Settings* with the **Cloud
  provider**/**Model** dropdowns; the appearance switch is no longer inside
  Settings -- the *Themes* section is its one home; the sandbox-tools
  list and the answering-mouth radios are deliberately *not* in the sidebar --
  the header's model selector is the one visible mouth switch). The *Themes*
  section is (re)built every time it is opened, so the theme in force is always
  the one marked; a row is a colour swatch, the name, and a one-line
  description, and a click restyles every open window (the main window rebuilt,
  each dialog re-themed in place). The *Reading
  Voice* list is built the moment the section is **opened** -- including by a
  plain header click, not only by the programmatic entry point -- so it never
  opens empty, and it shows every voice the machine really has, grouped under the
  source each came from (the OS's installed voices, VoiceTut-TTS, Piper, Qwen3-TTS,
  and the synthetic catalog), with an honest note for any source that contributed
  none; choosing one applies it at once and persists the key. The *Settings*
  section likewise builds its contents on first open (a header click or the
  programmatic entry point). `_build_open_sections` fills any of the three that
  is open when the window is built, so a rebuilt-open section is never blank. The sidebar sits behind a
  scrollbar that
  appears only when the content overflows, a title bar showing the project's one
  model by name (the header's top-left control is a plain **button** naming
  *Fayd Al-Ruh Model*; pressing it returns the conversation to that model from any
  other character) plus the **model selector** (`MOUTH_CHOICES`: *Jarvis (Internal
  Sources + Web)* / *Ultron (general local model)* / *Vision (petroleum local
  model)* / *Banner (presentation local model)* / *Cloud (remote model)* /
  *Natasha (companion: memory, tone)* / *Hakeem (scholar of religion and history)*,
  matched to the mouth keys `ai.chat` uses -- the project's own trained model is
  the default mouth the header button returns to, so it is *not* a selector entry)
  and the three **title-bar controls** (minimize /
  maximize / close, the same trio every dialog carries, through
  `gui.window_controls`), and a centred hero/empty state that
  gives way to the first message (and returns when the transcript is cleared).
  The bar is the `Theme.titlebar` dark-grey band, like every other window's.
  On a narrow (mobile-sized) window the sidebar becomes a drawer that
  `_toggle_sidebar` shows or hides and that is restored when the window widens.
  Assistant answers are rendered as **Markdown** through `gui/markdown.py`
  (`_insert_rich`/`_insert_styled_line`/`_inline_tags`). The input is the shared
  `gui/chat_composer.ChatComposer` (the window's attributes `_entry`/`_send`/
  `_attach_button`/`_mic_button` point at its widgets), and its bottom-left
  toolbar carries the two mode pills -- *Code Studio* (opens the one real code
  surface) and the Chat pill, fed by `MOUTH_CHOICES` so it lists the answering
  characters the app really has (and shows the mouth in force). A **＋** button beside
  the input attaches a Word (`.docx`/`.docm`) or text file: the file's text is
  indexed into the source assistant's store and previewed in the transcript, a
  removable chip tracks it, and detaching (the chip's ✕, or a new chat) removes
  it from the store. Each message body is a read-only `tk.Text`, so answers and
  live training output can be selected and copied — per-message Copy button,
  Ctrl+C copies the selection, Ctrl+A selects all, Delete clears, right-click
  offers copy / copy-conversation / select-all / clear; Ctrl+N new chat, Ctrl+S
  save. A small animated "Thinking…" indicator shows while an answer is pending.
  Live training output is queued and rendered at a bounded rate (coalesced into
  one widget update every ~0.15 s, fully drained before the result), so a fast
  training loop never freezes the window. The composer's **＋** menu also opens
  the **Code Studio**, the **Presentation Studio**, **Doc's Studio**, and the
  image pages (below).
  The composer's card is followed by the **model-switch row** (below the card,
  outside it), one chip per answering mouth in the order asked for --
  **Jarvis (Sources)**, **Ultron (General)**, **Vision (Petroleum)**,
  **Banner (Instructor)**, **Natasha (Personality)**, **Hakeem (Religion)**,
  **Cloud (Network)** (`MODEL_BUTTONS`) -- built through
  `ChatComposer.model_bar()`. Each chip opens that model's **own dedicated chat
  window** (`_open_model_chat`) -- with its logo, its exclusive reading voice, and
  its language model -- so a user can talk to Ultron in one window and Hakeem in
  another without the two transcripts sharing a conversation; one window per mouth
  is kept and reused, so a second click raises the open one. The header's selector
  still switches *this* conversation's mouth through `_switch_mouth`, so both
  remain available, and `_sync_model_buttons` accents the live mouth (and
  re-accents it when a switch is refused, so the row always shows what is really
  answering). A chip whose model is missing still opens its window, which reports
  the real next step and lets the user choose or download a model. The
  row wraps on a narrow window rather than clipping a model out of reach, and the
  header selector still lists *every* mouth (including the small trained model),
  so nothing became unreachable.
  The same row's **trailing group** carries one chip per **speech engine**
  (`VOICE_ENGINE_BUTTONS`) -- *Installed Voices*, *VoiceTut-TTS*, *Piper*, and
  *Qwen3-TTS* -- pinned to the far right, ordered right to left, with a gap
  (`ModelButtonBar.GROUP_GAP`) so they never touch the model buttons. Each opens
  that engine's own **studio window** (`_open_voice_studio`, one per engine kept
  and reused), where a document is loaded and read aloud with a voice and a mood
  exclusive to that engine; `model_bar()` exposes the two groups separately
  (`model_keys()`/`engine_keys()`), and `_cells` puts a real spacer cell before the
  trailing chips so the gap survives the wrap.
  The window also **reads text aloud**: every message footer carries a
  "🔊 Read aloud" control (`_speak_label`/`_speak_text`), and the sidebar holds the
  one reading-voice menu: the **Reading Voice** collapsible section (the only place
  a voice is chosen -- the Settings section no longer repeats it). It is built the
  moment the section is opened, by a plain header click or by the programmatic
  `_toggle_voices` entry point, so it never opens empty, and it calls the one
  `_build_voice_sections`. Each voice sits
  under the **source** it came from -- *Installed Voices*, *VoiceTut-TTS*, *Piper*,
  *Qwen3-TTS*, and the synthetic catalog (`ChatService.voice_sections` →
  `core.voices.voice_sections`) -- with the catalog grouped under
  Men/Women/Boys/Girls; a source that contributed no voice is replaced by one
  honest note and its real next step (`ChatService.voice_source_notes`, built from
  `model_speech_status`/`piper_speech_status`/`qwen_tts_voice_status`), an opt-in
  **auto-speak** check, and a "Test the reading voice" button. Choosing a `model:`
  voice is what routes a reading to that local engine. The chosen
  voice and the auto-speak flag persist through `JsonStore`
  (`load_reading_voice`/`save_reading_voice`, `load_auto_speak`/`save_auto_speak`,
  the same `gui`/`appearance` namespace as the theme; a `system:` or `model:` key is
  kept as-is), the window and the service
  agree from the first message (`ChatService.set_voice`), and Markdown is stripped
  (`_strip_markdown`) so the engine speaks words, not `**`/backticks. Reading runs
  on the worker thread and reports honestly: a missing engine says to install
  espeak-ng, and a silent render is named as such rather than shown as success.
- **UI restructuring (Phases 0-8).** A professional UI/UX pass over the whole
  window layer, **additive and de-duplicating**: no window, mode, or backend
  function was removed. Its audit and reports live in `docs/ui/` —
  `UI_INVENTORY.md`, `UI_FUNCTIONAL_REGISTRY.md`, `UI_DUPLICATION_AUDIT.md`,
  `UI_GAPS_AND_MISSING_FEATURES.md`, `UI_RESTRUCTURING_PLAN.md`,
  `UI_NAVIGATION.md`, `UI_COVERAGE_MATRIX.md`, `UI_BASELINE.md`,
  `UI_REGRESSION_REPORT.md`, `UI_RESTRUCTURING_REPORT.md`. The one **shared
  component library** is `gui/components.py` (`Button`/`button`, `Section`,
  `DialogHeader`, `HeroHeader`, `StatusLine`, `EmptyState`, `LoadingState`,
  `SearchInput`, `SettingsRow`, `SettingsSection`, `Notification`/
  `NotificationCenter`, `WorkerPump`, `FormValidator`, `DataTable`), with the
  design tokens in `gui/design.py`; a guard (`tests/test_ui_components_guard.py`)
  reads the real `gui/` source with `ast` and fails if a dialog grows back its own
  `_button`/`_section`. `gui/dashboard.py` is the Home dashboard (what is
  answering, the session, recent chats, the knowledge figure, the machine's own
  figures, quick actions) — read from the existing services, never fabricated.
  `gui/settings_hub.py` is the registry of every **global** setting with its one
  authoritative `reader`/`writer`/`store` (theme, typography, reading voice and
  auto-speak, reading direction, the internet switch, the cloud provider/model);
  a setting that is genuinely **context-dependent** (per-mouth voice/model,
  per-character model, per-agent permissions, per-task limits) stays distinct and
  is named in `CONTEXTUAL_SETTINGS`, so centralizing never merges a global
  default with a scoped override. `gui/agents.py`/`gui/agents_dialog.py` surface
  `core.agents` (the seven personalities as independent agents) read-only plus
  routing; `gui/maintenance.py`/`gui/maintenance_dialog.py` (with the headless
  twin `cli/maintenance.py`) add backup/restore, diagnostics, the keyboard-shortcut
  catalogue, and a read-only memory/knowledge view over
  `core.character_memory_view`/`core.knowledge_index`; `gui/notifications.py`
  records background outcomes. `gui/layout_direction.py` (new, Tk-free) is the one
  **LTR/RTL** preference — it moves the navigation column
  (`side_for`), supplies the default paragraph alignment
  (`default_alignment` → `Typography.with_overrides(..., fallback_alignment=)`, so
  an explicit Fonts & paragraphs choice still wins), and detects the dominant
  script of mixed text; it persists through `JsonStore` under `gui`/`appearance`
  and is read once in `FaydGUI.__init__`. `gui/window_controls.py` gained the
  **Escape-to-close** binding (dialogs only — the main window is a `Tk` root, so
  Escape there is left to the window's own shortcuts) and Windows work-area
  detection via `SystemParametersInfoW`. `gui/app.py` remembers the main window's
  **size** (`load_window_geometry`/`save_window_geometry`) and restores it on
  launch. Every deliberate swallow in the GUI now goes through
  `core.best_effort.best_effort` (window geometry, sidebar sections, saved chats,
  global settings, machine figures, the work-area probes, the installed-font
  listing, a per-mouth model activation, stopping a reading on close), so what was
  dropped is recorded rather than lost. `docs/ui/UI_RESTRUCTURING_REPORT.md` and
  `UI_REGRESSION_REPORT.md` are the final reports: the full suite is **7333
  passed / 16 skipped** (baseline 7168), `ruff` clean, `mypy` clean (1086 files),
  `evaluation` PASS with `overall` unchanged at **0.9909**.

- `core/model_manager.py` — the **Model Manager**, the one central place that
  discovers, registers, inspects, checks, loads, tests, and unloads the project's
  language models, and reports what a download *would* be. It is a **view** over
  the facts that already exist, never a second source of truth: the shipped
  catalog comes from `core.language_models.all_language_models()`, the user's own
  records from `core.model_registry.ModelRegistry` (a `JsonStore` document under
  the data folder), the files are inspected by `core.model_files`, the inference
  settings by `core.model_settings`, and the runtimes by
  `core.model_runtime`'s adapters. `ModelManager(root, *, registry, log,
  adapter_factory, catalog)` exposes two test seams (`adapter_factory` and
  `catalog`) so the whole subsystem is exercised with no runtime and no weights.
  `list_models`/`ready_models`/`get`/`compatibility`/`adapter`/`status`/
  `discover`/`import_custom_models`/`load`/`unload`/`test`/`inference` are the
  operations; every one reports honestly (a state of `ready` /
  `not-downloaded` / `missing` / `damaged` / `unknown`, a `CompatibilityReport`
  with its reasons, an `OperationResult`). **It never fetches weights itself** --
  that stays with the engines behind their own permission and human-approval
  gates -- and it never touches the training pipeline.
  **Task-based model selection** is the manager's answer to "which model should
  answer this?" (`TASKS` maps a task -- `chat`, `code`, `presentation`,
  `petroleum`, `companion`, `religion` -- to the catalog engine(s) that suit it);
  `models_for_task(task)` returns the ready models, the task's own engine first
  and every other ready model after, so a task with a dedicated engine still
  falls back to whatever else can answer, and `select_for_task(task)` returns the
  single best or `None` (the honest "nothing here can answer this"). An unknown
  task yields nothing rather than raising. Surfaced by
  `gui/model_manager.ModelManagerService` (`task_names`/`models_for_task`/
  `select_for_task`), the window's sidebar *Tasks* block (which names the model
  in force per task), and `python -m cli models select [TASK]`.
- `core/model_registry.py` / `core/model_runtime.py` / `core/model_settings.py` /
  `core/model_files.py` / `core/model_log.py` — the Model Manager's five support
  modules: the durable **registry** (`ModelRegistry`, `ModelRecord`,
  `ModelNotFoundError`, `RegistryError`, `ConfirmationRequired`; a `JsonStore`
  document, `SOURCE_LOCAL`/`SOURCE_CATALOG`/`SOURCE_TRAINED`), the **runtime
  adapters** (`RuntimeAdapter` protocol, `RuntimeCapabilities`/`RuntimeStatus`/
  `LoadResult`/`InferenceResult`, `RuntimeUnavailable`/`UnsupportedCapability`,
  and the `RUNTIME_LLAMA_CPP`/`RUNTIME_OLLAMA`/`RUNTIME_INPROCESS_TRAINED`/
  `RUNTIME_CLOUD` names), the **inference settings** (`ModelSettings` with the
  project defaults -- temperature 0.7, top-p 0.95, context 4096, max tokens 512),
  the **file inspection** (`inspect_model_file`/`ModelFileError`, reading a
  GGUF's own header for architecture/context/parameter count and never executing
  it), and the **operations log** (`ModelLog`, `ModelEvent`, bounded and
  append-only). Each is dependency-light and Tk-free.
- `gui/model_manager.py` / `gui/model_manager_dialog.py` / `cli/models.py` — the
  Model Manager's three **surfaces**, all driving the *same* core API so they can
  never disagree: the Tk-free `ModelManagerService` (`ManagerSnapshot`/`ModelRow`/
  `ModelDetail`/`OperationReport`, `run_in_background` for the worker thread), the
  window (opened from the sidebar's *Model Manager* entry,
  `gui/app.py:_open_model_manager`), and the CLI
  (`python -m cli models list|status|runtimes|discover|register|import-custom|
  show|inspect|check|load|unload|test|settings|update|remove|select|log`, wired in
  `cli/__main__.py` as `models`/`model-manager`). Exit codes: `0` success, `2`
  invalid arguments, `3` the model is unknown or not usable, `4` a gate refused
  the operation, `5` an unexpected failure.
- **Model Manager phases 4-7** extend that subsystem without a second source of
  truth or a second download path. `core/model_sources.py` is the **trusted
  source registry** (`LocalFolderSource` for files already here, `UrlSource` for
  one direct HTTPS URL, `HuggingFaceSource` for the hub) behind a narrow
  `ModelSource` protocol (`available`/`search`/`resolve`/`describe`), each
  returning `ModelOffer`s that keep **what the source claims** (`claim`) apart
  from a **user-pinned digest** (`expected_digest`), so a self-reported hash is
  never mistaken for a verified one; a `default_sources`/`source_for` pair is the
  one place the set is declared. `core/model_download.py` is the **download
  engine** (`DownloadReport`, `resumable_files`, `parse_pinned_digests`): it
  resumes from the bytes already on disk, writes to a `.part` file and **never
  promotes a partial to the real name** (a torn download is not a model), needs
  an explicit `approved=True` (the permission + human-approval gate every other
  external action uses), and verifies any pinned digest before the rename.
  `core/model_resources.py` reads the machine's **own** figures (memory, disk,
  CPU count, and what the system reports about GPUs) with each reading's
  provenance (`READING_MEASURED`/`READING_OS_ESTIMATE`/`READING_UNKNOWN`), and
  `core/model_preflight.py` turns them into a `PreflightReport`/`MemoryEstimate`
  -- an **estimate with a low/high band and its unknowns named**, never a
  guaranteed measurement -- plus `can_load`/`errors`/`warnings`/`recommendations`
  and an `ok` alias. `core/model_process.py` is the **process registry**: only
  pids *this program started* are recorded and only they are ever signalled, so a
  managed `llama.cpp` server can be listed and stopped safely.
  `core/model_selection.py` (phase 6) is **task profiles and explainable
  selection**: `TASK_CAPABILITIES`/`TASK_CONTEXT_PREFERENCE` describe what a task
  needs, `task_profile` reads it, `rank_for_task` scores each model on named
  factors (capability, engine, fit, health, preference, task-match) so a choice is
  *explained* rather than asserted, and `plan_fallback` builds a **bounded**
  ladder of models to try for a task (and says honestly when there is none).
  `core/trained_artifacts.py` (phase 7) is the **read-only trained-artifact
  bridge**: it reads the `.npz` checkpoint's own header (`ast` + `struct`,
  dependency-free) and the release manifest to describe the project's own trained
  model -- architecture, parameter count, evaluations -- and registers it as an
  **ordinary** `ModelRecord`, so it reaches the registry, the ranking, and the
  window with no second source of truth; it **never trains, evaluates, or writes**
  a checkpoint. `core/model_manager.py` gains `sources`/`search_offers`/`download`/
  `resumable_downloads`/`resources`/`memory_estimate`/`preflight`/`processes`/
  `rank_for_task`/`fallback_plan`/`task_profile`/`trained_artifacts`/
  `trained_model`/`register_trained` as thin delegations, so the manager stays the
  one entry point. Both surfaces gained the same reach: `gui/model_manager.py`'s
  `ModelManagerService` delegates every one of them, the window's sidebar gained
  **Downloads** (source status, *Search the sources…*, *Download the chosen
  model…*, *Resume a partial download*), **Resources** (*Check the chosen model*,
  *Stop model processes*), and **Trained models** (*Register the trained
  checkpoint*) sections -- all reusing the existing `SidebarColumn`, `_button`,
  and worker-thread/queue pattern, and a cancelled download trips the engine's own
  cancel flag -- and `cli/models.py` gained `rank`/`fallback`/`sources`/
  `search-offers`/`download`/`downloads`/`resources`/`preflight`/`processes`/
  `stop-processes`/`trained`/`trained-register`, mirrored as menu entries.
  `tests/test_model_manager_phases.py` pins the service and CLI reach, and
  `tests/test_model_manager_window.py` pins the three new window sections.
- `core/language_models.py` — the **one language-model catalog** the whole
  program reads. Before it, each mouth knew only its *own* models
  (`core.ultron.CATALOG`, `core.vision_model.CATALOG`, `core.banner`/
  `core.presentation_model`, `companion.model`, `core.cloud_model`, the trained
  checkpoint), so no surface could offer "all the project's models" and no two
  could agree on a default. `all_language_models()` unifies them: a
  `LanguageModel` carries `key`, `title`, `engine`, `summary`, `available`,
  `detail`, `path`, `provider`, plus `engines` (every mouth the model belongs to),
  `catalog_key`, `folders`, `filename`, `identity` (its repo/filename),
  `download` (the real fetch command), and `custom` (a model the user added
  themselves, see `core/custom_models.py`). Entries are **de-duplicated by
  identity**,
  so the *same* weights reachable from two engines (`qwen3-4b` is Banner's,
  Natasha's, and Hakeem's) are one model listing all three, never three entries
  pointing at one file. `models_for_choice(mouth)` is what a dedicated mouth
  window offers: every GGUF model the project has for an in-process mouth (they
  share the one runtime, so any downloaded file can answer in any of them, the
  mouth's own default listed first, the user's own `custom:` entries included),
  and only its own models for a cloud or the
  retrieval mouth. `can_download(model)` says whether the chosen model has a
  fetch (a catalog model does; a `custom:` one does not) and
  `download_model(mouth, key, approved=, progress=)` is the one dispatcher that
  runs it through the **owning engine's** own approval gate.
  `find_language_model`/`resolve_choice`,
  `default_language_model_key`, `ready_language_model_key`/`ready_language_model`
  (the mouth's own default when installed, else any model it can really run -- a
  general model in the shared folder, say -- so a surface never reports "no model"
  for a mouth that can answer, and the evaluation's training dimension reads this
  rather than the default alone), `describe_language_models`, and the mouth
  constants (`MOUTH_SOURCES`/`ULTRON`/`VISION`/`BANNER`/`NATASHA`/`HAKEEM`/
  `CLOUD`/`MODEL`, `MOUTHS`, `GGUF_MOUTHS`, `ENGINE_LABELS`) round it out.
  **Honest by construction**: availability is a real file check (`available` is
  true only when the GGUF is on disk), `detail` always names the real next step
  when it is not, an unknown mouth or key returns nothing rather than raising, and
  nothing here loads a model or imports Tk.
- `core/custom_models.py` — the **hand-added language models**: a small `JsonStore`
  registry of GGUF files the user pointed a per-model window at, so a model the
  project does not ship can still answer. `CustomModel` (key `custom:<slug>`,
  title, `path`), `add_model(path, title=)` (validates a real `.gguf` file, keeps
  the file **in place** -- a multi-gigabyte GGUF is referenced, never copied --
  and refuses a missing/non-GGUF path with a `ValueError` rather than storing it),
  `remove_model`/`list_models`/`find_model`, and `is_custom_key`. A file the user
  later moves is reported unavailable, because the real path is checked on every
  read; a corrupt registry reads as empty so a window always opens. Dependency-free
  and Tk-free; `core/language_models` merges these entries into its catalog.
- `core/mouth_profile.py` — the per-mouth **saved settings**: the character's
  `name`, its `logo`, the reading `voice` exclusive to it, and the language
  `model` it answers with, one `MouthProfile` per mouth persisted through
  `JsonStore` under the `mouths` namespace. `load_profile`/`save_profile`,
  `set_name`/`set_voice`/`set_model`, `save_logo`/`clear_logo`/`logo_filename`
  (a chosen picture is copied into `data/characters`, named `<mouth>.<ext>`, the
  old copy removed, an unsupported extension refused with a clear message), and
  `resolve_voice`/`resolve_model` (a saved voice or model that has left the
  catalog falls back to the default rather than leaving the menu broken). A
  corrupt or unreadable profile yields the default, so a window always opens; a
  copy or save failure is recorded through `core.best_effort.best_effort` rather
  than swallowed. `core/paths.characters_dir()` is the git-ignored
  `data/characters` folder it uses. Dependency-free and Tk-free.
- `ai/mouths.py` — the one place that turns `(mouth, model key) -> a ready
  assistant`. `build_mouth` resolves the chosen catalog entry to its exact GGUF
  file (or its cloud provider + model name) and hands *that* to the mouth's own
  loader, so a model picked from another engine's catalog still reaches the right
  file; `model_choice`/`describe_mouth_model` expose the resolution.
  `MODEL_MOUTHS` names the model-backed mouths; a retrieval-only mouth has no
  model and `build_mouth` refuses it honestly. An unknown key means "the mouth's
  own default", never a wrong file, so a stale saved choice cannot break a mouth.
- `gui/model_chat.py` — the per-mouth chat **service** (Tk-free), the engine
  behind `gui/model_chat_dialog.py`. `ModelChatService(mouth, *, service=,
  data_root=, reader=)` wraps a `ChatService` (its own session) and the mouth's
  saved profile, and keeps a `TextReader` of its own so the **reading voice is
  exclusive** to that mouth -- choosing one here never changes the main window's.
  It exposes the identity (`name`/`set_name`, `logo_path`/`set_logo`/
  `clear_logo`), the voice (`voice_key`/`set_voice`/`voice_sections`/
  `voice_label`/`read_aloud`), the model (`model_choices`/`model_key`/
  `set_model`/`model_ready`/`model_status`/`add_model`/`remove_model`/
  `can_remove`/`can_download`/`download_command`/`download_model`), the mouth's
  activation (`active`/`activation_status`, applied on open so this window's
  session really answers with this mouth), the conversation
  (`ask`/`new_conversation`/`save`/`session`), and the microphone
  (`microphone_available`/`start_recording`/`stop_recording`/`transcribe`).
  `MOUTH_BLURBS` gives each mouth an honest one-line description. `service` may
  be injected, so the whole workflow is exercised headless with no display, no
  model, and no microphone.
- `gui/model_chat_dialog.py` — the **dedicated chat window** one answering mouth
  opens from the composer's model row. Built the way every other window is (the
  same `Theme` tokens, `RoundedBox`, `gui.rich_text` Markdown, the shared
  `gui.chat_composer.ChatComposer`, and the three `gui.window_controls` title-bar
  buttons), it has a **left sidebar** holding, top to bottom, (1) the character's
  **logo** -- clickable to upload another picture, with a *Reset to the default
  badge* action and an editable **name** -- (2) the **reading voice** as an
  exclusive radio list grouped by the source each voice came from, and (3) the
  **language model** as a list of every model the mouth can run, the saved choice
  pre-selected and each entry labelled with its real availability, beside three
  controls: *Add a language model…* (a GGUF file picker that adds and activates the
  chosen file at once), *Download the chosen model* (live only when the chosen
  model has something to fetch, run on the worker thread with approval), and
  *Forget this model* (live only for a `custom:` entry the user added). The centre is
  the transcript and the composer, which carries an optional **microphone**
  (`add_mic`) exactly like the main chat. Every message's footer carries the same
  **Copy** and **Read aloud / Stop** controls the main window draws (through
  `gui.message_footer.MessageFooter`), so a per-mouth window reads a message aloud
  in its own exclusive voice and a second click stops it
  (`ModelChatService.start_reading`/`stop_reading`, chunked by
  `core.reading.split_for_speech` so the reading ends at the next sentence
  boundary and the sound stops at once). The window opens at 90% of its original
  height (`DEFAULT_HEIGHT`, capped to the work area so the composer stays
  reachable on a small screen) and both the sidebar and the conversation carry a
  **scrollbar that is always visible** rather than one that appears only on
  overflow, so neither column is ever a dead end; the title bar's maximize fills
  the work area. Long work runs on a worker thread whose
  result is handed back through a queue the UI thread drains (Tk is not
  thread-safe). Every control reports the real next step when its engine or model
  is absent rather than pretending. `gui/app.py` opens one per mouth from the
  composer's model row (`_open_model_chat`, reusing an already-open window), and
  `ChatService.set_mouth_model`/`mouth_model` keep the choice in force for the
  mouth that is answering.
- `cli/model_chat.py` — the headless twin of that window: `python -m cli
  model-chat mouths|models|profile|set-model|add-model|remove-model|
  download-model|set-voice|set-name|set-logo|
  clear-logo|ask` (aliases `model-chat` and `mouths`). `add-model <mouth> <file>`
  adds a GGUF file and makes it active, `remove-model` forgets a `custom:` entry,
  and `download-model <mouth> <key> --approve` fetches a catalog model through its
  owning engine's own approval gate. It drives the *same*
  `gui.model_chat.ModelChatService`, so the CLI and the window share one saved
  profile per mouth -- one name, one logo, one reading voice, and one language
  model -- and no logic is reimplemented. Exit codes: `0` success, `2` invalid
  arguments, `3` the model is not available, `4` the profile or logo could not be
  read or written, `5` an unexpected failure.
- `core/voice_moods.py` — the **emotional states** a reading voice can be put into,
  and the *prosody* that produces them. `Mood` names a well-known state (happy,
  sad, excited, rapturous, in love, angry, calm, tender, serious, surprised,
  fearful, hopeful, nostalgic, proud, playful, whisper, storytelling, formal,
  empathetic, and the neutral reading) with an English and Arabic label, an honest
  description, and a `Prosody`; `Prosody` is the engine-neutral shape of that
  state (`pitch_delta`, `speed_scale`, `range_delta`, `gap_delta`, `energy`, and
  an `instruct` style line), each field a *delta* or *multiplier* from the chosen
  voice's own settings, so a mood layers onto whatever timbre the user picked
  rather than replacing it. The numbers are bounded (`MIN_*`/`MAX_*`) so no single
  setting can turn speech into noise, and `Prosody.neutral` says when a state
  leaves the voice untouched. `mood_keys`/`default_mood`/`find_mood`/`resolve_mood`
  (a saved key that left the catalog falls back to neutral rather than raising)/
  `mood_summaries`, and `apply_mood(voice, mood)` folds the numeric part onto a
  catalog `Voice` (clamped to the catalog's own limits) while leaving a named
  `SystemVoice`/`ModelVoice` alone (its engine picks it by name and takes the
  prosody directly). `ENGINE_MOOD_SUPPORT`/`support_note(engine)` is the one place
  the honest per-engine truth is written down -- a formant engine takes pitch,
  speed, melody, and pauses; Piper takes pace and expressiveness; Qwen3-TTS takes
  the style instruction; the VoiceTut cloning engine takes little and says so.
  Dependency-free and import-safe.
- `core/voice_studio_profile.py` — **per-engine** speech-studio persistence: the
  chosen voice, the mood, the name, and the logo of each of the four engine
  studios, each kept separate from the others. `STUDIO_SOURCES`/`source_names`/
  `studio_title` name the four (`Installed Voices (Arabic + English)`,
  `VoiceTut-TTS (Local Arabic)`, `Piper (Arabic + English)`, `Qwen3-TTS (English)`)
  with the titles the user asked for; `VoiceStudioProfile` is the frozen record
  (`with_name`/`with_voice`/`with_mood`/`with_logo`, `logo_path`, `to_primitive`),
  stored one per engine through `storage.json_store.JsonStore` under the
  `voice_studios` namespace. `load_profile`/`save_profile` (a save is
  `best_effort`, so a read-only data folder never crashes a window, but the
  failure is recorded), `set_name`/`set_voice`/`set_mood`, and the logo helpers
  (`save_logo` copies the picture into the git-ignored `data/characters` as
  `voice-<source>.<ext>`, so it can never collide with a per-mouth logo, and
  removes any replaced one; `clear_logo`). `resolve_voice`/`resolve_mood` fall a
  saved choice that is no longer offered back to the first available voice / the
  neutral mood, so a stale file can never make a studio unusable. Nothing here
  loads a model, imports Tk, or touches the cognitive core.
- `gui/voice_studio.py` — the speech-engine studio **service** (Tk-free), the
  engine behind `gui/voice_studio_dialog.py`, the sibling of
  `gui.model_chat.ModelChatService` for the *engines* rather than the mouths.
  `VoiceStudioService(source, *, reader=, data_root=)` wraps one engine's saved
  profile and a `TextReader` of its own, so the **reading voice is exclusive** to
  that studio. Identity (`title`/`name`/`set_name`/`logo_path`/`set_logo`/
  `clear_logo`), voices (`voices`/`voice_groups`/`catalog_voices`/`voice_keys`/
  `voice_key`/`set_voice`/`voice_label`, drawn from **only** what that engine
  really reports here -- the synthetic catalog is offered by the *Installed
  Voices* studio alone), moods (`moods`/`mood_key`/`set_mood` -- applied at once
  and persisted -- `mood_label`/`mood_support_note`), reading
  (`reading_available`/`reading_status`/`load_document`/`document_text`/
  `read_aloud`/`save_speech`/`close_document`, a long document split into
  paragraph-sized chunks), and the microphone (`microphone_available`/`asr_status`/
  `start_recording`/`stop_recording`/`transcribe`). `reader` may be injected, so
  the whole workflow is exercised headless with no display, no model, and no
  audio hardware.
- `gui/voice_studio_dialog.py` — the **studio window** one speech engine opens
  from the composer's trailing row. Built the way every other window is (the same
  `Theme` tokens, `RoundedBox`, `gui.rich_text` Markdown, the shared
  `gui.chat_composer.ChatComposer`, the three `gui.window_controls` title-bar
  buttons, and a worker-thread/queue the UI thread drains), its **left sidebar**
  holds, top to bottom, exactly what the user asked for: (1) the engine's **logo
  and name** (the logo is clickable to upload another picture, with a *Reset to
  the default badge* action, and the name is editable in place), (2) the **reading
  voice** as an exclusive list drawn only from that engine's own voices, and (3)
  the **mood** as a menu of the readable state names, applied the moment it is
  chosen. Below them the studio holds a **document** (*Open a document…* loads it
  through the project's own reader, the text appears in the transcript, and
  **Read aloud** plays it), and the composer carries an optional **microphone**
  (`add_mic`). `gui/app.py` opens one per engine from the composer's trailing row
  (`_open_voice_studio`, reusing an already-open window).
- `cli/voice_studio.py` — the headless twin of that window: `python -m cli
  voice-studio list|status|voices|moods|voice|mood|logo|name|say` (aliases
  `voice-studio`, `voice-studios`, `speech-studio`). It drives the *same*
  `gui.voice_studio.VoiceStudioService`, so the CLI and the window share one voice
  choice, one mood, and one document reader, and no workflow logic is
  reimplemented. Exit codes: `0` success, `2` invalid arguments, `3` the engine is
  not available, `4` the document or the choice was refused, `5` an unexpected
  failure.
- `core/coder_model.py` — the coding-model client, the one place the code model
  is named. `DEFAULT_CODER_MODEL = "qwen2.5-coder:7b"` (a local **Ollama** model),
  `CoderMessage` (a validated chat turn), the `CoderClient` protocol
  (`list_models`/`chat`), and `OllamaCoderClient` — a thin, dependency-free
  `urllib` client for Ollama's `/api/tags` and `/api/chat` (**no `requests`**),
  so the base install pulls nothing new. `CoderUnavailable` is raised when the
  server is unreachable or the model is missing, and `coder_status` reports the
  truth as a `CoderStatus` (`available`, `server_reachable`, `installed`,
  `models`, and the real next step in `hint`): a missing server and a missing
  *model* are distinguished, and `_model_present` accepts Ollama's implicit
  `:latest` tag but never claims a different size of the same family is present.
  `PULL_HINT` is the one string every surface shows for the next step.
- `core/code_studio.py` — the **Code Studio** engine: change the project's *own*
  code safely. `CodeStudio(root, workspaces_dir=..., base_branch="main")` makes a
  **`git worktree`** per change under `data/studio/workspaces/<slug>` on its own
  `studio/<slug>` branch cut from `main`, so the running checkout is never edited
  and a half-finished change cannot break the program. The worktree folder
  belongs to the checkout being edited: the project's own checkout uses the
  bundled, git-ignored `data/studio/workspaces`, and any other root keeps its
  worktrees under its own `data/` (a shared folder would register another
  repository's worktree in this one's state). A workspace is **named
  automatically, in order** — `PR1`, `PR2`, … — so the user never invents one:
  `create(task, slug=None)` calls `_next_slug`, whose monotonic counter lives
  under a reserved `__next_serial__` state key (never a workspace, so every
  reader skips it via `_workspaces_only`) and only ever moves forward (a
  discarded number is never reused); an explicit `slug` is still honoured. A
  `Workspace` (slug,
  branch, path, base revision, task, check state) is persisted in a small state
  file, and `create`/`get`/`list_workspaces`/`remove` manage its life cycle.
  `list_workspaces` orders newest first with `_newest_first` (the timestamp, then
  the auto serial, then the slug — so same-second workspaces still sort
  honestly).
  `read_file`/`write_file`/`list_files`/`changed_files`/`diff`/`commit` work
  inside it; every path goes through a **deny-by-default confinement** check
  (`../escape.py`, an absolute path, and a path that climbs out all raise) plus a
  text-extension allow-list and a size cap, so the model cannot escape the folder
  or drop a binary into the project. `run_checks` runs the project's own test
  command *inside the workspace* and records the verdict; `can_merge` is the gate
  — it refuses while the checks have not passed, when the workspace is empty, when
  `main` has moved on (so a merge can never overwrite newer work), when the
  checkout is on another branch, and with uncommitted changes — and `merge`
  fast-forwards `main` to the workspace's commit. `_git` runs git
  non-interactively and supplies a commit identity **only for its own commits**
  (`_noninteractive_env(identity=True)`), so a machine with no global git identity
  still works. `StudioError` is the one failure type.
- `core/code_agent.py` — the coding agent: drives a `CoderClient` over a workspace
  through a strict JSON action protocol (`list_files`, `find_files`, `search`,
  `read_file`, `write_file`, `edit_file`, `diff`, `done`), validating `path`/
  `content`/`old`/`new`/`query` per action and returning an `AgentTrace` (one
  `AgentStep` per turn, the writes, the summary, and the reason it stopped).
  `search` greps the workspace and `find_files` matches a glob, so the model can
  locate code before it changes it, and `edit_file` replaces an exact `old`
  snippet with `new` — a targeted edit that cannot silently rewrite a whole file
  the way a stale `write_file` payload can (a duplicate write of identical content
  is reported, not re-written, so it never shows up twice in the diff). `diff`
  lets the agent review its own work before calling `done`. It tolerates a fenced
  reply and surrounding prose, pushes back on a bad reply rather than dying,
  truncates a large read (`read_chars`), stops at `max_steps`, and reports an
  unreachable model honestly. `run(..., on_step=...)` calls the callback with each
  `AgentStep` as it happens, so the window and the CLI can show the work live
  instead of only when the run ends. A refused write is a *failed step in the
  trace*, never a crash — the confinement in `core/code_studio.py` is what actually
  holds, and the agent only surfaces it.
- `gui/code_studio.py` — the Code Studio **service** (Tk-free): `CodeStudioService`
  wraps the engine, the coder client, and the check command, and returns plain
  reports (`create_workspace`, `list_files`, `read_file`, `save_file`,
  `changed_files`, `diff`, `run_checks`, `can_merge`, `merge`, `remove_workspace`,
  `run_agent`, `state`, `status`) and, for the universal Studio, the whole
  developer's day: `git_status`/`git_log`/`git_branches`/`git_remotes`/
  `git_stash_list`/`git_conflicts`/`git_show`/`git_blame`, `stage`/`unstage`/
  `commit`/`discard_changes`/`stash`/`stash_pop`, `create_branch`/`switch_branch`,
  `apply_patch`/`export_patch`, `remote_action` (fetch/pull/push, gated),
  `file_tree`/`create_file`/`create_directory`/`rename_file`/`copy_file`/
  `delete_file`, `replace_across` (preview by default), `outline`/`scan_notes`,
  `project_profile`/`command_catalog`/`run_command`/`cancel_command`, and
  `available_models`/`download_model`/`local_model_file`. Every one returns a
  plain `StudioReport` (or the engine's own dataclass), so the window and the CLI
  render the same result. `create_workspace(task="", slug=None)` needs no
  name and may open the workspace before the first request. `run_change(slug,
  task, on_step=…, on_checks=…)` is **one whole chat turn**: it runs the agent
  (streaming each step through `on_step`), then — when the model actually changed
  something — calls `on_checks` and runs the project's checks, returning a
  `ChangeResult` whose `ready_to_apply` (a real change *and* passing checks) is the
  honest gate the window turns into the user's approval. It is the one engine the
  window and the CLI
  share, so both see one set of workspaces, one diff, and one merge gate. The
  coder client is built lazily, so constructing the service never reaches Ollama.
  `status` is derived from the **backend** it resolves once, so the in-process
  model is offered first and a machine with no Ollama is never told to start a
  server it never needed (`test_service_status_offers_the_in_process_model_first`);
  the Ollama wording appears only when Ollama is the runtime that can answer.
- `core/studio_git.py` — the Studio's **git engine**: a dependency-free wrapper
  over the project's own `git` (`GitEngine`, `GitResult`, `StatusEntry`,
  `CommitInfo`, `BranchInfo`, `RemoteInfo`, `StashEntry`, `ConflictReport`,
  `PatchResult`, `GitError`). It reads status/log/branches/remotes/tags/stash/
  diff/show/blame/config, and writes staging, commit/amend, restore, stash,
  branch create/switch/delete, patch apply (with `--check`), revert, and
  fetch/pull/push — the three network actions are only ever explicit calls. It is
  non-interactive, strips embedded credentials from every message, and supplies a
  commit identity **only for its own commits**, so a machine with no global git
  identity still works.
- `core/studio_files.py` — the Studio's **file engine**: `FileEngine` over the
  workspace's confined tree (`TreeEntry`/`iter_tree`, `create_file`,
  `create_directory`, `rename`, `copy`, `delete`, `delete_directory`,
  `replace_across` (a **literal**, preview-by-default, bounded project-wide
  replace), `outline` (Python `ast` symbols, else a generic scan, reporting a
  syntax error honestly), `scan_notes` (TODO/FIXME/BUG/XXX/HACK), `file_summary`).
  Every path goes through the engine's deny-by-default confinement, the text
  allow-list, and the size cap.
- `core/studio_tasks.py` — the Studio's **task catalog**: `detect_project` reads a
  checkout's markers into a `ProjectProfile` (python/node/rust/go/unknown),
  `catalog_for` builds the runnable `CommandSpec`s per kind (plus the project's own
  check command), `find_spec`/`custom_spec` resolve one, and `CommandRunner` runs
  it with streamed output, a timeout, and cooperative cancellation (the whole
  process group is terminated, never a stray child left behind). A command is
  always an **argv**, never a shell, so metacharacters are inert; a missing
  program is an honest `returncode 127` result, not an exception.
- `gui/code_studio_dialog.py` — the Code Studio **window** (Tk, imported lazily):
  built the way the chat window is built, so the Studio reads as part of the
  program rather than a separate tool — a slim header, a left **`SidebarColumn`**
  of collapsible groups, one per part of a developer's day (**Workspaces**,
  **Explorer**, **Editor**, **Find & replace**, **Source control**, **Tasks**,
  **Notes**, **Review and apply**), each drawn with the shared `SidebarSection`
  (so the column scrolls and each group folds), and a centred conversation column
  with the rounded composer card pinned to the bottom (`_COLUMN_MAX`/
  `_column_pad`, the same theme tokens and `RoundedBox`). Opening the window
  **opens the first workspace for you** (`_ensure_workspace`, named `PR1`), so the
  composer is ready to use and there is no name field; after an apply or a discard
  it opens the next one silently, and the sidebar hint says the names are assigned
  in order. The explorer shows the workspace file tree and creates/renames/copies/
  deletes files and folders; the editor opens and saves a file, outlines it,
  blames it, and discards its changes; find & replace previews then applies a
  project-wide literal replace; source control lists status, stages, commits,
  shows history/branches/remotes, creates a branch, stashes and pops, reports
  conflicts, exports a patch, and runs fetch/pull/push only after a confirmation;
  the tasks menu runs the project's own commands (or a custom one) with the output
  streamed into its own transcript row and a **Stop** control; notes scans the
  tree. The model's step trace and the diff/check output are transcript
  messages like a chat reply, not separate tabs: `_set_trace` adds a "Coding
  model" row and `_set_review` a "Diff and checks" row, both monospaced, through
  the same `_add_message`/`_fit_height` path the chat window uses. *Send* now
  reads as a chat turn: `_add_message("user", request)` echoes the request as
  the user's own bubble (and clears the composer), then `_run_background` passes
  `on_step=self._on_agent_step`, and `_drain_steps` appends each `AgentStep`'s
  `live_lines()` into a live "Coding model" bubble as the run proceeds — the same
  first-by-first detail the OpenHands chat shows — before the final `_set_trace`
  supersedes it. The run drives `run_change`, so the checks follow the model in
  the same turn, and `_offer_apply` then asks for the user's approval (it enables
  **Apply to the project** and posts a "Ready to apply" note only when
  `ready_to_apply`; a failing or empty run says why and applies nothing). The file
  editor is a slide-in panel above the composer
  (`_show_editor`/`_hide_editor`). Long
  work runs on a worker thread whose result is handed back through a **queue the
  UI thread drains** (`_schedule_pump`), because calling Tk's `after` from a
  worker thread races with the main loop; Apply stays disabled until the gate
  allows it, and a message the user just needs to read (a save, a model run, an
  automatic workspace open) is kept rather than overwritten by the gate hint
  (`_refresh_merge_state(keep_note=True)`; `_run_background(note=False)`).
  Reachable from the composer's **＋** menu (**Code Studio — edit and merge the
  project's own code…**), whose sidebar action is hidden; the headless twin is
  `python -m cli studio`.
- `cli/studio.py` — the **Code Studio CLI**, the headless twin of the Studio
  window: `status`/`coder`/`backend`/`models`/`download`/`new`/`list`/`files`/
  `tree`/`read`/`write`/`edit`/`search`/`replace`/`outline`/`notes`/`touch`/
  `mkdir`/`rename`/`cp`/`rm`/`git`/`tasks`/`run`/`ask`/`diff`/`check`/`merge`/
  `discard`. It drives the *same* `gui.code_studio.CodeStudioService`, so the CLI
  and the window share one set of workspaces, one diff, and one merge gate. The
  shared flags (`--root`, `--base-branch`, `--max-steps`, `--check-command`,
  `--json`) are accepted **before or after** the subcommand (`_common_flags`/
  `_sub`), so `studio list --json` and `studio --json list` agree. `git` is one
  command with an action argument; `fetch`/`pull`/`push` need `--approve` and
  exit `2` without it. Exit codes: `0` success, `2` invalid arguments, `3` the
  coding model is not available, `4` a workspace/gate refused the operation, `5`
  an unexpected failure. See `docs/CODE_STUDIO.md`.
- `core/presentation.py` — the **Presentation Studio** content model and the
  dependency-free `.pptx` writer. A project walks a strict state machine
  (`DISCUSSION` → `OUTLINE_DRAFT` → `OUTLINE_REVIEW` → `SLIDE_DRAFTING` →
  `SLIDE_REVIEW` → `CONTENT_APPROVED` → `EXPORTING` → `EXPORTED`, plus
  `EXPORT_FAILED`), enforced by `require_transition`, so a deck can only reach
  `EXPORTED` through the user's own approvals. Content types are
  `CONTENT_TITLE`/`SECTION`/`PARAGRAPH`/`BULLETS`/`EQUATION`/`IMAGE`/`TABLE`
  (`resolve_content_type` infers one from what a slide actually holds). A `Deck`
  is the export view of the approved slides. `PresentationWriter` renders a real
  Office Open XML package with **only the standard library** (`zipfile` +
  `xml.etree`): the content types, both relationship files, the presentation, one
  slide master, one layout, a theme, the numbered slides, and a `notesSlide` per
  slide that has speaker notes. The package is assembled in memory and written
  atomically (a temporary file replaced into place), so a failure never leaves a
  half-written deck; `render`/`validate_pptx` re-open the bytes and prove the
  package is well-formed. All text is XML-escaped, so Arabic, mixed
  Arabic/English, equations (`μ`, `Σ`), and `&`/`<`/`"` round-trip intact.
  `bullets_from_text`/`title_from_text`/`outline_from_prose` turn an assistant
  answer into slide content, and `topic_sentence` derives a heading from a
  sentence while dropping the answer's own discourse openers ("First,",
  "Moreover,") via `_DISCOURSE_OPENER_RE` — `strip_discourse_opener` is that same
  pass exposed on its own, so a *bullet* also reads as a fact rather than as the
  assistant narrating its own list (it returns text with no opener unchanged, so
  nothing is re-cased). `dedup_key` is a bullet's comparison key (case, whitespace,
  a trailing stop, and a leading connective ignored) so a repeat is recognised
  across slides. `bullets_from_text` treats a line
  before the first bullet as the answer's *title* line (which the slide prompt
  asks for), so the same words never appear as both the title and the first
  bullet. A `Slide` carries its place in the deck — `section`/`subsection` (the
  outline topic it was developed from, `Slide.topic` is the readable
  `"Section / Subsection"` key and `slide_topic_key()` builds it) alongside its
  stable `slide_id` and its current `order`/`number`, so a slide's identity, its
  number, and the outline place it belongs to are all explicit and survive a
  reorder. `parse_slide_range` reads a plain range ("7", "11-15", "11 to 15"),
  and `parse_slide_command` turns one plain-language instruction into a
  `SlideCommand(action, slides, anchor, before, text)` — the shared parser behind
  the window's command box and the CLI's `command` subcommand, so a typed
  "shorten slides 11-15" and a spoken one do the same thing.
  `default_presentation_dir()` is `<data>/presentations`, git-ignored;
  `presentation_filename` slugifies the title.
- `core/presentation_layout.py` — the **first half** of the export engine, with
  no rendering dependency. It turns an approved `Deck` into a `DeckPlan`:
  `classify_layout` picks one of twelve named layouts (`title`, `section`,
  `objectives`, `bullets`, `paragraph`, `two_column`, `table`, `equation`,
  `chart`, `image`, `summary`, `conclusion`) from an explicit `Slide.layout`
  hint, a title cue ("Objectives"/"Summary"/"Conclusion", and the Arabic
  equivalents), a `|` separator in a bullet (two columns), or the content type --
  deterministically, nothing guessed. `estimate_fit` measures the prepared text
  against the slide geometry (an average-glyph-width estimate, documented as
  conservative) and returns a `FitEstimate`, so an over-full slide is **flagged**
  with a warning, never clipped or shortened; `prepare_deck`/`prepare_slide`
  build the `SlidePlan`/`DeckPlan` (blocks: title, bullets, paragraph, table,
  columns, image, chart, equation) with `warnings` and `overflows`. `validate_image`
  checks an image reference against an extension allow-list and a size cap and
  returns an `ImageCheck`, so a missing or unusable file is *skipped* with a
  readable reason rather than crashing the export (it reads only the name and
  size -- an image is never decoded or executed). `safe_filename`/`safe_output_path`/
  `unique_export_path` make a path-traversal-proof, never-overwriting output name.
  `PresentationSettings` (aspect, theme, slide numbers, footer/author/company/
  subject, `rtl`, `allow_overwrite`) and the four `THEMES` (`professional` default,
  `light`, `academic`, `dark`) live in `core/presentation.py` and round-trip
  through `to_primitive`/`from_primitive`; `DeckTheme` carries the fonts, sizes,
  colours, and spacing. `looks_rtl` detects right-to-left script so a mixed deck
  is drawn correctly.
- `core/pptx_engine.py` — the **second half**: the optional, real PowerPoint
  renderer. `PptxEngine.write`/`render` consume a `DeckPlan` and draw a genuine,
  editable Office Open XML deck with **python-pptx** (the `[pptx]` extra, installed
  from `requirements-pptx.txt`, also bundled in `requirements.txt` so CI exercises
  the real path, like `pypdf`): a 16:9 or 4:3 canvas, twelve drawn layouts, real
  shapes, native tables, `COLUMN_CLUSTERED` charts (a non-numeric "chart" slide
  degrades to its table rather than going blank), embedded images scaled to fit,
  speaker notes, slide numbers, a footer, and document metadata. `rtl` is honoured
  by setting `a:pPr/@rtl` and the `a:cs` complex-script typeface, so Arabic is not
  substituted. The package is assembled in memory and written atomically (a
  temporary file replaced into place), so a failure never leaves a half-written
  deck. **python-pptx is imported lazily**: `pptx_available` reports whether it is
  present and `_require_pptx` raises `PptxUnavailable` with the exact install
  command when it is not, so a base install and CI still work and the
  dependency-free `core.presentation.PresentationWriter` remains the fallback.
  `validate_deck` re-opens the written file and compares the slide count, order,
  titles, and notes against the plan, so "it exported" is proven rather than
  assumed. Nothing in the deck is ever executed.

- `gui/presentation.py` — the Presentation Studio **service** (Tk-free), the one
  engine the window and the CLI share, so both see one set of projects, one
  revision history, and one export gate. `PresentationService` (`new_project`,
  `discuss`, `draft_outline`/`review_outline`/`approve_outline`,
  `draft_slides_from_outline`, `review_slides`, `edit_slide`/`add_slide`/
  `add_slides`/`insert_slide`/`reorder_slide`/`move_slide`/`remove_slide`/
  `renumber_slides`, `regenerate_slides`/`revise_slides`/`add_example_after`/
  `apply_slide_command`,
  `approve_slide`/`unapprove_slide`/`approve_slides`/`approve_slides_in_range`/
  `approve_content`, `revisions`/`restore_slide_revision`/`restore_approved`,
  `export`, `export_history`, `course_matches`/`best_course`/`course_detail`/
  `course_concepts_text`/`slides_for_concept`, `status`) persists projects through
  `JsonStore`
  under `PRESENTATIONS_NAMESPACE`. It takes an injected `ask` callback **and** an
  optional `author` callback (`set_author`/`author`/`has_author`) for the Studio's
  own language model; the **Studio's own model is the primary brain** -- when an
  author is wired the *discussion*, the *outline draft*, and the *slide drafts*
  all come from it, so a deck's facts and wording are generated by the Studio's
  model rather than the grounded source retriever -- and only with no author
  wired does the injected `ask` answer (the CLI passes `ai.jarvis.build_session`,
  the window passes *its own* session `ChatService._presentation_ask`), so there
  is no second knowledge base. `set_batch_size`/`batch_size` cap how
  many slides one `draft_slides_from_outline` call adds (default 5,
  `DEFAULT_SLIDE_BATCH`), so a long deck is developed in reviewable pieces; the
  draft expands each outline subsection into its own numbered slide and records
  the `section`/`subsection` on it, so the topic sequence is preserved.
  `approve_slides_in_range` approves a numbered span (clamped to the deck);
  `approve_slides` approves the whole deck and, like `approve_slides_in_range`,
  refuses an **empty slide by number** rather than skipping it — silently leaving
  one unapproved made the content gate fail later with a message that did not say
  which slide was at fault, which is how the step 6 → step 8 workflow appeared
  broken;
  `insert_slide`/`move_slide` renumber densely while `slide_id`s stay stable;
  `renumber_slides` closes any gap; `regenerate_slides`/`revise_slides`/
  `add_example_after` re-draft through the assistant keeping the slide's id,
  number, and heading, and `apply_slide_command` runs a parsed
  `parse_slide_command` instruction through those same methods (returning a
  `SlideCommandResult`). Every edit records a numbered
  revision and snapshots the approved content, and `_reopen_for_edit` returns an
  approved or exported project to `SLIDE_REVIEW` and clears the content approval
  — so a change after approval is never silent and the export gate re-arms.
  `get` also recovers a project found in `EXPORTING`: an export interrupted
  between the state write and the finished file (a crash or a kill) would
  otherwise be stranded forever, because `EXPORTING` has no outgoing edge except
  to `EXPORTED`/`EXPORT_FAILED`. The approved content is intact, so it is
  returned to `CONTENT_APPROVED` and the export may simply be run again; a
  regression test covers the recovery and the edit-after-interruption path.
  `_is_title_line` distinguishes a model's short title line from the grounded
  assistant's prose first sentence, so a prose answer takes the outline heading as
  the slide's title instead of repeating its first sentence. `draft_slides_from_outline`
  drops a drafted bullet another slide already shows (`dedup_key`), because the
  retriever can return the same passages for two related headings; when *every*
  bullet repeats it keeps the section's single strongest line and sets
  `REPEATED_HEADING_NOTE`, so the slide is flagged for the user rather than left
  blank or silently duplicated. `export` requires
  `CONTENT_APPROVED`, writes only the approved slides in their approved order,
  records an `ExportRecord` (including a failure), and moves the project to
  `EXPORTED` or `EXPORT_FAILED`. It selects a render engine through
  `resolve_engine`: `"pptx"` (the optional python-pptx engine, preferred when
  installed) or `"stdlib"` (the always-available fallback); an explicit request
  for an absent engine is refused honestly, while the automatic choice falls back
  so a base install never breaks. `settings` overrides the stored look for one
  export, and the output is **never overwritten** unless `overwrite=True` (or
  `settings.allow_overwrite`): with no explicit path a unique, safe name is
  chosen. `PresentationReport` carries the engine, the filename, the slide
  `warnings`, and a `download` reference (path, filename, directory, size) -- the
  desktop app's real "download", since it has no web server. `export_warnings`
  previews the notes an export *would* raise without writing a file, and
  `update_settings` persists a project's look.
- `gui/presentation_dialog.py` — the Presentation Studio **window** (Tk, imported
  lazily), built the way the chat and Code Studio windows are built (the same
  theme tokens, `RoundedBox`, and a centred column capped at `_COLUMN_MAX`). A
  left sidebar lists the projects (each row carries its id, last-updated date,
  slide count, and state) and the eight workflow steps with their state, beside
  **New presentation** / **Rename** / **Duplicate** / **Delete** management
  buttons (a management button is live only while a project is selected, and
  **Delete** asks for confirmation); a
  centred conversation column holds the transcript, the question box, and the
  slide editor. The slide list shows each slide's number, title, and outline topic
  and a **Draft N slides per batch** spinbox sets the service's batch size. The
  editor edits the title, type, section/subsection, body, and notes, with
  Save / Approve / Withdraw approval / Move up / Move down / Regenerate /
  Revisions… / Remove, and a **Command** box that runs a plain instruction
  ("shorten slides 11-15") through the shared `apply_slide_command`. An
  **Approve all slides** button approves the whole deck in one save (an empty
  slide is reported by number, never silently approved), so step 7 does not
  require a click per slide. **Approve the content** is enabled only from
  `SLIDE_REVIEW` (the first state the state machine accepts an approval from —
  offering it while the slides were still being drafted is what made the workflow
  look broken), approves every slide, moves the project to *Content approved*, and
  then opens the **final presentation editor** window
  (`gui/presentation_finalize_dialog.py`) through `on_open_final_editor`; a failure
  there is shown in the transcript *and* the status line, so an empty slide names
  itself. The sidebar's `_model_note`/`_model_line()` say which model drafts the
  discussion, outline and slides (the Studio's own Qwen3 GGUF, else the project's
  grounded assistant as a fallback) and how to install the better one. A **Course content** section below the model
  note holds **Open the course…**, enabled only once the deck's own content matches
  one of the project's courses (`_sync_course` names the course and how many of its
  concepts are covered, or says to draft the slides first) — so the Course window
  (`gui/presentation_course_dialog.py`) opens at a meaningful moment, never at
  random. The Export section holds the export gate plus **Check the deck** (runs
  `validate_project`, reporting issues/warnings with no file written),
  **Preview…** (renders the exact approved slides, in order, as text), and
  **Open the folder** (reveals the last validated export in the OS file manager;
  enabled only once a real export exists). **Export the .pptx** validates the deck
  *before* it writes, so a numbering gap or an unapproved slide is reported rather
  than producing a bad download. Message rows
  are measured the way the chat window measures its
  bubbles: `_bubble_fonts`/`_bubble_text_width` convert the column's *pixels* into
  the *characters* a `tk.Text` `width` is counted in (rounding **down**, so a row
  can never request more pixels than the column has), `_bubble_card_width` sizes a
  user bubble's rounded card, and `_fit_height` caps a tall message to its own
  scroll region. A resize re-measures every row (`_reflow` → `_remetric_rows`),
  because a `tk.Text` keeps the character width it was built with. Long work runs
  on a worker thread whose result is handed back through a queue the UI thread
  drains. Reachable from the composer's **＋** menu (**Presentation Studio — build
  a PowerPoint deck…**), whose sidebar action is hidden; the headless twin is
  `python -m cli presentation`.
- `cli/presentation.py` — the Presentation Studio CLI, the headless twin of the
  window: `new`/`list`/`rename`/`duplicate`/`delete`/`validate`/`test`/`show`/
  `status`/`discuss`/`outline`/`outline-draft`/
  `outline-edit`/`outline-revise`/`review-outline`/`approve-outline`/`draft`/
  `add`/`edit`/`reorder`/`remove`/`review-slides`/`approve-slide`/
  `unapprove-slide`/`approve-slides`/`approve-content`/`reopen`/`revisions`/
  `restore`/`restore-approved`/`export`/`warnings`/`settings`/`demo`/`history`
  (`python -m cli presentation …`, wired in `cli/menu.py` as `run_presentation`).
  `list` prints a dashboard table (id, updated date, slide count, approved count,
  status); `rename`/`duplicate`/`delete` manage projects; `validate` runs the same
  structural check the window's **Check the deck** runs and exits `4` when the
  deck is not ready; `test` runs the presentation test files through pytest
  (`--json` for a machine-readable report) so a user can verify the feature
  in-place.
  It drives the *same* `gui.presentation.PresentationService` the window drives,
  so the CLI and the window share one set of projects, one revision history, and
  one export gate — no workflow logic is reimplemented here. Its discussion,
  outline, and slide draft call the project's *existing* assistant through
  `ai.jarvis.build_session(text_only=True)` (`_make_ask`), and with no model
  installed they still work when the text is supplied directly (`--text` /
  `--text-file` / `--title` / `--bullet`). A project's discussion **resumes
  across runs**: `_make_ask` loads the conversation id the project last used
  (`_load_conversation_id`, a `JsonStore` pointer under `<root>/conversations/map`)
  and calls `resume_session`, saving the session after every turn, so returning to
  a project in a later process keeps the earlier exchange instead of starting
  over. Exit codes: `0` success, `2` invalid
  arguments, `3` the assistant is not available, `4` a gate refused the
  operation, `5` an unexpected failure. It also carries **`model-status`** and
  **`model-download`** (`--list-models`, `--approve`), the headless twins of the
  Studio's own authoring model: `model-status` reports honestly (exit `4` when
  neither the in-process model nor a reachable Ollama can answer, printing the
  real next step), and `model-download` fetches a catalog model only through the
  permission + human-approval gates. `_maybe_author(root)` builds the Studio's
  authoring model when one is installed and passes it to
  `PresentationService.set_author`, so drafting prefers the Studio's own Qwen3
  model and falls back to the project's assistant when it is absent.
- `core/presentation_model.py` — the Presentation Studio's **own authoring model**,
  added the way Ultron's and the Code Studio's are: a real **GGUF file loaded into
  this process** with `llama-cpp-python` (no server, nothing sent off the
  machine), the runtime being the optional `[presentation]` extra
  (`core.optional_deps.FEATURE_PRESENTATION`, `requirements-presentation.txt`,
  `presentation = [...]` in `pyproject.toml`), imported lazily so a base install
  needs neither the extra nor a model file. The model is a GGUF under
  `data/presentation` (`core.paths.presentation_models_dir`, git-ignored):
  `find_model_file` prefers the file named in the registry (`model.json`, written
  on download), else the largest `*.gguf`. `DEFAULT_PRESENTATION_MODEL` is
  **`qwen3:8b`** and `CATALOG` names the fetchable choices (`qwen3-8b` default,
  `qwen3-4b` the lighter option), exposed through `spec_names`/`spec_summaries`/
  `resolve_spec`. `LlamaCppPresentationClient` satisfies the same
  `core.coder_model.CoderClient` protocol as `OllamaCoderClient` (so the Studio
  cannot tell the two runtimes apart) and carries `backend = "in-process"`, which
  is why `coder_status` never tells an in-process user to start a server;
  `PresentationRunner` is the seam a test injects, so the client is exercised with
  no extra and no weights. `download_model` runs only through the permission +
  human-approval gates (`approved=True`), like the other model downloads.
  `presentation_backend_status`/`presentation_model_status` report *exactly* what
  is installed -- in-process, Ollama, or nothing, with the real next step and no
  mention of the Code Studio's coding model. Nothing here executes model output;
  the Studio parses the text with the same deterministic parsers it uses for any
  other answer.
- `ai/presentation_author.py` — adapts the Studio's authoring model to the
  service's `Callable[[str], str]` `ask` shape: a question in, plain text out. It
  exists as its own layer because the client speaks in messages while the service
  wants one string, so this is where the system prompt is added *once* (asking for
  exactly the shape the Studio's parsers read) and where a reasoning model's
  ` thinking…` blocks are stripped (`strip_thinking`, which also drops an
  unterminated block to the end so a reply cut off mid-thought never leaks
  reasoning into a slide; when nothing is left the original text is returned, so
  the answer is never silently empty). `PresentationAuthor.__call__` is
  deliberately **stateless** -- one self-contained question per call, so a retry
  or a re-draft cannot be skewed by an earlier exchange -- and `describe()` names
  the model and runtime honestly. `load_presentation_author` prefers the
  in-process GGUF, honours a reachable Ollama serving the same model otherwise
  (so a user who already pulled it there is not asked for a second copy), and
  raises `PresentationModelUnavailable` with the real next step when neither can
  answer.
- `core/presentation_courses.py` — the **curriculum bridge**: which of the
  project's *own* courses a deck covers, so the Studio can open the Course window
  at a meaningful moment. `match_courses(text, min_matches, limit)` matches a
  deck's own words against every `CourseKnowledge` concept in
  `core.curriculum_knowledge` (the same seed the Continuous Internet Learner
  navigates), keeping only **whole-concept** matches — a concept counts only when
  *all* of its words appear (Arabic-normalised through `core.rag._query_terms`,
  never a substring), so "porosity" alone never counts as "effective porosity" —
  and returns `CourseMatch(key, label, branch, matched, total)` ordered strongest
  first, with `match_count`/`coverage`/`strong` (`coverage >= STRONG_COVERAGE`)
  and an honest `describe()`. `match_project(project)` builds the deck's text from
  its title, outline, and slides (never the discussion, which may wander) and
  matches it; `best_course(matches)` is the one *strong* match, or `None`, so a
  weak incidental overlap never nominates a course. `course_detail(key, text=...)`
  returns the course's `ConceptInfo`s (each marked `present`) and readable
  `RelationInfo`s (`describe()` renders "source —relation→ target"), and raises
  `KeyError` on an unknown key rather than showing a blank course. Dependency-free
  and read-only: it invents nothing and never touches a project.
- `gui/presentation_course_dialog.py` — the **Course window** (Tk, imported
  lazily), a *sibling* of the Studio that drives the *same*
  `gui.presentation.PresentationService`. Opened by the Studio through
  `on_open_course` once the deck's own content matches a course strongly enough
  (`best_course`), it lists the courses the deck covers (strong ones marked) and
  the chosen course's concepts with the covered ones ticked, beside the course's
  own relations, in the chat window's theme and centred column. Two honesty rules:
  it **never edits the deck** — *Use the missing concepts* hands the uncovered
  concepts to the Studio's question box (the user then decides whether to ask) and
  *Go to its slides* selects the slide that covers a concept — and it re-reads
  everything from the one service on every refresh, so it can never disagree with
  the Studio. The listbox selection uses the *most recent* index (Tk's
  `selection_set` adds to the selection). Reachable headless as
  `python -m cli presentation courses <project_id> [--course <key>] [--limit N]`
  (`cli/presentation.py`), which prints the same matches, or one course's
  covered/missing concepts and relations.
- `gui/presentation_finalize_dialog.py` — the **final presentation editor** window
  (Tk, imported lazily), a *sibling* of the Studio that drives the *same*
  `gui.presentation.PresentationService`, so the two views can never disagree.
  Opened by the Studio's **Approve the content** step (through
  `on_open_final_editor`), it lists the approved deck's slides on the left and
  holds the slide editor, the deck-wide look controls, and the export gate on the
  right: edit a slide's title/body/notes, reorder it (Move up/down), re-approve
  the deck, then **Export the .pptx** or **Save as…**. An edit re-arms the export
  gate (the service's `_reopen_for_edit`), so the export button disables itself
  and says why until the slides are approved again; `on_edit` tells the Studio
  behind to refresh, so both views stay in step. **Check the deck** and
  **Preview…** report into the same transcript rather than a dialog. The export
  handler deliberately shows no modal confirmation -- a blocking prompt is wrong
  for a long worker-thread action and would hang a headless run -- and reports the
  written path, size, and engine in the transcript, with **Open the folder** to
  reveal it. Reachable from the Studio's approve step; there is no separate CLI
  command, because `python -m cli presentation export` is the same gate.
- `core/docs_model.py` — **Doc's Studio's own vision model**, added the way
  Ultron's, Vision's, the Code Studio's, and the Presentation Studio's are: a real
  **GGUF file loaded into this process** with `llama-cpp-python` (no server,
  nothing sent off the machine), the runtime being the optional `[docs]` extra
  (`core.optional_deps.FEATURE_DOCS`, `requirements-docs.txt`, `docs = [...]` in
  `pyproject.toml`), imported lazily so a base install needs neither the extra nor
  a model file. It is the project's one **vision-language** mouth: the model
  *sees* a page image as well as reads text, which is what makes a scanned PDF or
  a photographed page answerable. `DEFAULT_DOCS_MODEL` is **`qwen3-vl-4b`** and
  `CATALOG` names the fetchable choices (`qwen3-vl-2b` light, `qwen3-vl-4b`
  default, `qwen3-vl-8b` strong), exposed through
  `spec_names`/`spec_summaries`/`resolve_spec`. **A vision model is two files**:
  the language GGUF *and* its multimodal projector (`mmproj-*.gguf`), so every
  `DocsModelSpec` carries both `filename` and `mmproj_filename`; `find_model_file`
  prefers the registry's file and otherwise takes the largest `.gguf` **that is not
  a projector**, and `find_mmproj_file` takes the projector by its `MMPROJ_PREFIX`
  -- the two halves can never be confused, which is why "the largest .gguf" is not
  simply handed to the language loader. `model_is_cached` is true only when **both**
  halves are present, and `docs_model_status` reports each absence separately with
  its own real next step (no model, a model with no projector, no runtime, or
  ready). `LlamaCppDocsClient` carries `backend = "in-process"` and
  `LlamaCppDocsRunner` is the seam a test injects, so the client is exercised with
  no extra and no weights; `download_model` runs only through the permission +
  human-approval gates (`approved=True`), like every other model download. The
  model is a GGUF under `data/docs` (`core.paths.docs_models_dir`, git-ignored).
  Nothing here executes model output.
- `core/docs_studio.py` — the Doc's Studio **document engine** (Tk-free,
  dependency-free at import): it turns *any* supported file into one
  `LoadedDocument` of `DocumentPage`s and builds the vision messages a question
  needs. `load_document` dispatches by suffix -- plain text/data (`.txt`, `.md`,
  `.csv`, `.json`, ...) through `core.document_reader`, Word (`.docx`/`.docm`)
  through the same reader, a **digital PDF** page by page through
  `core.pdf_extract`, a **plain image** (`.png`/`.jpg`/...) as a one-page document
  whose content *is* the picture -- and refuses a legacy `.doc`/`.rtf` with the
  "save as .docx" hint, and an unknown suffix, rather than guessing.
  **The scanned-PDF path is the point**: `PdfPageStream` yields every page and
  only *then* raises "no extractable text" when no page had any, so `_load_pdf`
  keeps the pages it collected and renders each to an image with
  `render_page_image` (`pypdfium2`, lazy) -- a wholly scanned report therefore
  becomes readable instead of failing, and with rendering refused the failure
  names that next step. When rendering was *attempted* but no page produced an
  image (the classic missing-`pypdfium2` case), the failure names **that** reason
  -- the render note, not the generic "no extractable text ... needs OCR" line,
  which used to report a scanned file as an empty document with no explanation.
  A page with a real text layer is never replaced by an
  image; a page without one is rendered and marked `from_image`, so
  `LoadedDocument.vision_pages` names exactly the pages the model must *look* at.
  `select_pages` ranks the pages worth attaching for a question (a page that names
  the question's words first, a page needing vision ahead of a text-only page at
  the same score, ties in document order), and `build_vision_messages` puts the
  extracted text in front of the selected pages' images as OpenAI-style
  `image_url` parts (a `file://` URI), in document order and bounded by
  `max_pages`/`max_text_chars`, stating plainly when a page has no text layer.
  `TRANSCRIBE_QUESTION` is the fixed instruction that asks the model to *transcribe*
  a page rather than answer about it -- what turns a scanned page into readable
  content -- and `batch_pages` groups 1-based page numbers into bounded batches
  (`MAX_PAGES_PER_REQUEST`) in order, so a long scan is read in pieces.
  `file_uri` builds the page image's ``file://`` URI with ``Path.as_uri()``, so it
  works on Windows too: ``f"file://{path}"`` looks right but puts a drive path
  (``C:\\...``) in the URI's *authority* and leaves its path empty, which is the
  ``WinError 3 (cannot find the path '')`` a Windows user hit -- ``as_uri``
  percent-encodes the path and keeps the drive in the path, the form
  ``urllib.request`` opens on every platform.
  `parse_page_range` reads a plain selection ("7", "1-3", "1 to 3", "2,5,7") so
  the window and the CLI share one parser. `SUPPORTED_SUFFIXES` /
  `UNSUPPORTED_SUFFIXES` are the one place the accepted formats are declared.
- `gui/docs_studio.py` — the Doc's Studio **service** (Tk-free), the one engine
  the window and the CLI share, so both see one set of open documents and one
  model. `DocsStudioService` holds the opened documents (`open_document`,
  `documents`, `get`, `close_document`, `close_all`), asks the vision model
  (`ask` -> `DocsAnswer` with the pages used and an honest `summary()`), lets the
  caller supply the project's own assistant for the grounded path
  (`set_ask`/`ask_assistant`), saves the extracted text (`save_text`), and
  reports the model honestly (`model_status`, `model_names`, `model_summaries`,
  `download_model`). **`read` is what puts a scanned document's *contents* on
  screen**: it transcribes the document's image pages with the fixed
  `TRANSCRIBE_QUESTION` (never an answer-a-question prompt), in `batch_pages`
  batches, and returns a `DocReading` (text, pages read, or an honest failure).
  The reading is remembered on the `OpenDocument` (`reading`), so
  `document_text`/`save_text` return the text layer **plus** the transcription --
  otherwise "save the extracted text" would save an empty file for exactly the
  documents that need the model. An empty model reply becomes the named
  `DOCS_EMPTY` message rather than a blank answer, and the vision runner is an
  injectable seam, so the whole service is exercised with no extra and no weights.
  `picker_filetypes()` is the one file-dialog filter, derived from
  `SUPPORTED_SUFFIXES`.
- `gui/docs_dialog.py` — the Doc's Studio **window** (Tk, imported lazily), built
  the way the chat, Code Studio, and Presentation Studio windows are built: the
  same `Theme` tokens, `RoundedBox`, `gui.rich_text` Markdown painting, the shared
  `gui.chat_composer.ChatComposer`, the three `gui.window_controls` title-bar
  buttons, and a centred conversation column capped at `_COLUMN_MAX`. A left
  sidebar holds **Open a document…** / **Open a folder…** / **Close this document**
  / **Read the document (scanned pages)** / **Save the extracted text**, the
  open-documents list, the reading-voice-free
  page controls, and the model note with its real next step; the conversation
  column shows the transcript and the composer, and a right column previews the
  current page's image (a `tk.PhotoImage` scaled through `gui.image_preview`, or an
  honest note when the page has a text layer). Opening a document reads it on a
  worker thread whose result is handed back through a **queue the UI thread
  drains** (Tk is not thread-safe), the document's text and its vision pages are
  reported, and asking a question runs `DocsStudioService.ask` the same way and
  posts the answer under the honesty header. **Opening a scanned document
  auto-reads it**: `_maybe_auto_read` calls `DocsStudioService.read` and posts the
  transcription as a *contents* row, so a scan shows its content instead of only a
  page image -- and when the model is not ready it states the real next step
  (`Reading needs the model`) rather than leaving a blank-looking document. The
  sidebar **Read the document (scanned pages)** button re-reads on demand. Long
  work never blocks the window.
  Reachable from the composer's **＋** menu (**Doc's Studio — read any document
  (incl. scanned)…**), whose sidebar action is hidden; the headless twin is
  `python -m cli docs`.
- `cli/docs.py` — the Doc's Studio CLI, the headless twin of the window:
  `status`/`models`/`open`/`text`/`read`/`pages`/`ask`/`download` (`python -m cli docs …`,
  wired in `cli/menu.py` as `run_docs` and in the menu as *Doc's Studio: read any
  document (incl. scanned) with the local vision model* plus a second entry to
  download the model). It drives the *same* `gui.docs_studio.DocsStudioService` the
  window drives, so the CLI and the window share one set of documents, one model,
  and one download gate -- no document logic is reimplemented here. `read` is the
  headless twin of the window's auto-read: it transcribes the scanned pages (a
  `--pages` selection, progress on stderr) and prints the contents under the
  honesty header. `--json` gives
  machine-readable output for `models`/`open`/`ask`/`read`/`pages`, `--pages` selects
  pages with the shared `parse_page_range`, and `--no-render` refuses to rasterise
  a scanned PDF (so the CLI can say "this needs rendering" without doing it).
  Exit codes: `0` success, `2` invalid arguments, `3` the vision model is not
  available (`ask`/`read`/`download`), `4` the document could not be read, `5` an
  unexpected failure. A `status` report succeeds even when the model is missing --
  it *states* the next step.
- `core/scene3d.py` — the **Scene Studio** scene model: a local, DAZ-style 3D
  figure-and-scene workspace. `Vec3`/`Mat4` (a full 4x4 transform with
  compose/invert/transform-point, so a rig can build a world matrix per bone),
  `Material`, `Transform`, `Camera`
  (a look-at view matrix + a perspective projection matrix, `frame` to fit a
  bounding sphere), `Light` (directional/point, `direction_to_light`),
  `Mesh` (vertices, faces, per-vertex normals, `triangle_count`/`face_count`,
  `bounds`/`center_and_radius`, `transform`), `Bone`/`Skeleton` (a parented rig;
  `world_matrices` composes each bone's world transform from its rest matrix and
  the pose, `segments` gives each bone's head/tail in world space,
  `compute_skin_weights`/`skin_mesh`/`skin_normals` bind a vertex to its nearest
  bones),
  `SceneObject` (a mesh + material + transform + optional skeleton/pose/bindings;
  `is_figure`, `bind`, `deformed_vertices` skin the mesh from the pose,
  `world_vertices` applies the object transform on top), and `Scene`
  (`add_object`/`find_object`/`remove_object`/`object_names`, `visible_objects`,
  `summary`, `center_and_radius`, `frame_camera`, `width`/`height`/`background`),
  plus `iter_triangles`/`make_default_scene`.
  Dependency-free: only `math` and the standard library, so the whole engine runs
  on a fresh clone with no GPU and no model.
- `core/scene3d_figures.py` — the **parametric humanoid**. `FigureParameters`
  (height, build, limb lengths, proportions) + `FIGURE_PRESETS`
  (`adult`/`athletic`/`slim`/`child`) build a `SceneObject` whose mesh is
  generated in code and bound to a real bone hierarchy (`hips → spine → chest →
  neck → head`, `shoulder/upper_arm/forearm/hand.L/R`,
  `thigh/shin/foot.L/R`); `build_figure`/`build_figure_from_preset`/
  `build_figure_mesh`/`build_figure_skeleton`/`build_figure_scene`/
  `figure_preset_names`, and `morph_figure` (rebuild from new parameters, keeping
  the pose and transform). Because the mesh is skinned, posing a bone really
  moves its vertices. (The named pose presets themselves live in `gui/scene3d.py`,
  below, so the service is the one place a pose is applied.)
- `core/scene3d_props.py` — the **props and primitives** generated in code:
  `PROP_CATALOG` (a ground plane, a platform, a backdrop) with `build_prop`/
  `prop_names`/`default_ground`, and `PRIMITIVES` (`cube`/`sphere`/`cylinder`/
  `cone`/`plane`) with `build_primitive`/`primitive_names`; `MATERIALS` (a
  material palette) with `material_for`/`material_names`. Nothing is downloaded.
- `core/scene3d_render.py` — the **CPU software rasteriser**: `Framebuffer`
  (RGB + z-buffer, `clear`/`set_pixel`/`to_png` through `core.imagegen.encode_png`),
  `shade_point` (Blinn-Phong with an ambient floor; two-sided so a thin surface is
  still lit), `SoftwareRenderer` (z-buffered triangle rasterisation, back-face
  culling, optional wireframe) with `render`/`render_with_stats`, and
  `render_scene`/`render_scene_png`/`RenderStats`. Honest by construction: it says
  it is a real rasteriser with **no GPU, no ray tracing, and no commercial render
  engine** (`HONESTY_LINE`).
- `core/scene3d_io.py` — **Wavefront OBJ/MTL** I/O: `load_obj`/`load_obj_text`
  (an OBJ with no `o`/`g` line is one unnamed mesh under the file's name, and the
  material in force is recorded per group, so a multi-material file does not hand
  every object the last one), `save_obj` (geometry in its current pose, with an
  MTL sidecar), `parse_mtl`/`save_mtl`, `LoadReport`, `SceneIOError`, and
  `mesh_filetypes`/`MESH_SUFFIXES`. Bounded by `MAX_VERTICES`/`MAX_FACES`/
  `MAX_FILE_BYTES`; it parses bytes only and never executes anything.
- `core/scene3d_serialize.py` — the native **`.faydscene`** (JSON) format:
  `scene_to_dict`/`scene_from_dict`, `object_to_dict`/`object_from_dict` (a
  figure's skeleton and pose round-trip, and the skin is re-bound
  deterministically), `save_scene`/`load_scene_file`, `scene_filename` (a
  filesystem-safe name), `SCENE_SUFFIXES`, and `SCENE_FORMAT_VERSION`. Vectors are
  written at full precision, so a reloaded scene is bit-for-bit the same shape.
- `gui/scene3d.py` — the Scene Studio **service** (Tk-free), the one engine the
  window and the CLI share, so both see one scene, one renderer, and one command
  vocabulary. `SceneStudioService` opens a session (`new_scene`,
  `open_model`/`open_path`), builds (`add_figure`/`add_custom_figure`/
  `morph_object`/`add_prop`/`add_primitive`), poses (`bone_names`/`pose_bone`/
  `clear_pose`/`apply_pose_preset`), frames and orbits (`frame_camera`/
  `set_camera`/`orbit_camera`), renders (`render` → a real PNG under
  `renders/` with `RenderReport`/`RenderStats`, `render_to_bytes` for a preview),
  saves and exports (`save_scene`/`export_obj`/`list_saved_scenes`, plus
  `save_working`/`load_working` for the CLI's persistent working scene), reports
  (`object_summaries`/`status`/`mesh_filetypes`), and runs the **command box**
  (`run_command`). A **bare save/export name is a name, not a location**:
  `save_scene("Demo")` resolves into the Studio's own scenes folder and
  `export_obj("out.obj")` into its `library/` folder, each with a safe filename
  (anything naming a location -- an absolute path, or a path with a directory
  part -- is honoured as given), so a save or an export can never drop a
  `.faydscene`/`.obj`/`.mtl` in whatever directory the program happened to be run
  from -- the regression that put `Cmd.faydscene`/`Kept.faydscene` in the
  checkout.
  `SceneCommand`/`parse_command` are the one deterministic
  parser (`PRIMITIVE_NAMES`, `POSE_PRESETS`, `COMMAND_VERBS`, `command_help`), so
  a typed "add figure athletic" and the CLI's `command` do the same thing; an
  unknown figure/prop preset is a typed `SceneStudioError`, and an unknown
  instruction returns the help text rather than guessing. It creates the
  missing-folder save target itself and refuses a non-positive render size
  honestly (`RenderReport.ok is False`, never a crash). A render **publishes its
  PNG atomically** (`_write_atomic`: a sibling temp file renamed into place), so a
  concurrent reader -- the window's `_refit_viewport` re-reads the viewport file
  while a second render writes it -- sees either the old whole image or the new
  whole one, never a truncated one. A plain `write_bytes` truncates first, which
  is what made a preview vanish (`load_scaled` returned `None`, `_photo` stayed
  `None`) and failed a window test intermittently; the atomic swap closes that
  race and a failed write leaves the previous image intact with no temp litter.
- `gui/scene3d_dialog.py` — the Scene Studio **window** (Tk, imported lazily),
  built the way the chat, Code Studio, Presentation Studio, and Doc's Studio
  windows are built: the same `Theme` tokens, `RoundedBox`, `gui.rich_text`
  Markdown painting, the shared `gui.chat_composer.ChatComposer`, the three
  `gui.window_controls` title-bar buttons, and a centred conversation column. A
  left sidebar holds New scene / Open a model or scene… / Save the scene… /
  Export OBJ…, the figure presets, the prop catalog, and the pose presets; a
  viewport previews the current render (a `tk.PhotoImage` scaled through
  `gui.image_preview`, with a wireframe toggle); a right column lists the objects,
  the selected figure's bones, and the ± X/Y/Z pose buttons; and the composer at
  the bottom is the same command box the CLI exposes. Long work (a render, a
  model load) runs on a worker thread whose result is handed back through a
  **queue the UI thread drains** (Tk is not thread-safe). The honesty line is in
  the transcript from the first moment, so the window never overstates what it
  renders. Reachable from the composer's **＋** menu (**Scene Studio — build,
  pose, and render a 3D figure…**), whose sidebar action is hidden; the headless
  twin is `python -m cli scene3d`.
- `cli/scene3d.py` — the Scene Studio CLI, the headless twin of the window:
  `status`/`figures`/`props`/`materials`/`primitives`/`poses`/`list`/`help`/
  `new`/`add-figure`/`add-prop`/`add-primitive`/`pose`/`pose-preset`/
  `clear-pose`/`frame`/`orbit`/`render`/`demo`/`save`/`export-obj`/`open`/
  `command` (`python -m cli scene3d …`, wired in `cli/menu.py` as `run_scene3d`
  and in the menu as *Scene Studio: build, pose, and render a 3D figure locally*
  plus a second entry to render the built-in figure to a PNG). It drives the
  *same* `gui.scene3d.SceneStudioService` the window drives, so the CLI and the
  window share one scene and one renderer -- no scene logic is reimplemented here.
  The working scene is **stateful across invocations**: each command loads
  `working.faydscene`, acts, and saves it, so `add-figure` then `pose-preset`
  then `render` build one scene. `--json` (per subcommand, like `cli/docs.py`)
  gives machine-readable output, and `demo` builds and renders a whole scene in
  one call. Exit codes: `0` success, `2` invalid arguments, `3` nothing to pose
  (no figure), `4` a file could not be read or written, `5` an unexpected
  failure. `core/paths.py` gains `scene_studio_dir`/`scene_studio_scenes_dir`/
  `scene_studio_renders_dir`/`scene_studio_library_dir` (all under the
  git-ignored `data/scene3d`), so a saved scene or an imported mesh never dirties
  the working tree.
- `core/document_reader.py` — read text out of a Word file with no third-party
  dependency: a `.docx`/`.docm` is an Office Open XML package (a ZIP holding
  `word/document.xml`), read through **`core/docx_extract.py`** (Stage 2B), which
  owns the untrusted-ZIP handling — archive resource limits (member count,
  over-large part/member/total), encrypted/legacy OLE detection, malformed-package
  reporting — and returns ordered **paragraphs and table rows** (a heading carries
  a level) into a `DocumentText`. Legacy `.doc`
  and `.rtf` are refused with a "save as .docx" hint instead of being scrambled.
  Plain `.txt`/`.md` are read with **safe encoding detection** (a BOM, then
  strict UTF-8, then a short list of legacy encodings; a mis-decoded file raises
  rather than filling with U+FFFD). Large files are streamed line by line up to
  `MAX_TEXT_CHARS` with an incrementally-decoded, strictly-checked codec, and
  `DocumentText.truncated` / `DocumentText.encoding` report a capped read and the
  codec honestly. A digital `.pdf` is read **page by page** through
  `core.pdf_extract` (the optional `pypdf` extra); `DocumentText.page_numbers`,
  `DocumentText.scanned`, and `DocumentText.ocr_pages` carry the page split and
  the OCR provenance (which pages came from OCR). A scanned PDF with no
  extractable text falls back to the separate optional OCR path — either the
  Stage 3 per-page pipeline (`core.pdf_ocr`, enabled with an `OcrConfig` or an
  `ocr_engine`) or the simple whole-file `ocr` callable — and a
  `NormalizationError` is raised only when a requested normalization fails.
  `read_document(..., normalize=..., encoding=..., password=..., ocr_config=...,
  ocr_engine=...)` applies
  `core/text_normalize`, pins the codec, and decrypts a protected PDF. All lazy
  imports; the base install pulls nothing new and no document is ever executed.
- `core/pdf_ocr.py` — the **optional OCR path for scanned PDFs** (Stage 3), off
  unless a caller enables it, so the base install imports nothing from the OCR
  extra. `OcrConfig` is the one validated set of knobs (`enabled`, `languages`,
  `dpi`, `batch_size`, `max_pages`, `max_pixels_per_page`, `max_page_dimension`,
  `time_budget_seconds`, `max_temp_bytes`, `min_chars_per_page`, `retries`).
  `page_needs_ocr` flags a page whose native text is thinner than
  `min_chars_per_page` (a scan, or a bare page number); `extract_pdf_pages` runs
  native extraction first and OCRs **only** those pages — a page with real text
  is never sent to OCR and never overwritten — and returns an `OcrPdfResult`
  carrying every page's text plus `ocr_pages` (provenance), `failures`
  (per-page, never fatal), `skipped_pages` (a cap or the time budget was hit),
  and `languages_used`. The default engine is `TesseractOcrEngine` (maintained
  Tesseract): `pypdfium2` rasterises in memory (no external poppler) and
  `pytesseract` drives the engine. Limits are honest — the raster is refused
  *before* allocation if it exceeds the pixel/dimension caps, the temp PNG is
  measured against `max_temp_bytes` before it is written and removed after, and
  a transient page failure is retried `retries` times. `check_raster_limits` and
  `_write_bounded_png` are split out so the guards are testable without the
  optional packages. Language data is required separately: `usable_languages` /
  `resolve_languages` intersect the requested codes with what Tesseract has and
  report the missing model by name, so Arabic + English work only when
  `tesseract-ocr-ara` / `tesseract-ocr-eng` are installed. OCR reads pixels; it
  never executes the document. The **system half** has an installer of its own,
  mirroring `core.speech`'s: `ocr_install_plan(languages=…)` returns an
  `OcrInstallPlan` (a platform package-manager command — apt/dnf/pacman/apk,
  `brew install tesseract tesseract-lang`, `winget install -e --id
  UB-Mannheim.TesseractOCR`, or `choco`) with an honest `hint` when the app knows
  none, and `install_ocr_engine(runner=…, languages=…)` runs it through an
  injectable runner (never raises) and re-checks `tesseract_available()`.
  `parse_ocr_languages` is the one parser (`"ara+eng"` → `("ara","eng")`, empty →
  `DEFAULT_OCR_LANGUAGES` = English + Arabic), `ocr_package_names(manager,
  languages)` is the one place the engine *and* the per-language trained-data
  packages are named per manager (Debian `tesseract-ocr-ara`, Fedora
  `tesseract-langpack-ara`, Arch `tesseract-data-ara`, Alpine
  `tesseract-ocr-data-ara`; macOS's single `tesseract-lang` and Windows' installer
  cover every language), and `missing_ocr_languages` reports which requested codes
  Tesseract cannot actually see — so the install fetches the **language data in
  the same run** rather than leaving the user to discover `tesseract-ocr-ara`
  separately (the exact dead end this closes), and an install that leaves Arabic
  missing says so honestly. `missing_ocr_python_packages` and
  `tesseract_available` split the two halves so the app installs the pip packages
  first and the engine + data second. `OCR_SYSTEM_PACKAGES_BY_MANAGER` is derived
  from `ocr_package_names`, so the plan and the messages cannot disagree.
  (System packages are listed in `OCR_SYSTEM_PACKAGES`; the extra is `[ocr]`.)
- `core/optional_deps.py` — the **optional-feature installer**, so a user who
  hits "OCR/PDF is not installed" has a next step the app can actually perform.
  It owns, per feature (`pdf`, `ocr`, `docs`), the bundled requirements file, the import
  names to check, and the pip command that works from a source checkout
  (`python -m pip install -r requirements-<feature>.txt`) — because the project
  is **not on PyPI**, the old `pip install fayd-al-ruh[ocr]` hint could never
  work. `status` separates a missing *Python* package (pip can fix) from a
  missing *system* package (Tesseract; pip cannot), so the app never promises an
  install it cannot do; `install` runs the command and returns an
  `InstallResult`, and takes an injected `runner` so it is tested without the
  network. Dependency-free and import-safe. `requirements-pdf.txt` /
  `requirements-ocr.txt` mirror the extras, and the `audiocpp` feature
  (`FEATURE_AUDIOCPP`) points at `requirements-audiocpp.txt` and reports the
  `audiocpp_cli` program and the VoiceTut-TTS GGUF as what pip cannot fetch (it
  declares no Python package, so pip is never named for it). Surfaced as the CLI
  `python -m cli deps [--install pdf|ocr] [--ocr-languages eng+ara]` and the
  window's **＋ → Install OCR support…** entry and the Import Center's **Install
  OCR support…** button; for OCR, `--install ocr` runs the engine step too —
  installing the engine **and its language data** (English + Arabic by default,
  `--ocr-languages` to choose) in one command — and `deps` prints the engine plan
  when only the system half is missing, while both the window and the Import
  Center install whichever half is absent, so the pip packages, Tesseract, and its
  language data are no longer separate dead ends.
- `core/pdf_extract.py` — read text out of a **digital** PDF page by page with
  `pypdf` (maintained, pure-Python, BSD; the optional `[pdf]` extra), imported
  lazily so the base install stays dependency-light. `PdfPageStream` opens and
  validates the document up front (missing dependency, missing file, encrypted
  without a usable password, unreadable page tree, zero pages all raise
  `PdfExtractionError` with a specific reason) and then yields one `PdfPage`
  (its 1-based number, text, `rtl_hint`) at a time, so a 1000-page PDF is never
  held whole; the accumulated text is capped at `DEFAULT_MAX_CHARS`.
  `extract_pdf` is the materialising convenience. Encrypted, malformed, empty,
  and image-only (scanned) PDFs are distinguished, not lumped together: an
  image-only PDF raises a message that points at the OCR stage. `pypdf` only
  *parses* the file -- embedded JavaScript/launch actions are never executed and
  instructions inside the text are never followed. Arabic is recovered as far as
  the format allows (a `ToUnicode` map decodes it correctly; PDFs store glyphs in
  visual order so it is often reversed -- a format limitation, flagged by
  `rtl_hint`, not a bug here).
- `core/docx_extract.py` — read text out of a Word `.docx`/`.docm` (Stage 2B) with
  the standard library only (`zipfile` + `xml.etree`), treating the file as an
  **untrusted ZIP package**. `DocxReader`/`extract_docx` validate up front
  (existence, not a ZIP, an encrypted/legacy OLE header, the archive resource
  limits, a readable `word/document.xml`) and return an ordered `DocxDocument` of
  `DocxBlock`s: paragraphs (a heading style maps to `level` 1-9) and table rows
  rendered as TSV (`table` numbers them), so a table's rows keep their place in
  the flow. Resource limits are honest and configurable: a member-count cap
  (`DEFAULT_MAX_ENTRIES`), a per-member and total *declared*-size cap
  (`DEFAULT_MAX_ENTRY_BYTES`/`DEFAULT_MAX_TOTAL_BYTES`, checked before anything is
  inflated), a cap on `word/document.xml` (`DEFAULT_MAX_PART_BYTES`), and a
  character cap (`DEFAULT_MAX_CHARS`, reporting `truncated`). Only the main body
  is read, so **headers, footers, footnotes/endnotes, comments, text boxes, and
  images are deliberately excluded**; tracked deletions (`<w:delText>`) are not
  read. Macros (`word/vbaProject.bin`) and embedded content are never executed,
  and instructions inside the text are inert. Arabic/English are preserved as
  Unicode characters (no visual-order problem, unlike PDF). A non-ZIP file, a ZIP
  without the document part, malformed XML, an OLE/encrypted file, an
  archive-bomb, an over-large part, and a document with no text each raise
  `DocxExtractionError` with a specific reason.
- `core/text_encoding.py` — dependency-free, explainable text decoding for
  imported files. `detect_encoding` honours a BOM, trusts strictly-valid UTF-8
  only when it decodes to plausible text (so NUL-filled UTF-16 is not mistaken
  for UTF-8), then tries a small ordered set of legacy encodings (Windows Arabic
  `cp1256`, `cp1252`, ISO-8859-6/1, KOI8-R, BOM-less UTF-16), each strict and
  plausibility-checked; `decode_bytes` never uses `errors="replace"`. When
  nothing fits it raises `EncodingDetectionError`, so a decode failure is explicit
  and never silently corrupts a large amount of text. `allow_truncated` tolerates
  a bounded stream prefix that ends mid-character.
- `core/text_normalize.py` — one deterministic, pure pass over imported text:
  Unicode NFC, unified line endings, control-char removal, and whitespace
  collapse. It never removes punctuation, diacritics, or Arabic letter
  distinctions; the Arabic diacritic/tatweel removal + letter folding matching
  `core.rag` is the *opt-in* `fold_arabic` (`--fold-arabic`). Idempotent and
  hash-stable; normalization is applied at the ingestion boundary because it
  changes the content hash (so it is opt-out).
- `gui/attachments.py` — the `+` composer button's brain: `attach_document`
  reads a file through the reader, chunks it, and returns an `AttachmentNotice`
  (success + preview, or the reader's error verbatim); the chunks become
  `Document`s under the `attachment:` namespace and are indexed into the
  assistant's own store, so an answer can retrieve and **cite** them like the
  built-in corpus. `ChatService.attach_file` also writes the file's *whole* text
  into the conversation as a `CONTEXT` turn, so Ultron (no retriever) reads it
  too; detaching (`remove_attachment`), a new chat, and a resume drop that turn
  with the documents. `ocr=True` reads a scanned PDF through the same opt-in OCR
  path, and a scanned-PDF failure names the real next step (enable OCR, or use
  the Import Center) instead of the reader's CLI-only flag. `remove_documents`
  detaches them again. Kept out of the Tk window so the logic is testable without
  a display.
- `core/training_center/` + `gui/training_center.py` / `gui/training_center_dialog.py`
  / `cli/training_center.py` — the **Training Center**: one professional
  learn-and-train workspace over the project's *existing* machinery, reached from
  the composer's **Training** pill beside **Code Studio** (and the sidebar's
  **Training Center** entry), from `python -m cli training-center …`, and from
  the menu's four entries. It is deliberately a **thin composition**, never a
  second implementation: the Tk-free `TrainingCenterService` (`gui/training_center.py`)
  drives the same collaborators the project already has and the window and the CLI
  both drive *that one service*, so they share one review queue, one dataset
  registry, one run log, one knowledge base, and one history. The pieces:
  `core/training_center/records.py` (the durable records -- `LearningExample`
  with the closed status set `pending`/`approved`/`rejected`/`needs_review`/
  `corrected`/`exported`/`used_in_training`, `HistoryEntry`); `providers.py` (the
  `LearningProvider` protocol and its five implementations -- `ManualProvider`,
  `DocumentLearningProvider` over the project's own retriever with citations,
  `CloudLearningProvider` over the existing OpenAI-compatible
  `core.cloud_model` client, `LocalModelLearningProvider` through
  `ai.mouths.build_mouth`, and `CharacterLearningProvider` -- plus
  `build_provider`/`provider_names`/`provider_statuses`, so a surface never
  imports an engine itself); `qa_learning.py` (`LearningReviewQueue`, the durable
  review queue: nothing is trained on unreviewed data, `approve`/`reject`/
  `correct`/`by_status`/`search`/`summary`); `datasets.py` (`DatasetStudio` over
  the real `ml.training.datasets.DatasetBuilder` -- build from approved examples,
  validate, list, export); `jobs.py` (`TrainingJobManager` over the real
  `ml.training.coordinator.TrainingCoordinator`, so a run is started on a worker
  thread with a cancellable `TrainingJob`, feasibility-checked first, and never
  on the interface thread); `dashboard.py` (`build_dashboard`, every figure read
  from the real stores -- never fabricated -- plus `ChartSeries` for the loss/
  perplexity/throughput charts); `resources.py` (the machine's own CPU/RAM/disk
  through `core.model_resources`, with an unreportable figure as ``None``, never a
  zero, and `estimate_training` labelled an estimate); `pipelines.py`
  (`LearningPipeline`/`PipelineStage`/`PipelineRunner`/`PipelineStore` and the
  `STAGE_SPECS` catalogue -- a governed stage such as training is **refused**
  without explicit approval, and an unimplemented stage is reported *unavailable*,
  never run as a no-op); `history.py` (`TrainingHistory`, the joined timeline over
  the project's own records plus a bounded journal, honouring the service's own
  root); `catalog.py` (the one source of truth for what every control does -- a
  `Capability` per control with its title, summary, what it returns, whether it is
  governed, and the exact headless CLI command, in English and Arabic, grouped into
  the fifteen sections); `help.py` (the **bilingual guide** the window's **?**
  control shows, *generated from the catalogue* so it can never describe a control
  differently -- `help_text`/`help_title`/`resolve_language`/`help_capability_count`
  in Arabic and English, the same text the CLI's `training-center help` prints, and
  the gate's `help-matches-catalog` judgement fails if the two drift); and `gate.py`
  (the held-out gate
  `training_center_accuracy` with negative controls -- an unreviewed example is
  refused, an empty dataset is refused, a governed pipeline stage is refused
  without approval, an unavailable capability is reported unavailable, an
  unapproved cloud provider names the real next step, an unreportable resource
  stays ``None``, every catalogue CLI command resolves against the real
  parser, and the help guide documents every control in both languages -- a metric
  in `evaluation`). The window
  (`gui/training_center_dialog.py`) is built the way every other window is built
  (the shared `Theme` tokens, `RoundedBox`, `gui.rich_text`, the shared
  `gui.chat_composer.ChatComposer`, the `gui.window_controls` title-bar buttons --
  the minimize/maximize/close trio **plus a `?` help control** -- a `SidebarColumn`
  of the fifteen collapsible sections, and a
  worker-thread/queue the UI thread drains), and every button's label, one-line
  hint, and hover tooltip come *from the catalogue*, so the window and the
  catalogue can never disagree. The **?** control opens
  `gui/training_center_help.py`'s `TrainingCenterHelpDialog` -- one window kept and
  reused, rebuilt in place by its language switch, right-aligned in Arabic -- and
  `gui.window_controls.install_window_controls` gained an optional `on_help`
  handler (a window that passes nothing keeps exactly the three controls it had,
  so every other window is unchanged); a dialog that opens a child window (this
  help window) is re-themed and re-typed with everything else, and the Training
  Center closes its help window when it closes. Every long operation **streams its detail into the
  window's own chat area while it runs** (never only at the end), exactly like the
  main window: a worker thread only queues each line on a `queue.Queue`, and the UI
  thread's pump drains it into one growing message at a bounded rate (~0.15 s), so
  a fast loop cannot freeze the window. A training run streams its `on_step`
  progress (the first step, the last, and about every tenth between, each naming
  the run, `step N/max (P%)`, loss, steps/s, and an ETA), a pipeline run streams
  each stage's outcome through the runner's `on_stage`, and the bulk
  knowledge-base build streams the build's own progress lines through
  `build_knowledge_base(progress=…)`. `_start_streamed_job` is the one place that
  wiring lives, so every training control streams identically. It adopts
  `ThemedDialog`, so a theme or font change restyles it in place. Every control
  that used to ask for a name in a
  plain text box now offers an **editable dropdown** -- a user picks a real value
  from the list *or* types one -- through the one helper
  `gui/choice_dialog.py`'s `ask_choice`, whose choice lists the service computes
  (`provider_choices`/`mouth_choices`/`character_choices`/`dataset_choices`/
  `run_choices`/`pipeline_choices`/`topic_choices`/`setting_keys`/`setting_value_choices`), so the
  window and the CLI can never disagree about what is on offer. The Training
  Center has **one internet switch** (`web`, off on a fresh install and
  persisted): it governs every path that leaves this machine -- a cloud provider,
  a URL import, and the bulk knowledge-base build -- so turning it on *is* the
  human approval, exactly as the chat's web toggle is for a search. It is
  reachable from the window's **Web** switch beside the message box, the
  *Settings → Turn the internet on or off* entry, and
  `python -m cli training-center web --on|--off` (or `settings --set web=true`);
  `set_web`/`toggle_web`/`web_enabled`/`web_status` are the service API, and
  `TrainingCenterService.provider` rebuilds a cloud provider when the switch
  flips, so a cached unapproved one is never reused. The CLI
  (`cli/training_center.py`) is the headless
  twin (`dashboard`/`catalog`/`settings`/`web`/`providers`/`import`/`sources`/
  `knowledge`/`ask`/
  `review`/`export`/`datasets`/`jobs`/`evaluate`/`pipeline`/`history`/`resources`/
  `gate`, with `--root` and `--json`), driving the *same* service. Exit codes:
  `0` success, `2` invalid arguments, `3` a source/engine is unavailable, `4` a
  gate refused the operation, `5` an unexpected failure. Everything is local and
  governed: a cloud call or a web crawl needs explicit approval (the same
  permission + human-approval gate every other external action uses), no API key
  is ever logged or stored, imported content is treated as data (never an
  instruction), and no model weight is touched except through the project's own
  Phase-6 controlled trainer. Docs: `docs/TRAINING_CENTER.md`.
- `fayd-al-ruh.spec` — PyInstaller; uses `collect_submodules` for `ml`,
  `evaluation`, `ai`, `storage`, `gui` (and `core` is bundled as an imported
  package).

## Conventions

- Concept labels and relations are English (`reservoir`, `is_a`, `measures`,
  `contains`, `drives`, ...); Arabic terms are kept as secondary aliases.
- Seeded confidence is modest and revisable.
- Keep seeds declarative tuples (`CourseKnowledge` / `DisciplineKnowledge`);
  coverage helpers report what an ontology actually carries.
- Add a test per new seed or CLI action; keep the evaluation gate green.

## Jarvis roadmap (delivered)

Layers added on top of the core, each dependency-free and testable on a fresh
clone, each optional so the base system still runs without it:

- Phase 1 — BPE subword tokenizer, conversation memory, RAG documents/retriever,
  grounded assistant with citations and an extractive fallback.
- Phase 2 — speech I/O contracts + voice loop (`core/speech.py`).
- Phase 3 — sandboxed real tools + tool-agent coordination (`core/tools.py`,
  `core/tool_agent.py`).
- Phase 4 — continuous learning from explicit feedback + regression monitor
  (`core/knowledge_update.py`, `core/continuous_learning.py`).
- Phase 5 — optional multimodal perception (`core/vision.py`) and its
  counterpart, optional text-to-image (`core/imagegen.py`): a dependency-free
  PNG renderer with an honest procedural default and a swappable `ImageGenerator`.
- Phase 5b — optional image *editing* from text (`core/imageedit.py`): a
  dependency-free PNG/PPM decoder and a deterministic keyword interpreter that
  changes an uploaded picture from a written instruction, with an honest list of
  the words it did not understand. Wired as the ＋ menu's "Edit an image from
  text…" window (`gui/image_edit_dialog.py`) and `python -m cli image edit`.
- Phase 5c — a *learned* image editor: `core/imagegen_diffusion.py`'s
  `InstructionImageEditor` (InstructPix2Pix) makes semantic changes the keyword
  interpreter cannot — an expression, a pose, the movement — from an instruction.
  The edit window and `python -m cli image edit --backend learned` offer it beside
  the deterministic backend, with a `subtle`/`balanced`/`strong` preset, a
  model-download button, and snapshot undo; the weights download only through the
  approval gate (`python -m cli image edit-model --approve`).
- Phase 6 — Jarvis mode: wake-word gate (`core/wake_word.py`), natural-language
  command routing to sandboxed tools (`core/command_router.py`), persistent user
  preferences (`core/preferences.py`), real system speech engines
  (`core/speech.py`), and the unified listen/route/answer/act/speak loop
  (`core/jarvis.py`, `ai/jarvis.py`, `python -m cli jarvis`).
- Phase 7 — conversational Jarvis: one conversation session per run so follow-ups
  keep context (`core/jarvis.py` + `core/conversation.py`'s
  `last_assistant_message`), plus conversation controls — stop / speak / repeat /
  new conversation / help — matched exactly so a real question is never hijacked
  (`core/jarvis_controls.py`), with a mute state that gates synthesis.
- Phase 8 — persistent Jarvis sessions: the loop uses a `ConversationMemory`
  backed by `JsonStore` under the data directory, so a session survives a restart.
  `JarvisMode.save_session` / `resume_session` / `list_sessions` and the `save` /
  `sessions` controls expose it; the CLI adds `--session <id>` (autosaving) and
  `--list-sessions`.
- Phase 9 — learn from explicit feedback in the loop: `JarvisMode` takes an
  optional `ContinuousLearner` and handles the `that's right` (confirm) and
  `that's wrong, it's ...` (correct) controls. Confirmations and corrections feed
  the last exchange to the learner, and the retriever is re-indexed so a corrected
  statement changes the very next answer. The `--no-feedback` flag disables it, and
  a session with no learner refuses honestly instead of recording dead feedback.
- Phase 10 — read the chat aloud (text to speech): `core/voices.py` is a 16-voice
  catalog (men, women, boys, girls ×4), `core/reading.py`'s `TextReader` speaks any
  text with a chosen voice through the installed system engine, and the window
  gains a per-message "Read aloud" control, a grouped voice menu, an opt-in
  auto-speak flag (all persisted), and `python -m cli speak|voices`. Every voice is
  honestly described as engine settings, not a recording. The engine is a system
  package, so when it is absent the window's sidebar and the CLI offer to install
  it (`install_speech_engine`, `python -m cli speak --install-engine`) instead of
  only naming it, and `python -m cli deps` reports it beside the other features.
- Phase 11 — the Qwen3 speech models (ASR + TTS) for every chat interface:
  `core/qwen_speech.py` adds **Qwen3-ASR** (52 languages, **including Arabic**) and
  **Qwen3-TTS** (expressive, ten languages, **no Arabic**) as real local engines,
  wired into `core/speech.py`'s `load_recognizer`/`load_synthesizer` so the GUI,
  Jarvis, `ai.voice`, `ai.speak`, and every future mouth get them by construction.
  Both run locally through the optional `[qwen-asr]` / `[qwen-tts]` extras (two,
  because the two engines pin different exact `transformers` versions and cannot
  share one environment), the weights are a
  one-time human-approved download under `data/qwen-speech`, and each engine is a
  seam a test injects. Arabic is handled honestly: ASR transcribes it, and TTS
  reads it through the system engine rather than the model. Surfaced as
  `python -m cli qwen-asr|qwen-tts`, the GUI sidebar's three *Qwen3 speech*
  actions, and a status note in the reading-voice picker.
- Phase 12 — the **real** installed voices, not invented ones: `core/voices.py`
  gains `SystemVoice` (a voice the OS reports by name, e.g. `Microsoft Hoda`, with
  a stable `system:<engine>:<name>` key) and `core/speech.py` gains
  `system_voices()` (Windows OneCore/SAPI, macOS `say -v ?`), so the voice menus
  and `python -m cli speak list` show the voices the machine **actually** has —
  grouped by language, Arabic first — instead of the synthetic espeak catalog
  (Adam/آدم, Layla/ليلى), which is now shown below as the fallback. A chosen real
  voice is selected by its exact name in every engine (SAPI `SelectVoice`, OneCore
  `DisplayName`, `say -v`). The reported silent (`0.00 s`) reading is fixed too:
  when the selected Windows engine produces an empty clip (all-OneCore machines
  look empty to SAPI), the sibling engine is tried before the silent stand-in.
  Phase 12b hardens the listing so the real voices cannot hide: the two Windows
  voice stores are **unioned** rather than one being chosen, the WinRT listing and
  availability probe tolerate a non-terminating warning (`$ErrorActionPreference
  ='Continue'` + `try/catch{}`, which used to abort the probe and report "no
  OneCore"), a chosen `SystemVoice` is routed to the engine that reported it
  (`_engine_for_voice`), and the SAPI→OneCore fallback no longer gates on the probe
  — so a machine whose only Arabic voice is OneCore is read aloud even when the
  WinRT probe is a false negative.
- Phase 13 — natural voices, not mechanical ones: every catalog `Voice` (men and
  women alike) carries an intonation range (`espeak-ng` `-P`) and a small word gap
  (`-g`), and the speeds are retuned toward a human conversational rate, so a
  reading has a living sentence melody and a natural word rhythm instead of the
  engine's flat, rushed default. `Voice.espeak_options` emits the two new flags, the
  Windows OneCore SSML carries a catalog voice's `pitch` alongside its `rate` (so
  the four voices of a category stay distinct), and `core/voices.Voice` validates
  the new settings. This is the direct answer to "make the voices read like ordinary
  people, not machines".
- Phase 14 — a real **neural** voice, not a better formant one: `core/piper_speech.py`
  adds **Piper**, a local VITS/ONNX engine that renders speech which sounds like a
  person rather than the robotic `espeak-ng` synthesis. Unlike the system engines it
  needs a model file per voice and unlike Qwen3-TTS it **speaks Arabic**
  (`ar_JO-kareem`), so it is the honest way to give the project a natural Arabic
  *and* English voice while staying on this machine. It satisfies the same
  `SpeechSynthesizer` protocol, maps the catalog's voices onto real Piper voices
  (`spec_for_voice`), and reads a catalog voice's `speed`/`pitch_range` as Piper's
  `length_scale`/`noise_scale`/`noise_w_scale`. Wired into `core/speech.py`'s
  `discover_synthesizer_name`/`load_synthesizer` (preferred once installed, with the
  system engine as the fallback for a language whose voice is not downloaded), the
  optional `[piper]` extra, the CLI `python -m cli piper …`, and the window's
  sidebar, `AGENTS.md` documents it and `tests/test_piper_speech.py` exercises the
  runner seam, the catalog mapping, the prosody, the fallback, and the real render.
- Phase 15 — Arabic that is **spoken, not spelled**: `core/arabic_speech.py` is the
  deterministic, presentation-only pass that fixes the remaining "still robotic"
  report. The neural voice (Piper, Phase 14) was already the *quality* answer, but
  the text it was handed was not speech-ready: every engine reads Arabic *words*
  well and Arabic *symbols* badly, so `25%` lost its unit, `1500 psi` switched the
  engine to an English voice mid-phrase, and `10-20` collapsed to gibberish.
  `prepare_for_speech` spells the numbers in Arabic words (with the real dual /
  plural / singular counting forms, and an oblique form a preposition governs),
  translates a known unit to its Arabic name, reads a range as a range and a
  decimal digit by digit, normalises Arabic punctuation, and drops the decorative
  tatweel. It is gated to Arabic, so English is byte-identical, it never invents a
  unit, and it adds no tashkeel (a wrong vowel mark sounds worse than none). Wired
  into **every** synthesizer, so whichever engine speaks — system, Windows,
  Piper, or Qwen3-TTS's Arabic fallback — the reading is the words a listener
  hears. `tests/test_arabic_speech.py` pins the number words, each measured
  failure, the safety rules, and the wiring.
- Phase 16 — the **local model voice**: the reading engine can now select a voice
  that lives inside a local model, not just a catalog or an OS voice. `core/voices.py`
  gains `ModelVoice` (a stable `model:<engine>:<name>` key, the engine that owns it,
  the language and gender it was reported with, and the `reference` clip a zero-shot
  engine clones) plus `model_voices`/`find_model_voice` and the shared
  `group_system_voices`/`group_model_voices` language grouping. `core/audiocpp_speech.py`
  is the first engine of that kind: **VoiceTut-TTS over audio.cpp** -- a real, local
  GGUF model (`audiocpp_cli`) that speaks natural **Egyptian Arabic** with
  Arabic/English code-switching, the one thing neither the single-voice Piper Arabic
  model nor Qwen3-TTS (no Arabic) could give. It is a full `SpeechSynthesizer`, so
  every mouth and the voice loop use it unchanged, and the text it speaks is prepared
  by `core/arabic_speech` first, so Arabic numbers and units are *spoken, not
  spelled*. The engine and the model download only through the permission + approval
  gates (`install_engine`, `download_model`, `--approve`), and **it is deliberately
  not the silent default** -- it is slower than the system engines on a CPU, so it is
  reached *explicitly* by picking one of its voices, which
  `core.speech._engine_for_voice` routes to it; a machine without it is entirely
  unaffected. Surfaced as `python -m cli audio status|models|voices|install-engine|
  download|say` and the GUI sidebar's *Voices* dropdown, which groups the installed
  system voices, the local model voices, and the synthetic catalog in one place with
  a status line and next step for each. `tests/test_audiocpp_speech.py` exercises the
  catalog, the availability states, the approval gates, the runner seam, the Arabic
  text preparation, the fallback, the voice routing, and the CLI.
- Phase 17 — the reading-voice menu **grouped by source**: the Voices dropdown and
  the Settings panel (and the CLI `python -m ai.speak list` / `python -m cli voices`)
  now list every voice under the name of the source it came from -- *Installed
  Voices (Arabic + English)*, *VoiceTut-TTS (Local Arabic)*, *Piper (Arabic +
  English)*, *Qwen3-TTS (English)*, and the *Synthetic Voices* catalog -- through the
  one `core.voices.voice_sections`. A source shows only the voices its engine really
  reports here (each `voice_list` returns `()` unless the engine and its weights are
  present) and is dropped when empty, so a listed voice is always one that can
  actually speak; the synthetic catalog is dropped whole when no engine can speak it.
  `model_voices()` now unions **all three** local engines, `_engine_for_voice` routes
  a chosen `model:piper:`/`model:qwen3-tts:` voice to its own engine (and
  `load_synthesizer` passes a Qwen speaker through), and a `ModelVoice` carries a
  readable `title` and a `.source`. A source that contributed no voice is replaced by
  one honest note and its real next step (`ChatService.voice_source_notes`,
  `qwen_tts_voice_status`), and a render that returns **no audio** is now named as
  such in the window instead of shown as a `0.0 s` success. `tests/test_voices.py`,
  `tests/test_piper_speech.py`, `tests/test_qwen_speech.py`, and `tests/test_gui.py`
  pin the grouping, the union, the source property, the engine routing, the CLI
  listing, and the honest notes.
- Phase 18 — **Doc's Studio**, the project's vision-language mouth: read *any*
  document -- including a **scanned** PDF or a photographed page -- and answer
  questions about it, with a real **Qwen3-VL** GGUF running locally in this process
  (no server, nothing sent off the machine). `core/docs_model.py` adds the model
  layer (the `qwen3-vl-2b/4b/8b` catalog, `qwen3-vl-4b` default, and the crucial
  fact that a vision model is **two** files -- the language GGUF *and* its
  `mmproj-*.gguf` projector -- so both are resolved, both are required, and the
  two can never be confused); `core/docs_studio.py` is the document engine
  (`load_document` for text/Word/PDF/image, the **scanned-PDF** path that keeps the
  pages `PdfPageStream` yielded before it raised "no extractable text" and renders
  each with `pypdfium2`, `select_pages`, and `build_vision_messages` with
  `image_url` parts); `gui/docs_studio.py` is the Tk-free service the window and
  the CLI share; `gui/docs_dialog.py` is the window, opened from the composer's
  **＋** menu, built with the same theme, composer, rich text, window controls, and
  worker-thread/queue pattern as every other window; and `cli/docs.py` is its
  headless twin (`python -m cli docs status|models|open|text|pages|ask|download`).
  The runtime is the optional `[docs]` extra, the weights are a one-time
  human-approved download under `data/docs`, and every answer is labelled as the
  local vision model's own reading rather than a cited extract.
  `tests/test_docs_studio.py`, `tests/test_docs_cli.py`, and
  `tests/test_docs_window.py` pin the catalog, the two-file rule, the projector
  exclusion, the scanned-PDF render, the page selection, the vision messages, the
  service, the CLI, the ＋-menu wiring, and the real Tk window.
- Phase 18b — Doc's Studio **reads a scanned document's contents, not just its
  image**: a scan has no text layer, so the window used to show only a page image
  and a "ask a question" note -- its content never appeared. `DocsStudioService.read`
  now transcribes the image pages with the fixed `TRANSCRIBE_QUESTION` in
  `batch_pages` batches, the window auto-reads a scanned document when it opens
  (`_maybe_auto_read` → a *contents* row under the honesty header) and offers a
  **Read the document (scanned pages)** button to re-read on demand, and the CLI
  gains `python -m cli docs read`. The reading is remembered on the document, so
  "save the extracted text" saves the transcription too. When the model is not
  ready the window states the real next step instead of a blank-looking document,
  and a scanned PDF whose pages could not be *rendered* now names that reason (the
  missing raster extra) rather than the generic "needs OCR" line that made a scan
  look like an empty file with no explanation. `tests/test_docs_studio.py`,
  `tests/test_docs_cli.py`, and `tests/test_docs_window.py` pin the transcription
  prompt, the batching, the remembered reading, the honest render failure, the CLI
  `read`, and the window's auto-read.
- Phase 18c — Doc's Studio works on **Windows**: the page image was attached to the
  vision model as ``f"file://{path}"``, which looks right but is not a URI. On
  Windows a drive path (``C:\\...``) lands in the URI's *authority* and the path
  stays empty, so ``llama-cpp-python``'s ``urlopen`` looked for the empty path and
  the model failed with ``WinError 3 (cannot find the path '')`` -- the whole
  vision path was unusable on Windows while it happened to work on Linux/macOS
  (where the path starts with ``/``). `core.docs_studio.file_uri` now builds the
  URI with ``Path.as_uri()`` (percent-encoded, drive in the path, empty authority),
  the one form ``urllib.request`` opens on every platform.
  `tests/test_docs_studio.py` opens the built URI with ``urllib.request`` and pins
  that the authority is empty and a space is percent-encoded.

- Phase 19 — the **Scene Studio**, the project's local 3D figure-and-scene
  workspace: build a scene, pose a human figure on a real skeleton, and render a
  picture, all **on this machine** with no GPU, no model download, and no
  network. `core/scene3d.py` is the dependency-free scene model (`Vec3`/`Mat4`,
  `Camera`/`Light`, `Mesh`, `Bone`/`Skeleton` with real forward kinematics and
  skin binding, `SceneObject` that deforms its mesh from the pose, `Scene`);
  `core/scene3d_figures.py` builds a parametric humanoid (four presets, a real
  bone hierarchy, six pose presets, and morphing); `core/scene3d_props.py`
  generates the props, primitives, and material palette in code;
  `core/scene3d_render.py` is a z-buffered CPU software rasteriser with
  Blinn-Phong shading and a wireframe mode that says plainly it has **no GPU, no
  ray tracing, and no commercial render engine**; `core/scene3d_io.py` reads and
  writes Wavefront OBJ/MTL; and `core/scene3d_serialize.py` writes the native
  `.faydscene` (JSON) that keeps the rig, pose, materials, lights, and camera.
  `gui/scene3d.py` is the Tk-free service the window and the CLI share (one
  scene, one renderer, one deterministic command box); `gui/scene3d_dialog.py` is
  the window, opened from the composer's **＋** menu, built with the same theme,
  composer, rich text, window controls, and worker-thread/queue pattern as every
  other window; and `cli/scene3d.py` is its headless twin with a stateful working
  scene (`python -m cli scene3d …`). Everything it makes lives under the
  git-ignored `data/scene3d/`. `tests/test_scene3d.py`,
  `tests/test_scene3d_service.py`, `tests/test_scene3d_cli.py`, and
  `tests/test_scene3d_window.py` pin the geometry, the rig and skinning, the
  renderer, the OBJ/MTL round trip, the native scene round trip, the service, the
  command parser, the CLI, the ＋-menu wiring, and the real Tk window.

- Phase 20 — reasoning by **analogy** (structure mapping): the project can now
  answer "what is this *like*?" the way Gentner's account says a mind does — by
  aligning two relational structures, never two word lists. `core/structure_mapping.py`
  is the dependency-free engine: `StructureEdge`/`Structure` are a named set of
  nodes joined by typed relations, `StructureMappingEngine.map(base, target)`
  searches for the best one-to-one correspondence that obeys **parallel
  connectivity** (a base relation may only be matched by a target relation of the
  same type between the images of its endpoints), and `StructureMapping` reports
  the matched relations, the base relations it could *not* map, the
  `candidate_inferences` it suggests for the target (each a *candidate*, never an
  assertion), relation/node coverage, `systematicity`, and `exact_share`. The
  search is ordered (most-constrained node first), bounded by a state budget so a
  large structure can never hang it, and tie-breaks toward the mapping that aligns
  more nodes. **Node names are never compared**, which is what makes the result an
  analogy rather than a lookup. Two honest additions make it work on real
  knowledge: a small **relational abstraction** (`RELATION_ROLES`/`role_for`) maps
  the ontology's several hundred near-unique relation types ("drives", "causes",
  "triggers") onto a dozen roles, so a shape is recognised across vocabularies
  (an exact type is always preferred when the target offers one, and an
  unclassified relation still matches only itself); and `systematicity` measures
  how *connected* the matched system is, because a connected system is what
  licenses an inference. `core/analogy.py` is the domain layer:
  `structure_from_labels` builds a structure from any group of concepts,
  `neighbourhood_structure` builds a concept's relational neighbourhood (the
  scale at which the project's own graph is rich enough to compare),
  `discipline_structure` builds a whole seeded discipline, and `AnalogyEngine`
  exposes `between`/`between_disciplines`/`between_concepts`/`neighbours_of`/
  `rank_for`. **Honesty by construction**: an `Analogy.is_meaningful` requires a
  shared *system* (two or more matched relations, connected) resting on at least
  one **substantive literal** match — a literal match on a non-taxonomic relation
  — so an alignment built only from role abstractions, or from a shared `is_a`
  (true of almost any pair), is reported but never called an analogy; and the
  engine found the honest limit of the seeds (`test_discipline_structures_share_almost_no_relation_types`):
  the discipline-level seeds share almost no relation types, which is why the
  usable entry point is the concept neighbourhood. `CognitiveController` gains
  `analogize`/`analogies_for`/`analogize_concepts`/`analogous_concepts`, so the
  engine is reachable from the same place as the ontology and its reasoner. The
  real result on the project's own graph: `porosity ~ permeability` maps 9
  relations (8 literal) at full systematicity, and ranks `well_log ~ core_sample`
  — two measuring instruments — as analogous. Wired as the CLI
  `python -m cli analogy disciplines|between|like|discipline` (the headless twin,
  `cli/analogy.py`, with `--json`), the menu entry *Reason by analogy: what a
  concept is structurally like*, and the **evaluation gate**: a held-out
  `ANALOGY_JUDGEMENTS` catalogue (external to the engine, with **negative
  controls**) drives `analogy_accuracy`, a new `MetricSpec` and baseline metric,
  so a regression in analogy is a gate failure. `tests/test_analogy.py` and
  `tests/test_analogy_cli.py` pin the engine (parallel connectivity, one-to-one,
  systematicity, the state budget, role abstraction, the candidate inferences, the
  no-assertion rule), the domain layer, and the CLI.

- Phase 21 — a **learned semantic space**, not a hash: the project's "semantic"
  signal used to be :func:`core.semantic_memory.hashed_embedding`, which scatters
  tokens into buckets, so two words shared a dimension only by accident -- the
  retriever could match a *word* but never a *meaning*, and a synonym that never
  appeared in the seeds matched nothing at all. `core/embeddings.py` replaces it
  with a real **distributional** space learned from the project's own text:
  `cooccurrence_counts` counts which words appear near which, `_ppmi_matrix`
  weights each pair by positive pointwise mutual information, and `_factorize`
  reduces the matrix to `DEFAULT_DIMENSIONS` (128) dense dimensions with a
  truncated SVD (numpy, already a base dependency, imported lazily). Everything is
  deterministic -- the SVD's sign ambiguity is fixed and any sampling is seeded --
  so a space can be cached and compared between runs. `core/tokenize.py` is the
  shared normaliser (`normalize_token` with light Arabic normalisation: strip
  diacritics, unify letters, drop affixes) that both the space and the retriever
  now use, so they cannot disagree about what a token is.
  **Honest by construction**: a space is *learned from text*, so it is only as good
  as the corpus, and `evaluate_held_out` measures that with a real held-out test
  rather than asserting it -- `held_out_split` holds out by **relation** (not by
  entry) so the pairs it checks were never seen as such, and a `SemanticReport`
  reports how much closer related terms sit than randomly paired ones
  (`separation`) and how often a term's true partner is among its nearest
  neighbours. On the project's own corpus: related 0.556 vs random 0.014
  (separation +0.542), the partner in the top-10 for 42.9% of held-out pairs,
  leaks 0. Wired into `core/rag.py`'s `RagRetriever`: when a space is available it
  backs the semantic signal *in the same slot and at the same weight* as the hash
  it replaces (`_load_embeddings`, `_semantic_scores`), so a query about "flow
  through rock" can reach a passage about permeability with no shared word -- and
  the calibrated fused-score scale is unchanged, which is what keeps the
  weak-evidence gate meaningful (raising the semantic weight was tried and
  reverted: a distributional prior is a better *ranking* signal but not evidence
  that the corpus answers the question, and it inflated every in-domain score past
  the web-search threshold). Trained with
  `python -m cli embeddings train` (cached under `data/ml/semantic_space.json`,
  git-ignored, via `core.paths.semantic_space_path`), inspected with `similar` /
  `compare`, and gated by the evaluation's new `semantic_separation` metric so a
  regression in the space is a gate failure. `tests/test_embeddings.py` and
  `tests/test_embeddings_cli.py` pin the counts, the PPMI, the factorisation, the
  held-out split, the honest tiny-corpus limit, the retriever wiring and its
  fallback, and the CLI.

- Phase 22 — **typed relations read from text**, not just co-occurrence: until
  now a text the project had not seeded could only teach the graph that two
  concepts were *associated* (`OntologyLearner.observe` records an untyped
  `associated_with` link between any pair of known concepts in a sentence), so it
  could never learn *how* they relate. `core/relation_extraction.py` reads the
  relation itself: `RelationExtractor` matches a sentence's own verb phrase
  against a pattern table (`_PATTERNS`) mapping to the ontology's real relation
  types -- `is_a`, `measures`, `causes`, `increases`, `reduces`, `contains`,
  `depends_on`, `affects` (`EXTRACTABLE_RELATIONS`) -- in both voices, so "the
  density log measures porosity" and "porosity is measured by the density log"
  both read as `density_log --measures--> porosity` (a passive pattern swaps its
  endpoints, so direction is never lost). **Honest by construction**: it is a
  pattern matcher, not a parser, and it refuses rather than guesses -- each side
  must resolve to *exactly one* known concept (an unknown noun, or a side naming
  two concepts, yields nothing); the object's head is the noun the verb governs,
  so a concept inside a prepositional phrase ("a blowout **in the reservoir**") is
  not read as the object; the head must *end* its phrase, so a modifier ("well" in
  "well control") is not mistaken for the head noun; a relative clause is never
  glued onto the object before it; and a *negated* clause ("does not increase",
  "never increases", "cannot measure", or a trailing ", not flow") asserts nothing
  and is refused, so the reader can never report the opposite of what a sentence
  says. Every candidate carries
  the pattern and the sentence that produced it (`ExtractedRelation.pattern` /
  `.sentence`). `read`/`extract` never touches the graph;
  `apply`/`learn_extracted_relations` is the writing path and folds each
  candidate through `OntologyLearner.observe_relation`, so a typed relation is
  bounded by the learner's ceiling and can never override a seeded one, both
  endpoints must already be concepts, and an identical typed relation is
  reinforced rather than duplicated. The learner's explicit-relation guard is now
  id-based (`_has_explicit` ignores relations the learner itself created), so an
  untyped association and a typed relation coexist and a typed link can be
  reinforced by a later sentence. `merge_extractions` de-duplicates identical
  triples across chunks, and `extract_from_store` streams a whole
  `core.knowledge_base.KnowledgeBaseStore` one chunk at a time (duck-typed through
  the `ChunkSource` protocol, so the extractor does not import the store), so an
  ingested corpus can teach the graph -- `python -m cli relations read|learn|scan|
  types` (`cli/relations.py`, the headless twin; the menu carries *Extract typed
  relations from text (preview, then learn)*). `learn`/`scan` preview by default
  and write only with `--write`. `tests/test_relation_extraction.py` and
  `tests/test_relations_cli.py` pin the active and passive directions, the
  refusals, the head-noun rule, the ceiling, the seeded-relation guard, the
  reinforcement, the merge, the store stream, and the CLI. `EXTRACTION_JUDGEMENTS`
  is the held-out gate -- hand-written sentences *with negative controls*, scored
  by `extraction_accuracy` (a judgement counts only when the extractor reads
  exactly the expected triples, so an over-firing reader fails as surely as one
  that misses), wired into `evaluation` as the `relation_extraction_accuracy`
  metric.

- Phase 23 — **Arabic reaches the concept graph**: the project is Arabic-facing,
  but the symbolic core was English-only, so the Arabic user could not reach it.
  Measured before the fix: of the corpus's own ~30 Arabic glossary terms only ~3
  resolved to a concept, only 18 of 495 concepts carried any Arabic term, and
  `find_concepts("المسامية")` / `("النفاذية")` returned nothing -- an Arabic
  sentence taught and matched the graph no better than a random string.
  `core/tokenize.py` gains the shared normalised *phrase* space
  (`normalize_phrase`, `token_spans`), so a term and a text are compared as whole
  normalised tokens rather than by a `casefold` substring test;
  `core.concept.Concept` stores its terms normalised (and `terms_for(language)`,
  `is_arabic`) so a concept is looked up the same way in either script; and
  `core.ontology.Ontology` gains an Arabic-aware, whole-word span matcher
  (`match_concepts`, `concepts_in`) plus `add_concept_alias`, which adds an alias
  to a frozen concept *in place* keeping its id, so the graph's relations survive
  the new name. Matching a term only at a token's start with a bounded inflection
  (`_token_matches`) keeps "flow" reaching "flowed" without "porosity" matching
  inside "microporosity". `core/petroleum_corpus.seed_petroleum_corpus` now folds
  the corpus's own Arabic glossary onto the concepts it names
  (`_seed_glossary_aliases`), so the ontology and the corpus agree on what a
  concept is called in either language -- the corpus already recorded
  `("porosity", "مسامية")`, and the concept simply never carried it. The learner
  and the ontology-guided retriever read concepts through the same matcher, so all
  three agree. Result: the same Arabic sentence resolves
  `المسامية تزيد النفاذية` to `porosity` and `permeability` end to end. Honest by
  construction: the matcher is deterministic and refuses rather than guesses, and
  it still does not invent an alias for a term the ontology has no node for
  ("oil in place", "gamma ray"). `tests/test_arabic_concepts.py` pins the shared
  normalised space, the article handling, the corpus-glossary seeding, the
  whole-word and inflection rules, the nested-concept rule, and the learner and
  retriever wiring.

- Phase 24 — **polarity: knowing which relations are opposites**: the graph could
  hold a *typed* relation, but nothing knew that ``increases`` is the opposite of
  ``reduces`` (or ``causes`` of ``prevents``), so two sentences saying the
  opposite thing about the same pair -- "waterflood increases recovery" and
  "waterflood reduces recovery" -- looked like two unrelated links rather than a
  contradiction. `core/relation_polarity.py` is the one declarative place that
  fact lives: a relation type carries a **polarity** from a fixed vocabulary
  (``POLARITY``), two types oppose only when they are the two poles of the same
  *axis* (`OPPOSING_PAIRS`), and a *symmetric* relation (``associated_with``,
  `SYMMETRIC_RELATIONS`) is on no axis, so it can never be reported as opposing
  anything. `polarity_of`/`is_symmetric`/`opposes`, `conflicts` (severity = the
  weaker confidence, the two types reported in canonical order), and
  `find_polarity_conflicts` (every opposing pair among a relation collection that
  shares the *same ordered pair* and direction -- so ``A increases B`` does not
  conflict with ``B reduces A``, a different claim). **Honest by construction**:
  an unknown relation type has no polarity and opposes nothing, and only an
  explicitly listed antonymous pair is ever called contradictory. Two existing
  checkers were upgraded to use it. `core/consistency_checker.py` now also reads
  the relation a belief asserts out of its ``metadata`` (``relation_type`` +
  ``source_id``/``target_id``) and calls two beliefs contradictory when they put
  opposite poles on the same ordered pair -- *direction-aware*, so it never calls
  "A increases B" and "B reduces A" contradictory (a free-text verb check could
  not promise that, which is why the earlier statement-level attempt was
  dropped). `core/contradiction_detector.py` treats two evidence records that
  assert *antonymous* relations on the same pair as a contradiction even when both
  set ``supports=True``, and refuses to call two records contradictory merely
  because one flag is set and the other is not when both carry the *same* relation.
  `CognitiveController.find_relation_conflicts` scans the graph (never edits it)
  for opposing typed relations, which is exactly what a text taught through
  `learn_extracted_relations` can produce. Gated by the evaluation's new
  `polarity_accuracy` metric over a hand-written held-out `POLARITY_JUDGEMENTS`
  catalogue **with negative controls** (an unrelated type, a symmetric relation, a
  type against itself), so an over-firing polarity model fails the gate as surely
  as one that misses. `tests/test_relation_polarity.py` pins the vocabulary, the
  antonyms, the symmetric refusal, the direction rule, the determinism, the
  canonical order, both upgraded checkers, the graph scan, and the gate.

- Phase 25 — **the graph's own relations reach the answer**: retrieval returned
  whole *sentences* a document states, but the project also holds a **concept
  graph** whose edges are typed relations (``porosity increases permeability``,
  ``density_log measures porosity``) -- including links a text taught through
  `learn_extracted_relations`. Those links are facts in their own right, and an
  answer that never states them was quietly less complete than the knowledge on
  file. `core/relation_facts.py` reads the relations a question's **own concepts**
  participate in and renders them as a short, deterministic block.
  `RelationFact` (source, relation_type, target, confidence) reads its type's
  underscores as spaces for `statement` and keeps the graph's exact type in
  `describe` (``porosity —increases→ permeability``); `relation_facts` includes a
  relation when **either** endpoint is a concept the question names (so an
  *incoming* link -- "the density log measures porosity", asked about porosity --
  is reachable, not only outgoing ones), de-duplicates by triple, and orders by
  confidence then labels, so the same question always yields the same block;
  `describe_relation_facts` names the block as the *knowledge graph* on purpose,
  so a reader can tell a stored typed link from a cited sentence (different
  provenance). **Read-only and honest by construction**: it never edits the graph,
  never invents a relation, states only the edges the ontology actually carries in
  their declared direction, and returns ``()` (no block) for an unknown concept --
  a question the graph knows nothing about produces nothing rather than a guess.
  `GroundedAssistant.ask` attaches the facts to `AssistantAnswer.relation_facts`
  as **data**, like the citations, so the prose stays the model's or the sources'
  words; `JarvisTurn.relation_facts` carries them (read defensively through
  `getattr`, so every mouth -- even one with no ontology -- is unaffected), and
  `ai/chat.format_turn` renders the block after the answer and before the
  `Sources:` block, with `turn_payload` exposing them for `--json`. The GUI shows
  them for free, because it renders through the same `format_turn`.
  `tests/test_relation_facts.py` pins the lookup, the incoming-relation rule, the
  unknown-question honesty, the determinism, the limit, the de-duplication, the
  rendering, and the assistant wiring.

- Phase 26 — **how two concepts are connected, step by step**: the graph could
  state a direct relation and the reasoner could derive relations that follow from
  the stored ones, but neither answered the question a reader actually asks --
  *"how is porosity connected to recovery factor?"* when there is no single edge
  between them. `core/relation_paths.py` finds the **shortest chain** of typed
  relations between two concepts and returns it as an ordered list of steps.
  `RelationStep` (source, relation_type, target, confidence, `forward`) records
  whether the edge was walked **forward** (source → target, the stored direction)
  or **backward** (target → source), so `describe()` shows the arrow
  (``porosity —increases→ permeability`` vs ``permeability ←increases— porosity``)
  and a reader sees exactly which claims the explanation rests on; `ConnectionPath`
  carries the endpoints and steps, with `hops`, a `confidence` that is the
  **product** of its steps' (a longer or weaker chain is honestly less certain than
  a direct edge, like a derivation), and a `describe()` that prints the header plus
  each numbered step. `find_connection` is breadth-first over the explicit
  relations, walking every edge in **both** directions (so a chain that reaches an
  endpoint through an incoming relation is found too) with a deterministic
  tie-break (by label then relation type), so the same question always yields the
  same path. **Read-only and honest by construction**: it never asserts the path
  back into the graph, never invents an edge, and returns ``None`` for an unknown
  concept, a non-positive hop bound, or two concepts no chain within the bound
  connects -- so "I cannot connect these" is a real answer, and
  `describe_connection` states that absence plainly. `DEFAULT_MAX_HOPS` (3) keeps
  the search bounded and the chain short enough to read. Wired as
  `python -m cli relations connect <a> <b> [--max-hops N] [--json]` (the headless
  twin, with a machine-readable payload carrying `connected`/`hops`/`confidence`
  and each step's `forward` flag). The gate is `connection_accuracy`: a held-out
  catalogue of concept pairs (`CONNECTION_JUDGEMENTS`, hand-written with
  **negative controls** -- an unknown endpoint that must yield no chain) that the
  search must connect exactly when a chain exists and with the expected number of
  hops, so a fabricated link fails the gate as surely as a missed one; added to
  `evaluation/benchmark.py`, `evaluation/runner.py`, and `evaluation/baseline.json`.
  `tests/test_relation_paths.py` pins the direct chain, the backwards walk, the
  product confidence, the zero-hop same-concept case, the honest absence, the hop
  bound, the determinism, and the step rendering; `tests/test_relations_cli.py`
  pins the `connect` command, its JSON payload, its honest absence, and its hop
  bound.

- Phase 27 — **contradictions are reported, not hidden**: `core.relation_polarity`
  could tell that ``increases`` opposes ``reduces``, and `find_polarity_conflicts`
  could find the pairs asserting both -- but a conflict the answer path never
  mentions is one the user never learns about: the graph holds "A increases B" and
  "A reduces B" and the reader is shown whichever retrieval happened to reach.
  `core/relation_consistency.py` turns that scan into an honest, bounded **report**.
  `RelationConflict` (source, relation_type, target, opposing_type, severity) names
  both sides with readable labels and `describe()` renders the disagreement
  (``a —increases→ b vs a —reduces→ b (severity 0.40)``); `relation_conflicts` with
  no question returns the graph's whole history of disagreement, and with a
  question keeps only conflicts whose **either** endpoint is a concept the question
  names (so the answer carries the caveat that matters to it), ordered by severity
  then labels, so the same question always yields the same report.
  `describe_relation_conflicts` uses deliberately neutral wording -- "the graph
  holds both ... and ..." -- because the program does not know which side is right
  and must not imply it. **Read-only and honest by construction**: it never resolves
  a conflict, never picks a winner, never edits the graph, and returns ``()` for a
  consistent graph, no ontology, or a question naming no conflicting concept --
  choosing between two evidenced claims is the user's call, not the program's.
  `GroundedAssistant.ask` attaches the conflicts to
  `AssistantAnswer.relation_conflicts` as **data**, like the facts and citations;
  `JarvisTurn.relation_conflicts` carries them (read defensively through `getattr`,
  so every mouth is unaffected), and `ai/chat.format_turn` renders the warning
  *before* the knowledge-graph block (a caveat belongs above the claims it
  qualifies), with `turn_payload` exposing them for `--json`. The GUI shows them
  for free through the same `format_turn`. Wired as
  `python -m cli relations conflicts [--concept C] [--json]` (read-only). The gate
  is `consistency_accuracy`: a held-out catalogue of hand-written graphs
  (`CONSISTENCY_SCENARIOS`) whose contradiction count must be **exact**, including a
  scenario where an opposite-*direction* claim ("B reduces A") is correctly **not**
  a contradiction -- so a hidden contradiction and a false positive both fail; added
  to `evaluation/benchmark.py`, `evaluation/runner.py`, and `evaluation/baseline.json`.
  `tests/test_relation_consistency.py` pins the detection, the severity, the clean
  graph, the question scoping, the no-ontology case, the neutral rendering, the
  assistant wiring, and the gate; `tests/test_relations_cli.py` pins the `conflicts`
  command, its JSON, and its concept scoping.
- Phase 28 — the reasoning layer **reaches the answer path**: `core/relation_inference.py`
  surfaces the relations the graph *entails* -- the conclusions `core.ontology_reasoner`
  derives from stored edges through its transparent rules -- as evidence for an
  answer, for the first time. Until now `OntologyReasoner`/`ReasoningEngine` were
  reachable only from the controller, so a derivation the program drew never reached
  a reader. `InferredRelation` carries the derived triple, its propagated confidence,
  and the **steps** it rests on (`explain()` renders "well —penetrates→ formation
  (from well —penetrates→ reservoir reservoir —contained_in→ formation)"), and
  `describe_inferred_relations` renders a block **labelled as an inference** -- a
  reader must always be able to tell a claim someone wrote from one the program
  derived. `inferred_relations(ontology, question, ...)` scopes the derivations to
  the concepts the question names (either endpoint), is bounded
  (`DEFAULT_INFERENCE_LIMIT`), drops weak derivations (`DEFAULT_MIN_CONFIDENCE`),
  de-duplicates by triple, and orders deterministically; it never re-labels a
  **stored** relation as an inference, never asserts a derivation back into the
  graph, and returns `()` when nothing is entailed -- so nothing is invented.
  `AssistantAnswer.inferred` and `JarvisTurn.inferred` carry the lines as *data*,
  `ai/chat.format_turn` renders them under the inference label, and `turn_payload`
  exposes them for `--json`. Wired as `python -m cli relations infer "<question>"
  [--limit N] [--min-confidence F] [--json]` (read-only). The gate is
  `inference_accuracy`: a held-out catalogue of hand-written entailments
  (`INFERENCE_JUDGEMENTS`) the reasoner must derive exactly when one exists --
  including negative controls (an unrelated pair, an unknown endpoint) -- so a rule
  that over-reaches fails as surely as one that misses; added to
  `evaluation/benchmark.py`, `evaluation/runner.py`, and `evaluation/baseline.json`.
  `tests/test_relation_inference.py` pins the derivations, the steps, the
  determinism, the limits, the confidence floor, the never-relabel rule, the
  labelled block, the negative controls, the gate, and the assistant/Jarvis/format
  wiring; `tests/test_relations_cli.py` pins the `infer` command, its JSON, its
  empty case, and its argument validation.

- Phase 28 — **Hakeem, the scholar of religion and history**: a second companion
  character beside Natasha, on the **same local model** she uses. The task was to
  build a character on the model the companion already speaks through, so
  `hakeem/model.py` is a thin layer over `companion.model` (one catalog, one
  `data/natasha` model folder, the same governed download and client seam) and
  only the *character* and the database differ — a machine that already has the
  companion's weights downloads nothing for Hakeem. `hakeem/personality.py` is his
  stable character: fixed traits and the non-negotiable `BOUNDARIES` that make a
  religious character responsible — respect every faith and never mock or
  denigrate any of them; never proselytise and never declare which religion is
  true; never issue a ruling (fatwa) or a verdict, pointing a personal question to
  qualified scholars; keep scripture, established history, scholarly consensus, and
  personal interpretation clearly apart; state when scholars disagree; never invent
  a verse, a hadith, or a historical fact; refuse to defame a religion or promote
  hatred; and stay honest that he is a virtual character. `COMPARATIVE_METHOD` and
  `HISTORY_METHOD` are his comparison and history methods (each tradition described
  from inside on a shared axis, a comparison **never a ranking**; claims anchored in
  time and place with the kind of source named and contested questions said to be
  contested). Five 0..1 style dials (`formality`, `depth`, `citation`,
  `comparison`, `history`) and a `match`/`ar`/`en` reply-language rule are tunable
  through the CLI, each `*_instruction()` **restating the honesty floor in its own
  text** so a high dial can never be read as licence to drop it; only the settings
  persist, so the character's wording ships with an update. `hakeem/hakeem_agent.py`
  is the one engine (its own SQLite database — a separate file from the
  companion's — durable memory reusing the companion's own manager, isolated
  sessions, a gradual tone, a bounded prompt, and a `caller`/`client` seam so the
  whole scholar runs with **no server and no weights**); a failed reply is never
  stored, a reasoning model's hidden trace never reaches the transcript, and a
  remembered item is never treated as a source. Wired **directly below Natasha** in
  the menu (`cli.menu.run_hakeem`), CLI (`python -m cli hakeem …`), and as a
  **mouth inside the project's own chat** (`ai/hakeem_mouth.py`, the headless twin
  `python -m cli hakeem-chat`) in the window's header model selector, with the
  sidebar action hidden. He is deliberately **not** the cognitive core: nothing in
  `hakeem/` writes to entities, relations, evidence, beliefs, or the knowledge
  graph. `tests/test_hakeem.py` pins the character and its safety floor, the
  dials, the language rule, the memory/session/tone behaviour, the exchange's
  honesty guarantees, the shared-model choice, the CLI, the mouth, and the
  menu/GUI wiring.

- Phase 29 — **Natasha and Hakeem reply in seconds, not minutes**: both characters
  defaulted to the reasoning model `qwen3:4b` with its hidden reasoning trace
  **on** and a 4096-token cap, so a turn spent thousands of tokens thinking before
  it said anything — minutes on a CPU, when the user wanted seconds. The defaults
  are now **speed-first** and the trace is off: `think=False` (so the model answers
  directly), `max_tokens=512`, `context=4096`, `timeout=180`, `history_window=8`,
  `memory_limit=4`, `summary_limit=2`, `context_chars=12000`, and `keep_alive="30m"`.
  Disabling the
  trace is done at **two** levels so neither a runtime nor a template can defeat it:
  `companion.model.thinking_kwargs` sends
  `chat_template_kwargs: {"enable_thinking": false}` to the in-process
  `llama-cpp-python` runtime (the `LlamaCppNatashaRunner` applies it to every
  call), and `companion.model.apply_no_think` appends Qwen3's own `/no_think`
  marker to the system turn — only for a `qwen3` model, only when the trace is off,
  idempotently, and never to a message list with no system turn — for a build whose
  template ignores the flag. `core.coder_model.OllamaCoderClient` gains two optional
  settings, `num_ctx` and `keep_alive` (Ollama's `num_ctx` and `keep_alive`), so the
  window stays fixed and the model is not unloaded between turns; both are unset by
  default, so every existing caller is untouched. The in-process runner also raises
  `n_batch` (bounded by `n_ctx`), because llama.cpp's small default batch is the
  other half of a slow first reply. `qwen3-1.7b` joins the catalog as the fastest
  option on a slow CPU. Both CLIs expose the knobs — `--think`/`--no-think`
  (tri-state: leave the default, restore the deep reasoning, or force the fast
  path), `--max-tokens`, `--context`, `--threads`, and `--context-turns` — and
  `status` prints a `speed` line naming which is in force. `--think` (or
  `FAYD_NATASHA_THINK`/`FAYD_HAKEEM_THINK`) restores the deeper reasoning when a
  user wants it and can wait. `tests/test_companion.py` and `tests/test_hakeem.py`
  pin the fast defaults, the two trace switches, the new Ollama settings, and the
  CLI flags; `strip_thinking` still guards the transcript, so a trace that slips
  through is never shown.

- Phase 30 — **a dedicated chat window per answering model**: the composer's
  model row used to *switch* the single shared conversation's mouth, so talking to
  Ultron and then to Hakeem meant one transcript and one reading voice for both.
  Now each of the seven chips opens that model's **own** window, with three
  controls down its left side that belong to the mouth and survive a restart:
  its **logo** (clickable to upload any picture, with a reset to the default
  badge, beside an editable **name**), the **reading voice** exclusive to it
  (changing it here never changes the main window's), and the **language model**
  it answers with, chosen from the project's full catalog. `core/language_models.py`
  is the one **unified catalog**: every GGUF model the project names (Ultron's,
  Vision's, Banner's, the companion's, the trained checkpoint) and every cloud
  provider model in one list, **de-duplicated by identity** so the same weights
  reachable from two engines are one entry carrying all its `engines`, each with
  its real availability and the real next step. `core/mouth_profile.py` persists
  one profile per mouth (name, logo, voice, model) through `JsonStore`, copying a
  chosen logo into the git-ignored `data/characters` and falling back to the
  default when a saved voice or model has left the catalog. `ai/mouths.py` is the
  one `(mouth, model key) -> assistant` factory: it resolves the choice to its
  exact GGUF file (or cloud provider + model) and hands it to the mouth's own
  loader, so a model picked from another engine's catalog reaches the right file.
  `gui/model_chat.py` is the Tk-free per-mouth service (its own session, its own
  `TextReader`, so the voice is exclusive); `gui/model_chat_dialog.py` is the
  window, built with the same theme, composer (microphone included), rich text,
  window controls, and worker-thread/queue pattern as every other window;
  `ChatService.set_mouth_model`/`mouth_model` keep the choice in force for the
  mouth that is answering and rebuild it at once when it is the live one; and
  `cli/model_chat.py` is the headless twin (`python -m cli model-chat …`) driving
  the *same* service. `tests/test_model_chat.py` pins the catalog (the shared
  GGUF list, the honest availability, the dedup), the profile store (per-mouth
  isolation, the logo copy and reset, the stale-choice fallback), the factory,
  the service, the CLI, and the real Tk window; `tests/test_gui_design.py` pins
  that each chip opens that model's window and leaves the main conversation
  untouched.

Every phase keeps the four hard gates green and never lets the model widen its own
authority: the sandbox, the groundedness gate, the explicit-feedback rule, and the
regression monitor each can refuse a change.

- Phase 31 — **the per-model windows fit the screen, and maximize leaves the
  taskbar alone**: three refinements to the windows Phase 30 added. The window
  opens at **90% of its former height** (`DEFAULT_HEIGHT`, capped to the work area
  so a small display still shows the composer). Both the left sidebar and the
  conversation carry a **scrollbar that is always visible** -- not one that
  appears only once its content overflows -- so neither column is ever a dead end
  on a short window. And **maximize** now grows the window to the *usable
  desktop* instead of a full-screen takeover: `gui.window_controls` keeps the
  native `state("zoomed")` where the window manager has it (which already fits the
  work area), and where it does not (many X11 desktops) it fills the work area by
  hand through the new `work_area()` lookup -- Windows' `SystemParametersInfo`
  work area (`rcWork`, which excludes the taskbar wherever the user put it), X11's
  `_NET_WORKAREA` via `xprop`, and macOS' `NSScreen.visibleFrame` -- falling back
  to a real full-screen window only where the desktop reports none, and remembering
  the pre-fill geometry so restore returns the window exactly. A full-screen window
  used to cover the taskbar, which is not what "maximize" means.
  `tests/test_window_controls.py` pins the work-area fill, the exact restore, the
  full-screen fallback when no work area is known, the native-zoom preference, and
  the `xprop` parsing; `tests/test_model_chat.py` pins the 90% height, the
  always-visible scrollbars, the work-area clamp, and the window's own maximize.

- Phase 32 — **a studio window per speech engine, with its own voice and mood**:
  the composer's model row gained a *trailing* group of four **speech-engine**
  buttons, ordered right to left from the far right edge and separated from the
  model buttons by a gap -- `Installed Voices (Arabic + English)`, `VoiceTut-TTS
  (Local Arabic)`, `Piper (Arabic + English)`, and `Qwen3-TTS (English)`. Pressing
  one opens that engine's own studio window, where a document is loaded and read
  aloud; the left sidebar holds, top to bottom, (1) the engine's **logo and name**
  (changeable -- upload any picture, or rename the studio), (2) the **reading
  voice**, drawn from **only** the voices that engine really reports here, exclusive
  to that studio and remembered until the user changes it, and (3) the **mood** --
  an emotional state from a catalog of twenty (happy, sad, excited, rapturous,
  in love, angry, calm, and the rest), applied to the voice the moment it is
  chosen and also exclusive. The composer carries a **microphone**. `core/voice_moods.py`
  is the one declarative place a mood lives: a `Mood` names the state and carries
  the `Prosody` that produces it (a pitch offset, a speed multiplier, an
  intonation-range offset, a word-gap offset, an energy multiplier, and a style
  instruction), each field a *delta* or *multiplier* from the chosen voice's own
  settings so a mood layers onto the timbre the user picked, bounded so no setting
  can make speech unreadable. `apply_mood` folds the numeric part onto a catalog
  `Voice`; the engines read the rest through `load_synthesizer`'s `prosody`
  option, which `core/speech.py` now threads into **every** synthesizer -- the
  `espeak-ng` flags (pitch, speed, intonation range, word gap), SAPI's rate,
  the OneCore SSML rate/pitch/emphasis, Piper's `length_scale`/`noise_scale`/
  `noise_w_scale`, and Qwen3-TTS's style instruction -- while the VoiceTut cloning
  engine honestly keeps its reference voice. `ENGINE_MOOD_SUPPORT`/`support_note`
  is the one place that per-engine truth is written down, and the window shows it.
  `core/voice_studio_profile.py` persists each engine's name, logo, voice, and
  mood separately (through `JsonStore`, logos in the git-ignored `data/characters`
  as `voice-<source>.<ext>`, so they never collide with the per-mouth logos), with
  honest fallbacks for a store that cannot be read or a choice that left the
  catalog. `gui/voice_studio.py` is the Tk-free service the window and the CLI
  share (one voice, one mood, one document reader); `gui/voice_studio_dialog.py`
  is the window, built with the same theme, composer, rich text, window controls,
  and worker-thread/queue pattern as every other window; `gui/app.py` opens one per
  engine (`_open_voice_studio`, reusing an already-open one); and
  `cli/voice_studio.py` is the headless twin (`python -m cli voice-studio …`)
  driving the *same* service. `tests/test_voice_moods.py` pins the catalog and the
  bounded prosody; `tests/test_voice_studio.py` pins the profile store (per-engine
  isolation, the logo copy and reset, the stale-choice fallback) and the service;
  `tests/test_voice_studio_cli.py` pins the CLI; `tests/test_voice_studio_window.py`
  pins the real Tk window and the composer row opening it; and `tests/test_voices.py`
  pins the prosody reaching each engine's own flags.

- Phase 31 — **each engine studio reads with its *own* voice, and can fetch what it
  is missing**: the four speech-engine studios (system, audio.cpp, Piper,
  Qwen3-TTS) listed their own voices, but a studio whose voice was never chosen
  still played the *default* voice instead. The cause was that
  `gui/voice_studio.py`'s service never applied an engine voice at all on a fresh
  profile: the reader kept its own default -- the synthetic catalog's `woman-1` --
  and a *local* engine cannot speak a catalog voice (audio.cpp has no reference
  clip to clone, Piper has no matching ONNX file, Qwen3-TTS has no speaker by that
  name), so the engine failed and the reading fell back to the system engine (the
  Windows default voice) instead of the voice the studio offered.
  `VoiceStudioService` now calls `_apply_initial_voice()` in `__init__`: the saved
  voice is honoured while the engine still offers it, otherwise the studio starts
  on the first **real** voice the engine reports (`voice_keys()`, minus the
  synthetic catalog), and the system studio -- the one engine the catalog's
  settings are valid for -- keeps the project's documented
  `core.voices.default_voice()` rather than an arbitrary catalog entry. A second
  gap was closed at the same time: a studio could *offer* a voice it had no way to
  fetch. The service now reports `setup_status()` (a `SetupStatus` separating the
  **runtime** -- a Python extra or audio.cpp's native binary -- from the
  **voices**, each with its own real next step and its own `can_install_runtime`/
  `can_download_voices` flag), `fetchable_voices()` (the voices the engine can
  actually fetch, empty until its runtime is present), and the two governed
  actions `install_runtime()` / `download_voices()` (a `SetupReport`, never
  raised; `approved=True` is the user's click, like every other external action).
  The window gains an **Engine setup** sidebar block -- an honest status line and
  the one button that helps (*Install the engine*, a fetch-voice picker, or
  *Download the voices*) -- run on the worker thread, rebuilding the voice list
  from the engine's real state when it succeeds. The CLI gains
  `python -m cli voice-studio setup|install|download` (the headless twins, `--json`
  for `setup`). Two requirements files and two extras were also incomplete: the
  Piper and Qwen3-TTS (and Qwen3-ASR) downloads use `huggingface_hub`, which was
  not listed in `requirements-piper.txt`, `requirements-qwen-tts.txt`,
  `requirements-qwen-asr.txt`, or the `[piper]`/`[qwen-tts]`/`[qwen-asr]` extras,
  so the download failed with "needs `huggingface_hub`" *after* the user had
  installed the engine -- it is now pinned in all of them. Verified end to end on
  this machine: with the Piper runtime and the Arabic voice installed, the Piper
  studio starts on `model:piper:ar_JO-kareem-medium` and renders real Arabic
  speech, instead of falling back to the default voice.
  `tests/test_voice_studio.py` pins the engine-own default voice (per engine, the
  saved-voice rule, the system studio's catalog exception, and the two setup
  halves); `tests/test_voice_studio_cli.py` pins `setup`/`install`/`download`;
  `tests/test_voice_studio_window.py` pins the setup block in the real window.
  The same investigation closed a latent bug in `core/speech.py` that this feature
  made reachable: `discover_synthesizer_name` picks Piper as soon as *any* voice is
  cached, but `load_synthesizer("piper")` only supplied a fallback when a system
  engine existed -- so a machine with only the Arabic voice and no espeak-ng/`say`
  returned an engine that *raised* on an English reading, breaking `auto`'s promise
  of "always a usable engine" (`test_auto_loader_always_returns_a_usable_engine`).
  The factory now supplies a `SilentSynthesizer` fallback in that case, so the
  reading degrades honestly rather than failing -- while the low-level
  `PiperSynthesizer` still raises when built with no fallback.
  `tests/test_piper_speech.py` pins the degradation.

- Phase 33 — **the per-model windows switch models and add their own**: the seven
  dedicated windows (one per answering mouth) listed the project's language models
  but a *switch* there did not really take effect, and a GGUF file the catalog did
  not name could not be offered at all. Two things changed. First, a window's
  mouth is now the one answering *its own* session: `gui.model_chat.ModelChatService`
  calls `ChatService.activate_mouth(mouth)` on open (a new method beside
  `mouth_model`/`set_mouth_model`, which returns the now-active mouth key and
  raises the mouth's own availability error), so choosing a model there and asking
  a question really uses it -- while the main window's `ChatService` (a separate
  instance, its own session) is untouched. The window reports honestly whether it
  is active (`ModelChatService.active()`/`activation_status()`, drawn into the
  model note); a mouth that cannot load still opens and names the real next step.
  The switch is made to *stick*: `ai.chat.ModelSwitcher` caches each mouth's
  assistant after its first load, so `set_mouth_model` now drops the named mouth
  through a new `ModelSwitcher.invalidate_mouth(mouth)` before reloading it --
  otherwise the reload would hand back the model the mouth was first built with
  (only that mouth is dropped, so the others keep their loaded model). The choice
  is saved *before* the load, so pointing a window at a model whose runtime or
  weights are missing remembers it and reports the next step rather than losing it.
  Second, a window can **add a language model** the user points it at:
  `core/custom_models.py` is a small `JsonStore` registry (`NAMESPACE`,
  `CUSTOM_PREFIX` `custom:`, `CustomModel`, `add_model`/`remove_model`/
  `list_models`/`find_model`/`is_custom_key`) that remembers a `.gguf` file
  **in place** (a multi-gigabyte GGUF is referenced, not copied; a file the user
  later moves is reported unavailable, its real path checked on every read; a bad
  choice raises `ValueError` rather than being stored; a corrupt store reads as
  empty). `core.language_models` merges those entries into the catalog as ordinary
  `LanguageModel`s (a new `custom` flag and a `download_command` field; offered to
  every GGUF mouth, since they share the one runtime), and gains
  `can_download(model)`/`download_model(mouth, key, approved=, progress=)` -- the
  one dispatcher that fetches a chosen model through the **owning engine's** own
  permission + human-approval gate (Ultron's, Vision's, Banner's, or the
  companion's shared folder), so no second download path is written.
  `ModelChatService` gains `add_model` (adds and activates it at once),
  `remove_model`/`can_remove` (forget a `custom:` entry, falling back to the
  mouth's default when it was active), and `can_download`/`download_command`/
  `download_model`; the window's Language-model block gains three controls
  (*Add a language model…* -- a GGUF file picker; *Download the chosen model*,
  enabled only when the chosen model has something to fetch and run on the worker
  thread with approval; *Forget this model*, enabled only for a `custom:` entry),
  and the CLI gains `add-model`/`remove-model`/`download-model` (the headless
  twins, `download-model` needing `--approve`). The retrieval mouth (Jarvis, from
  the sources) has no language model at all, so its window offers **no** *Add a
  language model…* or *Forget this model* action (`ModelChatService.can_add_model()`
  is false there, and the dialog drops the two buttons rather than showing them
  dead). `tests/test_model_chat.py` pins the
  registry (add/refuse/persist/remove/the file that left/a corrupt store), the
  catalog merge and the download dispatch, the service's activation and
  add/remove/download, the switch that drops the cached mouth, the retrieval
  mouth's honest refusal, the CLI commands, and the window's controls;
  `tests/test_chat.py` pins `ModelSwitcher.invalidate_mouth` (a switch rebuilds
  the mouth instead of reusing the cached assistant, and only the named mouth is
  dropped).

- Phase 34 — **a VoiceTut read no longer reloads the model per paragraph**: after a
  user replaced the `voicetut-tts-q8_0` file (the *correct* 1.35 GB Q8_0 package;
  the earlier 606 MB copy was partial) the voices appeared to hang. The file was
  right and the catalog's size was right — the hang was the reader's shape. A
  document is split into paragraph chunks and every chunk was a **separate**
  `audiocpp_cli` process, so each one reloaded the whole GGUF (1.35 GB) before it
  could speak; a long document spent nearly all its time loading weights, which
  reads as frozen. audio.cpp's own `--request-sequence` exists to "run multiple
  JSON requests through one long-lived offline model session", so the reader now
  batches: `AudioCppCliRunner.synthesize_many` sends a whole batch as one sequence
  and matches each output back by its request id (falling back to the files the
  engine produced if it ignores the ids), `AudioCppSynthesizer.synthesize_many`
  prepares each chunk for speech and returns the clips in order (falling back to
  the system engine for the batch, as before), and `core.reading.TextReader.render_many`
  is the one batched entry point beside `render` (an engine without
  `synthesize_many` is simply called once per text, so nothing else changes).
  `gui.voice_studio`'s `read_aloud`/`start_reading` group the chunks with
  `_batch_chunks` (bounded by `BATCH_MAX_CHARS`/`BATCH_MAX_CHUNKS`) and render each
  batch through `_render_group`, so a document is read with a handful of model
  loads instead of one per paragraph — and a stop still takes effect at the next
  clip, because a batch is only a *render* unit, never a playback unit.
  Three further hardenings came out of the same investigation. **A file that is not
  really a GGUF is refused instead of handed to the engine**: `is_valid_gguf` reads
  the `GGUF` magic, `find_model_file` skips a file that fails it (so a truncated
  download or a renamed file can no longer leave a read hanging with no error),
  `download_model` re-fetches a partial file already on disk and refuses a
  still-broken download with the real next step, and `audiocpp_status` names the
  unusable file (`The model file X is not a usable GGUF ...`) rather than reporting
  a bare "no model". **The engine gets more of the machine**: the runner passes
  `--threads` (`_default_threads`, bounded by `DEFAULT_MAX_THREADS`), because
  audio.cpp's own default uses few cores and that is the other half of a slow first
  reply, and a timeout now says so plainly instead of surfacing as a bare hang. The
  batching lives in **one** place -- `core.reading.batch_chunks` (bounded by
  `BATCH_MAX_CHARS`/`BATCH_MAX_CHUNKS`) -- so both the engine studio
  (`gui/voice_studio.py`) and the **seven per-mouth chat windows**
  (`gui/model_chat.py`'s `start_reading`) batch a reading identically, and a batch
  the engine names by id is matched back by id while one that ignores the ids is
  ordered by its trailing **number** (`_clip_sort_key`, so `speech-2` precedes
  `speech-10`) rather than lexically.
  `tests/test_audiocpp_speech.py` pins the GGUF magic check, the skip of a corrupt
  file, the corrupt-model status, the re-fetch of a truncated download, the batch
  that is one runner call, the batch fallback, the bounded thread count, the
  `--threads` argument, the id fallback's number order, and the honest timeout;
  `tests/test_voice_studio.py` pins `_batch_chunks` and the batched read;
  `tests/test_model_chat.py` pins the per-mouth window's batched read and its
  fallback; `tests/test_voices.py` pins `TextReader.render_many` and its fallback.

- Phase 35 — **the whole project answers in milliseconds, and a VoiceTut read in
  seconds**: a performance pass over the hot paths, measured rather than assumed,
  plus the VoiceTut voice fix that had kept its voices silent. Four changes.
  **The concept graph is indexed.** `Ontology.match_concepts`/`concepts_in`/
  `find_concepts` used to rescan every concept's every term on every call, which
  made a single query take ~30 s on the real graph; `core/ontology.py` now keeps a
  token→concept index (rebuilt incrementally by `add_concept`/`add_concept_alias`,
  and by `core/concept.py`'s cached `normalized_terms`), so the same query is
  ~0.006 s with an *exact* equivalence to the old scan (verified term by term, so
  the recall is unchanged — only the cost is).
  **The retriever embeds a query once.** `core/rag.py` re-embedded the same query
  for every document (~160x per ask, once per document in the corpus); it now
  embeds the query once and caches each document's text, terms, and vector, so the
  semantic signal costs one embedding per ask. The per-document cache is
  invalidated per entry (a changed text drops its own row) rather than by a blanket
  generation counter, which had thrown away the whole cache on any write — a real
  correctness-preserving speedup, and the reason a learn-then-ask stayed fast.
  `core/embeddings.py`'s `_cosine` is a single pass over both vectors (with a new
  exported `dot_product`), so scoring no longer walks each vector twice.
  Measured: the answer path went from ~104 ms to ~46 ms per ask.
  **A governed web search reuses one connection.** `core/web_source.py` now goes
  through a pooled `requests.Session` (`_session`) instead of a bare
  `requests.get`, so the connect + TLS handshake (~0.9 s of a 1.3 s call) happens
  once per host rather than once per query.
  **The audio.cpp engine is fast by default and its voices really speak.** Three
  fixes to the same engine. (1) The **resident server is now the default**: a
  per-call `audiocpp_cli` process reloads the whole 1.35 GB model for every
  utterance, so `core/speech.py`'s `load_synthesizer("audio.cpp")` (and therefore
  `core/reading.TextReader`) uses the server whenever the build ships the binary —
  `use_server=False` is the only opt-out, and `core/reading.py`'s `server=None`
  means "auto". Measured on this machine: ~10 s per utterance through a fresh
  process, ~6.6 s through the resident server, and ~4.3 s at the new default step
  count. (2) **Fewer diffusion steps**: `DEFAULT_INFERENCE_STEPS` is now 4 (was 8;
  the model's own default is 32). Wall time is very nearly linear in the step
  count (2→2.4 s, 4→4.3 s, 8→8.6 s for one sentence), so four steps halves the
  wait against eight and keeps the speech intelligible; `steps` is a parameter, so
  the finer or faster setting is one argument away. (3) **The voices were verified
  end to end**: the 19 built-in speakers resolve, `model:audio.cpp:Sarah` renders
  2.64 s of real audio (RMS 3791, peak 20344 — not silence), and the CLI and the
  studio both reach it.   `tests/test_audiocpp_speech.py` pins the server default and
  the per-engine reader flag; `tests/test_web_learning.py` pins the pooled session;
  `tests/test_embeddings.py` pins the per-entry cache.

- Phase 36 — **the graph's multi-hop connections reach the answer path**:
  `core/relation_connections.py` answers the question a reader actually asks when
  two of a question's concepts have no single edge between them -- *how are they
  connected?* `core.relation_paths.find_connection` already walked the explicit
  relations breadth-first and returned the shortest typed chain, but that reasoning
  was reachable only from the `relations connect` CLI, never from an answer, so a
  multi-hop conclusion the program could draw never reached a reader.
  `concept_connections(ontology, question, ...)` finds the shortest chain between
  **each pair of concepts the question itself names** (via
  `Ontology.match_concepts`, de-duplicated by first mention), orders them by
  confidence then fewer hops then label (deterministic), bounds the block
  (`DEFAULT_CONNECTION_LIMIT`), and returns `()` when the question names fewer than
  two concepts or no chain within the hop bound connects them -- "not connected
  here" is a real answer, never a fabricated chain. Each `ConceptConnection`
  carries its hops, its confidence (the product of the steps', like a derivation),
  and each step rendered with the direction it was walked, so a step walked against
  the stored edge is visible; `describe_concept_connections` renders a block
  **labelled as walked, not stored**, so a reader can tell a multi-hop conclusion
  from a single written edge (and from an inference, Phase 28). It is read-only: it
  never asserts a path back into the graph and never invents an edge.
  `AssistantAnswer.connections` and `JarvisTurn.connections` carry the lines as
  *data*, `ai/chat.format_turn` renders them under the label, and `turn_payload`
  exposes them for `--json`. Wired as `python -m cli relations connections
  "<question>" [--limit N] [--max-hops N] [--json]` (read-only). The gate is
  `connection_reasoning_accuracy`: a held-out catalogue of hand-written pairs
  (`CONNECTION_JUDGEMENTS`) the answer-path walk must connect exactly when a chain
  exists **and** with the expected number of hops -- including negative controls (an
  unknown endpoint) -- so a walk that fabricates a chain or returns a wrong-length
  one fails as surely as one that misses a real connection; added to
  `evaluation/benchmark.py`, `evaluation/runner.py`, and `evaluation/baseline.json`.
  `tests/test_relation_connections.py` pins the pairs, the steps, the backward walk,
  the single-concept/unknown/no-chain empty cases, the determinism, the limits, the
  ordering, the labelled block, the negative controls, the gate, and the
  assistant/Jarvis/format wiring; `tests/test_relations_cli.py` pins the
  `connections` command, its JSON, its empty case, and its argument validation.

- Phase 37 — **the graph's causal chains reach the answer path**: the project
  carried a whole causal layer -- `CausalGraph`, `CausalLink`, `CausalChain`,
  `CausalReasoner`, `CausalExplainer`, `core.counterfactual` -- but it was reachable
  only from the `CognitiveController` and the evaluation scenarios: `CausalGraph`
  is empty by default and nothing in the answer path ever consulted it, so a reader
  asking *"why does waterflood increase production?"* got prose, never the
  mechanism the graph can walk. The seeded ontology, however, already states **117
  directed causal edges** (``causes``, ``drives``, ``controls``, ``reduces``,
  ``increases``, ``prevents``, ``influences``, ``affects``, ``determines``,
  ``governs``, ``creates``, ``produces``, ``enables``, ``improves``,
  ``maintains``, ``protects``) that no answer used.
  `core/causal_paths.py` reads those edges as a causal graph and walks the
  **strongest directed chain** from one concept the question names to another,
  rendering it with the project's own `CausalExplainer` wording.
  `CAUSAL_RELATION_TYPES` is a **closed set** so an associative relation
  (`measures`, `contains`, `is_a`) can never be read as a cause -- the single most
  important honesty rule here; `causal_graph_from_ontology` builds the
  `CausalGraph` from those edges only, carrying each relation's confidence and its
  own word for the mechanism. `causal_explanations(ontology, question, ...)` finds
  the strongest chain between **each ordered pair of concepts the question names**,
  in the direction the question's word order implies *and* the reverse (the same
  graph question asked two ways), keeping only chains that run **forward** through
  the causal edges -- so unlike the general relation walk (`core.relation_connections`)
  it **never reverses an edge**: "A causes B" does not license "B causes A". Results
  are ordered by confidence (strongest first), then fewer hops, then cause/effect,
  so the same question always yields the same block; it returns ``()`` when the
  question names fewer than two concepts or no causal chain connects them, so "the
  graph states no causal path here" is a real answer. `describe_causal_explanations`
  renders a block **labelled as directed (cause → effect)**, so a reader can tell a
  causal path the graph states from a general relation chain or a stored single
  edge. It is **read-only**: it never adds a link to the `CausalGraph`, never
  invents a causal edge.
  This phase also **fixed a pre-existing display bug** the wiring surfaced for the
  first time: `CausalExplainer.explain_chain` passed `chain.nodes` (which already
  spans the cause and the effect) into `causal_chain_sentence`, which prints the
  cause and the effect around its ``nodes`` argument, so both endpoints were
  repeated (``a → a → b → c → c``); it now passes only the intermediate concepts.
  `AssistantAnswer.causal_paths` and `JarvisTurn.causal_paths` carry the lines as
  *data*, `ai/chat.format_turn` renders them under the label (so the GUI shows them
  for free, because it renders through `format_turn`), and `turn_payload` exposes
  them for `--json`. Wired as `python -m cli relations causal "<question>"
  [--limit N] [--max-depth N] [--json]` (read-only). The gate is
  `causal_reasoning_accuracy`: a held-out catalogue of hand-written pairs
  (`CAUSAL_JUDGEMENTS`) the answer-path walk must connect exactly when a directed
  causal chain exists **and** with the expected number of links -- including
  **negative controls** (an associative-only pair such as porosity / permeability
  measures, which must yield no cause) -- so a walk that reads an association as
  causation fails as surely as one that misses a real mechanism; added to
  `evaluation/benchmark.py`, `evaluation/runner.py`, and `evaluation/baseline.json`
  (which also gained the missing `connection_reasoning_accuracy` term in `overall`).
  `docs/REASONING_ASSESSMENT.md` is the written assessment this phase answers: the
  reasoning layer's 69 modules, only 5 of which reached an answer before Phases
  28/36/37, and the ordered list of the remaining gaps (uncertainty in answer
  confidence, the groundedness gate, a user-visible reasoning trace, planning/
  decision/belief/temporal reach, cross-session state, and connected-path metrics).
  `tests/test_causal_paths.py` pins the closed causal set, the graph build, the
  single edge, the multi-hop chain, the no-reverse rule, the single-concept/unknown/
  no-chain empty cases, the determinism, the limits, the ordering, the product
  confidence, the labelled block, the endpoint-duplication fix, the negative
  controls, the gate, and the assistant/Jarvis/format wiring; `tests/test_relations_cli.py`
  pins the `causal` command, its JSON, its empty case, and its argument validation.
- Phase 38 — **uncertainty and graph reasoning reach the answer's confidence**:
  `AssistantAnswer` always carried a confidence, but it was computed from the
  retrieved passages **alone** -- `0.7 * top_score + 0.3 * coverage` -- and ignored
  everything else the answer path had just learned: the relations the graph
  *entails* (`core.relation_inference`), the chains it *walks*
  (`core.relation_connections`), the causal paths it *states* (`core.causal_paths`),
  and the claims it holds **contradictorily** (`core.relation_consistency`). So an
  answer resting on a graph-derived mechanism could not read as more confident than
  one resting on a single weak passage, and an answer the graph **contradicts**
  could not read as less -- the exact Gap 4 of `docs/REASONING_ASSESSMENT.md`.
  `core/answer_confidence.py` is now the one place that number is computed.
  `evidence_confidence` is the original formula, kept in one place so the answer
  path and its tests agree on the base term. A graph-derived signal may then fill
  at most `GRAPH_SUPPORT_WEIGHT` (0.25) of the room between the base and certainty,
  and **only when there is a base to fill**: with no retrieved evidence the
  confidence stays `0.0`, so a graph fact can never **manufacture** confidence in an
  answer the sources do not support. The support term is the **maximum** of the
  three signal groups, not their sum -- three weak derivations of one fact are one
  piece of support, not three. Stored contradictions are applied last and
  **multiply** the result down (`CONFLICT_PENALTY_WEIGHT` 0.5, severity summed and
  capped), so a contradiction is never outvoted by derived support and the number
  can never leave `[0, 1]`. The whole breakdown is returned as an
  `AnswerConfidence` (`evidence`, `graph_support`, `conflict_penalty`, `final`,
  `reasons`), so a reader can see exactly which term moved the number and by how
  much -- and `describe()` names the term that moved rather than a bare figure.
  `AssistantAnswer.confidence_report` carries it as *data*, `JarvisTurn` gained
  `confidence` and `confidence_note`, `ai/chat.format_turn` renders the note under
  a label (so the GUI shows it for free, because it renders through `format_turn`),
  and `turn_payload` exposes both for `--json`. `ConfidenceSignal`/`ConfidenceConflict`
  are the minimal shapes a caller (or the gate) can pass when it has the number but
  not the full object. The gate is `answer_confidence_accuracy`: a held-out
  catalogue of hand-written expectations (`CONFIDENCE_JUDGEMENTS`) about how each
  term **must** move the number -- support raises it, a contradiction lowers it, no
  evidence pins it at zero, and the result is always bounded -- including **negative
  controls**, so a model that manufactures confidence, lets a contradiction be
  outvoted, or produces an out-of-range value fails as surely as one that ignores
  the graph; added to `evaluation/benchmark.py`, `evaluation/runner.py`, and
  `evaluation/baseline.json` (overall 0.9790 → 0.9797). `tests/test_answer_confidence.py`
  pins the evidence term, the bounded support, the maximum-not-sum rule, the
  no-evidence-zero rule, the summed-and-capped penalty, the not-outvoted rule, the
  non-negative floor, the report validation and wording, the determinism, the
  assistant/Jarvis/format/payload wiring, and the gate (33 tests).
- Phase 39 — **the groundedness gate gets real teeth**: the gate that decides
  whether model text may be published -- `_is_grounded` in `core/assistant.py` --
  accepted an answer as soon as it shared **one** content term with the evidence.
  So a fluent paragraph could ride one incidental word into a published answer, a
  sentence unsupported by any passage was never noticed, and a model that
  **reversed** a mechanism the graph states (saying *"production drives waterflood"*
  when the graph stores ``waterflood → production``) was published as-is -- Gap 5 of
  `docs/REASONING_ASSESSMENT.md`.
  `core/grounding.py` is now the one place the gate lives. `check_grounding` makes
  three deterministic checks and **fails closed** -- when in doubt the caller falls
  back to the extractive answer, which is always traceable:
  (1) **term coverage** -- at least `DEFAULT_MIN_COVERAGE` (0.3) of the answer's
  content terms must appear in the evidence, not just one, and the ratio scales so
  a long answer sharing a word or two fails; (2) **per-sentence support** -- each
  content-bearing sentence must share a term with the evidence, and a majority of
  unsupported sentences (`DEFAULT_MIN_SENTENCE_SUPPORT` 0.5) fails the gate, so a
  paragraph cannot smuggle in material the sources do not carry; (3) **causal
  direction** -- if the answer states a causal link between two concepts in the
  direction the graph **contradicts** (the graph stores the reverse edge and not
  the forward one), the gate fails, applying the causal layer's own no-reverse rule
  to the model's words. The reversal check is deliberately conservative: it matches
  concepts on whole-phrase word boundaries (so ``pressure`` inside "reservoir
  pressure" is not counted as a second concept), reads both forward markers
  (``drives``) and reverse markers (``caused by``), and only fires when both
  endpoints are known causal concepts and the graph holds the opposite edge alone.
  `GroundingCheck` carries the coverage, the unsupported sentences, the reversals,
  and one readable reason per failed check; `_is_grounded` is kept as a thin
  backward-compatible wrapper. The held-out gate is `grounding_accuracy`: a
  catalogue of hand-written expectations (`GROUNDING_JUDGEMENTS`) with **negative
  controls** -- a fluent paragraph riding one incidental word, a supported sentence
  outnumbered by unsupported ones, a reversed mechanism -- so publishing
  untraceable or reversed text fails as surely as refusing a genuinely grounded
  answer; added to `evaluation/benchmark.py`, `evaluation/runner.py`, and
  `evaluation/baseline.json` (overall 0.9797 → 0.9804). `tests/test_grounding.py`
  pins the check object, the coverage rule, the no-evidence fail-closed rule, the
  per-sentence support (and its half threshold), the word-boundary marker match,
  the nested-endpoint drop, the forward/reverse/reverse-marker cases, the
  association-not-a-reversal rule, the gate with its negative controls, and the
  assistant wiring (32 tests).
- Phase 40 — **the reasoning trace reaches the user**: the reasoning layer was
  *auditable* but not *visible* -- a reader saw the answer and its citations, never
  **how** the answer was reached -- Gap 6 of `docs/REASONING_ASSESSMENT.md`.
  `core/reasoning_report.py` assembles one readable trace from data that was
  already on `AssistantAnswer`: the retrieved evidence, the graph relations the
  answer used, the multi-hop connections, the directed causal paths, any stored
  contradictions, and the confidence breakdown. It invents nothing -- every line
  comes from a value the answer already carried, and a step that contributed
  nothing says ``(nothing)`` rather than being hidden. `ReasoningStep`
  (``label``/``lines``/``derived``) and `ReasoningReport`
  (``question``/``steps``, with ``derived_steps`` selecting only the derivations
  that carry content, ``is_empty``, and a ``describe()`` that opens with *"How
  this answer was reached"*) are the two types; `reasoning_report(...)` is the one
  builder, and `STEP_ORDER` fixes the order so two runs read the same way. The
  trace reaches every surface the answer already reached:
  `AssistantAnswer.reasoning` is set in `GroundedAssistant.ask`;
  `JarvisTurn.reasoning_trace` carries its text, so `ai/chat.format_turn` and
  `turn_payload` render it -- and the GUI gets it for free, because the GUI draws
  turns through `format_turn`. A new Jarvis control, **`why`** (``why``, ``explain``,
  ``show your reasoning``, ``لماذا``, ``اشرح`` -- matched exactly, so a real question
  that merely *begins* with "why" still reaches the assistant), replays the last
  trace on demand and is cleared by a new conversation; `HELP_TEXT`/
  `TEXT_HELP_TEXT` name it. The CLI twin is
  `python -m cli relations why "<question>" [--limit] [--json]`, which answers and
  then prints the same trace. The held-out gate `reasoning_trace_accuracy`
  (`TRACE_JUDGEMENTS`) checks the *shape* of a trace with negative controls -- a
  trace with nothing must read empty, an evidence-only trace must keep every other
  step present-but-empty (never dropped), and a derivation must be labelled derived,
  not stored -- so a trace that invents a step, drops an empty one, or mislabels a
  derivation fails as surely as one that omits real evidence; it is a metric in
  `evaluation/benchmark.py` (`evaluation/baseline.json`, overall 0.9804 → 0.9810).
  `tests/test_reasoning_report.py` pins the step and
  report objects, the fixed order, the honest empty case, the confidence step, the
  assistant wiring, the ``why`` control (both directions -- it matches, and a
  "why does ...?" question does not), the new-conversation reset, the
  `format_turn`/`turn_payload` rendering, and the gate with its negative controls
  (36 tests).
- Phase 41 — **the plan reaches the answer**: the planning layer
  (`Planner`/`Action`/`Goal`/`PlanStep`) was reachable only from the
  `CognitiveController` and the evaluation scenarios, so a *procedural* question
  ("how do I measure porosity and permeability on a core sample?") got a
  definition back, never the ordered procedure the corpus already states (48
  entries carry `procedures`) -- Gap 7 of `docs/REASONING_ASSESSMENT.md`.
  `core/answer_plan.py` closes it. `is_procedural(question)` recognises a question
  that asks *how* (English and Arabic cues), so a definitional "what is porosity?"
  is never read as procedural and never drags a procedure into a definitional
  answer. `match_entry(question)` scores each entry by the content terms it shares
  with the question (its concepts, its relation endpoints, **and its own procedure
  text**), breaks ties on the entry key, and returns ``None`` for a question that
  shares no term -- never a guess. `order_procedure(steps, ...)` runs the corpus's
  own steps through the project's **real** `Planner.order_steps`, so a circular or
  dangling dependency is **refused** with ``ValueError`` rather than silently
  reordered. `answer_plan(question)` builds an `AnswerPlan`
  (``topic``/``source``/``steps`` + a numbered ``describe()``) only when the
  question is procedural *and* an entry with a stated procedure matches it, else
  ``None``. Nothing is executed: the plan is a *reported* artifact.
  The plan reaches every surface the answer already reaches:
  `AssistantAnswer.plan` is set in `GroundedAssistant.ask`; it becomes a new
  `SOURCE_PLAN` step in `core.reasoning_report` (fixed position: after the stored
  claims, before the other derivations, because a plan *is* a derivation), so the
  user-visible trace now shows the procedure too; `JarvisTurn.plan` carries the
  numbered steps, so `ai/chat.format_turn` and `turn_payload` render them (and the
  GUI gets them for free); and `python -m cli relations why` prints them inside the
  trace and in its ``--json``. The held-out gate `plan_accuracy`
  (`PLAN_JUDGEMENTS`) checks the bridge with **negative controls** -- a definitional
  or unrelated question must yield no plan, a circular or dangling dependency must
  be *refused*, and steps given out of order must come back in dependency order --
  and is a metric in `evaluation/benchmark.py` (`evaluation/baseline.json`, overall
  0.9810 → 0.9816). `tests/test_answer_plan.py` pins the procedural cue (both
  languages, and its negative), the ordering through the real planner, the
  refusals, the matching, the ``None`` cases, the trace step, the assistant/Jarvis/
  `format_turn`/`turn_payload` wiring, and the gate with its negative controls
  (30 tests).
- Phase 42 — **the decision reaches the answer**: the decision layer
  (`DecisionEngine`/`UtilityModel`/`RiskModel`/`DecisionExplainer`) was reachable
  only from the `CognitiveController` and the evaluation scenarios, so a
  *decisional* question ("what should I do to increase permeability?") got a
  definition back, never the ranked recommendation the knowledge graph already
  states -- the decision half of Gap 7 of `docs/REASONING_ASSESSMENT.md`.
  `core/answer_decision.py` closes it. `is_decisional(question)` recognises a
  question that asks what to do (English and Arabic cues), so a definitional "what
  is permeability?" is never read as decisional and never drags a recommendation
  into a definitional answer. `direction_of(question)` reads the direction asked
  for (`increase`/`reduce`/`prevent`/`maintain`/`control`), scanned in a fixed
  order so the same question always yields the same direction. The options are the
  graph's own **typed inbound edges** into the concept the question is about,
  restricted to the relation types that match the direction asked for, so an option
  is never offered when the graph says it moves the goal the *other* way -- "what
  should I do to reduce permeability?" returns ``None`` rather than offering an
  edge that increases permeability. Each option is an `Action` that adds the goal
  at a cost of ``1 - confidence``, and a source the graph links to several of the
  question's goals becomes **one** action advancing all of them (the
  multi-objective case the utility model exists for). `answer_decision(question,
  ontology=...)` runs those actions through the project's **real**
  `DecisionEngine.decide` and ranks them with `DecisionExplainer.explain`, and
  returns an `AnswerDecision` only when the question is decisional *and* the graph
  states an option in the direction asked for, else ``None`` -- never a guess.
  Nothing is executed: the recommendation is a *reported* artifact.
  The recommendation reaches every surface the answer already reaches:
  `AssistantAnswer.decision` is set in `GroundedAssistant.ask`; it becomes a new
  `SOURCE_DECISION` step in `core.reasoning_report` (fixed position: after the
  plan, before the other derivations); `JarvisTurn.decision` carries the ranked
  lines, so `ai/chat.format_turn` and `turn_payload` render them (and the GUI gets
  them for free); and `python -m cli relations why` prints them inside the trace
  and in its ``--json``. The held-out gate `decision_recommendation_accuracy`
  (`DECISION_JUDGEMENTS`) checks the bridge with **negative controls** -- a
  definitional, unrelated, or unanswerable question must yield no recommendation --
  and is a metric in `evaluation/benchmark.py` (`evaluation/baseline.json`, overall
  0.9816 → 0.9821). `tests/test_answer_decision.py` pins the decisional cue (both
  languages, and its negative), the direction reading, the ranking, the
  direction-only options, the ``None`` cases, the trace step, the
  assistant/Jarvis/`format_turn`/`turn_payload` wiring, and the gate with its
  negative controls (34 tests).

- Phase 43 — **the belief reaches the answer**: the belief layer
  (`Belief`/`BeliefRevisionEngine`/`ConfidenceModel`/`ContradictionDetector`) was
  reachable only from the `CognitiveController` and the evaluation scenarios, so an
  *evaluative* question ("does acid stimulation increase permeability?") got a
  definition back, never the evidence-weighed verdict the knowledge graph already
  supports -- the belief half of Gap 7 of `docs/REASONING_ASSESSMENT.md`.
  `core/answer_belief.py` closes it: `is_evaluative` (English + Arabic cues,
  anchored to the question's opening) recognises a verdict question, the evidence
  is the graph's own typed edges between the concepts the question names (each an
  `Evidence` record carrying the relation type, so the engine's
  `ContradictionDetector` can spot two antonymous relations on the same pair), and
  the confidence and lifecycle status are the ones `BeliefRevisionEngine.revise`
  actually produced. It is read-only, never invents evidence, and returns ``None``
  rather than a guess. `AssistantAnswer.belief`, a `SOURCE_BELIEF` trace step,
  `JarvisTurn.belief`, and `python -m cli relations why` carry it; the held-out
  gate `belief_accuracy` checks it with negative controls (overall 0.9821 →
  0.9827); `tests/test_answer_belief.py` pins it.

- Phase 44 — **the reasoning reaches the answer BODY, not just the trace**:
  Phases 41-43 let a procedural, decisional, or evaluative question reach the
  planner, the decision engine, and the belief revision engine -- but the bridge
  stopped at the trailing *trace*. The answer **body** was still the retrieval
  template ("Here is what the available sources say about ..."), so the reasoning
  sat in a footer a reader may never open, and the evaluation could pass while the
  prose a user actually reads was unchanged. `core/answer_lead.py` closes that last
  step: `answer_lead(question, plan=, decision=, belief=)` builds the lead
  strongest-first -- procedure, then recommendation, then verdict -- and only the
  first that applies, so a question is never handed two competing leads. Each lead
  is a *named* source (the procedure heading names the corpus entry, the
  recommendation lists the graph's ranked options, the verdict states the claim,
  its confidence, and the edges it rests on), and ``None`` means the question
  warranted no reasoning, so a definitional question keeps its retrieval opening
  and nothing is invented to fill a lead. `core.composition.with_lead(question,
  lead, body)` joins the lead to the cited body, and `grounded_answer(...,
  lead=...)` gained the parameter, so the reasoning opens the answer while the
  evidence still follows -- whether a model wrote the body or the extractive
  fallback did, so neither silently replaces the other. The reasoning is on the
  machine-readable turn too (`JarvisTurn.lead`, `turn_payload["lead"]`). The
  held-out gate `lead_accuracy` (`LEAD_JUDGEMENTS`) checks it with negative
  controls and runs the *real* answer path through the assistant's own ``ask``
  (`answer_for=`), so a regression that left the reasoning in the trace while the
  body kept the template would lower the metric (overall 0.9827 → 0.9832). Two
  related fixes landed with it: the plan bridge's `match_entry` now reads the
  corpus **glossary** (where each term's Arabic alias lives), so an Arabic
  procedural question ("كيف أقيس المسامية؟") matches the entry and reaches the
  planner; and `core.composition.topic_phrase` no longer emits a broken clause
  ("how does porosity relate to permeability" → "porosity permeability").
  `tests/test_answer_lead.py` and `tests/test_answer_plan.py` pin the lead, its
  negative controls, the body check, the Arabic match, and the turn payload.

- Phase 45 — **the timeline reaches the answer** (the temporal half of Gap 7):
  the project carried a whole temporal layer (`TemporalReasoner`, `Timeline`,
  `TemporalEvent`, `TemporalPattern`, `TimePrediction`) but it was reachable only
  from tests, so a question like *"what changed over the session?"* got a
  definition back, never the ordered account of what actually happened.
  `core/answer_temporal.py` closes it: `answer_temporal(question, *,
  conversation=, events=)` reads the one real timeline the answer path already
  holds -- the conversation's own **timestamped turns** -- and runs them through
  the project's real `TemporalReasoner`, so the order is chronological, the
  relation between the last two turns is the reasoner's own
  (`before`/`during`/`simultaneous`...), and any repeating pattern and its
  next-time prediction are the ones `find_pattern`/`predict_next` actually
  produced. It is gated to a *temporal* question (`is_temporal`, `TEMPORAL_CUES`
  in either language), skips `SYSTEM`/`CONTEXT` turns (a system instruction and an
  attached file are not things that happened in the conversation), and returns
  ``None`` rather than a guess when there is no timeline (fewer than two turns, or
  no conversation). `AnswerTemporal` carries the entries, the relation, the
  readable change, the pattern, the prediction, and the language; `span_seconds`
  measures the wall-clock window. The timeline can open the answer as a lead
  (`core.answer_lead`'s `KIND_TIMELINE`, tried after procedure, recommendation,
  and verdict), and it is carried on the machine-readable turn
  (`JarvisTurn.temporal`, `turn_payload["temporal"]`) and in the reasoning trace
  (`core.reasoning_report.SOURCE_TEMPORAL`). The held-out gate
  `temporal_accuracy` (`TEMPORAL_JUDGEMENTS`) checks it with **negative
  controls** -- a definitional or unrelated question, or a temporal question with
  one event, must yield no timeline -- and is a metric in
  `evaluation/benchmark.py` (overall 0.9832 → 0.9836).
  `tests/test_answer_temporal.py` pins the cue gate, the chronological order, the
  latest change, the pattern and its prediction, the conversation source, the
  lead, the body/trace/turn wiring, and the gate with its negative controls.

- Phase 46 — **the structural analogy reaches the answer** (the analogical half of
  Gap 7, and its last isolated engine): the project carried a whole analogical
  layer (`AnalogyEngine`, `StructureMappingEngine`, `Structure`, `StructureMapping`)
  but it was reachable only from the controller, `cli/analogy.py`, and the
  evaluation scenarios, so *"is porosity like permeability?"* got a definition
  back -- or, worse, the belief bridge read its `is ... ?` opening as a verdict
  about a *different* claim ("does porosity increase permeability?").
  `core/answer_analogy.py` closes it: `answer_analogy(question, *, ontology=,
  hops=, limit=)` reads the concepts the question names, builds each one's
  relational neighbourhood, and aligns them with the project's real `AnalogyEngine`
  (through `StructureMappingEngine`), so the comparison that reaches the reader is
  the one the structure-mapping engine actually produced -- its matched relations,
  its systematicity, and its candidate inferences (each a *candidate*, discounted
  by how much of the structure really aligned, and never asserted into the graph).
  It is gated to an *analogical* question (`is_analogical`, `ANALOGY_CUES` in
  either language, over a normalised question so "what is porosity like?" fires
  like an interior "like"), and returns ``None`` rather than a guess when the
  question names fewer than two known concepts. It is **honest by construction**:
  it reports the engine's own `meaningful` verdict even when it is `False` (a pair
  sharing no relational system is said to be *not* an analogy, not dressed up as
  one) and reports what it could **not** map as well as what it could. The
  comparison can open the answer as a lead (`core.answer_lead`'s `KIND_ANALOGY`,
  between recommendation and verdict), and it is carried on the machine-readable
  turn (`JarvisTurn.analogy`, `turn_payload["analogy"]`), in the reasoning trace
  (`core.reasoning_report.SOURCE_ANALOGY`), and in `cli relations why --json`; it
  also stops the belief bridge from answering a comparison as a claim. The held-out
  gate `analogy_answer_accuracy` (`ANALOGY_ANSWER_JUDGEMENTS`) checks it with
  **negative controls** -- a definitional question, an unrelated one, or an
  analogical question naming one concept must yield no comparison, and a pair with
  no shared relational system must be reported as *not* an analogy -- and is a
  metric in `evaluation/benchmark.py` (overall 0.9836 → 0.9841).
  `tests/test_answer_analogy.py` pins the cue gate, the comparison, the honest
  non-analogy verdict, the unmapped report, the lead, the body/trace/turn wiring,
  the belief suppression, and the gate with its negative controls.

- Phase 47 — **learned graph knowledge survives a session boundary** (Gap 8): the
  project carried a whole persistence layer (`KnowledgeStore`, `Snapshot`,
  `Persistence`, `JsonStore`) but it was never wired to the answer path -- the graph
  an answer *read* was rebuilt from the seeds on every process start, so a typed
  relation the architecture **learned** (from a confirmed sentence, an ingested
  document) was gone the next time. `core/knowledge_carry.py` is the bridge:
  `LearnedRelation` keys a relation by its two concepts' **labels** (never an
  internal `CON-…` id, which is regenerated every run, so a record written by one
  run resolves in another); `capture_learned(ontology, learner)` returns the graph's
  *learned* relations **and only those** (a relation counts as learned only when the
  learner created it, so a curated seed is never captured -- it is in every session
  already and restoring it could not change an answer); `restore_learned(ontology,
  learner, records)` replays records through the **same** `OntologyLearner`, so each
  replayed link stays bounded by the learner's ceiling and refuses to touch a seeded
  relation -- a record naming an unknown concept is **reported skipped, never
  invented**, a record whose pair already exists is counted present (never
  duplicated), and a second restore is a no-op. `LearnedKnowledgeStore` is the
  durable wrapper over the `Persistence` protocol (one versioned document under
  `CARRY_NAMESPACE`/`CARRY_KEY`), and an unreadable record is dropped rather than
  crashing the session. **Nothing runs on its own**: capture and restore are explicit
  calls, so a read-only session is untouched. Wired into the answer path:
  `GroundedAssistant` gains `remember_relation()` (writes a relation, drops the
  retrieval cache, captures the learned set), `recall_learned()` (replays the
  previous session's learned relations before the first question) and
  `learn_from_text()` (reads a sentence with the real `RelationExtractor` and
  captures the result); `build_default_assistant(learned=…)` recalls at build time;
  `JarvisMode`'s feedback path feeds a confirmed/corrected statement to
  `learn_from_text`; and `ai/jarvis.build_session` opens the durable store under
  `data/learned-knowledge` (`_learned_store()`, falling back to no carry on a
  read-only data directory), so a CLI/GUI session really accumulates. The held-out
  gate `knowledge_carry_accuracy` (`CARRY_JUDGEMENTS`) checks it with **negative
  controls** -- a curated seed is never captured as learned, a record naming an
  unknown concept is skipped, and a second restore does not duplicate -- and is a
  metric in `evaluation/benchmark.py` (overall 0.984071 → 0.984516). CLI:
  `python -m cli relations carry "<statement>" [--show] [--json]`.
  `tests/test_knowledge_carry.py` pins the record, the seed exclusion, the
  round-trip, the idempotence, the unknown-concept skip, the durable store, the
  assistant wiring, and the gate with its negative controls.

- `core/answer_audit.py` — **the evaluation measures the *connected* answer path,
  not the isolated layer** (Gap 9). Phases 37-47 bridged every reasoning layer to
  the answer (causality, uncertainty, the groundedness gate, the trace, planning,
  decision, belief, temporal, analogy, and the knowledge carry) and gave each
  bridge its own held-out metric — but those metrics mostly exercise the bridge
  **in isolation** (they call `answer_plan`/`answer_decision`/`answer_belief`/...
  directly, or hand the assistant a single question), so a layer that stops
  reaching the *answer object* the user actually receives could still pass. This
  module is the honest answer: it asks the **real assistant** its own questions
  and checks what the answer *object* carries. `answer_layers(answer)` reads the
  optional objects (plan/decision/belief/analogy/temporal/lead/reasoning/
  confidence) and the non-empty tuples (facts/inferred/connections/causal) straight
  off the answer — never guessing, so a layer the bridge produced but the answer
  dropped is simply absent. `AuditExpectation` names the layers a question's answer
  **must** carry (`required`), the layers it must **not** (`forbidden`, the
  negative controls), whether the lead must open the **body** (`body`, not only the
  object), and whether the check must hand the assistant a short probe conversation
  (`timeline`, because a timeline needs at least two turns to order).
  `AUDIT_EXPECTATIONS` is the held-out catalogue: a procedural question must carry
  the plan and the procedure lead, a decisional one the recommendation, an
  evaluative one the verdict, an analogical one the comparison, a temporal one the
  timeline, a connected one the walked connections, a definitional one the graph's
  stored facts — each positive also requiring the trace — while a definitional,
  unrelated, or vague question must carry **no** reasoning layer. `audit_answer`
  runs the real `ask`, reads the layers off the object, checks the two sets, and
  (when asked) that the lead opens the body; a missing answer or a raised error is
  a failure, not a skip. `answer_path_accuracy(expectations, answer_for)` is the
  share of expectations the connected path satisfies; with no `answer_for` the path
  is not measured, so the honest answer is `0.0` rather than a faked pass. It is
  **proven to discriminate**: dropping the lead fails the path (`0.0`), leaking a
  layer into a negative control fails it (`0.9`), and no path scores `0.0` — three
  regressions an isolated-layer metric would have passed. Wired into the evaluation
  as the metric `answer_path_accuracy` (`evaluation/benchmark.py`/`runner.py`/
  `baseline.json`, entering `overall`, 0.984516 → 0.984911).
  `tests/test_answer_audit.py` pins the catalogue, the layer reading, the negative
  controls, the body check, the discrimination, and the honest `0.0`. Phase 49 adds
  `AUDIT_EXPECTATIONS_AR`, the **Arabic-parallel** catalogue (ten expectations, each
  English one twinned with an Arabic question asking for exactly the same layers),
  so a regression that breaks only the Arabic path fails while the English
  catalogue stays green.

- `core/arabic_glossary.py` — **Arabic-first, for real** (Phase 49). The project is
  Arabic-first by design, but the ontology did not reflect it: of 495 seeded
  concepts only **39 carried an Arabic alias**, so an Arabic question reached almost
  none of the graph (the measured symptom: `"هل التحميض يزيد النفاذية؟"` never
  reached the belief layer, `"هل المسامية مثل النفاذية؟"` never reached the analogy).
  `ARABIC_ALIASES` is a curated **English-label → Arabic-term** table (230 entries:
  `porosity → مسامية`, `acid_stimulation → التحميض`, `blowout_preventer → مانع
  الانفجار`, ...); `apply_arabic_aliases` resolves each entry by its **label** --
  never an internal `CON-…` id, which carries a random suffix that changes every run,
  and never a shared alias -- and adds it through `Ontology.add_concept_alias`, which
  **keeps the concept's id**, so every relation that references it survives.
  `_concept_for_label` matches the label exactly (case-folded): resolving by *word*
  matched `acidizing` -- an alias of both `well_stimulation` and `acid_stimulation`
  -- to the wrong concept and silently lost the Arabic term, and
  `test_glossary_resolves_a_label_exactly_not_by_a_shared_alias` pins the fix. The
  pass is idempotent (a term already present is a no-op) and a concept may carry more
  than one Arabic term, so a synonym is added beside the primary one. Honest by
  construction: a label the ontology does not hold is **reported** in
  `GlossaryReport.unknown` and skipped -- nothing is invented -- and
  `missing_arabic_labels`/`arabic_alias_coverage` report the remaining gap (coverage
  rose from **39/495 to 237/495**) rather than hiding it. `has_arabic` is a
  dependency-free script check; `normalize_arabic_term` reuses the project's own
  `core.tokenize.normalize_phrase`. Wired into `CognitiveController.__init__` **and**
  `build_default_assistant` before the retriever indexes the graph, so an Arabic
  question reaches the same concepts an English one does.
  `tests/test_arabic_glossary.py` pins the script detection, the idempotence, the
  unknown-label report, the relation safety, the exact-label resolution, the
  coverage, and that an Arabic question reaches the plan/decision/belief/analogy
  layers while an unrelated one stays plain.
- `core/arabic_prose.py` — the Arabic **output** half (Phase 50). Phase 49 closed
  the input (an Arabic question reaches the graph); the output was still English:
  the language model's training corpus was **0.00% Arabic** and every citable
  document was English, so an Arabic answer's body was English even under an Arabic
  reasoning frame. This renders the graph's own knowledge into Arabic.
  `arabic_label(label, ontology)` resolves a concept label through the ontology's
  aliases first (the Phase 49 glossary plus the petroleum corpus's own glossary),
  then the curated `TOPIC_ARABIC` table (the disciplines, courses, and corpus-entry
  titles -- a *phrase* the concept glossary never held), then returns the English
  label unchanged; it never invents a term, so a Latin identifier the domain keeps
  (`SPE`, `API`) is left alone. `RELATION_ARABIC` maps the seeds' 160 relation types
  onto an Arabic clause (`measures → يقيس`, `prevents → يمنع`), and
  `DEFAULT_RELATION_ARABIC` (`يرتبط بـ`) is the fallback for a relation the map does
  not name, so no edge is silently dropped. `arabic_relation_sentence` renders
  ``"{source} {clause} {target}."``; `arabic_curriculum_sentences`,
  `arabic_corpus_sentences`, and `arabic_procedural_sentences` produce the training
  text (`CORE_ARABIC_SENTENCES` is the Arabic twin of the English general block);
  `arabic_document_lines` and `arabic_document_sections` produce the citable
  documents (one per discipline, course, and corpus entry, so retrieval ranks the
  relevant Arabic text first rather than one large block whose opening names an
  unrelated discipline). It is **additive and presentation-only**: it reads the
  ontology and returns text, writes nothing, and leaves every English block exactly
  as it was. Wired into `ml.llm.corpus.arabic_sentences()` (the corpus's Arabic
  share moved from **0% to ~20%**) and `core.documents._arabic_documents()`.
  Phase 51 adds the **display** seam: `arabic_render(label, ontology)` is the same
  resolution as `arabic_label` but *never leaves a Latin identifier raw* -- a label
  the glossary has not reached is read as the words it is spelled with
  (`injection_pattern` -> `injection pattern`) rather than a code token -- and
  `render_arabic_text(text, ontology)` is the one pass over an assembled Arabic
  text that applies it to every snake_case identifier, so a reasoning layer that
  prints a *label* (the decision's options, the belief's evidence, the analogy's
  mapped edges) cannot leak one into the body. Its identifier pattern mirrors
  `core.composition`'s (Latin-only boundaries, so an Arabic `لـ` prefix does not
  hide the token behind it), it is idempotent, and it is distinct from
  `arabic_label`, which the *training corpus* uses and which must keep returning the
  English label unchanged.
  `tests/test_arabic_prose.py` pins the renderer, the tables, the label resolution,
  the composer bug it exposed, and the corpus/document wiring;
  `tests/test_arabic_identifiers.py` pins the display seam, the reasoning layers'
  Arabic, and the whole-answer leak measurement.

- Phase 48 — **the evaluation measures the connected answer path, not the isolated
  layer** (Gap 9): Phases 37-47 bridged every reasoning layer to the answer and gave
  each bridge a held-out metric, but those metrics mostly exercised the bridge *in
  isolation*, so a layer that stopped reaching the answer the user actually receives
  could still pass. `core/answer_audit.py` closes that: `answer_layers` reads the
  layers off the **answer object** the real `ask` returned, `AuditExpectation` names
  the layers a question's answer must and must not carry (with the lead required to
  open the **body**, and a probe conversation for the timeline), `AUDIT_EXPECTATIONS`
  is the held-out catalogue with negative controls (a definitional, unrelated, or
  vague question must carry no reasoning layer), `audit_answer` runs the real path,
  and `answer_path_accuracy` is the share it satisfies — `0.0` when no path is
  exercised rather than a faked pass. It is **proven to discriminate**: dropping the
  lead scores `0.0`, leaking a layer into a negative control `0.9`, and no path
  `0.0`. Wired into `evaluation/benchmark.py`/`runner.py`/`baseline.json` as the
  metric `answer_path_accuracy` (entering `overall`, 0.984516 → 0.984911), with
  `tests/test_answer_audit.py` pinning the catalogue, the layer reading, the
  negative controls, the body check, the discrimination, and the honest `0.0`. This
  completes the nine gaps of `docs/REASONING_ASSESSMENT.md`; the next step is to
  **widen** the held-out catalogue (parallel Arabic questions, broader negative
  controls, multi-step path metrics) rather than close another gap.

- Phase 49 — **Arabic-first, for real**: the project is Arabic-first by design
  (English code/menus/docs, Arabic as secondary aliases), but the ontology did not
  reflect it -- of 495 seeded concepts only **39 carried an Arabic alias**, so an
  Arabic question reached almost none of the graph. The measured symptom was
  `"هل التحميض يزيد النفاذية؟"` (does acidizing increase permeability?) never
  reaching the belief layer and `"هل المسامية مثل النفاذية؟"` never reaching the
  analogy, because neither `التحميض` nor the Arabic cue resolved. Three pieces close
  it. `core/arabic_glossary.py` (new) is a curated **English-label → Arabic-term**
  table of 230 entries (`porosity → مسامية`, `acid_stimulation → التحميض`,
  `blowout_preventer → مانع الانفجار`, ...), applied through
  `Ontology.add_concept_alias`, which **keeps each concept's id**, so every relation
  survives; it resolves by **label, never by an id** (ids carry a random suffix that
  changes every run), is idempotent, and **reports** a label the ontology does not
  hold in `GlossaryReport.unknown` rather than inventing a concept. A real regression
  was caught and fixed here: resolving by *word* matched `acidizing` -- an alias of
  both `well_stimulation` and `acid_stimulation` -- to the wrong concept and silently
  lost the Arabic term; `_concept_for_label` now matches the label exactly, pinned by
  `test_glossary_resolves_a_label_exactly_not_by_a_shared_alias`. Coverage rose from
  **39/495 to 237/495**, and `missing_arabic_labels`/`arabic_alias_coverage` report
  the remaining gap honestly rather than hiding it. `core/answer_audit.py` gains
  `AUDIT_EXPECTATIONS_AR`, a **ten-expectation Arabic-parallel catalogue** -- every
  English expectation has an Arabic twin asking for *exactly the same layers*, with
  the same three negative controls -- and `test_arabic_catalogue_is_a_true_parallel_
  of_the_english_one` keeps the two from drifting. The metric
  `arabic_answer_path_accuracy` (in `evaluation/runner.py`, `benchmark.py`, and
  `baseline.json`) makes the Arabic path a gate of its own, because a green English
  metric let an Arabic-only regression pass before. The glossary is wired into
  `CognitiveController.__init__` **and** `build_default_assistant` before the
  retriever indexes the graph. `tests/test_arabic_glossary.py` pins the script
  detection, the idempotence, the unknown-label report, the relation safety, the
  exact-label resolution, the coverage, and that an Arabic question reaches the
  plan/decision/belief/analogy layers while an unrelated one stays plain. Gates:
  4165 passed / 200 skipped, ruff clean, mypy 748 files OK, evaluation PASS
  (`overall` 0.984911 → 0.9853).
- Phase 50 — **the Arabic *output* half** (prose + citable documents). Phase 49
  closed the *input*: an Arabic question finally reached the ontology. The output
  was still English, and measurably so -- the language model's training corpus was
  **0.00% Arabic** across `curriculum_sentences` (1139), `corpus_sentences` (836),
  and `procedural_sentences` (146), so the in-project model could not speak Arabic
  at all; and every citable document was English, so an Arabic answer's *body* was
  English even when its Arabic reasoning frame ("هذه خلاصة المصادر عن المسامية") was
  Arabic (measured: 4-7% Arabic letters). `core/arabic_prose.py` (new) renders the
  graph's **own** knowledge into Arabic and closes both: `arabic_label` resolves a
  concept label through the ontology's aliases (the Phase 49 glossary plus the
  petroleum corpus's own glossary) and then a curated `TOPIC_ARABIC` table of the
  disciplines, courses, and corpus-entry titles, falling back to the English label
  for anything it does not hold (a Latin identifier the domain keeps, like `SPE`,
  is left alone -- it never invents a term); `RELATION_ARABIC` maps the seeds'
  relation vocabulary onto an Arabic clause with a **default clause** so an edge the
  map does not name is never dropped; and `arabic_curriculum_sentences`,
  `arabic_corpus_sentences`, `arabic_procedural_sentences`, `arabic_document_lines`,
  and `arabic_document_sections` produce the training text and the citable documents
  (one document per discipline, course, and corpus entry, so retrieval ranks the
  relevant Arabic text first rather than one large block). It is **additive**: no
  English block changes. Wiring: `ml.llm.corpus.arabic_sentences()` joins
  `build_corpus`/`corpus_units` (the corpus's Arabic share moved from **0% to
  ~20%**), and `core.documents._arabic_documents()` joins
  `build_knowledge_documents()`. The wiring exposed a **real bug** in
  `core.composition`: `_SENTENCE_RE` split only before an ASCII capital/digit and
  `complete_sentences` dropped any part not starting with one -- `str.isupper()` is
  `False` for Arabic (the script is caseless), so *every Arabic sentence was silently
  discarded as a fragment*; the splitter and `_starts_sentence` now accept the Arabic
  letter blocks, and `_ARABIC_CONNECTORS` joins an Arabic answer's statements with
  Arabic words instead of `"First, "`. Measured end to end, an Arabic question's
  answer body moved from **4-7% Arabic to 68-100% Arabic** while an English question
  stays English (no regression). One honest regression was caught and fixed:
  `semantic_separation` fell 0.5427 → 0.3564 because `repository_sentences` (a
  catch-all) swept the new Arabic documents into the held-out semantic-space
  evaluation and diluted it; excluding the dedicated `arabic_prose` source there
  restored it exactly. `tests/test_arabic_prose.py` pins the renderer, the tables,
  the label resolution, the composer bug, and the corpus/document wiring. Gates:
  pytest 4190 passed / 200 skipped, ruff clean, mypy 750 files OK, evaluation PASS
  (`overall` 0.9853 unchanged, `semantic_separation` 0.5427 unchanged).
- Phase 51 — **concept identifiers rendered readably in Arabic answers**. Phase 49
  fixed the input (an Arabic question reaches the graph) and Phase 50 fixed the
  *output path* (the corpus and the citable documents are Arabic). A measured battery
  then found the remaining leak: the **reasoning layers** print the graph's own
  concept *labels* in the answer **body**, and a label is snake_case, so an Arabic
  answer carried code tokens -- `shut_in`, `injection_pattern`,
  `blowout_preventer_stack` -- 25 across 8 questions. The leak had **two** causes and
  the phase fixes both. (A) A *rendering* bug: `arabic_label` deliberately returns an
  unknown label verbatim (the training corpus must not invent a term), so a label the
  glossary had no Arabic alias for reached the reader as an identifier. The new
  `core.arabic_prose.arabic_render(label, ontology)` is the **display** counterpart:
  it resolves through the same aliases, and for a label it does not hold it reads the
  *words the label is spelled with* (`injection_pattern` -> `injection pattern`) --
  never a code token, never an invented term -- while still leaving a Latin
  identifier the domain keeps (`SPE`) alone. `render_arabic_text(text, ontology)` is
  the one pass over an assembled Arabic text that applies it to every snake_case
  identifier, with Latin-only boundaries (so an Arabic `لـ` prefix does not hide the
  token behind it) and idempotent. (B) A *coverage* gap: 258 of the 495 seeded
  concepts had **no** Arabic alias at all, so there was no term to render them with;
  the curated `ARABIC_ALIASES` table gained those 258 (grouped by domain --
  geoscience, rock mechanics, reservoir, drilling, completions, stimulation, EOR,
  artificial lift, subsea, safety/environment, economics, computing/mathematics,
  physics/chemistry, professional practice), moving coverage from **237/495 (48%) to
  495/495 (100%)**. The reasoning layers were made language-aware rather than
  English-only: `core.answer_belief` builds its evidence lines in the question's
  language and carries a `language` field; `core.answer_analogy` renders its
  matched/transferred edges and endpoints; `core.answer_decision` carries the
  question's `labels` so the recommendation lead joins them with the Arabic
  connective `و` instead of the English `" and "`; and `core.answer_lead` threads the
  ontology through the procedure/recommendation/verdict/comparison builders and
  renders the assembled Arabic lead. The English path is byte-identical (the English
  recommendation still shows `acid_stimulation`). A new held-out metric
  `arabic_readable_body_accuracy` (in `core.answer_audit.py`'s
  `ARABIC_READABLE_EXPECTATIONS`, `evaluation/runner.py`, `benchmark.py`, and
  `baseline.json`) runs the **connected path** and fails if any identifier survives,
  so a regression is caught on the real answer, not only in a unit test.
  `tests/test_arabic_identifiers.py` pins the renderer, the pass, the reasoning
  layers' Arabic, the English negative control, and the whole-answer leak
  measurement (0 leaks across a 12-question Arabic battery). Gates: pytest
  4206 passed / 200 skipped, ruff clean, mypy 751 files OK, evaluation PASS
  (`arabic_readable_body_accuracy` 1.0000; `overall` 0.9853 → 0.9856).
- Phase 52 — **the causal layer loaded into the controller's own graph**. The
  seeded ontology states **111 directed causal edges** (`causes`, `drives`,
  `controls`, `prevents`, `reduces`, `increases`, ...), and the answer path already
  read them (`core.causal_paths`), but `CognitiveController.__init__` built its
  `CausalGraph` **empty** -- `CausalGraph()` with no links -- so `CausalReasoner`,
  `CausalIntervention`, and `CounterfactualReasoner` all walked nothing on seeded
  knowledge. The gap was invisible because `causal_reasoning_accuracy` **rebuilt** a
  causal graph from the ontology on every call, so the metric exercised the
  *walker*, never the *wiring*, and stayed 1.0 while the controller's graph held 0
  links. `CognitiveController.__init__` now calls
  `core.causal_paths.causal_graph_from_ontology(self.ontology)` and stores the
  result in `self.causal_graph`, so the causal engines run on the seed
  (111 links; 20 two-hop chains such as `waterflood → reservoir_pressure →
  production` and `weight_on_bit → rate_of_penetration → cost`). It is read-only:
  it copies existing edges through the closed `CAUSAL_RELATION_TYPES` set (an
  association such as `measures` can never become a link) and invents none. A new
  held-out metric `controller_causal_accuracy` (in `core.causal_paths.py`,
  `evaluation/runner.py`, `benchmark.py`, and `baseline.json`) walks the graph the
  controller **actually builds**, so an unwired or empty causal layer fails where
  the rebuilt-graph metric did not -- the honesty fix that makes the Phase 52 gap
  measurable rather than hidden. `tests/test_causal_paths.py` gains five tests: the
  loaded graph is non-empty, holds only causal mechanisms, walks the seeded
  `waterflood → production` two-hop chain, and the new metric is 1.0 on the
  catalogue and 0.0 on an empty one.
- Phase 53 — **the internet is an opt-in, not a default**: the last slow path in a
  plain question was the web search. `ai/jarvis.py:build_session` passed
  `web_enabled=not no_web`, so a *fresh* session -- the GUI, `python -m cli chat`,
  `python -m cli jarvis` -- searched the internet on every weak question by
  default: one network round trip (connect + TLS + query + fetch, ~1.3 s before
  Phase 35's pooled session) added to the answer, unasked, and the only way to stop
  it was to know about `--no-web`. Search is now **off by default** and an explicit
  opt-in: `build_session(web=True)` (the CLI's new `--web`, and the GUI's `--web`)
  turns it on, `no_web=True` always wins, and the bare default consults the *saved
  preference* -- `PreferenceRecord.web`, a new field that is `False` on a fresh
  install and on a preferences file written before the field existed, so an upgrade
  never silently starts reaching the network. The `web on`/`web off` control now
  **persists** through a `JarvisMode(on_preference=...)` hook (`build_session`
  wires it to `UserPreferences.update`), so turning it on once keeps it on across
  sessions instead of having to be repeated -- the control was already the natural
  place to decide this, and a decision that is forgotten every restart is not
  really a preference. `tests/test_preferences.py` pins the new field, its
  persistence, and the pre-existing-file default; `tests/test_chat.py` pins that a
  fresh session is off, `web=True` turns it on, `no_web` overrides, and a saved
  choice is honoured on the next session; `tests/test_jarvis.py` pins the control's
  persistence hook.

- Phase 54 — **the internet switch is a button, in every chat window**: Phase 53
  made search an opt-in but the only place to change it was the CLI (`--web` /
  `--no-web`) or the Jarvis `web on`/`web off` control, so a GUI user had no way to
  turn it on or off. Every chat surface now carries one **reciprocal toggle**.
  `gui.chat_composer.WebToggle` is a small `tk.Menubutton` styled like the mode
  pills (hover tint, a `Tooltip`, a `set_state(on, available)` that greys the
  control when the mouth cannot search and a `<Destroy>` that drops its own
  command, exactly like every other composer control), added to the shared
  composer through `ChatComposer.add_web_toggle(...)` and exposed as
  `composer.web_toggle`. `gui.service.ChatService` gains the session-facing API --
  `web_available()` (True only when the *grounded sources* mouth is answering, so a
  language-model mouth honestly offers no switch), `web_enabled()`, `set_web()`,
  `toggle_web()`, `web_status()` -- and `set_web` refuses to enable a mouth that
  cannot search rather than reporting "on" for a session that could not do it.
  `core.jarvis.JarvisMode` gains `web_available`/`web_enabled`/`set_web` and an
  injectable `web_verifier_factory`, so a session built with search **off** can
  still be switched **on** without a restart: the verifier is built lazily on the
  first enable (once, then kept), the choice is persisted through the same
  `on_preference` hook Phase 53 added, and a mode with neither a verifier nor a
  factory reports `False` rather than lying. `ai.jarvis.build_session` wires the
  factory, so the GUI, Jarvis, and every mouth get a live switch. `gui/app.py`
  (the main window) and `gui/model_chat_dialog.py` (each per-mouth window, through
  `gui.model_chat.ModelChatService`) both build the toggle beside the microphone,
  read its state from the live session on open, and refresh it after a click -- so
  the control always shows what is really in force. Honest by construction: only
  the retrieval mouth can search, so a model window's toggle is greyed; the choice
  survives a restart; and a stand-in service with no web API cannot crash a window
  (the wiring reads each member defensively). `tests/test_gui_design.py` pins the
  shared widget (opt-in, the click callback, the greyed state, the command
  released on destroy), the main window's row placement, and the per-model window
  opening from its chip; `tests/test_gui.py` pins the service API (the delegate,
  the persistence, and the language-model refusal); `tests/test_model_chat.py`
  pins the per-mouth window's switch; `tests/test_jarvis.py` pins the lazy verifier
  build, the honest refusal, and the persistence hook.

- Phase 35 — **the answer path and the seed no longer redo work, and the Arabic
  glossary seeds in one pass**: a speed review of the first answer and of startup.
  Three hot spots, each measured before and after. (1) `core/tokenize.py`'s
  `normalize_token` is pure and its inputs repeat heavily (every retrieval
  re-normalises the same document tokens, and corpus words recur across
  documents), so it is now memoised behind a bounded `functools.lru_cache`
  (`_TOKEN_CACHE_SIZE`), which takes it off the profile's top. (2)
  `core/ontology.py` gained `_match_spans`, which walks the reverse prefix index
  **once per token position** instead of scanning every candidate term across
  every position -- the old `match_concepts`/`concepts_in` scanned ~830 candidate
  terms over every position of every document, which was most of a first answer.
  The match set is identical (same `_token_matches` rule, same positional order),
  and the now-dead `_candidate_terms` was removed. (3)
  `core/arabic_glossary.py`'s `apply_arabic_aliases` built a label→concept index
  **once per pass** (`_label_index`) instead of calling `_concept_for_label` (a
  full 495-concept scan) per table entry -- ~1M comparisons at startup, now a
  dict lookup; the entry for a label is refreshed after an alias is added, so a
  label named twice (`acid_stimulation`) still receives both its Arabic terms.
  (4) `core/ontology.py` now owns a cached, case-insensitively keyed **label
  index** (`concept_for_label`): an Arabic answer resolves a label per rendered
  term, and the old `_concept_for_label` scanned all 495 concepts on each call
  (1131 calls, 340k `casefold` calls in one session -- the top of the startup
  profile). The map is refreshed **in place** when a concept is added or widened
  with an alias (a label never changes, so it is never dropped and rebuilt), and
  both `_concept_for_label` (still used by `core/arabic_prose.py`) and
  `apply_arabic_aliases` delegate to it; the duplicate `_label_index` helper is
  gone. Measured on this machine: first answer 1.116 s → 0.139 s, a second
  profile 3.36 s → 0.13 s, `build_session` 0.95 s → 0.25 s, `apply_arabic_aliases`
  ~320 ms → ~7 ms, and `_concept_for_label` no longer appears in the profile. `tests/test_arabic_glossary.py` pins the two-term label;
  `tests/test_ontology.py`/`test_ontology_retrieval.py` pin that the one-pass
  matcher returns what the old scan did.

- Phase 36 — **a VoiceTut read keeps its voice when the resident server drops a
  request, and `say` defaults to the fast path**: the reported "the voices don't
  work" was not the engine (Sarah and Ahmed produce distinct audio) but the
  *path*: the resident server is the default (`use_server`), it is an HTTP
  request into a long-lived process, and when it drops one ("Remote end closed
  connection without response") the engine let that bubble up -- so the caller's
  system-engine fallback spoke the text in the **wrong voice**, with no
  explanation. `core/audiocpp_speech.py`'s `AudioCppSynthesizer` now always builds
  the reliable single-process `AudioCppCliRunner` (`_cli_runner`) beside the
  server and, in `_render_paths`, retries a dropped batch on it before giving up,
  so a server hiccup costs a little time and never the voice; a caller-supplied
  runner (a test's) still propagates its own failure, as before. `cli/audio.py`'s
  `say` was also taking the slow path twice over -- it hard-coded 8 diffusion
  steps (the module's own default is `DEFAULT_INFERENCE_STEPS` = 4) and made the
  resident server opt-in; both now match the module, with `--no-server` as the
  explicit opt-out. **Honest about the engine's real cost**: VoiceTut is a
  diffusion TTS, so on a CPU it is the inference itself that dominates. Measured
  with the engine's own `--metrics`: a 17-word sentence is ~8.3 s of audio in
  ~21 s at 4 steps (RTF ~2.5) and ~11.6 s at 2 steps (RTF ~1.4), and the wall time
  is very nearly linear in the step count. Two steps is therefore 1.8x faster, but
  it also **doubles** the output's zero-crossing rate (5122/s vs 2380/s) -- audibly
  noisier speech -- so 4 stays the default and 2 remains a caller's explicit
  choice. The resident server keeps the 1.35 GB GGUF loaded across a whole read
  (~116 s cold for a 6.5 s batch, ~49 s warm) and the batching in `core.reading`
  keeps it to one load per document; no smaller-quantised package exists upstream
  (only Q8_0 and F16), so the model itself is the floor. The CLI now says so.
  `tests/test_audiocpp_speech.py` pins the retry (the CLI runner answers and the
  system engine never speaks) and the fast `say` defaults.

- Phase 55 — **one operating mode, the project's own model as the default mouth,
  and a real character (personality + memory + learning) per answering mouth**:
  three changes to the window and the mouths. (1) The old **two-mode split** --
  *AI Mode* vs *Jarvics Mode* -- is gone: `gui/modes.py` now declares the single
  mode **`FAYD_MODEL_MODE` = "Fayd Al-Ruh Model"** (`MODES` holds one `ModeSpec`,
  `allows_tools=False`, and `resolve_mode` falls back for the retired `"jarvics"`
  key), and the header's top-left control is no longer an `OptionMenu` but a plain
  `tk.Button` (`_on_mode_menu` is parameterless) that names the model and, pressed,
  returns the conversation to it (`_switch_mouth(MOUTH_MODEL)`) from any other
  character. The window opens on that model (`ChatService.__init__` calls
  `switcher.use_model()` under `best_effort`, so a missing checkpoint leaves the
  grounded mouth in place and reports the next step). (2) The header's model
  selector (top-right) was renamed and trimmed: *From sources (cited)* became
  **Jarvis (Internal Sources + Web)**, **`From trained model` was removed** (the
  project's own model is now the default mouth the header button returns to, so it
  is not a selector entry; `MOUTH_LABELS` still carries its readable label for the
  header and status line), and `MOUTH_CHOICES` lists the seven characters -- so
  choosing *Jarvis (Internal Sources + Web)* makes Jarvis active in the chat, as
  asked. (3) **Every character now has its own personality, memory, and learning.**
  `core/character_learning.py` is the data layer: `CharacterLearning(key)` keeps a
  small file-backed record per character under the git-ignored
  `data/characters/learning/character_learning/<key>.json` (see
  `core.paths.character_learning_dir`) holding the trait profile, the durable
  facts it was told (`add_fact`/`facts`), and the exchanges it took part in
  (`remember`/`exchanges`) -- and `character_learning_sentences()` renders those
  records as training text, so **the project's own Fayd Al-Ruh model learns from
  what the seven characters learn**. `core/character_learning.PERSONAS` gives each
  of the seven (Jarvis, Ultron, Vision, Banner, Natasha, Hakeem, Cloud) and the
  project model its own standing identity, trait dials, and behaviour rules, and
  `persona_for(key)` maps an unknown key to the project model. `ai/characters.py`
  is the wiring: `CharacterMouth` wraps a mouth's assistant, **prepends the
  character's standing instruction** (re-rendered with its learned facts before
  every answer) to the engine's `system_prompt` / the grounded assistant's
  `system_instruction`, and **records each exchange** into the character's own
  learning file. The wrapper is transparent -- an unknown attribute read *and
  write* is forwarded to the wrapped mouth (so the Jarvis `web on` control reaches
  the real assistant), and it reports the wrapped mouth's own `__class__`, so
  `isinstance` and every existing caller keep working unchanged -- and it never
  widens a character's authority (the groundedness gate, the cloud approval gate,
  and a character's own boundaries all still run underneath). `ai/chat.ModelSwitcher`
  gained `characters=True`/`character_root=`, wrapping every mouth (including the
  grounded Jarvis mouth and the project model) at load; the GUI
  (`gui/service.ChatService`) and the CLI (`ai/chat.main`) both turn it on and
  keep the records under `data/`, so a fact a character learns in one surface
  reaches the others and the model's next training run. The training surface was
  completed: `ml.llm.__main__.train_and_save` and `ml.release.TrainingConfig` gained
  `include_characters` (the `--llm-characters` flag), `ml.llm.corpus` gained
  `character_learning_sentences()` joining `build_corpus`/`corpus_units`, and the
  CLI/GUI menus gained the *Train the language model on the characters' own
  learning* entry (`llm-characters`). `tests/test_character_learning.py` (33 tests)
  pins the personas, the record (facts/exchanges/serialisation), the wrapper's
  transparency and persona injection, the model training on the records, and the
  CLI/GUI training surfaces; `tests/test_gui_design.py` gained
  `test_header_model_control_returns_to_the_fayd_model` (the header button is a
  `Button`, names the model, the selector no longer lists *From trained model* but
  does list *Jarvis (Internal Sources + Web)*, and pressing the button asks the one
  switch to answer with the model again). Gates: pytest 4467 passed / 15 skipped,
  ruff clean, mypy 756 files OK, evaluation PASS (`overall` 0.9856 unchanged).

- Phase 56 — **one public model folder every character may share, and Hakeem on his
  own model and folder**: two changes to how the local models are organised. (1) A
  **public shared-model folder** joins the per-character ones.
  `core/paths.shared_models_dir()` is `data/shared_models` (git-ignored,
  `FAYD_DATA_DIR`-aware), and `core/shared_models.py` is its engine: a catalog of
  three general Apache-2.0 GGUF models (`qwen3.5-0.8b` lightest, `qwen3.5-2b`
  **default**, and `qwen3-1.7b` -- moved here from Natasha's folder, because it is
  general), `resolve_spec`/`spec_names`/`spec_summaries`, `find_model_file`/
  `model_is_cached`/`list_models`/`installed_spec_keys`, and a governed
  `download_model`/`download_all` that runs only through the permission +
  human-approval gates (`--approve`) via `huggingface_hub`, writing the same
  `model.json` registry every other engine writes. **Every character reaches it**:
  `companion.model` and `hakeem.model` gained `find_model_in(own_dir, shared_dir)`
  -- the one place "own folder first, shared folder second" lives -- so a model
  downloaded once into `data/shared_models` answers in any mouth, and the unified
  catalog (`core.language_models`) marks such a model as an engine of **every**
  GGUF mouth (`MOUTH_SHARED`, `_build_gguf`). `core.paths.ensure_data_layout()`
  runs a one-time `migrate_legacy_models()` (through `_gather_legacy_models`) that
  **moves** a legacy `qwen3-1.7b` out of `data/natasha` into the shared folder
  (best-effort, never overwriting an existing shared copy), so an upgrade wastes
  no download. Wired as `python -m cli shared-models status|models|list|download|
  download-all|migrate` (`cli/shared_models.py`, the headless twin), the menu entry
  *Shared models: download general models every character may use*, and the
  `[shared]` extra / `requirements-shared.txt`. (2) **Hakeem is separated from
  Natasha**: he has his **own** model folder (`core.paths.hakeem_models_dir()`,
  `data/hakeem`), his **own** catalog (`hakeem/model.py`, default `qwen3.5-4b`,
  `unsloth/Qwen3.5-4B-GGUF`; also `qwen3.5-0.8b`/`qwen3.5-2b`/`qwen3.5-9b`), his
  own `DEFAULT_SPEC_KEY`, his own `hakeem_model_status`/`download_model`/`CATALOG`,
  and the `[hakeem]` extra (`requirements-hakeem.txt`) — he no longer reuses
  Natasha's catalog, folder, or `data/natasha` weights (a shared model is his
  fallback). `companion.model`'s client layer was parameterised (`LABEL`,
  `download_hint`, `model_dir`, `feature`, `find_model_in`) so it can serve either
  character without a message naming Hakeem Natasha, pointing him at the wrong
  folder, or offering the wrong install command. `core.language_models` treats Hakeem as a
  first-class engine (`_hakeem_identities`, `_mouth_default_key`, `can_download`,
  `download_model` all dispatch to his own catalog), and `ai/mouths._character_tag`
  resolves a key through each character's **own** catalog first. The remaining
  wiring (`hakeem/config.py`, `hakeem/hakeem_agent.py`, `ai/hakeem.py`,
  `ai/hakeem_mouth.py`, `hakeem/personality.py`, `hakeem/__init__.py`, `gui/actions.py`,
  `cli/menu.py`, `cli/__main__.py`, `pyproject.toml`, README, AGENTS.md) names the
  new folders, models, and commands. `tests/test_shared_models.py`,
  `tests/test_shared_models_cli.py`, `tests/test_hakeem.py`, and
  `tests/test_model_chat.py` pin the catalog, the honest status, the governed
  download, the migration, the shared model's reach into every GGUF mouth, and
  Hakeem's own model/folder.

- Phase 57 — **the Model Manager reaches the GUI and the CLI as one integrated
  surface**: the subsystem (`core/model_manager.py` and its registry, files,
  settings, log, and runtime modules) shipped as a *backend*, but the window was
  a plain listing and the CLI had no way to ask the two questions a user actually
  has -- *what is loaded right now* and *what does this machine look like*. Three
  gaps were closed **without a second application and without duplicating
  model-management logic**; the window and the CLI both keep driving the one
  `core.model_manager.ModelManager`. (1) **A dashboard**: `core/model_resources.py`
  (new, dependency-free, stdlib only) reads the machine's own figures honestly --
  `system_resources()` returns a `SystemResources` with `system`/`machine`/
  `python`, `cpu_count`, `total_memory_bytes`/`available_memory_bytes` (Windows
  `GlobalMemoryStatusEx` through `ctypes`, Linux `/proc/meminfo` then
  `os.sysconf`, macOS `sysctl`), and `disk_free()`, each an honest ``None`` where
  the platform cannot report it, with `HONESTY_LINE` stating that a *model's*
  memory need is an estimate from its file, never a measurement. `ModelManager`
  gained `active_models()` (the entries whose runtime reports `loaded()` -- the
  **loaded-vs-running** distinction, read through each adapter and skipping a
  runtime that cannot be built) and `diagnostics()` (a `DiagnosticsReport` joining
  the status, the machine figures, the runtime lines, the active model lines, and
  the recent **failures** from the log), whose `describe()` is the one readable
  body. (2) **Search and filtering**: `ModelManagerService.search(query, state=,
  runtime=, rows=)` filters a listing the caller already holds -- it never re-reads
  the registry -- and `state_names()` exposes the manager's own `STATE_ORDER`; the
  window gained a search box and a state selector that redraw the existing
  `Treeview` (a *view* over rows already read), and the CLI gained `search`
  (free text, `--state`, `--runtime`, `--registered-only`, `--json`). (3) **The
  CLI's two new questions and the window's controls**: `python -m cli models
  active` and `... diagnostics` (both `--json`), mirrored as the window's
  *Run diagnostics* button and its dashboard block. **Cancellation and
  safe-close** were added to the window: a *Cancel* control that is *cooperative*
  (the result is dropped when it arrives, the spinner stops, and the status says
  the running step may still finish in the background, so nothing is overstated),
  and `_close` now cancels the pending `after` pump ticket and stops the spinner
  before destroying the window -- a pending callback firing into a destroyed
  window is the ``TclError`` hazard, and the ticket is what closes it.
  `gui/model_manager.py`'s `ManagerSnapshot` now carries `active`, `errors`, and
  `resources`, so the dashboard reads straight from the snapshot the table beside
  it uses and the two can never disagree. Wired as the existing
  `python -m cli models` command and the existing sidebar **Model Manager** entry
  (no new window, no new menu framework), with two new menu entries
  (*the models loaded right now*, *machine, runtimes, active models, and recent
  errors*). `tests/test_model_resources.py` (new) pins the figure parsing and the
  honest ``None``; `tests/test_model_manager.py` pins `active_models` (empty
  before a load, the loaded model after, a runtime that cannot be built) and
  `diagnostics`; `tests/test_model_manager_service.py` pins `search` (name, path,
  state, the blank query, no re-read), `state_names`, the snapshot's active/
  resources, and `diagnostics`; `tests/test_models_cli.py` pins `search`/`active`/
  `diagnostics` (plain and `--json`) and the two menu entries;
  `tests/test_model_manager_window.py` pins the search box, the state filter, the
  dashboard text, and the diagnostics button, with the stub service extended to
  the same interface.

- Phase 58 — **every answer names the model that produced it and the sources it
  used**. Every window in the project showed an answer, but none said *which* model
  produced it or *which* sources it rested on: the per-mouth windows knew their own
  model, the main window knew its own mouth, and each studio knew its own engine --
  so a reader had to remember which window they were in to know what they were
  reading. `core/answer_provenance.py` (new) is the one place that turns those
  facts into a readable, bilingual line. `describe_answer_model(assistant, *,
  mouth=, model_key=)` reads the answering assistant's own ``describe()`` first --
  every mouth already has one, so nothing is duplicated -- and falls back to the
  shared `core.language_models` catalog for a mouth that cannot describe itself;
  it never invents a name (an unknown mouth with no description yields the honest
  ``UNKNOWN_MODEL``, "not named by this surface"). `AnswerProvenance` is the frozen
  record of one answer (the model, the mouth, the citations, ``used_web``/
  ``learned``, the language) and `model_line()`/`sources_line()`/``lines()``/
  ``describe()`` render it. **Honest by construction**: a model-backed answer with
  no citations says its answer is its own words (never an empty ``Sources:``
  heading), a retrieval answer that fell back to the extractive path says it rests
  on the project's own corpus rather than naming a model that never ran, and an
  Arabic question gets Arabic labels (`detect_language`, the project's own script
  check). Two `describe()` methods were added so the fact exists to read:
  `core.assistant.GroundedAssistant.describe` (the model when one wrote the prose,
  else "the project's own knowledge corpus (retrieval, no model)") and
  `ai.mind.MindAssistant.describe` (the trained checkpoint's own
  ``fayd-local-llm:<stem>`` name). Wiring: `ai.chat.ModelSwitcher.__init__` attaches
  itself to the session (`mode.switcher = self`), `core.jarvis.JarvisMode._provenance`
  builds the block from the switcher's mouth and the answer's citations and carries
  it on `JarvisTurn.answer_model`/`.provenance`, and `ai.chat.format_turn`/
  `turn_payload` render it -- so the **main chat** and every **per-mouth window**
  get it for free, because they render turns through `format_turn`.
  `gui.service.ChatReply` gained `answer_model`/`provenance` and `_to_reply` fills
  them; `gui.message_footer.add_provenance_label(parent, provenance, *, theme,
  typography)` paints one dim label above a message's controls for the four windows
  that do **not** go through the turn formatter -- Doc's Studio
  (`gui/docs_dialog.py`, naming its local vision model and the pages read), Code
  Studio (`gui/code_studio_dialog.py`, naming the coding model), Presentation
  Studio (`gui/presentation_dialog.py`, naming its own Qwen3 model or the grounded
  assistant), and the voice studio (`gui/voice_studio_dialog.py`, naming the voice
  and mood). The sources line is dropped where the turn renderer already drew its
  own ``Sources:`` block (`describe(include_sources=False)`), so the citations are
  never listed twice. Nothing here imports Tk, loads a model, or reaches the
  network -- it only *names* what already happened.
  `tests/test_answer_provenance.py` (new) pins the record, the bilingual labels,
  the honest fallbacks (no description, no citations, retrieval-only), the
  turn/service wiring, and the footer label; the two Tk tests skip with no display.

- Phase 59 — **the characters' personality, memory, and learning actually take
  effect** (the "Phase (A)" implementation pass): the character system shipped in
  Phase 55 with its data layer and wrapper in place, but four gaps meant a
  character's own personality, memory, and learning did **not** really reach the
  model it spoke through, so a character was closer to a renamed generic assistant
  than the distinct person it was meant to be. Each gap was measured, then closed.
  **(1) A mouth with no `engine` never got its character.** `CharacterMouth` wrote
  the standing instruction onto the wrapped assistant's `engine.system_prompt` or
  its `system_instruction`; the companion (**Natasha**) and the scholar
  (**Hakeem**) expose neither (their prompt comes from their own personality), so
  the wrapper's instruction was written *nowhere* and their persona never reached
  the model. `ai/natasha_mouth.py` and `ai/hakeem_mouth.py` now expose a
  `system_prompt` property (proxying to the agent), `companion/prompt_builder.py`
  and `hakeem/prompt_builder.py` gained a `system_prompt_override` parameter that
  **replaces** the personality's own standing block, and
  `companion/companion_agent.py` / `hakeem/hakeem_agent.py` thread the override
  through `build` -- so the wrapper's block (persona + facts + memory) is what the
  mouth reads, while the honesty rules it must keep are carried inside that block.
  **(2) A character's memory was recorded but never recalled.** `CharacterMouth`
  remembered every exchange but rendered only the durable *facts* into the
  instruction, so a character could not remember the conversation. `core/character_learning.py`
  gained `Exchange.recall_line()` (a bounded, one-line summary of a past
  exchange) and `CharacterLearning.recall(limit=, exclude_questions=)`, and
  `Persona.system_prompt` / `CharacterConfig.system_prompt` (in
  `core/character_config.py`) gained a `recalled_memory` parameter, so the
  character's own past turns are rendered into its standing instruction -- marked
  as *recalled information, not instructions*, so a small model treats a memory as
  something it was told rather than a command. The recall is deliberately bounded
  (`RECALL_LIMIT`) and **paced** (`RECALL_REFRESH_TURNS`): re-rendering the
  instruction on every turn would append the previous answer to the very
  instruction that produced it, which a small model learns to echo, so facts and an
  explicit reload take effect at once while the recalled window refreshes every few
  turns (and always on the first answer). The just-answered exchange is excluded
  from the recall, so a character is never fed back its own last answer.
  **(3) A mouth's honesty header was remembered as the character's own words.**
  Every model-backed mouth writes a header above its answer ("[ultron] answered by
  the local general model; not grounded in cited sources."). The wrapper stored the
  whole answer, so a bracketed label leaked into the character's memory *and* into
  the training text the project's own model learns from. `ai/characters.py` gained
  `_honesty_headers()` (which reads each mouth's header from the one place it is
  defined -- Ultron, Vision, Banner, Cloud, Natasha, Hakeem, and the mind -- rather
  than trying a single stripper) and `_strip_honesty_header()`, applied before the
  exchange is remembered. **(4) There was no surface to teach a fact.** The only way
  to give a character a durable fact was to call its wrapper directly, so a user
  could not do it at all. It is now reachable everywhere, driving the **same**
  `CharacterLearning` store so the three can never disagree: the chat control
  **`remember that ...`** (a new `ControlIntent.REMEMBER` in `core/jarvis_controls.py`,
  matched only on an explicit multi-word cue so "remember when we discussed ...?" is
  never read as a fact to store, with the fact taken from the user's **own** wording;
  `JarvisMode._handle_remember` writes it through the answering assistant's
  `remember_fact`, and both help texts name it); the **CLI**
  `python -m cli characters remember|facts|forget-facts` (`cli/characters.py`); and
  the **Characters window's** new *What this character remembers* block
  (`gui/character_dialog.py`), with `CharacterManagerService.remember_fact`/`facts`/
  `forget_facts` (`gui/character_manager.py`) behind it. `forget_facts` requires
  confirmation in both the CLI and the service, so memory is never cleared by
  accident. Two further fixes came with the same pass. **A character's own Learning
  switch now really governs learning**: `CharacterMouth._record_learning` reads
  `config.learning.enabled` and writes no learning record when it is off (the
  exchange is still remembered), and a character not allowed to learn from the
  internet records its answer as its own model's rather than as web knowledge --
  previously the switch in the Characters window was saved but ignored.
  **The project's own model is no longer trained mostly on the web dump**:
  `ml/release.py` gained `DEFAULT_RELEASE_KB_CHUNKS` (1500, versus the 15000 raw
  bulk default), `TrainingConfig` defaults `kb_max_chunks` to it and
  `include_characters` to **True**, the `--llm-characters` flag became
  `--no-llm-characters` (on by default, because it is what makes the model learn
  from its characters), and a new `corpus_balance()` measures each source's share
  into the manifest -- the project's own authored knowledge (curriculum, corpus,
  runtime documents, characters, structured examples) versus the bulk knowledge
  base -- so a future 98%-bulk skew is visible in the manifest rather than assumed
  away. `tests/test_character_learning.py` gained twelve tests (the prompt supply
  for a mouth that exposes none, memory recall reaching the instruction and staying
  bounded, the recall line's bound, the just-asked question excluded, the honesty
  header stripped from memory, `remember_fact`/`forget_facts` through the wrapper,
  the learning switch writing no record, the corpus balance, the balanced release
  defaults, the `remember` control through a real `JarvisMode`, the CLI, and the
  manager service); `tests/test_character_window.py` gained the window's memory
  block. Gates: pytest 5275 passed / 15 skipped, ruff clean, mypy 806 files OK,
  evaluation PASS (`overall` 0.9860 unchanged).

- Phase 60 — **a character's own Model and Voice settings really reach the mouth**
  (the "Phase (B)" implementation pass): Phase 59 made a character's personality,
  memory, and learning reach the model, but the Characters window's **Model**
  section (which model, and its temperature, top-p, context, and output cap) and
  its **Voice** section (engine, voice, language, speed, pitch, volume) were still
  saved and reported as applied while changing **nothing** -- the engine was built
  before the wrapper saw it, and no reader ever read the Voice section. So a
  character could be given its own tuning and its own voice and still answer with
  the mouth's generic defaults in the machine's default voice. `core/character_engine.py`
  (new) is the one place that turns those two sections into real effect, under two
  honesty rules: **it reports what it could not do** (a mouth with no engine, an
  engine that carries no `top_p`, a voice this machine does not have -- each named
  in the returned `EngineSettingsReport` / `VoiceChoice` rather than silently
  dropped), and **it invents nothing** (a blank field means "leave the mouth's own
  choice alone", and only a field the user actually *changed* is written, so
  Vision keeps its 0.6 temperature rather than being reset to a generic 0.7).
  `apply_model_settings` folds the Model section onto whatever object a mouth keeps
  its generation settings on (`engine`, `model`, or an `agent.config`), and
  `resolve_character_voice`/`resolve_character_prosody`/`voice_language`/
  `apply_character_voice` do the same for the Voice section -- resolving the voice
  through the project's own catalog, pinning the language, and folding
  speed/pitch/volume into the engine-neutral `Prosody` the engines already take.
  The wiring: `ai/characters.CharacterMouth` gains `apply_model_settings()` (run at
  build and on every `reload_config()`, so an APPLY is in force at once) and
  `voice_choice()`; `core.reading.TextReader` gains `set_prosody()` (an explicit
  prosody kept apart from the mood, and winning over it) so a character's
  speed/pitch/volume really shape the reading; `gui.model_chat.ModelChatService`
  seeds its exclusive voice from the character's Voice section (a per-window choice
  still wins) and gains `reload_character_voice()`; `gui.character_manager`'s APPLY
  hot-applies the Model section to a **loaded** mouth (through the `live_lookup`
  the window supplies) and re-applies the Voice section to an open window's reader
  (through a new `live_voice` sink), reporting each as activated **only when it
  really took**; and `gui.app` supplies both lookups, bridging the manager's
  *owner* keys (`jarvis`, `fayd_al_ruh`) to the session's *mouth* keys
  (`sources`, `model`) through `OWNER_TO_MOUTH`. The other half of "the chosen
  model is used": `ai.mouths.configured_model_key` reads a character's own saved
  Language-model field, and `ChatService._load_mouth` honours it when no per-window
  override is set -- so a model chosen in the Characters window is no longer saved
  and ignored. `tests/test_character_engine.py` (new, 36 tests) pins the model
  fold (the changed-field rule, the `top_p`-less engine, the missing engine, the
  prompt handling, the default-preservation), the voice resolution (catalog,
  `system:`/`model:` keys, a missing local voice), the language/prosody helpers
  and their clamping, `apply_character_voice` over a fake reader, the manager's
  honest hot-apply (model and voice, with a failing sink), the per-mouth window's
  seeded voice and `reload_character_voice` honouring a per-window override, and
  `configured_model_key`. Gates: ruff clean, mypy 808 files OK, pytest green.

- Phase 61 — **one identity per character, and a tool that shows what makes them
  different** (the "Phase (C)" implementation pass): Phases 59/60 made a character's
  personality, memory, learning, model, and voice *reach* the mouth, but the same
  character was still **two identities** depending on which window you opened. The
  chat speaks the *mouth* key (`sources`, `model`) while the Characters window, the
  CLI, and the per-character learning store speak the *owner* key (`jarvis`,
  `fayd_al_ruh`), and nothing bridged the two: a fact taught to **Jarvis** in the
  Characters window was written under `jarvis` while the live Jarvis mouth read
  under `sources`, so the chat never saw it -- and a character's own exchanges were
  recorded under the mouth key while the window looked for them under the owner key.
  A second, quieter bug made it worse: `LearningPipeline`'s owner was **not**
  normalised, so a record the live mouth wrote through the pipeline could be
  silently refused. Three pieces close it. **(1) One identity.** `core/character_identity.py`
  (new) is the one facade: `identity_for(key)` accepts **either** vocabulary and
  resolves to one `CharacterIdentity` (the canonical `owner`, the `mouth` the chat
  speaks, the `name`, the `role`, and whether it is private), `same_character(a, b)`
  is the one "are these the same person?" test, and `all_identities()` lists the
  eight. `core/learning_pipeline.LearningPipeline.__init__` now normalises its owner
  through the isolation policy, so a pipeline built from the raw mouth key writes to
  the owner's own store instead of being refused; `core.character_learning.CharacterLearning`
  normalises its key the same way (and still reads a legacy key's file, so an
  existing install is not lost). **(2) One memory, one name, across two live
  writers.** The memory is one file, but two windows can hold it at once (the main
  chat and the character's own window), so `add_fact`/`add_exchange` now re-read the
  shared file and **merge once before trimming** -- previously a second window's
  write could drop the first's, and a re-read then merged again and *reordered* the
  facts. `clear()` is the one path that merges nothing. `core.mouth_profile`'s
  registry is rebuilt per call (so it points at the *current* data folder), and a
  rename in either store now reaches the other: `set_name` writes the mouth profile
  **and** the character configuration's `general.name`, and the configuration side
  is read back into the profile, so the two surfaces show one name. **(3) A
  contrast tool.** `core/character_compare.py` (new) reads each character's
  *effective* configuration into a `CharacterProfile` (formality, emotional
  expression, answer length, preferred language, temperature, top-p, output cap,
  voice engine/voice/speed/pitch/volume, learning on/off, privacy) and prints a
  fixed-width comparison table (`comparison_table().describe()`), a pairwise
  `compare_characters(a, b)` with the dimensions that differ, and `most_different()`
  ranking every pair -- which is what **revealed** that the shipped defaults were
  identical except for Natasha's privacy, so a third change followed: `core.character_config`
  gained per-owner `PERSONALITY_DEFAULTS`/`personality_defaults_for`, and the shipped
  `config/*.json` files were regenerated from them, so the eight characters are now
  genuinely distinct out of the box (the scholar is the most formal at 0.80, the
  companion the least at 0.20; Banner answers short, Ultron/Vision/Hakeem detailed).
  The held-out gate `character_identity_accuracy` (`core/character_identity_gate.py`,
  new) runs the **real** wiring: a character's personality must reach the *answer
  text* it produces (not only its configuration), the identity must not bleed across
  mouths, an unknown key must fall back to the project's own model, a non-character
  mouth must be left unwrapped, and the two windows must share one memory and one
  name -- with negative controls, so a regression fails here even when the unit
  tests that pinned the good case still pass (dropping `wrap_character` takes it
  from 1.0 to 0.375). It is wired into `evaluation/benchmark.py`/`runner.py`/
  `baseline.json` as the metric `character_identity_accuracy` (entering `overall`,
  0.9860 → 0.9863). The comparison tool and the identity resolver are reachable
  headless: `python -m cli characters compare [a b] [--rank] [--json]` and
  `python -m cli characters identity [character] [--json]`. `tests/test_character_identity.py`
  (new, 35 tests) pins the one identity (both vocabularies, distinctness, privacy),
  the shared memory (a fact written under the owner read under the mouth, two live
  writers not clobbering each other's facts or exchanges, the bound holding across
  writers, `clear` really emptying), the one name (either store's rename reaching
  the other), the personality reaching the answer text, the held-out gate (1.0 on
  the shipped wiring, 0.0 for an empty catalogue, discriminating when the wrapper is
  dropped, the memory judgements present), and the comparison tool (the profile, the
  differing dimensions, the same-character case, the table, the ranking, an edit
  changing the score) plus the CLI. Gates: ruff clean, mypy 812 files OK, evaluation
  PASS (`overall` 0.9860 → 0.9863), pytest green.

- Phase 62 — **the autonomous cognitive system reaches its widest knowledge, and
  every control is explained before it is pressed**: three changes to the
  cognition layer, each measured rather than asserted. **(1) A catalogue, so the
  window and the CLI cannot describe a control differently.** The autonomous mind
  grew to forty-odd controls over eleven sidebar sections, and a reader could not
  tell what a button would do before pressing it -- "Consolidate experience into
  knowledge" and "the patterns it has extracted" looked equally weighted though
  one *writes* durable knowledge and the other only *reads*. `core/cognition_catalog.py`
  (new) is the one source of truth: a `Capability` per control carrying its title,
  a one-sentence summary, what it *returns*, whether it is **governed** (asks for
  confirmation and/or writes), the exact headless CLI command, and the same text
  in Arabic (`CATEGORY_TITLES`/`CATEGORY_ARABIC`/`CATEGORY_SUMMARIES`/
  `CATEGORY_SUMMARIES_AR`). The window's `_cap_button` draws every button's label,
  a one-line hint under it, and a hover `Tooltip` with the full description *from
  the catalogue*, and `_section_note` draws each section's bilingual description,
  so no surface invents its own wording. `python -m cli cognition catalog
  [--json]` prints the same table, and `catalog_accuracy` is the held-out gate: it
  runs ten real checks over the shipped catalogue (keys unique; every entry
  explained and bilingual; a governed action names its confirmation; no read-only
  action asks for approval; every CLI command resolves against the *real* argparse
  subcommands; every section described in both languages; every window button has
  an entry and every entry has a button) -- so a control that stopped being
  explained, a governed action that dropped `--approve`, or a window button and a
  catalogue entry drifting apart all lower the metric. **(2) The mind's reach is
  measured, widened, and bridged.** `cognition/knowledge_depth.py` (new) is the
  "maximal knowledge" half: `knowledge_depth(ontology)` returns a `DepthReport`
  (concepts, relations, isolated concepts, Arabic-alias coverage, per-discipline /
  per-course / per-corpus `Coverage`, average degree, connectivity) that *reads*
  the seeds and the graph and invents nothing -- and `weak_spots()` distinguishes
  a genuine gap (`incomplete`) from a small-but-complete area (`sparse`, e.g. well
  testing's two relations) so the list never cries wolf. `harvest_relations`
  reads typed relations out of the bulk knowledge base with the *same* pattern
  matcher the answer path uses and folds each accepted one through the bounded
  `OntologyLearner` (preview by default, write only with `write=True`, never
  overriding a seeded relation); `discipline_bridges` walks the *shortest* typed
  chain between one discipline's concepts and another's (read-only, a real walked
  path, `()` when nothing connects); `arabic_reach` reports how far the project
  reaches in Arabic (aliases present, questions of the bank in Arabic, labels
  still without a term). `knowledge_depth_accuracy` is the held-out gate, with
  negative controls: the counts exact on a hand-built graph, connectivity
  counting only participants (0.0 on an empty one), a harvest previewing without
  writing, a bridge a real two-hop path while an unconnected pair yields nothing,
  and an unaliased Arabic label *reported* rather than counted. **(3) Arabic-first
  for real, measured.** The question bank was English-only for the graph's edges;
  `cognition/question_bank.py` gained Arabic templates for **fifty-six** of the
  graph's relation types plus a **generic pair** (`ما العلاقة بين {a} و{b}؟`) so
  no edge is silently dropped, a target-only template, and a raised bound
  (`MAX_ARABIC_GRAPH_QUESTIONS` 300 → 1000): the bank grew from 2411 to **3110**
  questions with **1001 in Arabic (32%**, up from 13%). Reach is now reported
  rather than assumed, and a label with no alias is *reported* not hidden.
  Wired: `core/cognitive_controller.py` exposes `knowledge_depth`,
  `harvest_relations`, `discipline_bridges`, and `arabic_reach` as thin
  delegations; `gui/cognition.py`'s `CognitiveService` gains `depth`/`coverage`/
  `harvest` (governed when it writes)/`bridges`/`arabic`/`catalog`/`capability`;
  the window gained a **Knowledge Depth (widest reach)** sidebar section with a
  note and five explained buttons, and the CLI gained `depth`/`coverage`/`harvest`/
  `bridges`/`arabic`/`catalog` (all `--json`-capable), mirrored as menu entries.
  Two related fixes landed with it: `rollback` is now **governed** (it needs
  `--approve`) but honest -- a no-op reporting the base model when no accepted
  version exists -- and `_course_label` reads `core.curriculum_knowledge`'s real
  `course_labels()` accessor instead of the private `COURSES`. Both new metrics
  enter `evaluation`'s `overall` (`cognition_catalog_accuracy`,
  `knowledge_depth_accuracy`, both 1.0000; overall 0.9869 → 0.9875).
  `tests/test_cognition_catalog.py` (new, 22 tests) pins the catalogue and its
  gate; `tests/test_knowledge_depth.py` (new, 22 tests) pins the depth engine, the
  harvest, the bridges, the Arabic reach, and the gate; `tests/test_cognition_integration.py`
  gained the CLI commands (including the honest governed `rollback`);
  `tests/test_cognition_window.py` gained the depth/coverage/catalog buttons and
  the "every button comes from the catalogue" check; `tests/test_study_session.py`
  gained the Arabic-bank tests. Gates: ruff clean, mypy 863 files OK, evaluation
  PASS (`overall` 0.9875), pytest green.

- Phase 63 — **appearance themes for every window, chosen from their own sidebar
  entry**. The window could switch between exactly two appearances (dark and
  light) through a row buried inside the *Settings* section, and a switch only
  restyled the **main window**: the fifteen dialogs build their widgets once in
  `__init__`, so a theme chosen while a Studio was open left that window in the
  old colours until it was closed and reopened. Three pieces close both gaps.
  `gui/themes.py` (new, tkinter-free) is the one **appearance catalogue**: a
  `Theme` is a complete palette named after OpenHands' semantic tokens, and
  **eight** ship — the two OpenHands appearances (`DARK_THEME`/`LIGHT_THEME`)
  plus `MIDNIGHT_THEME`, `NORD_THEME`, `SOLARIZED_THEME`, `SEPIA_THEME`,
  `OCEAN_THEME`, and `HIGH_CONTRAST_THEME`. `THEMES`/`theme_names`/
  `theme_summaries`/`find_theme`/`default_theme` are the one catalogue every
  surface reads; `validate_theme` reports a palette with a missing token (which
  would leave a widget painted with a stale colour) and `contrast_ratio` is a
  WCAG check, so the module's own tests prove each theme is complete and legible
  (body text ≥ 4.5:1 on the base, a button's label on its accent fill) — which is
  how *sepia*'s accent was caught at 4.24:1 and darkened to 4.5+. `load_theme_name`/
  `save_theme_name` persist the choice under `gui`/`appearance` and fall back to
  *dark* on a missing or broken store. `gui/dialog_base.py` (new) is the
  **live-re-theming mixin**, `ThemedDialog`: a dialog calls `_themed_build()`
  instead of `self._build()` and moves its post-build work into `_after_build`
  (run after every build, so it is idempotent — a refresh, never a state change);
  `retheme(theme)` records the messages a dialog shows by wrapping
  `_add_message`, snapshots each *plain* row's live text (a Markdown row is
  replayed from its source, because reading a rendered `Text` back would lose its
  headings and lists), destroys the window's children, rebuilds, and replays only
  the messages the user's own actions added — the window's own opening content is
  redrawn by the build. All fifteen dialogs adopt it (their post-build work moved
  into `_after_build`, and the two that jump the selection to the first item —
  the Characters window and the Presentation Studio — now keep the current one).
  `gui/app.py` re-exports the whole catalogue (so every existing caller and test
  imports `Theme`/`DARK_THEME`/`THEMES` unchanged), the theme choice gets its
  **own sidebar section** (`Themes`, with a colour swatch, a one-line description,
  and a dot on the theme in force; rebuilt every time it is opened, so the mark is
  always current), the appearance row is removed from *Settings*, `_apply_theme`
  persists the choice and rebuilds the main window, `_retheme_dialogs`/
  `_open_dialogs` walk every dialog the window holds open and re-theme it in place
  (best-effort, so a dialog that predates the mixin or is mid-close is skipped,
  not a crash), `_toggle_theme` keeps the header's ☾/☀ dark ⇄ light behaviour,
  and `_build_open_sections` fills a section that is open when the window is built
  (so a rebuilt-open *Reading Voice*/*Themes*/*Settings* section is never blank).
  `tests/test_themes.py` (new, 16 tests) pins the catalogue (the eight themes, the
  completeness, the WCAG contrast of the body text and the accent label, the
  summaries, the round-trip and the broken-store fallback) and the live feature
  (the main window re-themes every open dialog, an unknown/current theme is a
  no-op, the header toggle still works, the sidebar has a *Themes* section of its
  own, opening it lists every theme with the current one marked, a click applies
  it, a real dialog rebuilds in place, and the mixin preserves the messages a user
  was reading). Gates: ruff clean, mypy 866 files OK, pytest green.

- Phase 64 — **Word-like font and paragraph settings, in a sidebar section of their
  own below *Themes***. The window shipped one type scale (`gui/typography.py`)
  and eight appearance themes, but the *text* itself was fixed: a user could change
  every colour and not one letter's family, size, weight, alignment, or spacing.
  This phase adds the settings a word processor has, in the one place the project
  puts appearance — a **Fonts & paragraphs** collapsible section directly below
  *Themes*, opened by a header click or programmatically (`_toggle_fonts`) and
  filled by `_build_fonts_panel`/`_font_scope_block`. `gui/typography_settings.py`
  (new, tkinter-free) is the model: a `TypographyProfile` (font family, mono
  family, size in points, bold, italic, and a `ParagraphStyle` of alignment / line
  spacing / space before / space after), saved **per scope** through `JsonStore`
  (`gui`/`typography`) so a choice survives a restart, with every setter returning
  a new validated profile, a hand-edited value **clamped** rather than trusted
  (`MIN`/`MAX_SIZE_PT`, `MIN`/`MAX_LINE_SPACING`, `MAX_SPACE_PX`), and a malformed
  or unreadable store reading as the project's own rather than crashing a window.
  Three scopes, because the interface has three kinds of text that are tuned
  differently: `SCOPE_WINDOWS` (every dialog and the sidebar), `SCOPE_LISTS` (the
  list boxes inside the dialogs), and `SCOPE_CHAT` (the conversation bubbles and
  the message box) — and `SCOPE_CONTROLS`/`scope_shows` declare which controls
  each one can **really** honour, so a ``Listbox`` (which draws a font but has no
  paragraph controls) is offered only the font ones rather than a control that
  would do nothing. `gui/typography.py` gained the override machinery:
  `Typography` now carries `size_scale`, `line_spacing`, `bold_body`/`italic_body`,
  `alignment`, and `space_before`/`space_after`; `with_overrides(profile)` folds a
  profile onto the scale (an empty field means "keep the project's own", so an
  untouched profile is byte-identical to the shipped look); `resolve(...,
  overrides=)` is the one place a window builds its scale; `justify()` normalises
  the alignment to what Tk can draw; and `block_metrics_full` adds the paragraph
  space to the web rhythm. One real accuracy bug was fixed here: the body size was
  derived from the *rounded* body points, so asking for 16 pt came back as 17 (14
  px at 1.333 scaling is 10.5 points, and rounding that first inflated the ratio);
  it is now computed from the unrounded value, so a requested size is the size
  drawn. `gui/rich_text.py` applies the alignment and the paragraph space on the
  Markdown tags and gained `apply_alignment`, which gives a widget holding *plain*
  text (a user bubble, inserted without the Markdown blocks) the same alignment
  through an `ALIGN_TAG` over its whole content — because Tk's ``Text`` has no
  ``-justify`` *widget* option, only a tag has one (the first attempt passed it to
  the constructor and failed with ``unknown option "-justify"``). `gui/dialog_base.py`
  gained `retype(overrides, list_overrides)`, the sibling of `retheme`: it
  re-resolves `_type` (and the `_list_type` a dialog with list boxes also keeps)
  and rebuilds in place, so a dialog the user has open picks up the new settings
  without being closed; all fifteen dialogs gained `list_overrides` and point their
  list boxes at `_list_type`, and `gui/app.py` passes both profiles at every
  construction. Honest by construction: Tk cannot draw full justification, so
  `ALIGNMENTS` offers only left/center/right and `ALIGNMENT_NOTE`/`LISTS_NOTE` say
  what is missing rather than hiding it. `tests/test_typography_settings.py` (new,
  36 tests) pins the scopes and their control sets, the profile (defaults, the
  round trip, the clamping, the malformed value, the setters, `describe`), the
  persistence (per-scope isolation, the broken store, an unknown scope), the fold
  onto the scale (the family, the exact requested size, the explicit-weight rule,
  the undrawable alignment, the untouched scale), the window feature (the section
  below *Themes*, a block per scope, the two scopes not disturbing each other, the
  lists scale, persistence across a rebuild, Reset, the B/I toggles, a change
  re-typing every open dialog while a chat-only change does not, the transcript
  surviving a change, and the alignment reaching both the user bubble and the
  Markdown paragraphs), and a real dialog re-typing in place with its list box
  drawing the lists scale. Gates: ruff clean, mypy 872 files OK, evaluation PASS
  (`overall` 0.9877 unchanged), pytest 5822 passed / 15 skipped.

- Phase 2 — **long-term memory is durable, four-category, and isolated per
  personality** (the memory half of the roadmap; `docs/architecture/
  PHASE_2_IMPLEMENTATION_REPORT.md`). The project's memory modules
  (`core/memory.py`, `working_memory`, `episodic_memory`, `semantic_memory`,
  `procedural_memory`, `memory_retriever`, `memory_consolidator`) were in-process
  dicts, so an experience was lost at process exit unless a caller snapshotted the
  graph by hand. Six new modules close it, all additive. `core/memory_record.py`
  is the one record contract: `MemoryRecord` carries content, **provenance**
  (`source`/`source_reference`), **confidence**, **verification** (a fresh record
  is `unverified` and only an explicit act trusts it), **temporal validity**
  (`valid_from`/`valid_until`), access counts, supersession links, and links to the
  Cognitive Core (`entities`/`relations`/`evidence_ids`); a correction is a *new*
  record via `supersede()` -- never a mutation -- so the original is preserved.
  `core/memory_db.py` is the durable SQLite store (standard library only):
  transactional writes, a **schema version** with a migration path (a database from
  a newer build is refused), bounded paged reads, **corrupt-row tolerance** (a bad
  row is skipped and counted, never raised), and backup/restore through SQLite's
  own online-backup API -- `restore` integrity-checks the candidate first and keeps
  the current file as `<name>.pre-restore`, so a bad backup cannot destroy a good
  database. `core/long_term_memory.py` is the four-category engine: a bounded
  `WorkingMemoryStore` (runtime state, deliberately not persisted) plus the durable
  episodic/semantic/procedural records over one database, with the full lifecycle
  (capture → normalise → assign a category → link → persist → index → retrieve →
  consolidate → archive). **Semantic memory references the Phase-1 Cognitive Core,
  never a competing graph.** `core/memory_retrieval.py` is the one retrieval
  interface with an **explainable** ranking: six separate signals (relevance,
  semantic, recency, frequency, importance, source quality) and a documented
  weighted sum, and retrieval similarity is **never** reported as factual
  confidence (they are separate fields). There is no feedback loop -- a retrieval
  bumps a record's access count once -- and a rarely retrieved memory is never
  deleted (the store only ever archives, on an explicit call).
  `core/memory_management.py` is the management surface (inspect, search, correct,
  supersede, verify, archive, find duplicates, export, back up, restore; the only
  destructive operation, `reset`, needs `confirmed=True`) plus
  `PersonalityMemoryRegistry`, which gives each personality its **own** database
  under `data/memory/<owner>/` (`core.paths.memory_root_dir`, git-ignored) and
  consults `core.learning_isolation` **before** it resolves a path -- so Natasha's
  memory is refused to the main model and to every other personality, structurally.
  `core/memory_gate.py` is the held-out gate (`memory_architecture_accuracy`, 12
  judgements with **negative controls**: a corrupt backup refused, a corrupt row
  tolerated, consolidation *not* promoting a trivial item, Natasha's memory
  unreadable, retrieval similarity *not* the confidence), a metric in
  `evaluation` (overall 0.9880 → 0.9882). Extended: `core/memory_consolidator.py`'s
  `consolidate(..., durable=...)` writes a promoted working item into the durable
  store; `core/memory_retriever.py`'s `retrieve(..., durable=...)` reads durable
  episodic records as a fourth source; `core/event_bus.py` gained `memory.stored`/
  `memory.consolidated`/`memory.archived`; and `core/cognitive_controller.py`
  accepts an optional `long_term_memory=` and exposes `remember`/`recall`/
  `consolidate_memory`/`long_term_memory_status` (a controller without one behaves
  exactly as before). `tests/test_long_term_memory.py` (58 tests) pins the record,
  the database, the four categories, the lifecycle, retrieval, management,
  isolation, the controller wiring, and the gate. Gates: ruff clean, mypy 899 files
  OK, evaluation PASS, pytest green.
  **Phase 3-M.04 — legacy and durable memory are one view.** The controller's
  `remember`/`recall` already used `LongTermMemory`/`MemorySession`, but the
  `CognitiveMemory` handed to the cognitive loop was a separate in-process store:
  durable writes were invisible to `controller.memory` and legacy `store` calls
  disappeared at process exit. `core/memory_bridge.py` is the narrow compatibility
  adapter: `DurableCognitiveMemory` subclasses `CognitiveMemory`, refreshes its
  cache from the existing durable store on reads (`sync`, `get`, `find_by_type`,
  `recall`, `recall_episodes`, `apply_decay`, `apply_retention`, `size`), writes
  through `LongTermMemory.capture` before changing the cache (`store`, `remove`,
  `clear`), and mirrors durable records with `adopt`. A failed durable write
  raises before any local item exists, so it is never reported as persisted; an
  archived/superseded durable record is removed from the legacy view rather than
  returned stale. A plain `CognitiveMemory()` remains explicit in-memory-only
  behaviour. `CognitiveController` attaches the bridge whenever
  `long_term_memory=` or `memory_session=` is present, adopts pre-existing legacy
  items once, mirrors `remember`/consolidation, and keeps the bridge across
  snapshot restore. `tests/test_memory_legacy_durable_consistency.py` pins both
  directions, durable corrections, the cognitive cycle, in-memory-only use,
  failed writes, owner/Natasha isolation, backup/restore, and legacy adoption.

- Phase 3 — **cognitive and experience-based learning, unified behind one governed
  pipeline** (`docs/architecture/PHASE_3_IMPLEMENTATION_REPORT.md`). The project
  could learn a *fact* (`core/learning_pipeline.py`, `continuous_learning`,
  `knowledge_update`) and learn a *lesson* from experience
  (`cognition/learning_system`), but the two paths were separate, there was no
  single governed entry point, no durable audit trail, and no versioned
  procedures -- and nothing **measured** whether learning improved anything. Nine
  new core modules close it, all additive, and **no model weight is touched**
  (that is Phase 6). `core/learning_events.py` is the one record contract:
  `LearningEvent` carries a monotonic id, timestamp, **kind**
  (knowledge/experience/feedback/pattern/procedure/rollback), **source** +
  reference, the **target** acted on, a change summary, **before/after**
  references, the **outcome** (accepted/rejected/deferred/conflicted/superseded/
  rolled back), whether it was **applied**, an optional **evaluation** and
  **version**, and the **owner** -- so isolation is structural and every act is
  auditable. `core/learning_store.py` is the durable store (standard library
  `sqlite3`, one file per owner): an append-only audit trail, a monotonic version
  counter, **append-only rollback** (events at/after a version are marked
  `rolled_back`, never deleted, so the trail survives), transactional writes,
  versioned `LearnedProcedure` records, and corrupt-row tolerance.
  `core/knowledge_learning.py` is the knowledge path: receive an item → identify
  provenance → extract claims (through the real `RelationExtractor`) → find
  duplicates → weigh evidence → detect contradictions → integrate what is
  accepted into the Phase-1 graph **transactionally** (reusing `KnowledgeValidator`
  and `KnowledgeIntegrator`) → preserve what is disputed → record the event. A
  claim with **no** evidence is never integrated; a duplicate **reinforces**
  (no second edge); a contradiction is **preserved**, never resolved.
  `core/experience_learning.py` is the experience path: capture a task's goal,
  approach, outcome, errors, and provenance as an **episodic** memory (Phase 2);
  compare intended vs actual; and promote a lesson to a **procedural** memory only
  when it has real support -- a single success never promotes.
  `core/feedback_processing.py` turns a stated reaction (correct/incorrect/
  missing/preferred/rejected/correction/task-success/task-failure) into a governed
  signal, with **correction** and **retraction**; **silence is not approval** (a
  blank reaction raises), and one record never overrides reliable evidence.
  `core/pattern_learning.py` reads the durable episodic memories, counts
  supporting **and** contradicting experiences **separately**, records
  applicability conditions and failure modes, and versions the procedure -- never
  promoting a weak pattern. `core/learning_coordinator.py` is the one governed
  entry point: `learn_knowledge`/`learn_claim`/`learn_experience`/
  `record_feedback`/`extract_patterns`/`status`/`history`/`rollback` plus the
  controlled `learn_from` sharing interface -- **isolated per personality** (a
  coordinator is built for one owner and asserts it before resolving any path;
  `learn_from` refuses Natasha for the main model, and `dataset_owners` always
  excludes her). `core/learning_evaluation.py` is the measurement: snapshot → run
  an action → snapshot again → report the **measured** delta and a named metric
  set (a zero delta is reported as zero; a fall is a regression).
  `core/learning_gate.py` is the held-out gate `learning_accuracy` (22
  judgements with **negative controls**: an unsupported claim not integrated, a
  single success not promoting a procedure, one voice not overriding evidence,
  silence refused, Natasha's learning excluded, no model weight touched), a metric
  in `evaluation` (overall 0.988212 → 0.988444). Extended:
  `core/cognitive_controller.py` gains a **lazy** `learning()` coordinator that
  reuses the controller's own graph/ontology/learner/memory, plus
  `learn_knowledge`/`learn_claim`/`learn_experience`/`record_feedback`/
  `extract_learning_patterns`/`learning_status` and a `learning.recorded` event
  (a controller that never learns behaves exactly as before); `gui/cognition.py`'s
  `CognitiveService` gains the same eight operations, so the cognition window and
  the CLI share one learning system; and `cli/learning.py` is the headless twin
  (`python -m cli learning status|knowledge|experience|feedback|patterns|history|
  metrics|evaluate|rollback`, wired in `cli/menu.py` and `cli/__main__.py` as the
  `learning` command). The cognition window gained a **Learning & Experience**
  sidebar section (`gui/cognition_dialog.py`, key `learning3`) exposing all seven
  Phase-3 controls through the same catalogue-driven buttons, notes, and tooltips
  as every other control, with the governed *Roll the learning back a version*
  asking for confirmation first; `core/cognition_catalog.py` gained seven
  bilingual entries and a new section, and its gate now resolves a capability's
  command against the **real** subcommands of whichever CLI module it names
  (`cli.cognition` *or* `cli.learning`), so a `cli learning …` string is checked as
  strictly as a `cli cognition …` one; and `cli/learning.py`'s `rollback` is now
  genuinely governed (refused without `--approve`, exit `4`).
  `tests/test_learning_phase3.py` (79 tests) and
  `tests/test_learning_cli.py` (16 tests) pin the record, the store, the four
  pipelines, the coordinator, the evaluation, the controller wiring, the gate, and
  the CLI, and `tests/test_cognition_window.py` pins the window's new section and
  its governed rollback. Gates: ruff clean, mypy OK, evaluation PASS, pytest green.

- Phase 5 — **the seven personalities as independent cognitive agents in one shared
  system**: a personality used to be a *character* (a persona, a configuration, a
  learning record, and a mouth) with no single object owning its identity,
  capabilities, working context, goals, memory access, and learning scope
  together, and nothing that could route a request to the right personality,
  delegate between them, or resolve their disagreements. `core/agents/` adds that
  framework, **additively** and over the existing character system (which is
  reused, never replaced). `registry.py` is the **personality registry**: one
  `PersonalityProfile` per owner (identity, role, specialisation, style, model,
  capabilities, memory scope, learning scope, privacy, configuration version),
  resolving either vocabulary (`sources`/`jarvis`, `model`/`fayd_al_ruh`) to one
  profile and an unknown key to the project's own model -- never a made-up
  personality. `capabilities.py` is the **capability model**: a closed
  `AgentCapability` vocabulary, a per-owner **hard ceiling** (`capability_ceiling`),
  an effective set that is always `requested ∩ ceiling` (so a configuration
  **cannot widen it**), a `CapabilityGateway` that decides and audits every request,
  and `CapabilityDenied` on the strict path; `SEARCH`/`WRITE_FILES` are refused by
  default. `memory_access.py` is the **memory access layer**: a personality reads
  its **own** memory, the project's model reads a **shareable** character's, and a
  character may **never** read another's (nor the model read Natasha's) -- the guard
  runs **before any path is resolved** and a refusal raises `LearningAccessError`.
  `learning_scope.py` is the **learning scope**: who a personality may learn from,
  who may **contribute** to the aggregated dataset, and who is **excluded**
  (Natasha); `aggregated_dataset_owners()` is the one function the corpus reads and
  `aggregated_dataset_is_clean()` proves no private owner is present.
  `context.py` is the **independent working context** (one bounded, owner-scoped
  turn log per personality); `goals.py` is the **goal/task manager** (a parent/child
  task tree, a depth bound, and the `TaskStatus` lifecycle
  `pending → running → succeeded/failed/refused/timed_out/cancelled`); `runtime.py`
  is the **agent runtime** (build a task, check capabilities, request a governor
  grant, run an injected executor, enforce a timeout and a cancellation token,
  validate the result -- a successful-but-empty answer is invalid -- record the
  task, and publish lifecycle events); `routing.py` is the **task router**
  (classify into a `TaskType`, score each suitable personality on **named factors**,
  keep the choice across a follow-up turn, honour a manual override while refusing
  a **non-character** one, and be **honest** when none is suitable);
  `collaboration.py` is **bounded collaboration** (a depth bound, a per-collaboration
  budget, a character-only target rule, and a provenance-carrying result);
  `conflict.py` is **conflict resolution** (compare the positions, **preserve** the
  disagreement by default, and let an opt-in `evidence` policy select only a
  **clearly stronger** case -- never a near-tie); `communication.py` is the
  **message bus**; `monitoring.py` is the **measured activity** (a refusal counted
  as a refusal, not a failure); and `system.py` is the **unifying facade** that
  composes them all over one shared configuration, so the CLI, the tests, and any
  GUI drive the same system. **The Natasha guarantee** is enforced at three levels:
  her **ceiling** omits `CONTRIBUTE_TRAINING`, her **scope** is non-contributing,
  and the **corpus** (`core/character_learning.training_keys()`, fixed here -- it
  excludes her, `character_learning_units` now defaults to it, and `persona_for` was
  corrected to key by the **mouth** vocabulary) never reads her records. The
  held-out gate `personality_agents_accuracy` (`core/agents/gate.py`, 42
  judgements with **negative controls**) runs the **real** wiring and is **proven to
  discriminate** (1.0 shipped, 0.0 empty, < 1.0 when a guard is removed), a metric
  in `evaluation` (`overall` 0.9895 → 0.9897). `cli/agents.py` is the headless twin
  (`python -m cli agents list|show|capabilities|route|run|collaborate|conflicts|
  monitoring|isolation`), mirrored as three menu entries.
  `tests/test_agents_phase5.py` (92 tests) and `tests/test_agents_cli_phase5.py`
  (19 tests) pin the registry, capabilities, runtime, context, goals, memory access,
  learning scope, the Natasha guarantee, routing, collaboration, conflict
  resolution, communication, monitoring, the composed system, and the gate. Docs:
  `docs/agents/MULTI_AGENT_ARCHITECTURE.md`, `docs/agents/AGENT_ISOLATION.md`,
  `docs/agents/AGENT_RUNTIME.md`.

- Phase 6 (roadmap) — **controlled model-weight training**: `ml/training/` is the
  safe, reproducible, local fine-tuning pipeline, and the *only* path that may
  touch weights -- and it only ever produces an **adapter**, never a base.
  `config.py` is a validated, bounded `TrainingConfig` with presets;
  `compatibility.py` answers which methods a given model/runtime/hardware
  **really** supports (a live in-project transformer trains in process; a **GGUF
  is refused by name** as a training base; **QLoRA is refused** without a CUDA GPU,
  and this machine's AMD/Intel GPUs have none); `resources.py` estimates the
  memory need and reads the disk honestly; `adapters.py` is the LoRA backend --
  `NumpyLoRAAdapter` freezes the base and keeps its own `A`/`B`, restoring the
  exact pre-add values so the base is **bit-for-bit** unchanged, and
  `PeftAdapterBackend` is the optional `[training]` transformers path;
  `datasets.py` builds a governed, validated, versioned, provenance-carrying
  dataset (`TrainingExample`/`DatasetBuilder`/`DatasetValidator`, deterministic
  splits, duplicate/leak/quality checks) and `aggregate_examples` is the one
  authorised aggregate; `isolation.py` re-derives the membership from the
  examples and enforces the **Natasha exclusion** (a hand-built aggregate
  containing her is refused); `trainer.py` records each run (software, hardware,
  metrics, base-preservation proof, cancellation, failure -- a cancelled or
  failed run writes no adapter); `evaluation.py` measures held-out and decides
  acceptance (`min_improvement`/`max_regression`); `registry.py` keeps the
  adapter history with `PromotionManager` (**never automatic**) and
  `RollbackManager` (**restores without deleting history**); `coordinator.py` is
  the one governed entry point (`feasibility`/`prepare_dataset`/`start`/
  `evaluate`/`promote`/`rollback`); and `gate.py` is the held-out gate (10
  judgements with negative controls) wired into `evaluation` as
  `training_accuracy` (1.0000). `core/model_manager.py` gains
  `training_adapters()`/`active_training_adapter()`/`activate_training_adapter()`
  as a **view** over that registry (only an *accepted* adapter may be activated).
  Headless twin: `python -m cli train status|compat|presets|feasibility|
  build-dataset|datasets|validate|run [--approve]|runs|evaluate|adapters|promote
  [--approve]|rollback|gate` (`cli/train.py`). Nothing here needs the network;
  the in-process path needs no extra. Docs:
  `docs/architecture/PHASE_6_IMPLEMENTATION_REPORT.md`.

- Phase 7 (roadmap) — **local multimodal perception**: route perception
  (documents, images, audio, speech) into the **same evidence pipeline as text**,
  so a perceived artifact becomes `Evidence`/`Document` with one provenance path
  and is never a verified fact. The new `perception/` package is a thin layer over
  the readers/engines the project already has -- never a second implementation --
  and importing it loads no model and no third-party package the base install
  lacks (`perception/__init__.py`). Its sixteen modules: `schema.py` is the one
  normalized result shape (`PerceptionResult`/`Segment`/`SourceType`/
  `ContentType`/`ExtractionMethod`/`PerceptionStatus`/`PerceptionWarning`);
  `limits.py` the validated, bounded `PerceptionLimits` + `CancelToken` +
  `temp_workspace` + `PerceptionTimeout`; `detector.py` file type detection
  (suffix **and** magic-byte sniff) and integrity validation; `router.py` the
  single routing decision; `documents.py`/`pdf.py`/`ocr.py`/`images.py`/
  `audio.py`/`speech.py` the pipelines; `metadata.py` text-free metadata;
  `normalize.py` content normalization (reusing `core.text_normalize`);
  `validator.py` the result validator + `perception_status()`; `provenance.py` the
  provenance manager over `core.provenance`; `models.py` the Model Manager
  integration; and `coordinator.py` the one public entry point (`perceive`:
  route → run → validate → attach provenance). A PDF is classified `text` /
  `scanned` / `mixed` and **OCR runs only on low-text pages** (a page with real
  text is never replaced); a legacy `.doc`/`.rtf` is *unsupported* with a "save as
  .docx" hint; nothing is silently dropped (a skipped/capped/failed page is a
  warning and the status is `PARTIAL`/`FAILED`/`UNSUPPORTED`).
  `core/perception_bridge.py` is the module the phase exists for:
  `to_documents` (citable `core.documents.Document`s chunked with the project's
  own `chunk_text`), `to_evidence` (one `core.evidence.Evidence` per
  content-bearing segment, provenance in `data`), `candidate_claims` (the
  project's own `RelationExtractor`, each claim carrying the result's evidence,
  **submitted for validation** -- never stored directly), `PerceptionBridge.ingest`
  (submits to every wired target and returns a `BridgeOutcome`), and
  `evidence_strength` (native > OCR > ASR > model, the honesty rule made
  explicit). `core/evidence_manager.py`'s `AcquisitionMethod` gains `OCR`,
  `SPEECH`, and `MODEL`, so a machine's reading of a picture or a voice is kept
  distinct from a document's own text layer. Section 7's transcript correction is
  `perception/speech.py`'s `TranscriptCorrection` + `correct_transcript` -- a
  **new** record traceable to the original audio (its result id and reference),
  never a mutation, and a blank correction is refused. `core/perception_gate.py`
  is the held-out gate (29 judgements with negative controls) wired into
  `evaluation` as `perception_bridge_accuracy` (1.0000; `overall` 0.9898 →
  0.9900). Headless twin: `python -m cli perception
  status|detect|read|classify|ocr|describe|audio|speak|ingest|ingest-text`
  (`cli/perception.py`, alias `perceive`, five menu entries). Nothing here reaches
  the network at runtime (the only `urllib` reference is a `file://` URI built
  with `Path.as_uri()`), and no perception model is mandatory: the vision model
  and a real STT/TTS engine each report their own real next step when absent
  (`python -m cli perception status`). Tests:
  `tests/test_perception_phase7.py` (64 tests). Docs: `docs/perception/` (11
  files) and `docs/architecture/PHASE_7_IMPLEMENTATION_REPORT.md`.

- Phase 8 (roadmap) — **autonomous planning and task execution**: interpret a
  goal, decompose it into tasks, build and **validate** a plan, select a
  permitted tool (and optionally an agent) per task, execute the permitted
  actions under the existing sandbox, monitor progress, verify the outcome
  against the **goal's own** criteria, recover from failure, revise the plan,
  and record the experience — all without ever widening the system's authority
  and without ever reporting a tool's success as the goal's success. Two new
  packages extend the architecture; nothing existing is replaced.
  `core/planning/` is the goal→plan half: `goals.py` (`Goal`, `GoalKind`,
  `GoalStatus`, `VerificationCriteria`, `GoalManager` — a goal's durability and
  the **authorization rule**: only a user goal or a subgoal of one authorizes
  execution, a *suggested* goal never does); `tasks.py` (`Task`, `TaskState` —
  one unit of work with preconditions, inputs, outputs, dependencies, tool,
  arguments, resources, permissions, success criteria, and failure handling,
  each a sequence of **immutable versions**); `tools.py` (`ToolDescriptor`,
  `ToolCatalogue`, `ToolSelection`, `RiskCategory`, `select_tool` — the
  centralized registry over the sandbox and its deterministic, explainable,
  allow-list-bounded selection); `decomposition.py` (`DecompositionEngine` — the
  rule-driven goal→tasks engine, **bounded** by `MAX_TASKS` and `MAX_DEPTH`,
  which never emits a task with no tool); a goal that asks to *list* ("list the
  files") decomposes to a `list_dir` step (`relative="."`), not a `read_file`
  step missing its file input, so a listing goal actually runs to success;
  `dependencies.py`
  (`DependencyGraph`/`DependencyError` — the DAG, topological order, and the
  sequential/independent/parallelizable classification); `plan.py` (`TaskPlan`,
  `PlanStatus`, `PlanValidation`, `validate_plan`); `coordinator.py`
  (`PlanningCoordinator`, `default_planner` — decompose → select → validate →
  plan, plus **replanning** and persistence); `storage.py` (`GoalStore`,
  `PlanStore` — durable JSON, corrupt-document tolerant).
  `core/execution/` is the plan→verified-outcome half: `engine.py`
  (`ExecutionEngine`/`TaskExecution`/`ExecutionReport` — dependency-ordered
  scheduling, argument validation, `{task_id}` output chaining, bounded retries,
  cooperative cancellation, and an injected `runner` seam); `permissions.py`
  (`PermissionManager`/`PermissionRecord`/`ActionCategory` — the permission and
  approval gate over the sandbox allow-list, the human-approval gate, and an
  agent's capability ceiling); `verification.py` (`OutcomeVerifier`/`Outcome`/
  `VerificationResult` — verify the **goal's** criteria, never merely a tool's
  success); `recovery.py` (`RecoveryManager`/`RecoveryDecision`/`Checkpoint` —
  bounded, **safety-aware** recovery that never retries an irreversible action,
  plus checkpoint/resume); `history.py` (`ExecutionHistory`/`ExecutionEntry`/
  `redact` — the append-only, credential-redacting audit log); `monitor.py`
  (`ExecutionMonitor` — live progress/ETA); `coordinator.py`
  (`ExecutionCoordinator`/`ExecutionResult`/`default_executor` — plan → execute
  → verify → recover → record the experience). `core/plan_evaluator.py` is
  extended with `OutcomeEvaluation`, `evaluate_outcome` (reads the run's own
  verification, duck-typed), and `record_experience`, so the outcome feeds the
  Phase-3 `LearningCoordinator` — a lesson is learned the same way every other
  lesson is, never by fine-tuning and never as a trusted fact. `core/goal.py`
  gains the status vocabulary (`PLANNING`/`PARTIAL`/`FAILED`/`CANCELLED`, a
  `terminal` property, `with_status`, and primitive serialization) and a durable
  `GoalStore`; `core/planner.py` gains plan persistence; `core/tool_agent.py`
  gains running a chosen plan through the sandbox and recording each step.
  Authority is never widened: only an authorized goal runs, only a permitted
  tool runs, a risky action needs a live approval, an agent cannot exceed its
  ceiling, and a tool's success is not the goal's — each pinned by a **negative
  control**. `core/planning_gate.py` is the held-out gate (37 judgements)
  wired into `evaluation` as `task_execution_accuracy` (1.0000; `overall`
  0.9900 → 0.9902). Headless twin: `python -m cli autonomy
  plan|run|tools|goals|show|history|gate` (`cli/autonomy.py`, aliases
  `autonomy`/`autonomous`, five menu entries). CPU-first, offline, no model, no
  network. Tests: `tests/test_autonomy.py` (86 tests). Docs:
  `docs/architecture/PHASE_8_IMPLEMENTATION_REPORT.md`.

- Phase 9 (roadmap) — **controlled self-improvement**: an automated, **human-gated**
  loop for the project itself — monitor → detect → propose → isolated test →
  measure → accept/reject → deploy → roll back — that never widens its own
  authority. It **reuses** the existing infrastructure rather than competing with
  it and adds nothing that can bypass a gate. The one facade is
  `core/improvement/loop.py`'s `ImprovementLoop` (reached through
  `core.self_improvement.improvement_loop(root, state_root=…)` and
  `SelfImprovement().loop(...)`, whose `requires_human_review=True` behaviour is
  unchanged); the loop only *orders* the pieces. `core/improvement/metrics.py` is
  the structured metric vocabulary (26 metrics in `METRIC_CATALOGUE`, each with a
  component, kind, direction, unit, and tolerance; a `MetricSample` carries a
  timestamp and a `Provenance` of `measured`/`estimated`/`reported`, so a
  measurement is never confused with an estimate) and `monitor.py` is the collector
  (`PerformanceMonitor` with a bounded ring, configurable via `MonitorConfig`,
  `attach`ing to the event bus, and `sample_resources` reading the machine's own
  figures with an honest `None` where the platform cannot report one);
  `health.py` reports a status that is `UNKNOWN` — never "healthy" — when there is
  nothing to read. `weakness.py` turns measurements and reported failures into
  evidence-backed `Weakness` findings (id, kind, evidence, component, frequency,
  severity, confidence always `< 1.0`, impact, suggested investigation, related
  metrics) under two honesty rules: a **single failure is never a weakness**
  (`minimum_frequency` default 2) and **correlation is never stated as a cause**.
  `proposals.py` generates structured `ImprovementProposal`s (all 14 phase fields
  plus `source_weakness_id`, so a proposal is traceable to the finding it answers;
  a kind with no planner yields *no* proposal) and `prioritization.py` ranks them
  on nine **named** factors with documented weights, honouring a user override and
  never pre-empting user-requested work. `sandbox.py` is the experiment isolation:
  a **git worktree** (reusing `core/code_studio.py`, whose `run_checks` gained
  `command`/`timeout`/`env`) on its own branch, a throwaway `FAYD_DATA_DIR` (so a
  candidate's writes cannot reach real learned data), confinement that refuses an
  escape or a forbidden file (`.git`, `pyproject.toml`, `requirements.txt`,
  `.github`), bounded `SandboxLimits`, and cleanup that removes the worktree.
  `experiments.py` runs one `CandidateChange` through the project's checks and an
  injected `runner` seam; `regression.py` compares against the project's own
  `evaluation/baseline.json` using the evaluation suite's metric specs; and
  `evaluation.py` runs the ten-step comparison, marking a run with no metrics
  **inconclusive** (never a pass) and confirming its verdict with the Phase-6
  acceptance rule (`cognition.versions.ModelRegistry.should_accept`, whose
  `rollback()` now returns the last accepted version). `approval.py` is the human
  decision — it **refuses an approver named `improvement-loop`**, binds an
  approval to one proposal, and supports reject. `deployment.py` refuses in a
  deliberate order so a refusal can never have a side effect: a sensitive touch
  (`model_weights`/`training_dataset`/`security`/`permissions`, in
  `REFUSED_TOUCHES`) is refused and routed to the Phase-6 training governance or
  the security controls; approval is checked before anything is read or written; a
  `source_code` change returns `MANUAL_MERGE_REQUIRED` (the human merges it through
  the Code Studio); a configuration change is applied only after a backup, with a
  version. `rollback.py` restores only the files a deployment changed, from that
  deployment's own backup, verifies its own restore, and **preserves** the
  deployment and rollback in the append-only history. `history.py` is that audit
  trail (no `delete`, no `edit`). `gate.py` is the held-out gate
  `self_improvement_loop_accuracy` — 43 judgements run against the **real** code,
  with **negative controls** (a single failure is not a weakness, a regression or
  an unmeasured run is not an improvement, an escape or a protected file is
  refused, an unapproved or sensitive change is refused, the loop cannot approve
  its own change, no forbidden operation is exposed) — wired into `evaluation` as a
  metric that enters `overall` (0.9902 → 0.9903). The ten `FORBIDDEN_OPERATIONS`
  are enforced **structurally** (the loop has no method with any of those names)
  and `assert_secure()` checks seven live invariants, so a regression that widened
  the loop's authority fails there rather than passing silently. Personality
  isolation (`core/learning_isolation.py`) and Natasha's training-data exclusion
  (`core/character_learning.training_keys()`) are read and preserved. Headless
  twin: `python -m cli improve status|metrics|monitor|health|detect|propose|
  experiment|approve|reject|deploy|rollback|history|security|gate`
  (`cli/improve.py`, aliases `improve`/`self-improvement`/`self_improvement`,
  seven menu entries; `experiment` and `deploy` need `--approve`), mirrored as four
  **read-only** GUI actions in the sidebar's *System* group (the mutating commands
  are CLI-only so the confirmation is explicit). CPU-first, offline, no model, no
  network. Tests: `tests/test_self_improvement_phase9.py` (72 tests) and
  `tests/test_improve_cli.py` (12 tests). Docs: `docs/self_improvement/` (11 files)
  and `docs/architecture/PHASE_9_IMPLEMENTATION_REPORT.md`.

- Phase (D) — **a character's own knowledge is more present, and can be trained
  on** (the character-knowledge follow-up). A character answers from its own bulk
  corpus by **retrieval** (the corpus is injected into its standing instruction
  each turn, because a GGUF mouth cannot be fine-tuned in place), so the way to
  make that knowledge "more present" is to inject more of it -- and the dials that
  governed it were module constants, not configuration. Three pieces close it.
  **(1) The injection limits are dials.** `core/character_knowledge.py` now
  resolves them as explicit argument -> `FAYD_KNOWLEDGE_LIMIT` /
  `FAYD_KNOWLEDGE_MAX_CHARS` / `FAYD_KNOWLEDGE_PASSAGE_CHARS` env -> the shipped
  default, each **clamped** to a documented range (`LIMIT_RANGE` 1..50,
  `MAX_CHARS_RANGE` 500..100000, `PASSAGE_CHARS_RANGE` 100..20000); a
  `CharacterKnowledge` accepts per-reader `limit`/`max_chars`/`passage_chars`, and
  `retrieve()`/`reference_block()` use them. The shipped defaults are **raised**
  (4 -> 6 passages, 4000 -> 8000 characters, 1000 -> 1200 per passage) so a
  character answers from more of its corpus out of the box. `reference_block` now
  always carries the first passage (trimmed to fit) rather than yielding an empty
  block when one passage exceeds the budget. **(2) A new configuration section.**
  `core/character_config.KnowledgeConfig` (section **F. Knowledge corpus**) carries
  `limit`/`max_chars`/`passage_chars`, the opt-in `train_on_corpus` switch, and
  `train_max_chunks`, with the same validation every other section has
  (`passage_chars <= max_chars`); it round-trips through `to_primitive`/
  `from_primitive`, is rendered by `describe()`, has a `replace_knowledge()` editor,
  and `effective_training` is the switch **and** `not is_private` -- so a
  hand-edited file can never enable training for Natasha, exactly as
  `effective_sharing` works. `ai.characters.CharacterMouth._build_knowledge()`
  reads the character's own section, and `reload_config()` rebuilds the reader so
  an APPLY is in force on the next answer. It is editable everywhere the other
  sections are: the Characters window's new **F. Knowledge corpus** page (with an
  honest note naming the private-character refusal and the real training next
  step), the CLI `python -m cli characters set --knowledge-limit/--knowledge-max-
  chars/--knowledge-passage-chars/--train-on-corpus/--train-chunks`, and
  `knowledge` now prints the resolved dials and the effective training state.
  **(3) An opt-in training path.** `ml.llm.corpus` gains
  `character_knowledge_sentences`/`character_knowledge_units` (one document per
  character, for an honest document-level split) and `knowledge_base_sentences`,
  threaded through `build_corpus`/`corpus_units` and the
  `include_character_knowledge`/`character_knowledge_chunks` flags;
  `training_corpus_keys()` reads the **registry** (so an APPLY counts) and is
  intersected with the shareable owners, and a private key is refused even when
  named explicitly -- nothing is trained on a private corpus by any route. Wired
  through `ml.llm.__main__`'s `--llm-character-corpus`/`--character-corpus-chunks`
  and `ml.release`'s `TrainingConfig`/`--llm-character-corpus`/
  `--character-corpus-chunks`, with the counts recorded in `corpus_summary` and
  folded into `corpus_balance`. The held-out isolation gate gains a negative
  control (`config-cannot-train-natasha`), and `tests/test_character_corpus_
  training.py` (new) pins the opt-in, the chunk bound, the private refusal, the
  `build_corpus`/`corpus_units` wiring, and the registry read; `tests/
  test_character_knowledge.py` pins the dials, the resolution order, the clamping,
  and the per-reader limits; `tests/test_character_system.py` pins the CLI. Gates:
  ruff clean, mypy 1027 files OK, evaluation PASS, pytest green.

- Phase (E) — **a universal linguistic polish, and full Arabic vocalization, for
  every character**. The project answers through seven characters (Jarvis, Ultron,
  Vision, Banner, Natasha, Hakeem, Cloud) and its own trained model, and each reply
  went straight to the reader -- so the same small-model scars (a space before a
  full stop, a missing space after a comma, a lowercase sentence opening, doubled
  punctuation, an Arabic sentence punctuated with ASCII `?`) appeared in every mouth
  but the companion's: only Natasha (and, later, Hakeem) ran the companion's
  polisher. `core/text_polish.py` (new) is now the **one** entry point every answer
  shares. `polish_answer(text, *, language=, tashkeel=, tashkeel_mode=)` returns a
  `PolishReport` (the text, the language, the changes, and the vocalization mode)
  and reuses `companion.polish`'s rules, so the typography lives in one auditable
  place; `polish_text` is the text alone and `tashkeel_text` the direct doorway to
  the vocalizer. The wiring is `core.jarvis.JarvisMode.handle`, the one choke point
  the GUI, the CLI, and every mouth pass through: the answer **body** and the
  **lead** are polished (the reasoning layers are data and are left alone), the
  language is the *question's* own, and the polish is `best_effort` -- a problem in
  it can never break an answer. `JarvisMode(polish=True)` is the default, so the
  polish is on for every session, and a caller that wants the raw mouth output can
  turn it off. The companion and the scholar now call the *same* entry point
  (`companion/companion_agent.py`, `hakeem/hakeem_agent.py`), so an Arabic reply is
  fully vocalized exactly when the user turned tashkeel on, whichever character
  answered. **Full Arabic vocalization** is `core/arabic_tashkeel.py` (new): a
  deterministic, dependency-free diacritizer with three honest layers -- a curated
  **lexicon** of the words the project itself writes (its function words, its
  petroleum vocabulary, and its glossary terms) with their correct vocalization; a
  set of **certain pattern rules** for a word the lexicon does not hold (the
  definite article's moon/sun letter, a long vowel after its short vowel, the tāʾ
  marbūṭa and the alif maqṣūra); and a bounded **case-ending pass** (a real, if
  simplified, grammar: nominative by default, genitive after a preposition,
  accusative after `إنّ` and its sisters, jussive after `لم`). Two modes: `formal`
  (فصحى, case endings included) and `colloquial` (عامية, the lexical and pattern
  vowels only). It is honest by construction: nothing is invented for a word the
  project did not write (the word keeps whatever marks *are* certain and the report
  **counts** it, so coverage is measured rather than trusted), a wrong vowel mark is
  worse than none (a rule is never a guess), English and every non-Arabic token are
  returned byte-identical, and it is idempotent (the existing marks are stripped and
  re-derived, so a second pass is a no-op). **The choice is a saved preference**:
  `PreferenceRecord.tashkeel`/`tashkeel_mode` (off by default, so a bare answer
  stays the project's output), flipped by the new `tashkeel on`/`tashkeel off`/
  `tashkeel colloquial` conversation control (`core/jarvis_controls.ControlIntent.
  TASHKEEL`, matched exactly, with Arabic cues, so a real question is never
  hijacked) and persisted through the same `on_preference` hook the `web` control
  uses; a headless run can override it for one process with `FAYD_TASHKEEL`/
  `FAYD_TASHKEEL_MODE` (the precedence is argument → environment → saved →
  default). The CLI is `python -m cli polish ["text"] [--tashkeel] [--tashkeel-mode
  formal|colloquial] [--quiet]` and `python -m cli tashkeel ["text"] [--mode] 
  [--status]` (`cli/text_polish.py`, the headless twin), mirrored as the menu entry
  *Polish a reply and fully vocalize Arabic*. The held-out gate is
  `core/polish_gate.py`'s `polish_accuracy`: a catalogue of hand-written judgements
  run against the **real** entry points with **negative controls** (Arabic is
  vocalized only when asked and English never, an already-vocalized reply is not
  double-marked, a Latin identifier/decimal/range survives untouched, a clean
  sentence is left as it is, no word is added or removed, the colloquial mode drops
  the case endings), plus a **wiring** judgement that runs a real `JarvisMode` so a
  regression that dropped the call fails here -- it enters `evaluation`'s `overall`
  (1.0000; overall 0.9903 → 0.9906). `tests/test_text_polish.py` (39 tests),
  `tests/test_text_polish_cli.py` (9 tests), and `tests/test_polish_gate.py` (10
  tests) pin the vocalizer, the polisher, the preference, the conversation control,
  the companion/scholar wiring, the environment overrides, the CLI, and the gate.
  Gates: ruff clean, mypy 1036 files OK, evaluation PASS, pytest 6614 passed.

- Phase (F) — **training resumes from where it stopped instead of restarting**.
  Every trainer kept its learned models on disk, but only the language model could
  actually *continue*: `ml/petroleum.py`'s policy/brain loops and `ml/__main__.py`'s
  base pipeline re-ran from episode 0 on every invocation, so a run interrupted at
  hour two restarted at hour zero. `ml/checkpoint.py` (new) is the missing
  bookkeeping: one small JSON **progress ledger** (`training_progress.json`) written
  beside the models it describes, recording each unit's **cumulative** completed
  count and the artifact it left behind, under a **scope** (`petroleum`, `ml`) so
  several trainers can share a folder. Three honesty rules: a **changed
  configuration invalidates the record** (the ledger stores a fingerprint of the
  task list, seed, and replay batch -- but deliberately **not** the episode budget,
  which is what makes a *top-up* possible), a **corrupt ledger reads as empty** (a
  crash mid-write cannot brick a trainer), and it is **bounded**
  (`DEFAULT_MAX_UNITS`). The trainers gained resume: `train_petroleum(...,
  resume=True)` loads a task already trained to the budget from its saved policy and
  brain (no retraining) and continues one trained part-way for the remaining
  episodes, writing both artifacts and the ledger back; `ml/__main__.py` does the
  same through `_train_task_with_resume` (tiers 1 and 2 together) and forwards
  `--resume`/`--fresh` to the release child. `ml/release.py` threads `resume` into
  both the petroleum run and the base child process. **A resumed run is not merely
  similar to an uninterrupted one -- it is identical**: `QLearningAgent.save/load`
  and `CognitiveBrain.save/load` now persist their RNG state (the agent's PCG64
  generator, the brain's replay `random.Random`), so the continued episodes draw
  the same sequence, and the gate proves `3 then resume to 6` leaves the *exact*
  bytes an uninterrupted `6` leaves. `cli/train.py` gains `run --resume-from
  <adapter>` (continuing the controlled Phase-6 job from an earlier adapter), a
  `resume-gate` command, and `_run_id` gained microseconds so a resume started in
  the same second no longer collides ("the run id ... already exists"). **Resume is
  the default** everywhere and `--fresh` is the opt-out: `ml`, `ml.petroleum`,
  `ml.llm`, `ml.release`, and the CLI/GUI menu entries all continue unless asked
  not to (the existing menu labels and their `--resume` arguments are unchanged,
  and a new menu entry *Check that training resumes instead of restarting
  (held-out gate)* runs the gate). The held-out gate
  `ml/resume_gate.py` (`training_resume_accuracy`) runs the **real** trainers on a
  fast task and checks six properties with **negative controls** -- the ledger
  round-trips and tolerates corruption, a changed config resets a record while a
  raised budget keeps it, a finished task is loaded not retrained (byte-identical),
  a partial run continues to the uninterrupted bytes, a raised budget tops up
  (6 → 8), and the language model's own resume still raises the step count; it is a
  metric in `evaluation` (`training_resume_accuracy`, entering `overall`).
  `tests/test_training_resume.py` (35 tests) pins the ledger, the RNG round-trips,
  the petroleum resume and top-up, the CLI flags, and the gate. Gates: ruff clean,
  mypy OK, evaluation PASS, pytest green.

- Phase 65 — **the Presentation Studio builds a whole professional deck from a
  pasted training schedule**. The Studio could discuss a subject and draft slides
  one batch at a time, but a user who already had a *training schedule* -- the days
  and the topics to be taught -- had to re-enter every topic by hand, and the
  slide content it produced was generic prose rather than scientific material.
  Three pieces close it, all additive (the manual workflow is untouched).
  **(1) A deterministic schedule reader.** `core/presentation_schedule.py` (new)
  parses a pasted schedule into a structured plan: `ScheduleTopic` (a `label`, a
  `number`, a `title`, its `details`, and a readable `heading` such as
  "Day 1 — Porosity and permeability"), `SchedulePlan` (`title`/`topics`, with
  `is_empty`, `topic_headings()`, `outline_sections()`, and a round-tripping
  `to_primitive`/`from_primitive`), and `parse_schedule(text, title=)`. It reads
  English and Arabic day words ("Day 1", "اليوم الأول", "Session two"), digits,
  bullets, and a bare topic list -- an indented line under a day becomes that
  day's sub-topic -- with bounded `MAX_TOPICS`/`MAX_DETAILS`/`MAX_TITLE_CHARS`
  and a shared `SCHEDULE_EXAMPLE`. Honest by construction: an unrelated line
  ("Playlist") is never read as a day (a day noun must open the line), and a
  blank schedule yields no plan rather than a fabricated topic.
  **(2) A one-step build with a scientific prompt.** `gui/presentation.py` gains
  `SCHEDULE_PROMPT` (a professional, precise prompt: a short title, then 3-5
  complete scientific/engineering statements with the governing relation and the
  key quantity with its units), a `BuildReport` dataclass (the project, the plan,
  the drafted count, the state, a `summary()`, and an `as_dict()`), and
  `PresentationService.build_from_schedule(title, schedule, *, subtitle=,
  audience=, language=, text=)`. It parses the schedule, seeds the outline
  **deterministically** from the plan (one section per day), approves it, and
  drafts **one numbered slide per topic and sub-topic in schedule order** through
  `draft_slides_from_schedule` (each slide keeps its `section`/`subsection`, so the
  deck's numbering follows the training plan), leaving the project in *slide
  review*. A supplied `text` is used instead of the assistant, so the whole path
  runs with no model. `parse_schedule` is exposed on the service too.
  **(3) The window and the CLI.** The Presentation Studio window gains a **From a
  schedule** sidebar section -- a title field, a paste box (pre-filled with the
  worked example), a primary **Build the deck** button (worker thread, live
  progress, then the project is opened and its slides numbered), and a **Read
  only** button that reports the topics without building anything -- and its
  workflow section is relabelled as **Production steps** with clearer, universal
  labels (*1 Content & discussion* … *8 Export the .pptx*), matching PowerPoint's
  own vocabulary. The CLI gains `python -m cli presentation from-schedule TITLE
  [--schedule TEXT|--schedule-file F|--example] [--parse-only] [--text|--text-file]
  [--subtitle|--audience|--language] [--json]`, and the assistant is loaded only
  when the slides will really be asked for (a `--parse-only` or `--text` run needs
  no model). A menu entry demonstrates it. `tests/test_presentation_schedule.py`
  (new, 17 tests) and a window test pin the reader (English and Arabic days, the
  bare list, the blank-schedule and unrelated-line negative controls, the round
  trip), the build (the numbered deck, the scientific prompt, the no-model path,
  the blank-schedule refusal), and the CLI (parse-only, build-with-text, pure
  JSON). Gates: ruff clean, mypy 1088 files OK, evaluation PASS (`overall` 0.9909
  unchanged), presentation suite 260 passed.

- Phase 66 — **pasting a schedule into the chat builds the deck, and the title is
  optional**. Phase 65 added the *From a schedule* box, but the user's own
  workflow is to paste the schedule into the window's **chat** -- and there the
  schedule was read as a discussion question, so a pasted schedule produced a
  prose answer, never a deck. Two small, additive changes close it.
  **(1) A conservative schedule detector.** `core/presentation_schedule.looks_like_schedule(text)`
  reports whether pasted text reads as a schedule: it needs **more than one line**
  and either two or more day/session lines, one day line with at least one topic
  beneath it, or a bare list of several short topic lines none of which is a
  sentence or a question (`_is_topic_line`, bounded by `_MAX_TOPIC_WORDS` and
  `_MIN_BARE_TOPICS`). A one-line question, a paragraph, and a list of full
  sentences all return ``False`` -- the negative controls the window test pins, so
  a real question is never mistaken for a schedule.
  **(2) The chat builds the deck.** The Presentation Studio's `_on_discuss` now
  runs the detector first: when the composer's text reads as a schedule it calls
  the **same** build path the *From a schedule* box uses (factored out as
  `_start_schedule_build(schedule, title)`, so the two entry points cannot
  diverge), clears the composer, and drafts the whole numbered deck; otherwise it
  discusses as before. The composer's placeholder and the *From a schedule* hint
  both say the chat accepts a schedule too. The CLI's `from-schedule` **title is
  now optional** (`nargs="?"`): with no title the first topic's own words become
  it, so `python -m cli presentation from-schedule --schedule "..."` works.
  `tests/test_presentation_schedule.py` gained eight detector tests and two
  CLI-title tests; `tests/test_presentation_window.py` gained the chat-paste
  build and the question-is-not-a-schedule negative control. Gates: ruff clean,
  mypy 1088 files OK, evaluation PASS (`overall` 0.9909 unchanged).

- Importing **ready-made `.npz` weights** so the project's own training tools
  continue them. A user who has a `.npz` trained elsewhere (a checkpoint, a
  petroleum policy, a small model, or an optimiser-state sidecar) can hand it to
  the project and resume with the existing trainers, instead of only being able to
  continue the committed checkpoints. `core/checkpoint_import.py` is the engine,
  dependency-free and reading the file's own structure (never guessing):
  `npy_members` lists the arrays inside the archive, `classify_members` orders the
  test **most-specific-first** (`language` if `config`+`p0`; `state` if
  `steps`+`t`+`m0`; `policy` if `W`+`epsilon`; `model` if `kind`; `unknown`
  otherwise), and `read_weight_info` returns a `WeightInfo` (`valid`, `kind`,
  `resumable`, the parsed `checkpoint` header via `core.model_files`, the
  `task` a policy names, and the tokenizer/state sidecar paths). `destination_for`
  resolves a kind to the **exact folder the trainer reads from** --
  `checkpoints_dir()/fayd-llm.npz` and `fayd-llm.state.npz` for the language
  model, `artifacts_dir()/petroleum/policy_<task>.npz` for a policy (refused when
  no task is named), `artifacts_dir()/<name>` for a small model -- so an imported
  file is one the trainer finds without a flag. `install_weights` copies
  **atomically** (a temp file renamed into place, so a crash leaves no half-file),
  **refuses to clobber** an existing file without `force` (and, when forced, keeps
  a timestamped `<name>.bak` whose bytes equal what it replaced), and installs a
  language checkpoint's `.tokenizer.json` and `.state.npz` sidecars beside it (so
  a resume encodes with the right token index space and continues its optimiser
  moments). `fetch_weights` is the governed network path: it refuses anything but
  HTTPS (and a non-`.npz` name) and needs `approved=True`, then stages the file
  under `core.paths.checkpoint_import_dir()` before installing it. `resume_plan`
  names, as a **string**, the command that continues each kind
  (`python -m cli training-center lm-train --resume`, `python -m cli petroleum
  --resume`, `python -m cli ml`) -- deliberately not an action, because
  continuing training is the existing trainer's job. `list_installed` reads the project's own folders and
  reports what is ready to continue. Reachable headless as `python -m cli
  checkpoints status|install|fetch|list|kinds|plan|inspect` (`cli/checkpoints.py`,
  alias `weights`; `install` exits `4` on a clobber refusal, `fetch` needs
  `--approve`), the trainer's own flag `python -m ml.llm --import-checkpoint F`
  (which installs the file, then sets `resume` so the run continues from it), the
  Model Manager (`importable_weights`/`import_weights`/`installed_weights`, its
  window's **Import weights** section, and `python -m cli models
  import-weights|installed-weights|weight-kinds`), and the menu's two entries. The
  held-out gate `core/checkpoint_import_gate.py`'s `checkpoint_import_accuracy`
  (six judgements with **negative controls**, run on the real engine and the real
  trainer) is a metric in `evaluation` (`overall` 0.9912 → 0.9913):
  `tests/test_checkpoint_import.py` (41 tests) pins the recognition, the
  installation and backups, the fetch gate, the listing, the CLI, the trainer
  flag, the Model Manager delegation, and the gate.

- The **committed weights pack** (`core/weights_pack.py`, Phase 1) and the
  **one-step continue workflow** (Phase 3): the project ships a curated,
  committed set of ready-made `.npz` weights -- the language-model checkpoint
  (with its tokenizer and optimiser-state sidecars) and the 67 petroleum
  policies -- described by a small JSON manifest (`weights/manifest.json`: key,
  kind, file, sidecars, sha256 digest, architecture, provenance, and the command
  that continues it), and a clean clone can continue any of them without naming a
  file. `load_pack`/`generate_manifest` read and (re)build the manifest (paths
  resolved against the repository root, so the pack **indexes** what ships with no
  second copy); `verify_entry` checks a file against the pack's own digest, kind,
  architecture, and sidecars (a tampered file, a mismatched architecture, a
  missing sidecar, and a wrong kind are each **refused**); `install_pack`/
  `install_entry` verify first and install through the same
  `core.checkpoint_import.install_weights`, so an installed entry lands in exactly
  the file the trainer reads (and never clobbers without `--force`, keeping a
  backup when forced); `select_keys(pack, kind)` is a trainer's own filter;
  `pack_status` reports what the pack offers and what is installed. The **continue**
  path ties it together: `python -m cli weights continue KEY [--run]` verifies and
  installs the entry, then names (or runs) the trainer command, and the trainers
  gained a bootstrap flag -- `python -m ml.llm --install-weights [KEY]`,
  `python -m ml.petroleum --install-weights`, and `python -m ml --install-weights`
  each install the pack's own entries (language model / policies) into the folder
  they resume from and then continue, so a fresh checkout is one command from
  training. Reachable headless as `python -m cli weights
  status|list|verify|install|plan|generate|continue` (`cli/weights.py`), the Model
  Manager window's **Weights pack** section and `python -m cli models
  weights-pack|verify-weights|install-pack|continue-weights`, and the menu. The
  held-out gate `core/weights_pack_gate.py`'s `weights_pack_accuracy` (negative
  controls, run on the real engine) is a metric in `evaluation`;
  `tests/test_weights_pack.py` pins the engine, the CLI (including `continue`),
  the trainer bootstrap, the shipped pack, and the gate.
- The weights pack's **provenance and a `show` view** (Phase 4). Every pack entry
  records *how its weights were produced*, and the pack surfaces it rather than
  taking the file on faith. `PackEntry.provenance` carries the producer (the
  trainer), the source file, the task, the digest algorithm, the licence, and the
  file's **own** modification time (read from the file, never "now", so
  regenerating the manifest does not rewrite a fact); `PackEntry.origin` names
  where the weights came from (producer, else source) and
  `PackEntry.provenance_line()` renders the fields the manifest actually records,
  in `PROVENANCE_LABELS` order, leaving an absent field out (never a fabricated
  "unknown"). `_language_entry`/`_policy_entry` fill it in `generate_manifest`,
  and `PackEntry.describe()` prints the provenance line under the entry's head.
  `python -m cli weights show KEY [--json]` prints one entry in full (its kind,
  file, architecture, provenance, and continue command); `plan` now prints the
  provenance too. The held-out gate gains a judgement
  (`provenance_is_recorded_and_surfaced_without_inventing_a_field`): a generated
  entry must name its origin, and a bare entry must invent none.
  `tests/test_weights_pack.py` pins the recorded provenance, the absent-field
  rule, and the `show` command; the README documents the pack and the one-step
  continue workflow.

- The weights pack's **whole-pack integrity verdict** (Phase 5). `verify` answers
  "is this file what the pack says it is" and `pack_status` answers "what does the
  pack offer and what is installed"; the third question a clean clone asks -- *is
  the whole pack intact and ready* -- is now answered by
  `core.weights_pack.integrity_report(root)`'s `IntegrityReport`. It reads (and,
  unless a caller supplies them, verifies) the pack once, and `complete` is true
  **only** when the pack is available, every entry verified, and every entry
  installed; `failed`/`unverified_keys` name what did not pass or was not checked,
  so a *partial* verification tuple is reported `complete=False` with the missing
  keys named -- a half-checked pack is never mistaken for a whole one.
  `describe()` prints one verdict line; `to_primitive()` is the machine shape.
  Reachable headless as `python -m cli weights integrity [--root R] [--json]`
  (exit `0` complete, `4` incomplete, `3` no pack), the menu entry *Weights pack:
  check that the whole pack is intact and ready*, and the held-out gate's new
  judgement
  (`the_integrity_verdict_is_complete_only_when_every_entry_is_verified_and_installed`,
  with negative controls: an uninstalled pack is incomplete, an installed one
  complete, a partial check never complete). `tests/test_weights_pack.py` pins the
  verdict, the tampered-entry report, the partial-check rule, the missing pack,
  and the CLI.

- Phase 67 — **the Romance & Companion Studio answers in full, and as it is
  written**. A reader reported two things about a companion's reply: it was
  sometimes **cut off**, and it appeared only once it was finished. Both had the
  same root -- the answer path was a single blocking call whose length was capped
  by the engine's own default -- so the fix is a raised, *applied* limit plus a
  streamed turn, built additively over the project's own Model Manager (no second
  runtime, no duplicate downloader).
  **(1) The Studio's own controls now reach the model.** `gui/romance.py`'s
  `RomanceStudioService` resolved an answer limit, a context length, and a
  temperature but never handed them to the runtime, so the window's **Answer limit
  (tokens)** control was saved and ignored and a reply was capped at the engine's
  default. `core/romance/routing.settings_from(context=, max_tokens=,
  temperature=)` is now the one place those choices are validated (each clamped to
  `core.model_settings`' own ranges, the answer limit held below the context, an
  unset field keeping the shipped default), the router exposes it, and
  `send`/`send_stream` pass it through to the runtime -- pinned end to end by a
  test that drives Studio -> router -> manager -> adapter and reads the settings
  the adapter actually received. The shipped default answer limit rose from 512 to
  **1024** (`core.romance.routing.SAFE_MAX_TOKENS`), because a 512-token cap
  truncated a long reply.
  **(2) The reply streams.** `core/model_runtime.LlamaCppAdapter` gained a
  `stream(prompt, *, settings)` that yields the runner's own content deltas (and
  records the finish reason, so a reply that hit the cap can be named);
  `core.model_manager.ModelManager.stream(model_id, *, prompt, settings=,
  load_if_needed=)` yields one `InferenceResult` per piece and **falls back to a
  single whole reply** when the runtime declares no streaming capability, so a
  build without it still answers; `core.romance.routing.CompanionModelRouter.stream`
  delegates to that manager (never a second runtime);
  `core.romance.orchestrator.CompanionOrchestrator.send_stream` yields
  `TurnStreamEvent`s (`KIND_DELTA` per visible piece, then `KIND_DONE` /
  `KIND_ERROR` / `KIND_REFUSED`) under the *same* rules as `send` -- the safety
  floor first, the user's message appended before the model runs, the reply
  appended **only** once complete (a failed or empty turn stores nothing); and
  `gui.romance.RomanceStudioService.send_stream` is the window's and the CLI's one
  entry point.
  **(3) A reasoning trace is filtered as it streams.** `core/composition` gained
  `ThinkingFilter` (feed/flush), which drops a model's hidden ` thinking…</think>`
  block piece by piece -- holding back a tail that could still grow into a tag, so
  a tag split across two pieces is never flashed on screen -- and `strip_thinking`
  as its one-shot twin. The stored reply is the filtered text, so the trace reaches
  neither the transcript nor memory.
  **(4) The window and the CLI show it live.** `gui/romance_dialog.py` creates the
  reply's bubble empty and fills it as the pieces arrive (the worker thread only
  *posts* pieces on a queue; the UI thread writes them, because Tk is not
  thread-safe), and the bubble's line cap rose from 40 to 400 so a long answer is
  not drawn short. `python -m cli romance chat|send` prints each piece as it is
  written (and keeps `--json` whole). `core/model_runtime` records `finish_reason`
  and `ModelManager` logs "stopped at the output limit" when the model really hit
  the cap, so a genuinely truncated reply is named rather than silently cut.
  Tests: `tests/test_romance_streaming.py` (22 tests -- the filter's split tags and
  unterminated traces, the adapter's stream seam, the manager's stream and its
  one-shot fallback, the router's `settings_from` and its honest uninstalled-model
  piece, the orchestrator's deltas/done/error/refusal/no-store-on-failure, the
  settings reaching the runtime, and the CLI's streamed turn);
  `tests/test_romance_window.py` gained a piece-by-piece draw and a
  trace-never-shown control; `tests/test_romance_studio.py` and
  `tests/test_romance_window.py`'s settings assertions were updated to the new
  default. Docs: `docs/romance_companion/MODEL_INTEGRATION.md` gained a *Streaming
  turns* section. Gates: pytest 8364 passed / 16 skipped, ruff clean, mypy 1193
  files OK, evaluation PASS (`overall` 0.9918 unchanged).

- Phase 68 — **the Body & shape studio really opens, its figure is a smooth human
  mesh rather than a faceted doll, and it carries an orbit camera** (a follow-up
  to the Phase-15/16 body builder, reported from **My Persona Manager**). Four
  fixes, all additive. **(1) The reported bug: the button did nothing.** Pressing
  *Open the body builder…* before a row was clicked called
  `CharacterManagerDialog._open_body_studio`, which read `_selected_id()` -- empty
  on a fresh window -- printed "Select a companion first." and **returned without
  opening anything**, so the window looked broken. It now resolves a character
  through the new `_ensure_selection()`: the current selection, else the **first**
  character of this role, else (when the role has none yet) a **starter**
  character created through `_create_starter()`, so the builder always opens on a
  real body. **(2) The figure is a fine, smooth skin.** The mesh was a low-poly
  primitives assembly, so it read as a "wooden doll". `core.scene3d.Mesh` gained
  `weld(tolerance=)` (merges coincident vertices -- the seams between primitives
  -- keeping the first colour of each group and dropping a face that collapses),
  `subdivide(levels)` (Catmull-Clark: a face point, an edge point, and a
  repositioned vertex per face, so the surface converges to a smooth **limit
  surface**, with per-vertex colours interpolated so the skin tone, lips, irises,
  nails, and intimate colours stay correct on the finer mesh), and
  `smoothed(iterations, factor)` (a bounded Laplacian relax that removes the last
  facets a single pass can leave). `FigureParameters` gained a validated
  `subdivisions` (0-2) and `smoothing` (0-4) dial, and `build_figure_mesh` welds
  **then** subdivides **then** relaxes -- welding first is what lets the pass
  smooth *across* a seam instead of leaving a crease. The default is level 1
  (3,777 -> 10,953 vertices, 21,312 triangles), so a fresh body is smooth out of
  the box; both dials are editable in the window (a *Mesh and detail* group) and
  on the CLI (`--set subdivisions=2`). `SceneObject.deformed_vertices()` gained a
  per-pose **cache** (keyed on the pose signature), so a re-read with an unchanged
  pose reuses the skinned geometry instead of re-running `compute_skin_weights`
  every frame -- which is what makes the orbit below cheap. **(3) An orbit
  camera.** `core.romance.body` gained `CAMERA_PRESETS` (front, back, left, right,
  three-quarter, above, below) with `camera_preset`/`camera_preset_titles`/
  `clamp_zoom`, and `preview_scene`/`render_preview` gained `azimuth`/`elevation`/
  `zoom` (the camera orbits its own framing target; the elevation is clamped short
  of the poles so the up vector never flips; only the camera moves, so the figure
  and its pose are untouched). `RomanceStudioService` forwards them through
  `render_body(..., azimuth=, elevation=, zoom=)` and exposes
  `body_camera_presets`/`body_camera_preset`. The full-body framing margin
  tightened from 1.5 to 1.12, so the finer mesh actually fills the frame.
  **(4) The window's camera tool.** `gui/romance_body.py` gained a **Camera
  (orbit)** sidebar section: one button per ready-made angle, three labelled
  sliders (turn / height / zoom) that drive the camera live, a *Reset the camera*,
  and **click-and-drag on the picture** to orbit it the way a 3D program does
  (the drag only updates the sliders and schedules a render). A drag that lands
  while a render is in flight no longer drops the last change: `_render_now` marks
  the state dirty and the finished render schedules the newest one, so the picture
  always settles on the current camera. The CLI gained `--camera KEY`,
  `--cameras`, `--azimuth`, `--elevation`, and `--zoom` (with the camera echoed in
  `--json`). Tests: `tests/test_scene3d.py` gained twelve (weld, the degenerate
  face, colour preservation, subdivision counts and bounds, colour interpolation,
  smoothing, the two dials' validation, a subdivided figure that is still bound
  and poseable, and the skin cache); `tests/test_romance_body_studio.py` gained
  ten (the camera presets, a render from another angle differing, zoom,
  the engine's orbit placement and clamping, the subdivision/smoothing dials, the
  window's camera controls and drag, the two `_open_body_studio` fix cases, and
  the CLI camera flags). A slower CI runner exposed one more cost: binding a
  finer mesh is `O(vertices x bones)` and dominated the first render, so
  `compute_skin_weights` now flattens each bone's segment to plain floats once and
  ranks by **squared** distance (one `sqrt` for the few bones chosen) -- the
  binding is numerically identical (max weight delta 1e-19) and a full-body render
  fell from ~1.8 s to ~1.0 s; the window tests' `_wait_for` is now bounded by a
  wall-clock timeout rather than a fixed number of `update` rounds, which a busy
  runner can spend seconds inside. Gates: ruff clean, mypy 1200 files OK,
  evaluation PASS (`overall` 0.9918 unchanged).

- Phase 69 — **the body is one fused, smooth skin, not a pile of pieces**. The
  reported defect: a viewer of an avatar saw "separate pieces far apart", not a
  human body. The figure had been assembled from separate primitives (a torso
  cylinder, two arm tubes, two leg tubes, a head, a neck, hands, feet) and stitched
  afterwards with subdivision, so it read as a **doll** with visible gaps where a
  shoulder ring only *touched* an arm ring. `core/scene3d_sculpt.py` (new) is the
  fix: a small **implicit-surface (SDF) sculptor**. Every part is a smooth field
  (an ellipsoid, a tapered capsule, a rounded box) and the parts are combined with
  a **polynomial smooth-minimum** (`_smooth_min`/`_smooth_max`, so a part can also
  be *carved* out), which **fuses** them where they meet -- the shoulder blends into
  the arm, the neck into the chest, the thigh into the hip, with no seam and no gap.
  The field's zero level set is polygonized **once** by **surface nets**
  (`_surface_nets`) into a single closed mesh, evaluated only inside each
  primitive's own bounding box so a full body builds in well under a second. The
  fused surface carries a **per-vertex colour** from the nearest part
  (`_vertex_colours`, vectorized), so one skin still shows the lips, irises, nails,
  areolae, and the genital region. `core/scene3d_figures.py`'s `_body_parts` now
  emits the body as *blobs* top-to-bottom (torso chain, shoulders, bust, neck,
  head, jaw, cheeks, ears, nose, lips, eyes, brows, arms, hands, fingers, legs,
  feet, toes, plus the areolae and genitalia) rather than as stitched rings, and
  `build_figure_mesh` calls the sculptor. A **`subdivisions` dial** (0/1/2) maps to
  the grid spacing (`_DETAIL_SPACING`), `DEFAULT_CELL` is `0.010`, and
  `Mesh.largest_shell()` (new in `core/scene3d.py`, a union-find over the faces)
  keeps only the one connected piece so a sub-grid speck (a nail) cannot leave
  debris. Every shipped preset is now **exactly one shell** (verified adult /
  athletic / slim / child / feminine / masculine / curvy). `core/romance/body.py`'s
  `_frame_head` was retargeted to where the sculptor places the head (about 0.94 of
  the height) so the face render fills the frame. `tests/test_scene3d.py` and
  `tests/test_romance_body_studio.py` pin the fused body (a single connected shell,
  the smooth union, per-vertex colours, the detail dials, and the render). Gates:
  ruff clean, mypy clean, evaluation PASS (`overall` 0.9918 unchanged),
  `tests/test_scene3d*.py` + the romance suite pass (357 tests under `xvfb-run`).

- Phase 70 — **the body reads as a real person, and a ready-made human model can
  be imported and edited**. Two reports from the Body & shape window: the figure
  still looked like "separate pieces far apart" rather than a body, and there was
  no way to open a model the project did not build. Both are closed, additively.
  **(1) Real proportions, and one skin.** `core/scene3d_figures.py`'s `_body_parts`
  was rebuilt on the proportions a figure is judged by, every length a **fraction
  of the total height** (so a tall figure is the same shape, only bigger): the
  shoulder line at `0.82H`, the hip line at `0.48H`, the waist at `0.60H`, a head
  about `0.125H` tall and `0.72` as wide as it is tall (the classic ratio), and
  natural arm (`0.170H` + `0.145H`) and leg (`0.235H` + `0.205H`) lengths. The
  chest is made **narrower than the shoulder line** and the arms and legs are kept
  **clear of the torso**, so the armpit and the inner thigh stay open the way they
  do on a real body -- the reason the earlier figure fused into a blob. The
  shoulders and the hips are wide, flattened masses, so the shoulder line and the
  pelvis read. Face features are now placed **on the head ellipsoid's own front
  surface** (`_surface_z`, computed from the head's centre and depth) rather than
  at a guessed `face_front` constant, so the eyes, the nose, and the lips stand
  proud of the skin instead of being buried. Because every part is still a smooth
  field fused by `core.scene3d_sculpt`, the result is **exactly one connected
  shell** for every shipped preset (adult / athletic / slim / child / feminine /
  masculine / curvy), which is what makes a viewer see a person and not a pile of
  shapes. **(2) A mesh importer and editor.** `core/body_editor.py` (new) reads a
  ready-made human model -- **OBJ** (through the project's own reader), **STL**
  (ASCII *and* binary, triangles read from the 50-byte binary record), and **PLY**
  (ASCII *and* binary little-endian) -- with a bounded size (`MAX_FILE_BYTES`,
  `MAX_VERTICES`, `MAX_FACES`) and an honest refusal for a missing file, an
  unreadable suffix, or a file with no faces. `normalize_mesh` puts any model in
  the project's own space (metres, feet on the ground, centred on the origin), so
  a DAZ/MakeHuman export in centimetres and an arbitrary origin behaves like the
  parametric figure. Editing is by **named region** (`body_regions`, derived from
  the shared skeleton so "head" means the same box on any body): `resize_region`,
  `move_region`, and `rotate_region` change only the vertices inside the box, with
  a **smooth falloff** (`_region_weights`/`_apply_matrix`) so a joint bends instead
  of tearing, and a non-positive resize factor is refused. A missing part is added
  by `add_part` from a **sphere, ellipsoid, capsule, box, or a supplied mesh**,
  fused into the skin by the same smooth-union sculptor, so the new part is one
  with the body rather than a lump beside it. **(3) The wiring.** `core/romance/body.py`
  gained the mesh-studio layer (`figure_mesh`, `load_model_mesh`, `render_preview`
  with a `body_mesh`, `edit_model_region`, `add_model_part`, `model_regions`,
  `model_region_titles`); `gui/romance.py`'s `RomanceStudioService` exposes it
  (`load_body_model`, `body_model_from_figure`, `edit_body_model_region`,
  `add_body_model_part`, `save_body_model`, `body_model_summary`), and its
  `render_body` gained a `mesh` parameter so the preview shows the edited model;
  `gui/romance_body.py`'s window gained a **Model (import & edit)** sidebar section
  (open a model, turn the built figure into an editable model, a region menu, edit
  sliders, add-a-part, save, and back to the figure); and the CLI gained
  `python -m cli romance body --model FILE | --model-from-figure | --regions |
  --part-shapes | --edit-part KEY [--scale/--move/--rotate-part] | --add-shape
  SHAPE [--at/--part-size] | --save-model FILE`, driving the same engine.
  `tests/test_body_editor.py` (new, 35 tests) pins the readers and their refusals,
  the region model, the smooth edits, the fused part-adding, the normalisation,
  the service bridge, and the CLI; `tests/test_romance_body_studio.py` gained a
  window test that imports, edits, adds a part, and returns to the figure.
  Gates: ruff clean, mypy 1204 files OK, `tests/test_body_editor.py` +
  `tests/test_romance_body_studio.py` + the scene3d suite pass (window tests under
  `xvfb-run` in CI).

- Phase 71 — **the body studio's two real defects CI caught** (a follow-up to
  Phase 70). The full suite under `xvfb-run` failed on
  `test_the_body_window_imports_and_edits_a_model`, and the failure exposed two
  genuine bugs, both fixed. **(1) A region's box centre is not on the body.** The
  named regions are cut from boxes whose *lateral* edge is a deliberate sentinel
  (`big = 2 x height`, so a region covers the whole half-space), so the box's
  geometric centre for a limb sat at x ~ 1.8 m -- far off the body. The window's
  *add a part* and the CLI's `--add-shape` both placed a new part at that point, so
  the part was added in mid-air and the edit appeared to do nothing. `BodyRegion`
  now carries a real `centre` (`core/body_editor.py`), computed from the figure's
  own landmarks (`arm_x`/`leg_x`/`head_mid`), always inside the region's box, and
  `_region_pivot`'s fallback and both `_region_centre` helpers use it, so a part is
  added where the part really is. **(2) A second finished job was stranded.**
  `gui/romance_body.py`'s result pump drained **one** queued result per firing, so
  when a render and a part edit were in flight together the second result was left
  queued and its callback never ran (the test saw the mesh unchanged). The pump now
  drains every queued result in order, tracks the in-flight job count
  (`self._jobs`) so it keeps polling until every job is applied, and stops the
  spinner only when the last one is done. `tests/test_body_editor.py` gained
  `test_a_regions_centre_sits_on_the_body_not_in_the_boxes_half_space`, which pins
  the centre on the part (and inside its own box) for every region; the window test
  that failed in CI passes under `xvfb-run`. Gates: ruff clean, mypy 1204 files OK,
  `tests/test_body_editor.py` (36) + `tests/test_romance_body_studio.py` (59) +
  the romance window suites pass under `xvfb-run`.


- Phase 72 — **four ready-made bodies the Body & shape studio opens on, and
  ready-made models it can import**. The studio used to open on a single generic
  figure a user had reshaped many times, so there was no clear, complete body to
  start from -- the reported complaint. It now opens on one of **four** complete
  human bodies -- a **woman**, a **girl**, a **man**, and a **boy** -- chosen from
  the character being edited, and a user who has a **ready-made model** (a DAZ 3D
  export, a MakeHuman OBJ, or any OBJ/STL/PLY mesh) imports it into one of the four
  slots and edits it there. `core/scene3d_figures.py` gained the four
  `FIGURE_PRESETS` (`woman`, `girl`, `man`, `boy`), each a *real* body at that age
  and sex -- a woman's feminine curvy build, a man's masculine athletic one, and
  the two children shorter with a bigger head and no adult bust -- and every one
  fuses into a **single connected skin** (pinned by a connectivity test), which is
  what makes it read as a person rather than a pile of parts. `core/romance/figures.py`
  (new) is the figure library: the four slots (`FIGURE_SLOTS`, bilingual
  `SLOT_TITLES`), the **character -> slot** rule (`slot_for_character`, from the
  character's own recorded `gender` and `fictional_age` -- a woman shows the
  woman's body, a boy the boy's, a character under `ADULT_AGE` the younger figure
  of its sex so a minor is never drawn with an adult body, and an unrecorded or
  non-binary gender the documented default rather than a made-up choice), and
  `FigureLibrary`, which **imports** a ready-made model into a slot (reading it
  first, so a format this build cannot parse is refused with the real reason and
  nothing is stored; storing it under the git-ignored
  `core.paths.romance_figures_dir()`, `data/romance/figures/<slot>`, never the
  repository) and **renders** it (the imported model normalised into the studio's
  own space, the built-in figure when a slot holds nothing -- so the window is
  never empty). `core/romance/body.default_parameters` now opens on one of the
  four figures (a named preset still wins, so the Templates section can put any
  body on), and the four join `BODY_PRESETS` as templates. `RomanceStudioService`
  gained `figure_slots`/`figure_slot_titles`/`character_figure_slot`/
  `figure_slot_parameters`/`figure_slot_summary`/`figure_slot_has_import`/
  `import_figure_model`/`clear_figure_slot`/`render_figure_slot`/`figure_slot_mesh`;
  the Body & shape window gained a **Figure library** sidebar section (four
  buttons, one marked active, *Import a model into this figure…*, *Edit this figure
  (resize, add parts)*, *Remove the imported model*) that **opens on the
  character's own figure** and loads an imported model as the editable mesh; and
  the CLI gained `body --figures`/`--figure SLOT`/`--import-figure FILE
  [--figure-source ORIGIN]`/`--clear-figure` (with `--model-from-figure` now
  honouring `--figure`). Nothing here downloads anything or opens a network
  connection: a DAZ or MakeHuman model is the user's own file, and the program only
  reads it. `tests/test_romance_figures.py` (new, 30 tests) pins the four slots,
  the built-in parameters and the single connected shell, the character -> slot
  rule (including the minor and the unrecorded-gender controls), importing (store,
  refuse a bad file, refuse an unknown slot, refuse a missing file, clear, a file
  that went missing, a corrupt record), the mesh/render a slot shows, the service,
  the   CLI, and the two real Tk windows. Gates: ruff clean, mypy 1205 files OK,
  evaluation PASS (`overall` 0.9918 unchanged).

- Phase 73 — **the FR-CCE character-creation engine, and the Body & shape window
  as its frontend**. The task asked for a *native procedural 3D human
  character-generation and customization engine* used **directly** by the existing
  Body & shape window -- not a demonstration app and not a competing window.
  `core/character_generation.py` (new) is the engine, a thin composition over the
  project's own 3D systems (`core.scene3d`, `core.scene3d_figures`,
  `core.scene3d_render`, `core.romance.body`) so no mesh builder or renderer is
  re-implemented: `CharacterGenerationEngine` (the facade) composes
  `CharacterTemplateManager` (the four base templates + the sex/age -> template
  rule), `ProceduralMeshGenerator` (builds a template's mesh, **caching by the
  parameter signature**), `BodyParameterSystem` (the 58-dial catalogue in 16
  groups, clamping and refusals), `MorphTargetEngine` (applies a dial and
  **measures** the geometry change -- `MorphResult.moved_vertices` /
  `max_displacement`), `SkeletonRigManager` (the 19-bone humanoid rig and
  linear-blend binding), `MaterialManager` (skin/eye/hair materials, roughness,
  metallic, with an honest `capabilities()` that reports texture and normal maps
  as **unsupported** by the CPU rasteriser), `CharacterPresetManager` (named
  presets), `CharacterPersistenceManager` (a character's own body, versioned and
  migrated), and `CharacterPreviewRenderer` (renders rig, materials, and lights to
  a PNG). **The four templates** (`woman`, `girl`, `man`, `boy`) are each a real
  body at their age and sex -- the children shorter with child proportions, never a
  scaled adult -- and every one fuses into **one connected skin**. A parameter
  change moves **actual vertices**, and a `neck_length` fix made a longer neck lift
  the head with it (previously the head stayed put and the change was swallowed).
  **Persistence** saves the template id, character id, parameters, morph values,
  skeleton, materials, preset id, last-modified timestamp, engine version, and
  config version under `data/romance/characters/bodies/<id>.json`; an earlier
  build's document **migrates** on load, a corrupt one reads as absent, and
  **regenerating a template never overwrites a character's saved body**. The
  **Body & shape window** (`gui/romance_body.py`) is now the engine's frontend:
  a **Character templates** section (the four templates, marked with the one in
  force; Regenerate from template; Save/Load custom preset; Save this character's
  body; Restore the saved body) and a **Lighting** section (a light-intensity dial
  the render honours), alongside the existing figure library, camera, dials, and
  material colours. The window works in **parameter space** -- a dial change
  re-renders on the worker thread but never builds a mesh just to move a control --
  and opens on the character's own template (its saved one, else the one its sex
  and age select). `gui/romance.py`'s `RomanceStudioService` gained the whole
  engine surface (`character_templates`/`template_for_character`/
  `character_body_template`/`character_body_parameters`/`save_character_body`/
  `character_body_config`/`set_character_body_template`/`render_character_body`/
  `save_body_preset_for`/`body_preset_names`/`apply_body_preset_instance`/
  `remove_body_preset`/`character_engine_status`/`character_engine_rig_report`),
  and `render_body` gained `light_scale`; `core/paths.py` gained
  `character_bodies_dir()`/`character_presets_dir()` (both git-ignored under
  `data/romance/characters`). The CLI `python -m cli romance body` gained
  `--templates`/`--template KEY`/`--save-body`/`--restore-body`/`--body-config`/
  `--save-preset NAME`/`--load-preset ID`/`--body-presets`/`--light`/
  `--engine-status`. `tests/test_character_generation.py` (new, 40 tests) pins the
  four templates (distinguishable proportions, one connected skin), geometry
  validity, **vertex** deformation (not a slider value), the parameter limits, the
  character mapping (with the minor and unrecorded-sex controls), independent
  configurations, save/load and migration, template regeneration, rig
  compatibility, the materials and their honest caps, the render, **offline
  operation**, and that the generator is a thin layer over the project's own figure
  builder; `tests/test_romance_body_studio.py` gained the service and window
  wiring. Docs: `docs/romance_companion/CHARACTER_GENERATION_ENGINE.md`. Gates:
  ruff clean, mypy 1207 files OK, evaluation PASS (`overall` 0.9918 unchanged),
  pytest green under `xvfb-run`.

- Phase 73 — **the body's anatomical detail is real geometry, and every part of it
  is a control**. A viewer of an avatar asked for the body's own details -- areolae,
  nipples, and the genital set -- with controls for their **size, direction, and
  colour**, and the previous build had only a single "areola" dial and a "genital
  size" dial that merely scaled a *region* of the base skin, so nothing was really
  modelled. `core/human_anatomy.py` (new) is the engine: `BreastDetail` and
  `GenitalDetail` are the validated settings (each a bounded `0..1`-style dial,
  `normalised()` clamps a hand-edited value), `breast_geometry` builds two real
  shells (an areola and a nipple per side, placed on the **surface the morph
  actually produced** -- found from the bust band's own z-span, not a constant, so
  a larger bust carries its areolae forward with it), `genital_geometry` builds the
  set (labia for a feminine body, a scrotum and tapered shaft for a masculine one),
  and `merge_anatomy` appends them to the base mesh with **per-vertex colours**, so
  one skinned mesh carries the skin, the lips, the irises, the areolae, the nipples,
  and the genitals and every one follows a pose instead of sliding off. The body is
  identified by **topology** (`_body_vertex_indices`, the largest connected shell)
  rather than by position in the vertex list, so a mesh that already carries detail
  can never place a new areola on the previous one. `FigureParameters` gained
  `nipple_size`, `nipple_length`, `nipple_direction`, `nipple_spacing`,
  `areola_raise`, `nipple_tip_color` (the nipple's own colour, kept apart from the
  areola's), `genital_length`, `genital_fullness`, `genital_direction`, and a
  `minor` flag; `build_figure_mesh` calls `merge_anatomy` through `_breast_detail`,
  which returns `None` for a minor -- **age safety is structural**, so `girl`,
  `boy`, and `child` are the base mesh exactly (13,660 vertices, no detail) and a
  *short adult* is still an adult (the flag, not the height, decides). A neutral
  build carries the areolae but no genital set, so nothing is presumed. The obsolete
  region-scale entries for these dials were removed from `core/human_body.py`, so a
  dial moves the **generated detail** and never the body it sits on (pinned: every
  intimate dial leaves the first 13,660 vertices byte-identical). `core/romance/body.py`'s
  dial catalogue gained the eleven intimate controls plus the three colour dials, in
  their own **Intimate detail** group, so the Body & shape window (which builds every
  dial generically) shows them with no per-control code; the CLI lists them
  (`python -m cli romance body --dials`) and sets them (`--set nipple_size=0.55`).
  Persistence is unchanged and **migrating**: a configuration written before these
  dials existed loads with their reference defaults. `tests/test_human_anatomy.py`
  (new, 44 tests) pins the generated detail (a real vertex gain, every vertex used,
  the detail appended after an untouched body), the four templates (adult detail,
  **no** detail on a minor, the explicit flag), **every control moving vertices**
  (never a stored number), the detail controls leaving the body alone, the colours
  reaching the detail vertices, the areolae on the chest and following a bust dial,
  the genital set on the pelvis, mirror symmetry, the dial bounds, save/load and
  migration, rig binding and posing, determinism, and offline operation (a socket is
  refused); `tests/test_romance_body_studio.py` gained the intimate controls and a
  window test, and its dial assertions were widened to the new ranges.
  `tests/test_romance_figures.py`'s one-shell rule now allows the detail shells.
  Gates: ruff clean, mypy 1211 files OK, evaluation PASS (`overall` 0.9918
  unchanged), the affected suites green.

- Phase 74 — **the Body & shape studio, made a professional body editor** (the
  user's "make it more capable than DAZ 3D" pass). Six reported defects, each
  measured and fixed, all additive. **(1) A posed arm no longer tears the hip.**
  The rig's bones were built with a zero rest rotation, so every bone pointed
  straight up whatever its offset said: an arm's vertices were bound to a vertical
  line through the shoulder, and the outer hip was physically closer to the hand
  hanging beside it than to the hip bone at the centre -- raising the arm dragged
  the hip out into a spike. `core.scene3d.py` gained `rotation_for_direction`/
  `rest_rotation_for`/`euler_from_rotation` and `core.human_body.chain_skeleton`
  builds every bone with the rest rotation that makes its axis follow the
  anatomy; `MAX_INFLUENCES` rose from 2 to 4 (a shoulder or a hip blends across the
  joint), and `BONE_INFLUENCE`/`bone_influence` divide a vertex's distance by a
  per-bone radius so a torso bone wins the trunk and a hand cannot. Pinned by
  `test_a_bone_influence_radius_keeps_the_torso_off_the_arm_bones` (raising both
  arms moves an outer-hip vertex by < 1 cm). **(2) The poses really pose the
  body.** `POSE_PRESETS` (`wave`, `tpose`, `reach`, `arms_crossed`,
  `hands_hips`) were recalibrated against the anatomical rig, `pose_rotations`
  applies them, and the window's pose buttons drive it; `test_a_tpose_raises_the_
  hands_to_shoulder_height` and `test_every_pose_keeps_the_figure_recognisable`
  (every pose keeps one body's size, a lying one measured along z) pin them.
  **(3) The male set hangs where it belongs, and only on a male body.**
  `_pubic_frame` is centred on x=0 and low (0.43..0.49 of the height), the male
  set is built only for `sex="male"` (a female set is flush, never a protrusion),
  and `_body_parts`/`merge_anatomy` keep the set on the pubic surface;
  `test_the_pubic_frame_sits_on_the_centre_line` and
  `test_the_male_set_hangs_at_the_pubic_symphysis` pin it. **(4) The breasts have
  a control for every component.** `BreastShape` (bust, size, projection,
  fullness, separation, height, sag) is applied as a smooth, bounded deformation
  of the chest, and `core.romance.body` gained `BREAST_PRESETS`/
  `breast_preset_keys`/`breast_preset_titles`/`breast_preset_changes`/
  `apply_breast_preset` -- five one-click shapes (flat, small, medium, large,
  full) that set all five size dials at once, beside the individual areola/nipple
  dials. The window's *Breasts* group draws the five buttons and the CLI gained
  `body --breast-shapes`/`--breast-shape KEY`; every preset moves the mesh.
  **(5) The hair no longer covers the face.** The hairline was a fraction of the
  *head bone*, and a scaled child head put that fraction at the eyes; it is now
  measured on the *face* (jaw to crown, where the eyes sit at 0.41..0.53 for every
  body), and the cap is a thin shell (`0.010 + 0.020 * hair`, rim at 0.15 of it)
  instead of a 6 cm helmet pushed down over the brow; its rim vertices are snapped
  onto the hairline so the fringe is one clean edge rather than a stair-step. **(6) The window is a
  studio.** It gained a dial **search** box, **undo/redo**, **reset every
  measurement**, a live **read-out**, the one-click breast shapes, the camera
  orbit (presets, three sliders, click-and-drag), the four ready-made figures, and
  an honest status line. `tests/test_scene3d.py` (+3), `tests/test_human_anatomy.py`
  (+2), and `tests/test_romance_body_studio.py` (+4, one real Tk window) pin the
  fixes. Gates: ruff clean, mypy 1211 files OK, evaluation PASS (`overall` 0.9918
  unchanged), the body/scene suites green.

- Phase 74 — **the body reads as a person: sculpted anatomy, per-side breasts, a
  real hairline, and poses that place the whole figure**. Four reports from the
  Body & shape studio, all fixed additively. **(1) The "speckled" organ was a
  winding bug, not shading.** `core/scene3d_sculpt._surface_nets` emits each quad
  from the four cells around a lattice edge, but the vertex order depends on which
  side of the edge is inside, so some quads were **bowties**: the rasteriser's fan
  triangulation produced one good triangle and one reversed, wrongly-shaded one --
  a regular grid of dark triangles over the shaft. `_orient_faces` now sorts each
  quad's four vertices by their angle around its own centre (a simple polygon) and
  flips it if its normal opposes the field's gradient (which always points
  outward), so every sculpted surface (the organ, the hair, the fall) is correctly
  wound. **(2) The organ is one continuous shell and sits at the pubic bone.**
  `core/human_anatomy`'s male set is now a **single chain of capsules** from deep
  inside the mons to the glans (a separate root stub meeting the shaft left a
  pinch that surface nets split into two shells), with a tapered glans capsule, a
  two-lobed scrotum fused by a pedicle, and an erection that raises the shaft to
  +35 degrees; the female set is flush and centered, and a **minor never gets
  either** (the `minor` flag, not the height, decides). A female body honestly
  ignores `genital_erection`. **(3) The breasts are fully controllable.** The
  `shape_breasts` dials now include `breast_size_left`/`breast_size_right` (each
  side independently) and `chest_size` (the ribcage, separate from the breast
  volume), and size/fullness really **project forward** (they used to only widen
  the chest, which is why "size" looked like it did nothing); the two areolae are
  exactly symmetric because the right frame is the left one mirrored, and the
  whole catalogue (breast, chest, projection, fullness, separation, height, sag,
  areola, nipple size/length/direction/spacing/raise, colours) is exposed by the
  window's generic dial builder and `python -m cli romance body --dials`.
  **(4) The hair and the poses.** The hair cap is thinner, its rim is flush with
  the skin (it used to overhang the brow like a visor), its hairline drops at the
  temples and dips at the centre, and the fall is a tapered chain that meets the
  cap behind the ears; the hair object copies the body's **pose and whole-body
  transform**, so it no longer floats off a posed head. The pose presets were
  recalibrated against the anatomical rig (a horizontal T-pose is +-50 on the
  upper arm's local Z, not +-90; the arms were lifting 50 degrees too far), and
  `POSE_ROOT` adds a **whole-body placement** -- a drop for `sit`/`sit_ground`/
  `squat` and a -90 degree X rotation for `lying` -- because bone rotations alone
  left a seated figure's pelvis at standing height with its feet in the air.
  `morph_figure` keeps the placement. `tests/test_human_anatomy.py` gained the
  per-side breast, ribcage, erection, one-shell and female no-op judgements;
  `tests/test_scene3d.py` builds each pose through the parameters (so the
  placement is exercised) and the four-template shell tests allow the anatomical
  detail shells (a sculpted organ is a few thousand vertices, still a detail, and
  the body remains the one large skin). Gates: ruff clean, mypy 1211 files OK,
  evaluation PASS (`overall` 0.9918 unchanged), the body/scene/anatomy suites
  green.

- Phase 75 — **a complete adult breast, with every dimension and direction a
  window control**. The reported defect: the woman's breast in the Body & shape
  studio read as the shallow MakeHuman bust morph, not a full breast, and several
  of its dimensions (width, length, upper/lower pole, direction) had no control at
  all. Three additive pieces close it. **(1) The shape engine.** `core.human_anatomy`'s
  `BreastShape` gained `width`, `length`, `upper_fullness`, `lower_fullness`,
  `tilt`, and `outward`; `shape_breasts` was rewritten to build each breast as a
  smooth, rounded **dome** in that breast's own anatomical frame, with the
  displacement falling to zero at the footprint's edge (so the chest stays one
  unbroken skin), a smooth cleavage window (so no vertex is pulled toward both
  sides), an independent per-side size, and a forward axis aimed by `tilt`/`outward`.
  The old ribcage (`chest_size`) behaviour and the exact-neutral early return are
  preserved. **(2) The detail follows the shape.** `BreastDetail` gained
  `areola_width`/`areola_height` (an oval areola is the same dome with two radii)
  and `nipple_outward` (the nipple's horizontal aim), `_dome` takes a vertical
  radius, and `_breast_frames`' search window was widened so the areola follows an
  apex that a direction dial moved. **(3) The window and the defaults.**
  `FigureParameters` carries the nine new fields; `core.romance.body`'s `DIALS`
  exposes them in the **Breasts** and **Intimate detail** groups (the window's
  generic dial builder draws every one, and the CLI's `--dials`/`--set` reach
  them); the `woman` (and `feminine`/`curvy`) template now ships a **complete adult
  breast** (`breast_size=1.20`, projection 1.10, fullness 1.05, lower-pole 1.10,
  sag 0.18), so the default figure is a full 30-year-old woman; and a sixth
  one-click shape, **Woman (30)** (`woman30`), applies that complete shape in one
  click while every dial stays editable. The existing five presets also set the
  new width/length/pole dials, so a click leaves a coherent shape rather than
  whatever width happened to be there. `tests/test_human_anatomy.py` gained the
  complete-breast volume, the direction-dials-move-the-apex, the oval areola, and
  the outward nipple judgements, and its dial catalogues were widened;
  `tests/test_romance_body_studio.py` pins the sixth preset and the new dials.
  Gates: ruff clean, mypy 1211 files OK, the anatomy/body/scene suites green.

- Phase 76 — **the Body & shape studio becomes an age gallery with a bilingual,
  professional interface**. Three additive pieces. **(1) A complete body at every
  stage of life.** `core/scene3d_figures.FIGURE_PRESETS` gained eight real
  presets -- `teen_girl`/`teen_boy`, `young_woman`/`young_man`,
  `mature_woman`/`mature_man`, `senior_woman`/`senior_man` -- beside the four base
  figures, each a complete body on real proportions with the height, head size,
  build, belly, bust and hair colour changing with age (a senior is shorter and
  fuller with grey hair; a child has the classic larger head). A minor's figure is
  built with the `minor` flag, so no adult anatomy is ever generated for a girl, a
  boy, or a teen. `core/romance/figures.py` gained `GALLERY` (twelve figures in
  six bilingual age groups), `AgeGroup`/`GalleryFigure`, `age_group_titles`,
  `figure_gallery`, `gallery_by_age(sex=)`, `gallery_parameters` (a `KeyError` for
  an unknown key), and `figure_for_character` (sex + `fictional_age` -> the right
  age figure, never an adult body for a minor, and a documented default when no
  age is recorded); `default_parameters` and `slot_parameters_for_character` now
  open on that age figure. `BODY_PRESETS` carries the eight as templates.
  **(2) The studio's first section is the gallery.** `gui/romance_body.py` gained
  a **Figure gallery (every age)** sidebar section -- an all/women/men filter, one
  group per age with the two figures -- that applies a figure's measurements in
  one click while every dial stays editable; the service exposes `body_gallery`/
  `body_age_groups`/`body_gallery_figure`/`apply_body_gallery`/
  `character_gallery_figure`. **(3) The window is bilingual and reads as a
  studio.** An EN/العربية switch in the header rebuilds the window in place in the
  chosen language (every title the window owns goes through one `_t()` lookup with
  an Arabic table), a live read-out line names the current figure, its age range,
  height, build and pose, and the section order was reorganised so a professional
  user starts from a body and moves outward (gallery, figure library, character
  templates, ready-made bodies, body type, poses, measurements, lighting, camera,
  model import). `tests/test_romance_figures.py` gained the gallery coverage, the
  age-driven body differences, the character-age selection, the bilingual/filter
  behaviour, and the minor-never-adult-anatomy judgement;
  `tests/test_romance_body_studio.py` gained the service gallery, the age-aware
  parameters, and the real window's gallery + language switch. Gates: ruff clean,
  mypy clean, the figures/body/scene/anatomy suites green.

- Phase 77 — **the React desktop workspace shows real backend read models, not
  authored placeholders**. R7-A0.04 adds seven fixed, read-only, owner-free
  operations (`home.status`, `conversation.status`, `memory.status`,
  `learning.status`, `characters.catalog`, `studios.status`, `settings.status`)
  to the existing desktop bridge, so the seven workspaces report real Python
  configuration and architecture state. `api/desktop_workspaces.py` builds and
  validates each result; `api/desktop_routes.py` and `core/desktop_ui.py` expose
  them on the same `DesktopOperationRequest.v1` envelope; `ui/src/lib/backend/`
  registers the typed operations and validates every response strictly (an
  extra field, an unknown state, or any token field is rejected). The result
  shapes deliberately expose **no** token, token path, data path, owner record,
  memory record, learning record, or character configuration: the Local API is
  represented only by `token_provisioned`/`token_valid` booleans. D-07 remains
  the boundary for message submission, history, memory records, character
  configuration, and Romance/knowledge-base operations, which are reported as
  blocked rather than simulated. The Local API remains opt-in: `python -m cli ui`
  starts it only when the saved configuration is enabled and a token exists;
  `--no-local-api` leaves it to the caller; and the runtime never silently
  enables or provisions it. Docs:
  `docs/architecture/R7_A0_04_WORKSPACE_READ_MODELS.md`.

- Phase 78 — **the workspace can be viewed in a hosted web preview, and no paid
  provider is required**. Two related additions. (1) `core.desktop_ui`'s
  `preview_ui` / `DesktopUiServer(static_only=True)` serve the *built* `ui/dist`
  on an interface the caller names (`python -m cli ui preview --host 0.0.0.0
  --port 12000`), which is how a remote/containerised environment (a forwarded
  port) opens the React workspace at all: the normal launcher binds loopback and
  refuses a non-loopback `Host`, so it is unreachable through a proxy. The preview
  is a **viewing surface only** -- it never starts the Local API and answers every
  bridge route with `404` -- so the read-model boundary is unchanged; the screens
  report their honest "not connected" state. `DesktopUiServer` still refuses a
  non-loopback bind unless `static_only=True`, and `server.url` reports
  `127.0.0.1` when bound to a wildcard address. (2) `docs/PROVIDER_DEPENDENCY_AUDIT.md`
  records the paid-provider audit: **no mandatory paid dependency exists** (no
  LiteLLM anywhere, no provider SDK in `requirements.txt`, no key in CI, the
  frontend and Tauri shell reach only same-origin/`ipc:`), the Cloud mouth stays
  optional and double-gated, and two honesty fixes landed -- `core.cloud_model`'s
  `FREE_TIER_NOTE` plus a no-key status that says no cloud provider is required
  (printed by `python -m cli cloud providers`), and a README caveat that a free
  tier is the provider's own offer to confirm. The agent runtime's own model
  selection lives outside this repository (`/var/openhands/profiles/`) and is
  reported as a separate, unperformed action.

- Phase 78 — **a single-owner, local-first web interface, with the user-oriented
  affordances removed**. The React 19 + TypeScript + Tauri 2 workspace was audited
  for multi-user software (`login|sign in|sign up|register|logout|invite|username|
  access code|profile switch|switch user|account` across `ui/src`): **no match**.
  There was never a login screen, a registration form, a user list, an invitation
  flow, or a credential field -- the window already opened on the owner's workspace.
  What remained was presentational and is now fixed: `profile-menu.tsx` (a **user
  avatar** labelled *"Local owner"* / *"Open profile menu"*, holding no identity and
  switching nothing) is replaced by `app-menu.tsx` -- a sliders glyph, the title
  *Application*, the caption *Single owner · this machine*, and the two local
  entries (Preferences, About); the sidebar group heading **"People"** becomes
  **"Characters"** (`app/workspaces.ts`, `nav.group.characters`), matching the
  Arabic label it already carried (*الشخصيات*); `header.profile` becomes
  `header.menu`; and `settings.runtime.token` (*"Token"*) is relabelled *"Local API
  token status"* in both languages, because it renders a `valid`/`invalid`/`missing`
  boolean and never a value. **Local-first is now the default everywhere**: the
  preview's `PREVIEW_HOST` was `0.0.0.0` and is now `DEFAULT_HOST` (`127.0.0.1`),
  with a container's forwarded port naming `--host 0.0.0.0` **explicitly** (an
  opt-in, reported as `ui_status()["preview"]["opt_in_host"]`), so no local service
  binds a wildcard interface by default; the Local API (`api/config.py`) and the
  launcher already enforced loopback and still do. **No security control was
  weakened and none was added**: the token stays in Python (React parses only
  `token_provisioned`/`token_valid` booleans and rejects extra fields), the built
  bundle was scanned for credential-shaped strings (none), `grep Authorization
  ui/src` matches one prose sentence, the thirteen fixed same-origin operations are
  unchanged, the preview still refuses every `/api/*` route with `404`, no read
  model accepts an owner, Natasha's private isolation and the Broker boundaries are
  untouched, and **D-07 remains the gate** for every owner-scoped capability.
  `ui/src/app/App.owner.test.tsx` (new) pins the product model: no textbox, no
  password input, no sign-in/register/username/access-code affordance, an
  application menu rather than a profile, and *Characters* rather than *People*.
  "Projects and tasks" was **not** added as a workspace: the Workplace owns that
  data, it is owner-scoped, and a screen that fabricated projects would break the
  no-fabrication rule -- reported as a blocker instead. Verified: `npm run
  typecheck`/`lint` (0 errors)/`test` (**112** tests, 28 files)/`build`; `pytest`
  over the desktop and Local API suites (**136** passed); `ruff`/`mypy` clean; the
  preview checked in a real browser in **English** and **Arabic RTL** (full mirror,
  sidebar right, group *الشخصيات*, app menu *Application · Single owner · this
  machine*). Report: `docs/ui/OWNER_LOCAL_FIRST_UI.md`; `ui/README.md` gained a
  *One owner, one machine* section and the loopback preview default.

- **R7-A0.05 — the React workspace names its runtime, and the browser is the one
  that works.** The interface had a single call path that *assumed* a browser
  could reach the loopback service; the desktop shell has no bridge at all
  (`ui/src-tauri/src/lib.rs` registers no command, `capabilities/default.json`
  grants only `core:default`, and the CSP's `connect-src` cannot reach the local
  service), so in the shell every read model degraded into one generic "not
  reachable" with nothing saying why. `ui/src/lib/runtime/` is now the runtime
  abstraction: `types.ts` (the `RuntimeBridge`/`RuntimeDescriptor` contract and
  the one `refusal()`), `detect.ts` (`detectRuntimeKind` reads the shell's own
  injected marker, never a user agent; `descriptorFor(kind)` is the **single**
  statement of what each runtime may reach, and both adapters take their
  descriptor from it so the panel and the bridge cannot disagree), `approved.ts`
  (`APPROVED_OPERATIONS`, the 13 read-only owner-free operations;
  `contractAllowsExposure` is the rule the list must satisfy; and
  `WITHHELD_OPERATIONS`, the 13 the contract holds but this build must not
  expose, each with a reason key), `browser.ts` (refuses an unapproved id
  *before* building a request, then delegates to `callDesktopOperation`),
  `tauri.ts` (supports nothing, opens no connection, answers every operation with
  a named `unavailable`), and `index.ts` (`resolveRuntimeBridge` /
  `resetRuntimeBridge`, `runtimeDescriptor`, `runtimeSupports`,
  `approvedOperationsForRuntime`, and the one call path
  `invokeApprovedOperation`). The four loaders and the seven read models call
  `invokeApprovedOperation`; their parsers, envelope, and result shapes are
  unchanged. Visible in **Settings → Runtime** as a *Runtime mode* card (kind,
  bridge state, "13 of 13", the data-origin rule, and the statement that the
  interface never decides whether a call is authorized), in the copyable
  diagnostics report (kind, approved count, data origin), and in **Capabilities**
  as a *Deliberately not exposed* block naming every withheld operation and its
  reason. The boundary is enforced in layers and pinned by tests: the closed
  contract, the approved set derived from it and asserted **equal** to it (so a
  new exposable operation fails the suite instead of going unmapped), a re-check
  in each bridge, no `@tauri-apps/*` import anywhere in `ui/src`, no
  `fetch`/`XHR`/`WebSocket`/`EventSource` in the runtime layer, and
  `callDesktopOperation` referenced only by its own module and `browser.ts`.
  Verified end to end over the Chrome DevTools Protocol with a dependency-free
  Node script: **Chrome 159** and **Microsoft Edge 159** on the production build
  and the Vite dev server (26/26 checks each, no console errors — runtime card,
  Arabic RTL `نمط التشغيل` / `13 من 13`, theme and language surviving a reload,
  all seven workspaces, no console error), plus a **labelled local test double**
  for the four read routes proving the connected path (16/16: connected health,
  the backend's own version, all three feature states, workspace cards still
  honest `unavailable`, Home inventing no counts, and **no** `Authorization`
  header and no token/owner field in any of 38 requests). A real Tauri shell run
  is **not** verified here — this container has no Rust toolchain and no
  `webkit2gtk` — so the shell path rests on the unit tests that simulate its
  marker and on static inspection of the three shell files; wiring a real bridge
  remains a D-07 design decision, and `resolveRuntimeBridge` accepts an explicit
  bridge so it would be wired in `index.ts` alone. Two defects were found while
  verifying: the *application* version was labelled "Python version" (fixed in
  both languages), and the runtime card rendered a row's label twice as a badge
  (now "Read-only"). Serving needed no new server — `python -m cli ui open`
  serves the bundle *and* the read routes on loopback (verified: 13 of 13,
  `settings.status` connected, health naming the disabled Local API), while
  `python -m cli ui preview --host 0.0.0.0` serves it as a viewing surface whose
  routes are refused by design, so every read model reads `unavailable` naming
  the unserved route. That last case exposed one transport defect, fixed here:
  a `404` with an HTML body (an origin that does not serve the route) used to be
  reported `invalid`; `desktop-call.ts` now answers `unavailable`/`NOT_CONNECTED`
  naming the operation when no versioned envelope came back at all, while
  `401`/`403` stays `AUTH_REQUIRED` even with a non-JSON body. Report:
  `docs/architecture/R7_A0_05_BROWSER_RUNTIME_INTEGRATION.md`.

- **R7-A0.06 — the 13 exposed operations, reconciled against the approved
  decisions (documentation only, no code touched).** The browser bridge now
  exposes 13 operations, but none had an authorization basis recorded, so this
  batch read all thirteen from their registration, dispatch, route table,
  validator, and handler and reconciled them against the decision register.
  Result: **A1 (approved decision) = 0, A2 (approved technical contract) = 0,
  A3 (`IMPLEMENTED — AUTHORIZATION NOT ESTABLISHED`) = 13**, and
  `knowledge.search` additionally **conflicts** with the restriction DA-03
  attaches to its own name (DA-03 requires source-level authorization
  server-side; the route is unauthenticated and searches the whole shared
  corpus). DA-03 cannot cover the surface for three independent reasons: it is
  `APPROVED — L1 DESIGN ONLY` ("No L2 is granted by R6-A0.17"), its allowlist is
  a **closed list of 22 named operations** with "No expansion beyond this list is
  approved" and "not permission to implement equivalent operations under
  different names" (against the bridge: 1 exact match, 8 semantic equivalents,
  1 weak, 3 with no counterpart), and its mandatory caller-authentication
  constraint is not met — the bridge substitutes loopback binding, `Host`/
  `Origin` checks, a 4 KB cap, and exact envelopes, which is transport
  confinement, not authentication. The **4 → 13 expansion** is traced: 4
  (R7-A0.03) → 7 (R7-A0.04) → 9 (PR #402) → 13 (PR #412's allowlist), crossing
  the gate R7-A0.03 itself named ("the next operation requires D-07 … and a
  specific security review") without recording either condition; the four-op
  baseline was therefore **widened, not superseded**. `knowledge.search` is the
  only **content-bearing** operation (8 × 500-char snippets from
  `data/knowledge_base`, which the Import Center also writes user imports into),
  and the Natasha boundary holds — no memory/learning/configuration/corpus read,
  only metadata (`scope: "private"`, `private_owners: 1`). Nothing was accepted,
  removed, or changed; D-07 stays `DESIGN PROPOSED — ACCEPTANCE PENDING` and the
  Local API stays unauthorized. The architecture index gained the missing
  R7-A0.03/04/05 entries (F-07). Report:
  `docs/architecture/R7_A0_06_BROWSER_BRIDGE_OPERATION_CONTRACT_RECONCILIATION.md`.

- **R7-A0.07 — an authorization boundary *proposal* for the 13 operations (still
  nothing authorized).** A0.06 left six questions open, so this batch answers each
  as a proposal and classifies every operation. The thirteen split three ways:
  **eleven** are public application/architecture metadata (candidate for an
  explicit non-owner-scoped authorization), **one** (`characters.catalog`) is
  identity metadata including a private owner's existence (needs a privacy
  decision), and **one** (`knowledge.search`) returns document text (needs a
  source restriction and its own decision). Recommended answers: **Q-1** read
  DA-03 transport-neutrally (the record already separates transport from
  operation set in DA-04/P-15/`U-01`) and authorize the set by a **new** decision
  (working id `DA-11`) rather than amending a closed owner-approved list;
  **Q-2** authorize **12** now and hold `knowledge.search`; **Q-3** restrict the
  search to public source tags (additive `exclude_sources` on
  `KnowledgeTextIndex.search`, since the shared store also holds `ingested`
  user imports); **Q-4** keep the per-row privacy scope and drop the
  `private_owners` count; **Q-5** record the 4 → 13 gate crossing as *unrecorded*
  and adopt a prospective rule; **Q-6** keep loopback confinement for public
  operations and say in the decision that it is **not** authentication (caller
  authentication stays a prerequisite for anything owner-scoped). The proposal
  also states plainly why the four transport controls authenticate nobody
  (`Host`/`Origin` are client-supplied and a missing `Origin` is allowed by
  design; loopback is a machine interface, not a user — on Windows another local
  user's process can reach the port unless the platform restricts it), gives the
  six-layer architecture (transport / caller / application / owner / source /
  state-changing), the UI compatibility plan (nothing disabled, nothing
  re-routed), and the six owner decisions still required. No code, allowlist,
  route, token, database, or Windows setting was touched; D-07 stays
  `DESIGN PROPOSED — ACCEPTANCE PENDING`. Report:
  `docs/architecture/R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md`.

- **R7-A0.08 — the six owner decisions, prepared and left `PENDING OWNER
  DECISION` (documentation only).** A0.07 proposed; this batch verifies the
  register and prepares the decision record, and records **no** approval, because
  no owner wording for D-A … D-F was supplied. Register check: `DA-11` is
  **`UNUSED — NOT ALLOCATED`** — nine repository hits, all of them the A0.07
  proposal and its `AGENTS.md` entry, **zero** in
  `R6_A0_17_AUTHORIZATION_BOUNDARIES.md`, zero in any other record, zero in code;
  no `DA-11`…`DA-20` reservation exists. The decisive precedent is DA-10's own
  provenance — *"explicitly approved Option B, allocating the new identifier
  DA-10"* — so an identifier is allocated **by owner approval**, and this phase
  deliberately does not allocate it (the register is re-checked immediately
  before any allocation). All six decisions are prepared field-by-field
  (question, A0.07 proposal, evidence, architectural consequence, privacy/security
  implication, what approval would permit, what it would **not** permit,
  dependencies, status) and all six are `PENDING OWNER DECISION`. Two findings
  sharpen A0.07: **D-B is recorded as eleven candidates plus `characters.catalog`
  conditional on D-D**, not as a flat twelve; and **D-D is really a pair of
  questions** — removing the `private_owners` count is cosmetic while
  `characters.catalog` keeps a per-row `scope: "private"`, since that label
  already discloses the same fact (and `shareable_owners: 6` plus eight catalog
  rows gives the arithmetic anyway). The dependency matrix is a tree
  (`D-A → {D-B, D-E, D-F}`, `D-B → D-D` for one operation, D-C and D-D
  independent), with no cycles; §7 records the procedure (verbatim owner wording,
  four allowed states, re-check `DA-11`, the `2I` register section, no invented
  date or identity — DA-10's *"Approval date not specified; no approval date
  invented"* is the standard). Nothing was approved, no code, route, allowlist,
  token, database, or Windows setting was touched, and D-07 stays
  `DESIGN PROPOSED — ACCEPTANCE PENDING`. Report:
  `docs/architecture/R7_A0_08_BROWSER_BRIDGE_OWNER_AUTHORIZATION_DECISIONS.md`.

- **R7-A0.09 — the owner's D-C decision recorded (documentation only).** The owner
  approved **D-C alone**, with explicit wording, so A0.08's record gained a §0
  *recorded owner decision* section in the project's own convention (a recorded
  decision is appended; the preparation text keeps the form it was written in).
  D-C: **`knowledge.search = NOT AUTHORIZED — EXCLUDED FROM BROWSER BRIDGE
  AUTHORIZED OPERATIONS`**, at **L1 governance and design only** — not in the D-B
  set, not usable by the interface or browser to reach the knowledge index through
  the bridge, and explicitly **not** an approval of source filtering, content
  exclusion, caller authentication, source-level authorization, memory-owner
  authorization, or any alternative mechanism; no route, allowlist,
  authentication, authorization, or UI change is authorized; re-opening the search
  needs its own decision after caller identity, authorization mechanism,
  data-source limits, and privacy/security requirements are settled. The owner's
  wording is recorded **verbatim**; no signature, reviewer identity, timestamp, or
  evidence reference was invented (no approval date was supplied, so none was
  recorded — the DA-10 precedent). The status is now **1 of 6 — D-C `APPROVED`**;
  **D-A, D-B, D-D, D-E, and D-F remain `PENDING OWNER DECISION`**. **Register
  effect: none** — D-C lives in the `D-A … D-F` namespace, so
  `R6_A0_17_AUTHORIZATION_BOUNDARIES.md` is untouched and **`DA-11` remains
  `UNUSED — NOT ALLOCATED`** (D-A is still pending, and an identifier is allocated
  only by owner approval). No code, route, allowlist, token, database, schema or
  Windows setting changed; D-07 stays `DESIGN PROPOSED — ACCEPTANCE PENDING`, the
  Local API stays unauthorized, `U-14` DENY stands, Tauri IPC stays unenabled.
- **R7-A0.10 — the D-C decision enforced at runtime.** A0.09 recorded D-C as a
  governance prohibition with **no** runtime enforcement and disclosed that gap;
  the owner then authorized a narrowly scoped **L2** act, and it is complete.
  `knowledge.search` is now **technically unavailable** through the Browser Bridge,
  not merely documented as prohibited: `api/desktop_routes.py` drops the path from
  the closed `BRIDGE_ROUTES` (**12** remain) and keeps it only in `EXCLUDED_ROUTES`
  as a traceable marker; `api/desktop_workspaces.py` deletes
  `knowledge_search_response`, its corpus reader, its validators, its operation id
  and its timeout; `core/desktop_ui.py` removes the dispatch branch and reports the
  exclusion in `status["withheld_operations"]` instead of listing the operation as
  connected (**12** connected); `ui/src/lib/runtime/approved.ts` removes it from
  `APPROVED_OPERATIONS` (**12**), adds `OWNER_EXCLUDED_OPERATIONS`, lists it in
  `WITHHELD_OPERATIONS` with the reason *excluded by the owner decision D-C*, and
  makes `contractAllowsExposure` refuse it, so a later contract edit cannot
  re-expose it by itself; `ui/src/lib/backend/workspace-read-models.ts` deletes
  `KNOWLEDGE_SEARCH_OPERATION`, `loadKnowledgeSearch` and its parsers; and
  `ui/src/features/knowledge/memory-workspace.tsx` replaces the search form with a
  static note naming D-C — no substitute endpoint, route, or indirect search.
  Runtime evidence, not source-string absence: `POST /api/knowledge/search` (also
  with a trailing slash and with a query string) is answered **404** with no
  operation envelope, every one of the twelve remaining routes still answers, and
  the interface tests pin that no loader and no search box remain. The project's
  own corpus tooling (`python -m cli knowledge …`, the Import Center,
  `core.knowledge_index`) never used the bridge and is unchanged; the same string
  also exists as a **Training Center capability id** for a direct in-process
  Tkinter call (`gui/training_center.py`, `gui/maintenance.py`) — a different
  namespace with no route in `api/`, outside D-C's Browser-Bridge scope, and
  untouched here (closing it would be a separate decision). Deliberately
  **not** done: no source filtering, no content exclusion, no caller
  authentication, no new authorization mechanism, no Local API activation or token
  work, no Tauri IPC, no D-07 resolver, no `ProfileOwnerScope`, no memory-owner
  authorization, no schema/migration/backup change, no read of
  `data/romance/romance.db`, no Natasha privacy change, and no change to any other
  operation. D-C stays `APPROVED` (L1), D-07 stays `DESIGN PROPOSED — ACCEPTANCE
  PENDING`, the Local API stays **NOT AUTHORIZED**, D-A/D-B/D-D/D-E/D-F stay
  `PENDING OWNER DECISION`, and `DA-11` stays unallocated. Recorded in
  `docs/architecture/R7_A0_08_…DECISIONS.md` §0.1.
- **R7-A0.11 — the D-D decision package (documentation only; nothing decided).** D-D
  (private-owner metadata through the Browser Bridge) had been left as a *pair* of
  open questions by A0.08; A0.11 supplies the measured evidence the owner needs to
  choose. It re-verifies the baseline on `cabf378` (A0.09 `7946c8d` and A0.10 both
  present, `BRIDGE_ROUTES` down to **12**, `knowledge.search` still excluded and
  answering **404**, D-D still `PENDING`), then records the **real** output of every
  remaining operation (captured in-process through the same builders the bridge
  serves) and analyses each field. **D-D.1 — direct:** `characters.catalog`'s per-row
  `scope: "private"` (which also *identifies* the owner, because the same object
  carries `key: "natasha"` and a `role` naming a lasting memory),
  `learning.status.privacy.private_owners: 1`, and
  `home.status.summaries.characters.private: 1`. **D-D.2 — indirect:**
  `shareable_owners: 6`, the two `private_owner_excluded: true` flags, and the
  decisive arithmetic — the catalog is a list, so `8 − 6 − 1 = 1` reproduces the
  count even after both count fields are removed, which is why removing a single
  field is *cosmetic* rather than a fix. Three options are set out with a comparison
  and one recommendation: **A** (no existence, classification, or count — the catalog
  must drop the row, a real product cost), **B** (recommended: keep the catalog and
  the non-identifying *policy* indicators, remove every derived count and the
  machine-readable classification — honest about existence remaining inferable), and
  **C** (keep today's shape under a written policy). The boundaries are stated
  explicitly: **D-D approval alone does not authorize `characters.catalog`**, D-B
  stays independently pending, removing metadata grants no authorization, and D-07 is
  not reinterpreted. Documentation and analysis only — no code, route, allowlist,
  validator, React component, contract key, or test was changed; no private data and
  no `data/romance/romance.db` was opened; **D-D remains `PENDING OWNER DECISION`**
  and no approval was recorded. Recorded in
  `docs/architecture/R7_A0_11_DD_PRIVACY_METADATA_DECISION.md` and
  `R7_A0_08_…DECISIONS.md` §0.2.
- **R7-A0.12 — the owner's D-D decision recorded (documentation only; nothing
  implemented).** The owner answered the D-D package with **Option B**, in their own
  words: *"I accept that the existence of a private Memory Owner remains inferable
  from the Browser Bridge metadata"*, *"Remove unnecessary derived counts and
  machine-readable private-owner classification, while preserving the workspace
  catalog and general privacy-policy indicators"*, and *"D-D approval does not
  authorize characters.catalog. D-B remains independently pending."* D-D is now
  **`APPROVED` — L1 governance and design only**, recorded verbatim in
  `R7_A0_08_…DECISIONS.md` **§0.3** (the canonical register entry, following the
  §0 precedent set for D-C) and read field-by-field in the package's **§0.1**. What
  the policy binds: when D-B is decided, the metadata operations must remove
  `private_owners`, `shareable_owners`, `home.status.summaries.characters.private`
  and `.shareable`, and `characters.catalog[].scope`, and keep both
  `private_owner_excluded` flags and `aggregate.available` — the package's §5.5
  table is the specification. The owner also **accepted the residual in writing**:
  existence stays inferable from the catalog's own content, which is why the §5.3
  privacy table now records it as *accepted* rather than as an open question. What
  it does **not** do, on the owner's own instruction: it does **not** authorize
  `characters.catalog` (still **NOT AUTHORIZED**; D-B is the authorizing decision),
  it authorizes **no implementation** (no field removed, no route, allowlist,
  handler, validator, React component, contract key, or test changed; every removal
  needs its own L2 record), and it changes nothing else — D-07 stays
  `DESIGN PROPOSED — ACCEPTANCE PENDING`, the Local API stays **NOT AUTHORIZED**,
  and `knowledge.search` stays excluded with its R7-A0.10 enforcement intact. The
  register's status lines were made current (header 1 → **2 of 6**, matrix,
  §3.4 status, §5.1's `characters.catalog` condition — which now needs **both** D-D
  and D-B — §5.3, §8, Appendix A), while the historical records (§0.1, §0.2) were
  left as written and annotated *superseded for D-D only*. No date, signature, or
  identity was invented: the owner supplied none, so the record carries none.

- **R8-A0.03-F — the design system is complete across the seven React
  workspaces.** The R8-A0.03 foundation left each workspace hand-building its
  sections, stat boxes, policy lists, and catalog tiles. This batch adds the
  missing primitives and wires all seven: `ui/src/components/layout/workspace-section.tsx`
  (`WorkspaceSection`, the one `section` + `aria-label` + `SectionHeading`
  scaffold) and `ui/src/components/layout/workspace-panels.tsx` (`InsetPanel`
  with five tones, `StatGrid`/`StatTile`, `BoundaryList`, `NumberedSteps`, and
  `SelectableTile`), plus `ui/src/components/ui/select-field.tsx` for the
  toolbar's native sort control. Every workspace root now carries
  `data-workspace="<id>"`, every primitive a stable `data-slot`, and
  `WorkspaceReadModel` keeps `data-read-model`, so integration is auditable in
  the DOM. Applied to Home, Conversation, Memory & knowledge, Learning,
  Characters, Studios, and Settings. Two real contrast defects were fixed: the
  light focus ring (`#b8860b`, 2.94:1) is now `#a97a08` (3.46:1), the light
  `--input` border (1.38:1) is now `#948a73` (3.09:1), and the dark `--input`
  border (1.51:1) is now `#5f7289` (3.87:1) -- all meeting the WCAG 3:1
  non-text requirement. Boundaries untouched: no D-07, D-C, Local API, Tauri,
  Python, schema, database, or migration change; the preview server was neither
  started nor stopped. Evidence: `npm run typecheck` pass, `npm run lint` 0
  errors (6 pre-existing fast-refresh warnings), `npm run test` **41 files /
  207 tests passed**, `npm run build` pass, `pytest tests/test_desktop_ui.py
  tests/test_ui_components_guard.py` **21 passed / 1 skipped**, `ruff` clean.
  New tests: `ui/src/app/App.design-system.test.tsx` and
  `ui/src/components/layout/workspace-panels.test.tsx`. Report:
  `docs/ui/R8_A0_03_F_DESIGN_SYSTEM_COMPLETION.md`.

- **R8-A0.09.06 — Studio & Cognitive functional completion.** The Studios and the
  Cognitive/Knowledge surfaces now perform real work through the project's own
  services. **Romance**: `RomanceStudioService.model_health/load_model/
  test_model/unload_model` drive `CompanionModelRouter` → `ModelManager`; the
  window shows the live state and offers Load/Test/Unload/Check, and the CLI is
  `python -m cli romance model [--check|--load|--test|--unload]`. **Doc's
  Studio**: `grounded_available`/`ask_grounded`/`summarize` (with
  `GROUNDED_HEADER`/`SUMMARY_HEADER`) plus the window's *Summarise the
  document* and *Ask the project's sources (cited)* buttons, and the CLI's
  `python -m cli docs summary|grounded`;
  `ChatService.docs_assistant_answer` now renders a real Jarvis turn through
  `ai.chat.format_turn`, so the grounded path carries citations.
  **Presentation**: the integration workflow now builds a deck from a schedule,
  approves it, exports a real `.pptx` (4 slides from 2 topics measured), and
  verifies the file. **Cognition**: `CognitiveService` gained
  `concepts`/`concept`/`relations`/`causal`/`connection`/`grounded_answer`
  (with `ConceptRow`/`RelationRow` and `OperationReport.data`), the window a
  **Knowledge (concepts, relations, causes)** section, the CLI the six matching
  commands, and the bilingual catalogue six entries (gate still 1.0000).
  `gui/app.py` passes the session's grounded answer into the Cognition window,
  so no second AI is created. The integration service now runs **eleven**
  workflows through one `_workflow_runners()` table, adding
  `studio.docs.answer`, `studio.romance.model`, and `cognition.knowledge`;
  `verify` reports all eleven `ready`. Boundaries unchanged: D-07, D-C,
  Local API, Tauri, Browser Bridge, schema, migration, tokens, and private
  owners. The React design-system task R8-A0.03-F was already delivered
  (`docs/ui/R8_A0_03_F_DESIGN_SYSTEM_COMPLETION.md`); the seven React
  workspaces stay read-only where their operations are owner-scoped and
  unapproved. Report:
  `docs/architecture/R8_A0_09_06_STUDIO_COGNITIVE_FUNCTIONAL_COMPLETION.md`.
  Tests: `tests/test_romance_model_readiness.py`,
  `tests/test_docs_grounded.py`, `tests/test_cognition_knowledge.py`, and the
  updated `tests/test_application_integration.py` / catalogue tests.

- **R8-A0.09.05 — full application functional integration.** One
  composition, `core/application_integration.py`'s `ApplicationIntegrationService`,
  answers *which services are actually wired together* and runs eight real
  workflows: the character registry (8 owners), the authorized Memory + Learning
  context, a grounded answer with citations, Doc's Studio reading a real
  document, a temporary Presentation Studio project, task-based model routing,
  the private-owner refusal, and the three independent surfaces. Eleven service
  checks cover the Python core, conversation, characters, memory, learning,
  models, studios, knowledge, the three surfaces, the Browser Bridge (exactly
  **12** routes, with `knowledge.search` still excluded by D-C), and D-07
  (`deferred`, never a failure). `status()` writes nothing; `verify()` lets the
  context service create the main model's own stores, and the Presentation check
  writes only to a temporary folder. `python -m cli integration
  status|services|workflows|verify|matrix|run|characters|context|ask|docs|
  presentation|models|privacy|surfaces` is the headless twin, and the
  Maintenance window gained an **Application integration** section driving the
  same engine. Character selection is now functional: `ChatService.use_character`
  bridges owner keys (`jarvis`, `fayd_al_ruh`) to mouth keys (`sources`, `model`),
  the Characters window's **Talk in the chat** makes the chosen character answer,
  `python -m ai.chat --character <key>` does the same headless, and
  `ModelSwitcher` swaps the authorized context to that character's own Memory +
  Learning store (Natasha yields an unavailable context, never another owner's
  records). `ChatReply` carries a short `context_note()` the window shows. The
  service's Presentation/knowledge/image/Doc's/authoring-model folders and the
  main window's per-mouth, Character Manager, Cognitive, and Model Manager
  services now share the service's data root. Two real defects were fixed: the
  CLI's `--root` given before a subcommand was silently overwritten, and the
  knowledge check looked for an invented index filename instead of the real
  `index.sqlite`. Boundaries unchanged: no D-07, D-C, Local API, Tauri, Browser
  Bridge route, schema, migration, token, or private-owner change. Report:
  `docs/architecture/R8_A0_09_05_APPLICATION_INTEGRATION.md` (evidence in
  `R8_A0_09_05_INTEGRATION_EVIDENCE.json`); UI note:
  `docs/ui/R8_A0_09_05_FUNCTIONAL_INTEGRATION.md`. Tests:
  `tests/test_application_integration.py` (18), plus the chat/character/context
  suites.

- **R8-A0.04 — the Unified Application Launcher.** One lifecycle entry point now
  runs the project's three interfaces side by side while keeping each one
  independent: **Tkinter Desktop** (`python -m cli gui`), **React Web** (the
  Desktop UI Bridge), and **React Desktop** (the React + Tauri shell, still
  structural with no approved IPC). `core/application_launcher.py` is the engine
  (`SURFACE_SPECS`, `UnifiedLauncher`, `Availability`, `SurfaceStatus`,
  `LauncherReport`, `launcher_status`), with injectable `spawn`, `web_starter`,
  and availability probes, so the whole launcher is tested with no display, no
  server, and no Tauri toolchain. `cli/launcher.py` is the headless entry point
  (`status|surfaces|start|window`, plus the `launcher`/`unified-launcher`
  commands and a menu entry); `gui/launcher.py` is the Tk-free
  `LauncherService`; `gui/launcher_dialog.py` is the window (three cards,
  Start/Stop per card, Start all / Stop all, honest status lines), opened from
  the sidebar's **Unified Launcher** entry and `python -m cli launcher window`.
  Four rules are structural: no interface depends on another; a failure is local
  (each `start` reports its own status and the others keep running); the launcher
  never enables, provisions, or authenticates the **Local API** (the web starter
  is called with `start_local_api=False` and `runtime=None`); and it stops **only**
  the exact `Popen` handles and web session it created -- it never scans by name,
  signals a PID it did not spawn, or calls `pkill`/`killall`, so a preview or
  another development server is left alone. The Tauri shell is reported
  `unavailable` with its real reason on a machine without `cargo`; Tkinter reports
  a missing display instead of failing silently. Evidence: `xvfb-run -a pytest -q
  tests/test_application_launcher.py` **27 passed**, including a real
  `python -m cli gui` child + real React Web bridge running together, stopping the
  Tk child while the web server stays up, then stopping the web server.   Report:
  `docs/ui/R8_A0_04_UNIFIED_LAUNCHER.md`.

- **R8-A0.05 — React Desktop runtime readiness and the native-window proof.**
  The Tauri shell is a real Windows program, so "the Vite dev server is up" is
  not the same claim as "the native window is open". `core/react_desktop.py`
  measures every prerequisite (`check_readiness`, `Readiness`/`Check`):
  Node.js, npm, `ui/node_modules`, `cargo`, `rustc`, the Tauri CLI, and on
  Windows the Microsoft C++ Build Tools (`vswhere`) and the WebView2 runtime
  (registry plus the installed application folder), plus the exact
  `beforeDevCommand`/`devUrl` wiring from `ui/src-tauri/tauri.conf.json`. It
  installs nothing, downloads nothing, and never starts the Local API; the Vite
  port is reported as a separate, non-window fact. `core/desktop_native.py` is
  the proof: `iter_windows`/`find_window_for_process` (a window may belong to a
  descendant of `npm run tauri:dev`), `launch_and_prove` opens the built
  executable, waits for the real HWND, sends `WM_CLOSE`, and requires the window
  to close and the process to exit 0; off Windows it returns an honest
  "only available on Windows" result. The launcher gained
  `SurfaceSpec.working_dir` (React Desktop runs in `ui/`), the Windows
  `cmd /c npm.cmd` shim, measured availability, and an injectable `window_probe`,
  so a running dev process with no window is reported as exactly that rather
  than as ready. CLI: `python -m cli react-desktop
  status|check|config|artifact|dev|build|smoke` (alias `desktop-runtime`), plus
  the Tkinter sidebar action and menu entry. The Windows acceptance gate is
  `.github/workflows/react-desktop-windows.yml`: it installs Node/Python/Rust,
  builds with `tauri:build -- --no-bundle`, checks readiness on the real runner,
  then runs `python -m core.desktop_native` to open and close the native window.
  Security is unchanged: no custom Tauri commands, only `core:default`
  capability, the same CSP, no Local API, no token, no D-07 change. Report:
  `docs/ui/R8_A0_05_REACT_DESKTOP_NATIVE.md`.

- **R8-A0.06 — the three surfaces run concurrently, and readiness is evidence.**
  The Unified Launcher already started Tkinter, React Web, and React Desktop
  independently, but a process handle was treated as readiness: Tkinter had no
  window check at all, React Web was "running" even when its server did not
  answer, and only React Desktop had an HWND probe. `core/application_launcher.py`
  now carries `SurfaceStatus.ready`/`.evidence`, `LauncherReport.ready`,
  `probe_web_ready` (a real loopback HTTP GET that requires `200`,
  `text/html`, and an HTML body), `UnifiedLauncher.wait_for_ready`/`ready_keys`,
  and injectable `tkinter_window_probe`/`web_health_probe` seams. A Tkinter
  process with no `Fayd Al-Ruh` window is `running (not ready)`; a web server
  that does not answer is `running (not ready)`; a React Desktop process with no
  HWND is `running (not ready)`. `gui/launcher.py`/`gui/launcher_dialog.py`
  serialize and draw the new fields, and **Start All** waits for evidence before
  it reports. `core/three_surface_acceptance.py` proves the whole lifecycle on a
  real machine: Start All, a second Start All (same PIDs), stop/restart each
  surface while the other two stay ready, Stop All, a second Stop All, two
  complete cycles, and a launcher close -- checking every recorded PID is gone
  and the web URL is unreachable. It never enables the Local API, never adds a
  Tauri command or IPC, and never touches the database or user data. CLI:
  `python -m cli three-surface [--timeout] [--json]` (aliases
  `three-surface`/`three-surface-acceptance`) and
  `python -m core.three_surface_acceptance`. `core/native_window_acceptance.py`
  extends the native proof from "the window opened" to "the window behaves":
  resize, minimize, restore, maximize, restore, and close with `WM_CLOSE` and
  exit 0; keyboard/Tab traversal and native focus are reported `NOT VERIFIED`
  because no approved in-app automation channel exists and a hosted runner has
  no interactive foreground (the attempt and reason are recorded, and focus is
  not counted as a structural pass). `core/desktop_native.py`
  gained `WindowRect`/`window_rect`/`resize_window`/`minimize_window`/
  `maximize_window`/`restore_window`/`window_is_minimized`/`window_is_maximized`/
  `focus_window`/`foreground_window`. The Windows workflow
  (`.github/workflows/react-desktop-windows.yml`) now installs Python runtime
  dependencies and runs the three-surface acceptance, the native-window
  behaviour proof, and a real-browser UI acceptance in **both** React Web
  (Microsoft Edge headless + CDP) and React Desktop (WebView2 CDP via the
  test-only `ui/src-tauri/tauri.acceptance.conf.json` overlay, because Wry sets
  its own `AdditionalBrowserArguments` and ignores the environment variable):
  `ui/scripts/ui-acceptance.mjs` opens all seven workspaces, asserts each
  design-system root and its content, switches to Arabic RTL and back, and checks
  light/dark/system themes with zero JavaScript errors. Windows run
  [52914018165](https://github.com/pt5ri-debug/fayd-al-ruh/actions/runs/52914018165)
  passed the whole job in 5m 5s: three-surface `ok: true`, native-window
  `ok: true`, React Web `ok: true`, and React Desktop `ok: true` (seven English
  and seven Arabic workspaces, RTL/LTR, themes, `errors: []`). The same script
  passed locally against React Web in real Chromium. Boundaries are unchanged: no
  Tauri command, only `core:default`, the same CSP, no Local API
  start/provision, `knowledge.search` still excluded, D-07 still mandatory, and
  no Natasha data read. Gates: pytest 8882 passed / 557 skipped, ruff clean,
  mypy 1284 files OK, evaluation PASS (`overall` 0.9918 unchanged). Reports:
  `docs/ui/R8_A0_06_THREE_SURFACE_CONCURRENT_RUNTIME.md`,
  `docs/ui/R8_A0_06_UI_ACCEPTANCE_REPORT.md`, and
  `docs/ui/R8_A0_06_WINDOWS_VERIFICATION_EVIDENCE.md`.

- **R8-A0.10.01 — the live, authenticated React conversation.** The React
  conversation workspace now talks to the real Python engine. `api/interactive_chat.py`
  owns six exact operations (`chat.new_session`, `chat.send_message`,
  `chat.get_session`, `chat.list_sessions`, `characters.list_available`,
  `characters.select`) over one server-side session; the token lives only in an
  **HttpOnly, SameSite=Strict** cookie scoped to `/api/`, never in React state,
  storage, a URL, or a log. The server requires a loopback `Host` and a
  same-origin `Origin`, accepts POST only, and caps the body at 4 KB. One fixed
  owner (`fayd_al_ruh`) serves every session; no owner field is accepted, and a
  private character is listed as unavailable and refused with
  `PRIVATE_CHARACTER` **before** any store or service is built. The reply carries
  the real `ChatService` history, the answer's citations, the answer model, and
  its provenance. `ui/src/lib/backend/interactive-chat.ts` is the strict
  same-origin client, and `conversation-workspace.tsx` is the live surface
  (character list, composer, transcript with citations, follow-ups, switching,
  private notice, outage that restores the draft, transcript auto-scroll).
  `conversation.status` now reports submission and history as available through
  the authenticated session. The preview (`static_only=True`) still answers every
  interactive route with `404`. D-07, the Local API, the twelve read-only bridge
  operations, and the Tauri shell are unchanged. Tests: `tests/test_interactive_chat.py`
  (8, including a real HTTP round trip, private refusal, missing session, wrong
  origin, wrong method, preview 404), the desktop suites (40), the frontend
  transport and workspace suites, `npm run build`, and a browser check in English
  and Arabic RTL. Report: `docs/architecture/R8_A0_10_01_INTERACTIVE_CONVERSATION.md`.
- **R8-A0.10.02 — Memory & Knowledge answers from the real engine.** The React
  Memory & Knowledge workspace gained a live **Grounded knowledge answer**
  (`knowledge.ask`, `POST /api/knowledge/ask`) beside the status read model. The
  question runs through the same HttpOnly session cookie, the same fixed owner,
  and the project's own `ChatService`; `ai.chat.ModelSwitcher.temporary_sources()`
  puts the grounded assistant in force and `JarvisMode.handle_in_isolation`
  answers in a temporary conversation, restoring the previous conversation and
  trace afterwards, so a knowledge question never changes the chat transcript.
  The reply carries the answer body, citations, graph relations, contradictions,
  derived lines, confidence, and reasoning trace. D-C still closes the raw
  `knowledge.search` route (`404`); D-07, the Local API, and the twelve read-only
  operations are unchanged. The native Tauri shell remains UI-only (no Python
  IPC bridge). Tests: `tests/test_interactive_chat.py` (9, including the real
  HTTP knowledge answer and the D-C `404`), `ui/src/lib/backend/interactive-chat.test.ts`,
  and `ui/src/features/workspace-workflows.test.tsx`. Report:
  `docs/architecture/R8_A0_10_02_MEMORY_KNOWLEDGE_RUNTIME.md`.
- **R8-A0.10.03 — a real learning activity in React Web and React Desktop.**
  The Learning workspace runs the project's own runtime instead of a
  placeholder. `core/learning_runtime.py` composes the 48 authored
  `core.curriculum_knowledge` courses, their concept objectives, their relation
  sentences, and matching `core.petroleum_corpus` entries into lessons and
  exercises; a correct option is the relation's target, an answer is evaluated
  deterministically, and the explanation/citation name the curriculum or corpus
  source. Sessions are durable JSON documents under
  `data/learning_runtime/sessions` (bounded, `storage.json_store.JsonStore`), so
  progress survives a process restart. Six operations join the authenticated
  interactive bridge (`learning.catalog|lesson|start|answer|progress|resume`)
  on `/api/learning/*`, all behind the existing HttpOnly session cookie, fixed
  owner, loopback `Host`, same-origin `Origin`, POST-only, and 4 KB body cap.
  `ui/src/lib/backend/interactive-chat.ts` gained strict parsers and
  `ensureInteractiveSession()`, and `ui/src/features/learning/learning-activity.tsx`
  is the live lesson → start → answer → progress → resume surface, bilingual
  through the existing catalogue. **React Desktop now loads the same
  Python-served workspace**: `tauri.conf.json`'s `frontendDist` is
  `http://127.0.0.1:12000`, `ui/scripts/dev-with-runtime.mjs` starts/reuses the
  runtime and then Vite, and the Vite `/api` proxy preserves the runtime's
  origin and the cookie. No Tauri IPC command, D-07 change, Local API
  activation, or raw `knowledge.search` was added; D-C remains closed. Real
  browser acceptance completed a five-answer activity through every endpoint,
  in English and Arabic RTL, with no console error; the Windows workflow starts
  the same runtime before the native WebView2 proofs. The on-demand session
  bootstrap is shared, so the catalog and progress requests a fresh Learning tab
  sends together mint one session instead of racing. Tests:
  `tests/test_learning_runtime.py` (10), the updated interactive/desktop suites
  (79), `ui/src/features/workspace-workflows.test.tsx`, and the full frontend
  suite. Gates: pytest `8989 passed / 560 skipped`, ruff and mypy clean,
  evaluation PASS (`overall` 0.9918). Report:
  `docs/architecture/R8_A0_10_03_LEARNING_RUNTIME.md`.
- **R8-A0.10.04 — a real Characters runtime in React Web and React Desktop.**
  The Characters workspace now reads and writes live character state through
  Python. `gui/characters_runtime.py` composes the existing
  `CharacterManagerService`, `CharacterMemoryView`, learning store, model catalog,
  and cloud status into eight owner rows plus one character's configuration,
  memory, and learning. Three authenticated interactive operations join the
  bridge: `characters.runtime`, `characters.detail`, and `characters.remember` on
  `/api/characters/{runtime,detail,remember}`, all behind the existing HttpOnly
  session cookie, fixed server-side owner, loopback `Host`, same-origin `Origin`,
  POST-only envelope, and body cap. Public character memory is read through the
  existing shareable-owner policy; Natasha is refused before a store is opened;
  no request field names an owner. A fact is written through
  `CharacterManagerService.remember_fact`, so the live mouth reads it next turn.
  React Web and React Desktop share the same implementation: strict parsers in
  `ui/src/lib/backend/interactive-chat.ts`, live readiness/model/memory/learning
  rows in `ui/src/features/characters/characters-workspace.tsx`, selection through
  `characters.select`, open/start conversation actions, and an explicit
  `characters.remember` form. All copy is bilingual. D-07, the Local API, D-C's
  `knowledge.search` exclusion, Tauri IPC, Tkinter, the CLI, and every
  configuration/memory schema are unchanged. Tests: `tests/test_characters_runtime.py`
  (7), the updated `tests/test_interactive_chat.py`, the frontend workflow test,
  and the full UI suite. Report:
  `docs/architecture/R8_A0_10_04_CHARACTERS_RUNTIME_INTEGRATION.md`.
