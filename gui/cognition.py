"""The Autonomous Cognitive System service: the engine behind the window and CLI.

One Tk-free service drives the whole cognition surface, so the cognition window
and ``python -m cli cognition`` share **one** proactive mind, **one** learning
system, **one** version log, and **one** evaluator -- no logic is reimplemented
in either front end. It wraps the objects that already exist:

* :class:`cognition.proactive_mind.ProactiveMind` -- thinking cycles, ideas, drives;
* :class:`cognition.learning_system.CognitiveLearningSystem` -- facts, recall, experience;
* :class:`cognition.training.IncrementalTrainer` -- staged and gradual training,
  the version log, and the rollback gate;
* :class:`cognition.evaluation.CognitiveEvaluator` -- the ten indicators;
* :class:`cognition.teacher_student.TeacherStudentSystem` -- the student-first exchange;
* :class:`cognition.knowledge_depth` -- how much of the project's knowledge the
  graph holds, harvesting typed relations from ingested text, and discipline
  bridges (the mind's *reach*);
* :class:`core.cognition_catalog` -- the one place every control's purpose is
  written down, so the window can explain each button before it is pressed;
* :class:`gui.character_evaluation.CharacterEvaluator` -- the eight characters.

Everything is exercised headless: no display, no model, and no network. The
proactive mind, the learning system, and the evaluator share one
:class:`~core.cognitive_controller.CognitiveController`, so the autonomous layer
reasons over the *same* ontology and causal graph the answer path does -- never a
second graph. Training is a **governed** action: :meth:`train` refuses unless it
is explicitly approved, exactly like every other external action in the project.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cognition.evaluation import INDICATORS, LABELS, CognitiveReport
from cognition.knowledge_depth import DEFAULT_HARVEST_LIMIT
from cognition.learning_system import CognitiveLearningSystem
from cognition.proactive_mind import ProactiveMind
from cognition.question_bank import DEFAULT_QUESTION_COUNT
from cognition.records import Source, SourceKind
from cognition.runner import CognitiveRunner, ResourceMode
from cognition.study import BenefitReport, StudyTurn
from cognition.training import STAGE_SETTINGS, IncrementalTrainer, TrainingStage
from cognition.versions import ModelRegistry, ModelVersion

from gui.character_evaluation import CharacterEvaluator, EvaluationReport


def _controller(data_root: Any | None = None) -> Any:
    """Build a fresh controller (the single shared ontology for this service)."""
    from core.cognitive_controller import CognitiveController
    from core.learning_isolation import MAIN_MODEL_OWNER
    from core.memory_api import default_session

    session = default_session(MAIN_MODEL_OWNER, data_root=data_root)
    return CognitiveController(memory_session=session)


def _fact_id(statement: str) -> str:
    """A stable, content-addressed id for a statement.

    ``hash()`` is salted per process, so an id built from it would change on every
    run and the same statement would be stored twice; a digest of the normalised
    text is the same across runs.
    """
    from hashlib import blake2b

    from core.tokenize import normalize_phrase

    digest = blake2b(normalize_phrase(statement).encode("utf-8"), digest_size=6)
    return f"gui-{digest.hexdigest()}"


@dataclass
class OperationReport:
    """A readable result for an action that either ran or was refused."""

    ok: bool
    title: str
    lines: tuple[str, ...] = ()
    detail: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    def describe(self) -> str:
        body = "\n".join(f"  {line}" for line in self.lines)
        text = f"{self.title}" + (f"\n{body}" if body else "")
        if self.detail:
            text += f"\n\n{self.detail}"
        return text

    def to_primitive(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "title": self.title,
            "lines": list(self.lines),
            "detail": self.detail,
            "data": dict(self.data),
        }


@dataclass(frozen=True)
class ConceptRow:
    """One concept the graph holds, as a search result."""

    label: str
    concept_id: str
    aliases: tuple[str, ...] = ()
    relation_count: int = 0
    confidence: float = 0.0

    def describe(self) -> str:
        aliases = f" ({', '.join(self.aliases)})" if self.aliases else ""
        return f"{self.label}{aliases} — {self.relation_count} relation(s), confidence {self.confidence:.2f}"

    def to_primitive(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "id": self.concept_id,
            "aliases": list(self.aliases),
            "relations": self.relation_count,
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class RelationRow:
    """One typed edge around a concept."""

    source: str
    relation_type: str
    target: str
    confidence: float
    direction: str = ""

    def describe(self) -> str:
        if self.direction == "incoming":
            return (
                f"{self.target} ← {self.source} "
                f"({self.relation_type}, confidence {self.confidence:.2f})"
            )
        return (
            f"{self.source} → {self.target} "
            f"({self.relation_type}, confidence {self.confidence:.2f})"
        )

    def to_primitive(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "relation": self.relation_type,
            "target": self.target,
            "confidence": self.confidence,
            "direction": self.direction,
        }


@dataclass
class StudyReport:
    """The result of one self-study session, for the window to show."""

    ok: bool
    title: str
    lines: tuple[str, ...] = ()
    report: BenefitReport | None = None
    turns: tuple[StudyTurn, ...] = ()

    def describe(self) -> str:
        body = "\n".join(f"  {line}" for line in self.lines)
        return f"{self.title}" + (f"\n{body}" if body else "")


@dataclass
class StageRow:
    """One row of the gradual-training progression."""

    stage: str
    accepted: int
    attempts: int
    done: bool
    description: str = ""


@dataclass
class ProgressionReport:
    """How far gradual training has come, and what stage is next."""

    rows: tuple[StageRow, ...] = ()
    next_stage: str | None = None

    def describe(self) -> str:
        if not self.rows:
            return "No training stages have run yet."
        lines = [row.description or f"{row.stage}: {'done' if row.done else 'pending'}" for row in self.rows]
        nxt = self.next_stage or "none (all stages done)"
        lines.append(f"next stage: {nxt}")
        return "\n".join(lines)


@dataclass
class IdeaRow:
    """One idea awaiting review, as the window shows it."""

    text: str
    kind: str
    engine: str
    confidence: float
    novelty: float
    critique: tuple[str, ...] = ()

    def describe(self) -> str:
        lines = [
            f"[{self.kind}] {self.text}",
            f"    engine {self.engine}  confidence {self.confidence:.2f}  novelty {self.novelty:.2f}",
        ]
        lines.extend(f"    critique: {note}" for note in self.critique)
        return "\n".join(lines)


@dataclass
class RecallReport:
    """The result of recalling a query from every memory."""

    query: str
    found: dict[str, list[str]] = field(default_factory=dict)

    def describe(self) -> str:
        lines = [f"Recall for: {self.query}"]
        for kind, items in self.found.items():
            lines.append(f"  {kind}:")
            if items:
                lines.extend(f"    - {item}" for item in items)
            else:
                lines.append("    (nothing)")
        return "\n".join(lines)


class CognitiveService:
    """The one engine behind the cognition window and the CLI.

    ``data_root`` keeps the character stores and configuration under one folder
    (the window passes the project's ``data_dir``); a test passes a temporary one.
    The controller, the trainer, and the evaluator are built lazily, so opening
    the window costs nothing until an action is run.
    """

    def __init__(
        self,
        *,
        data_root: Path | None = None,
        controller: Any | None = None,
        trainer: IncrementalTrainer | None = None,
        evaluator: Any | None = None,
        character_evaluator: CharacterEvaluator | None = None,
        ask: Callable[[str], str] | None = None,
    ) -> None:
        self._data_root = data_root
        self._controller = controller
        self._trainer = trainer
        self._evaluator = evaluator
        self._character_evaluator = character_evaluator
        self._ask = ask
        self._learning_coordinator = None

    # -- lazily built engines ----------------------------------------------

    @property
    def controller(self) -> Any:
        if self._controller is None:
            self._controller = _controller(self._data_root)
        return self._controller

    @property
    def mind(self) -> ProactiveMind:
        return self.controller.proactive_mind()

    @property
    def learning(self) -> CognitiveLearningSystem:
        return self.controller.cognitive_learning()

    @property
    def trainer(self) -> IncrementalTrainer:
        if self._trainer is None:
            self._trainer = IncrementalTrainer()
        return self._trainer

    @property
    def registry(self) -> ModelRegistry:
        return self.trainer.registry

    # -- Phase 3: cognitive and experience-based learning -------------------

    @property
    def learning_coordinator(self):
        """The Phase-3 learning coordinator over this controller's own knowledge."""
        if self._learning_coordinator is None:
            self._learning_coordinator = self.controller.learning()
        return self._learning_coordinator

    def learn_knowledge(self, text: str, *, source: str = "user", confidence: float = 0.6) -> OperationReport:
        """Learn one knowledge item through the governed Phase-3 pipeline."""
        result = self.learning_coordinator.learn_knowledge(
            text, source=source, confidence=confidence
        )
        verdict = "integrated" if result.changed else "not integrated (no supported claim)"
        return OperationReport(ok=True, title=result.describe(), lines=(verdict,))

    def record_experience(
        self, *, goal: str, outcome: str, success: bool = True, approach: str = ""
    ) -> OperationReport:
        """Capture one experience and the lesson it supports."""
        from core.experience_learning import experience_from_result

        experience = experience_from_result(
            goal, outcome, success=success, approach=approach, importance=0.6
        )
        result = self.learning_coordinator.learn_experience(experience)
        lines = [result.describe()]
        if result.lesson is not None:
            lines.append(f"lesson: {result.lesson.describe()}")
        return OperationReport(ok=True, title=f"Experience: {goal}", lines=tuple(lines))

    def record_feedback(self, kind: str, subject: str, **kwargs: Any) -> OperationReport:
        """Process one feedback record."""
        outcome = self.learning_coordinator.record_feedback(kind, subject, **kwargs)
        return OperationReport(ok=True, title=outcome.describe(), lines=(outcome.reason,))

    def extract_procedures(self) -> OperationReport:
        """Extract versioned procedures from the stored experiences."""
        report = self.learning_coordinator.extract_patterns()
        lines = tuple(report.promoted) or ("no procedure reached the support threshold yet.",)
        return OperationReport(ok=True, title=report.describe(), lines=lines)

    def learning_status(self) -> OperationReport:
        """A snapshot of the Phase-3 learning system."""
        status = self.learning_coordinator.status()
        return OperationReport(ok=True, title=status.describe(), lines=tuple(sorted(status.counts)))

    def learning_metrics(self) -> OperationReport:
        """The measured learning metrics (never asserted)."""
        from core.learning_evaluation import learning_metrics

        metrics = learning_metrics(self.learning_coordinator)
        lines = tuple(f"{name}: {value:g}" for name, value in sorted(metrics.items()))
        return OperationReport(ok=True, title="Learning metrics", lines=lines)

    def learning_history(self, *, limit: int = 20) -> OperationReport:
        """The learning audit trail, newest first."""
        events = self.learning_coordinator.history(limit=limit)
        lines = tuple(event.describe() for event in events) or ("no learning events recorded yet.",)
        return OperationReport(ok=True, title="Learning history", lines=lines)

    def rollback_learning(self, version: int) -> OperationReport:
        """Restore an earlier learning version (the audit trail is kept)."""
        reversals = self.learning_coordinator.rollback(version)
        lines = (f"rolled back {len(reversals)} event(s); the audit trail is kept.",)
        return OperationReport(ok=bool(reversals), title=f"Rollback to version {version}", lines=lines)

    # -- proactive mind -----------------------------------------------------

    def status(self) -> dict[str, Any]:
        """The mind's own snapshot (a plain dict, as the CLI prints it)."""
        return self.mind.status()

    def metacognition(self) -> OperationReport:
        """The mind's model of its own thinking: which strategies pay off."""
        return OperationReport(
            ok=True,
            title="Metacognition — the mind's self-model",
            lines=tuple(self.mind.metacognition.describe().splitlines()),
        )

    def plan_next(self) -> OperationReport:
        """How the mind intends to search next, and why."""
        plan = self.mind.plan_next()
        return OperationReport(
            ok=True,
            title="Metacognitive plan for the next cycle",
            lines=tuple(plan.describe().splitlines()),
        )

    def think(self, *, max_ideas: int | None = None) -> OperationReport:
        """Run one thinking cycle and report it."""
        cycle = self.mind.cycle(max_ideas=max_ideas)
        lines = [cycle.describe()]
        lines.extend(f"drive: {note}" for note in cycle.notes)
        return OperationReport(ok=True, title="Thinking cycle", lines=tuple(lines))

    def ideas(self, *, limit: int = 20) -> tuple[IdeaRow, ...]:
        """The ideas awaiting review."""
        return tuple(
            IdeaRow(
                text=idea.text,
                kind=idea.kind.value,
                engine=idea.engine,
                confidence=idea.confidence,
                novelty=idea.novelty,
                critique=idea.critique,
            )
            for idea in self.mind.pending_ideas(limit=limit)
        )

    def drives(self) -> tuple[str, ...]:
        """What the mind would pursue next, as readable lines."""
        return tuple(drive.describe() for drive in self.mind.top_drives())

    # -- cognitive learning -------------------------------------------------

    def learn(
        self,
        statement: str,
        *,
        source: str = "user",
        confidence: float = 0.6,
        verified: bool = False,
    ) -> OperationReport:
        """Learn a statement, recording its source and whether it is trusted."""
        try:
            kind = SourceKind(source)
        except ValueError:
            kind = SourceKind.USER
        trusted = self.learning.learn_fact(
            _fact_id(statement),
            statement,
            source=Source(kind, "cognition-window"),
            confidence=confidence,
            verified=verified,
        )
        verdict = "trusted fact" if trusted else "stored, not a fact (unverified)"
        return OperationReport(ok=True, title=f"Learned: {statement}", lines=(verdict,))

    def recall(self, query: str, *, limit: int = 5) -> RecallReport:
        """Retrieve from every memory the learning system holds."""
        found = self.learning.recall(query, limit=limit)
        return RecallReport(query=query, found={k: list(v) for k, v in found.items()})

    def experience(self, *, expectation: str, outcome: str, success: bool = True) -> OperationReport:
        """Record an expectation and its outcome as an experience."""
        record = self.learning.learn_from_error(
            expectation=expectation,
            expected_confidence=0.8,
            outcome=outcome,
            success=success,
        )
        return OperationReport(
            ok=True,
            title=record.describe(),
            lines=(f"lesson: {record.lesson}",),
        )

    def learning_stats(self) -> str:
        """One line summarising what the learning system holds."""
        return self.learning.stats().describe()

    def consolidate(self) -> OperationReport:
        """Consolidate raw experience into durable, reviewed knowledge."""
        report = self.learning.consolidate()
        lines = [f"{len(report.patterns)} pattern(s) extracted"]
        lines.extend(f"pattern: {p.describe()}" for p in report.patterns)
        lines.extend(f"upgraded to a learned fact: {statement}" for statement in report.upgraded)
        lines.append(f"{report.scheduled} item(s) now under spaced review")
        return OperationReport(ok=True, title="Consolidation", lines=tuple(lines))

    def patterns(self) -> tuple[str, ...]:
        """The regularities the mind has extracted from its own experience."""
        return tuple(p.describe() for p in self.learning.consolidator().patterns())

    def review_due(self, *, remembered: bool = True) -> OperationReport:
        """Settle the spaced-review items that are due."""
        due = self.learning.consolidator().review_due(remembered=remembered)
        if not due:
            return OperationReport(ok=True, title="No knowledge is due for review yet.")
        return OperationReport(
            ok=True,
            title=f"Reviewed {len(due)} item(s)",
            lines=tuple(item.describe() for item in due),
        )

    def practise_skill(self, name: str, *, success: bool, steps: tuple[str, ...] = ()) -> OperationReport:
        """Practise a procedure and record its outcome (skill refinement)."""
        skill = self.learning.consolidator().practise_skill(name, success=success, steps=steps)
        return OperationReport(ok=True, title=f"Practised {name}", lines=(skill.describe(),))

    def skills(self) -> tuple[str, ...]:
        """The procedures the mind has practised, with their proficiency."""
        return tuple(s.describe() for s in self.learning.consolidator().skills.skills())

    # -- staged / gradual training -----------------------------------------

    def stages(self) -> tuple[TrainingStage, ...]:
        return tuple(TrainingStage)

    def stage_settings(self, stage: TrainingStage) -> str:
        return STAGE_SETTINGS[stage].describe()

    def train(
        self,
        *,
        stage: TrainingStage = TrainingStage.SMOKE,
        approved: bool = False,
        progress: Callable[[str], None] | None = None,
    ) -> OperationReport:
        """Run one staged training round. Refused unless ``approved`` is true."""
        if not approved:
            return OperationReport(
                ok=False,
                title="Training is a governed action.",
                detail="Confirm the run to proceed: training writes a candidate model "
                "version that is adopted only when it does not regress.",
            )
        outcome = self.trainer.run(stage=stage, progress=progress)
        return OperationReport(
            ok=outcome.accepted,
            title=outcome.describe(),
            lines=tuple(self.registry.report().splitlines()),
        )

    def run_gradual(
        self,
        *,
        up_to: TrainingStage | None = None,
        approved: bool = False,
        progress: Callable[[str], None] | None = None,
    ) -> OperationReport:
        """Advance stage by stage, stopping on the first rejected stage."""
        if not approved:
            return OperationReport(
                ok=False,
                title="Gradual training is a governed action.",
                detail="Confirm the run to proceed: it advances one stage at a time and "
                "stops at the first stage the evaluation does not accept.",
            )
        report = self.trainer.run_gradual(up_to=up_to, progress=progress)
        advanced = ", ".join(s.value for s in report.advanced()) or "none"
        return OperationReport(
            ok=report.stopped_at is None,
            title=report.describe(),
            lines=(f"advanced: {advanced}",),
            detail=report.reason,
        )

    def progression(self) -> ProgressionReport:
        """How far gradual training has come, and what stage is next."""
        rows = tuple(
            StageRow(
                stage=p.stage.value,
                accepted=p.accepted,
                attempts=p.attempts,
                done=p.done,
                description=p.describe(),
            )
            for p in self.trainer.progression()
        )
        nxt = self.trainer.next_stage()
        return ProgressionReport(rows=rows, next_stage=None if nxt is None else nxt.value)

    def run_autonomous(
        self,
        *,
        max_stages: int | None = None,
        approved: bool = False,
        progress: Callable[[str], None] | None = None,
    ) -> OperationReport:
        """Run the adaptive curriculum: advance, adapt on a plateau, stop itself."""
        if not approved:
            return OperationReport(
                ok=False,
                title="Autonomous training is a governed action.",
                detail="Confirm the run to proceed: it advances the stages on its own, "
                "adjusts the learning rate when a stage plateaus, and stops at an "
                "explicit effort budget -- adopting a version only through the gate.",
            )
        from cognition.curriculum import AutonomousCurriculum

        curriculum = AutonomousCurriculum(trainer=self.trainer)
        report = curriculum.run(max_stages=max_stages, approved=True, progress=progress)
        lines = [f"{len(report.outcomes)} run(s)"]
        lines.extend(d.describe() for d in report.decisions)
        lines.append(f"stopped: {report.stopped_because}")
        return OperationReport(
            ok=any(o.accepted for o in report.outcomes),
            title="Autonomous curriculum",
            lines=tuple(lines),
        )

    def curriculum_memory(self) -> tuple[str, ...]:
        """The log of training attempts the adaptive policy reads."""
        from cognition.curriculum import TrainingMemory

        return tuple(a.describe() for a in TrainingMemory.load().attempts())

    def measure_candidate(self) -> OperationReport:
        """Measure the active candidate across seeds, honestly."""
        from cognition.curriculum import MultiSeedEvaluator
        from cognition.versions import candidate_path

        reading = MultiSeedEvaluator().measure(candidate_path(), self.trainer._units())
        return OperationReport(ok=reading.measured, title=reading.describe())

    def versions(self) -> tuple[ModelVersion, ...]:
        return self.registry.versions()

    def versions_report(self) -> str:
        return self.registry.report()

    def rollback(self) -> OperationReport:
        """Return to the last accepted version, or report the base model in use."""
        stable = self.registry.rollback()
        if stable is None:
            return OperationReport(
                ok=True,
                title="No accepted version to roll back to; the base model is in use.",
            )
        return OperationReport(ok=True, title=f"Rolled back to v{stable.number}.")

    # -- evaluation ---------------------------------------------------------

    def evaluate(self, *, questions: tuple[str, ...] = ()) -> CognitiveReport:
        """Run the ten cognitive indicators against the live project."""
        if self._evaluator is None:
            from cognition.evaluation import CognitiveEvaluator

            self._evaluator = CognitiveEvaluator(self.controller.ontology)
        return self._evaluator.evaluate(questions=questions)

    def indicators(self) -> tuple[tuple[str, str], ...]:
        """The ten indicators as ``(key, readable label)`` pairs."""
        return tuple((key, LABELS[key]) for key in INDICATORS)

    # -- teacher / student --------------------------------------------------

    def teach(self, question: str) -> OperationReport:
        """Run one student-first exchange and report it."""
        from cognition.backends import build_backends
        from cognition.teacher_student import TeacherStudentSystem

        student, teacher = build_backends()
        if not student.available():
            return OperationReport(
                ok=False,
                title="The student model is not available.",
                detail="Train one first: python -m cli training-center lm-train  (or the Training tab here).",
            )
        system = TeacherStudentSystem(student, teacher, ontology=self.controller.ontology)
        outcome = system.teach(question)
        lines = list(outcome.notes)
        if outcome.example is not None:
            lines.append(f"example: {outcome.example.describe()}")
        return OperationReport(ok=True, title=outcome.describe(), lines=tuple(lines))

    # -- resource mode and background ticks ---------------------------------

    def mode(self) -> ResourceMode:
        return CognitiveRunner(self.mind).mode

    def set_mode(self, mode: ResourceMode) -> OperationReport:
        CognitiveRunner(self.mind).set_mode(mode)
        return OperationReport(ok=True, title=f"Resource mode set to {mode.value}.")

    def tick(self) -> OperationReport:
        """One background tick: run a cycle if the scheduler says it is due."""
        runner = CognitiveRunner(self.mind)
        cycle = runner.tick()
        if cycle is None:
            decision = runner.decision()
            reason = getattr(decision, "reason", "not due")
            return OperationReport(ok=True, title=f"No cycle this tick: {reason}")
        return OperationReport(ok=True, title=cycle.describe())

    # -- characters ---------------------------------------------------------

    def evaluate_characters(self) -> EvaluationReport:
        """Evaluate the eight characters; private owners are listed, not evaluated."""
        if self._character_evaluator is None:
            self._character_evaluator = CharacterEvaluator(data_root=self._data_root)
        return self._character_evaluator.evaluate()

    # -- self-study: ask the mind's own questions, stream them, report the gain -

    def question_bank_size(self) -> int:
        """How many distinct questions the mind's bank holds."""
        return len(self.controller.question_bank())

    def next_questions(self, *, count: int = DEFAULT_QUESTION_COUNT) -> tuple[str, ...]:
        """A preview of the next questions the mind would ask (without recording)."""
        return tuple(q.text for q in self.controller.next_questions(count=count, record=False))

    def study(
        self,
        *,
        count: int = DEFAULT_QUESTION_COUNT,
        on_turn: Callable[[Any], None] | None = None,
        measure_indicators: bool = True,
        approved: bool = True,
    ) -> StudyReport:
        """Run one self-study session and return a report the window can show.

        The mind asks ``count`` of its own questions, reads the grounded
        assistant's cited answer to each, learns the relations the answers state,
        and reports the measured benefit. ``on_turn`` receives each
        :class:`cognition.study.StudyTurn` as it is produced, so the window can
        stream the questions and answers live. ``approved`` is the user's explicit
        consent to run the session (the button click); without it the session is
        refused, exactly like every other long action here.
        """
        if not approved:
            return StudyReport(
                ok=False,
                title="Self-study was not approved.",
                lines=("Press the button to start the session.",),
            )
        result = self.controller.study(
            count=count,
            on_turn=on_turn,
            measure_indicators=measure_indicators,
        )
        report: BenefitReport = result.report
        return StudyReport(
            ok=True,
            title=f"Self-study finished — asked {report.asked} question(s)",
            lines=tuple(report.describe().splitlines()[1:]),
            report=report,
            turns=result.turns,
        )

    def last_study_report(self) -> BenefitReport | None:
        """The most recent stored benefit report, or ``None`` when none was run."""
        from cognition.study import last_study_report

        return last_study_report()

    # -- the unified character memory view ----------------------------------

    def memory_view(self, key: str):
        """The unified, read-only memory view for one character."""
        from core.character_memory_view import CharacterMemoryView

        return CharacterMemoryView(key, root=self._data_root)

    def memory_stats(self, key: str) -> str:
        """One readable line describing a character's whole memory."""
        return self.memory_view(key).describe()

    def memory_search(self, key: str, query: str, *, limit: int = 5) -> tuple[str, ...]:
        """Search one character's memory, by meaning then by word."""
        return tuple(hit.describe() for hit in self.memory_view(key).search(query, limit=limit))

    # -- trait consistency ---------------------------------------------------

    def consistency(self, key: str):
        """The consistency report for one character's standing configuration."""
        from core.character_consistency import check_consistency
        from core.character_registry import default_registry

        return check_consistency(default_registry().load(key))

    def consistency_all(self) -> tuple[str, ...]:
        """One readable line per character's consistency report."""
        from core.character_registry import default_registry

        registry = default_registry()
        return tuple(self.consistency(key).describe() for key in registry.keys())

    # -- knowledge depth: widening the mind's reach -------------------------

    def depth(self) -> OperationReport:
        """How much of the project's own knowledge the graph actually holds."""
        report = self.controller.knowledge_depth()
        return OperationReport(
            ok=True,
            title="Knowledge depth",
            lines=tuple(report.describe().splitlines()[1:]),
            detail="\n".join(report.weak_spots()),
        )

    def coverage(self) -> tuple[str, ...]:
        """One readable line per discipline and per course the graph covers."""
        report = self.controller.knowledge_depth()
        lines = ["Disciplines:"]
        lines.extend(f"  {c.describe()}" for c in report.disciplines)
        lines.append("Courses:")
        lines.extend(f"  {c.describe()}" for c in report.courses)
        lines.append(f"connectivity: {report.connectivity:.0%}   isolated: {report.isolated}")
        return tuple(lines)

    def harvest(
        self,
        *,
        limit: int | None = DEFAULT_HARVEST_LIMIT,
        write: bool = False,
        approved: bool = False,
        on_progress: Callable[[int], None] | None = None,
    ) -> OperationReport:
        """Read typed relations from the ingested text, previewing or writing.

        Writing is a governed action: it changes the graph, so it is refused unless
        ``approved`` is true (the window asks first; the CLI passes ``--write``).
        """
        if write and not approved:
            return OperationReport(
                ok=False,
                title="Harvesting is a governed action when it writes.",
                detail="Confirm the write to fold the relations into the graph, or run "
                "it without --write to preview first.",
            )
        report = self.controller.harvest_relations(
            limit=limit, write=write, on_progress=on_progress
        )
        return OperationReport(
            ok=True,
            title="Relation harvest",
            lines=tuple(report.describe().splitlines()[1:]),
        )

    def bridges(
        self, *, source: str = "", target: str = "", max_hops: int = 3, limit: int = 5
    ) -> tuple[str, ...]:
        """The chains that connect one discipline's concepts to another's."""
        found = self.controller.discipline_bridges(
            source=source, target=target, max_hops=max_hops, limit=limit
        )
        return tuple(bridge.describe() for bridge in found)

    def arabic(self) -> OperationReport:
        """How far the project reaches in Arabic."""
        reach = self.controller.arabic_reach()
        return OperationReport(
            ok=True,
            title="Arabic reach",
            lines=tuple(reach.describe().splitlines()[1:]),
        )

    # -- the knowledge surface (concepts, relations, causes, grounded answers) --

    def _concept(self, label: str) -> Any:
        """Resolve a concept by label first, then by any known term."""
        ontology = self.controller.ontology
        concept = ontology.concept_for_label(label.strip())
        if concept is not None:
            return concept
        found = ontology.find_concepts(label.strip())
        return found[0] if found else None

    def _concept_row(self, concept: Any) -> ConceptRow:
        relations = self.controller.ontology.relations.values()
        touching = [
            relation
            for relation in relations
            if relation.source_id == concept.id or relation.target_id == concept.id
        ]
        confidence = (
            sum(relation.confidence for relation in touching) / len(touching)
            if touching
            else 0.0
        )
        return ConceptRow(
            label=concept.label,
            concept_id=concept.id,
            aliases=tuple(
                sorted(alias for alias in concept.aliases if alias.casefold() != concept.label.casefold())
            ),
            relation_count=len(touching),
            confidence=round(confidence, 6),
        )

    def concepts(self, query: str, *, limit: int = 10) -> tuple[ConceptRow, ...]:
        """Search the graph's concepts by label or alias.

        A blank query returns nothing rather than every concept, so a mis-typed
        search never dumps the whole graph. The order is exact-label first, then
        the best-connected concept, then label.
        """
        from core.tokenize import normalize_phrase

        if not query.strip() or limit < 1:
            return ()
        needle = normalize_phrase(query.replace("_", " "))
        if not needle:
            return ()
        ontology = self.controller.ontology
        rows: list[ConceptRow] = []
        for concept in ontology.concepts.values():
            haystack = " ".join((concept.label.replace("_", " "), *sorted(concept.aliases)))
            if needle not in normalize_phrase(haystack):
                continue
            rows.append(self._concept_row(concept))
        wanted = normalize_phrase(query.replace("_", " "))
        rows.sort(
            key=lambda row: (
                normalize_phrase(row.label.replace("_", " ")) != wanted,
                -row.relation_count,
                row.label.casefold(),
            )
        )
        return tuple(rows[:limit])

    def concept(self, label: str) -> OperationReport:
        """One concept: its aliases, its typed relations, and their confidence."""
        concept = self._concept(label)
        if concept is None:
            return OperationReport(
                ok=False,
                title=f"No concept named {label!r}",
                detail="Search the graph with `concepts`; nothing is invented.",
            )
        row = self._concept_row(concept)
        relations = self.relations(concept.label, limit=100)
        lines = tuple(item.describe() for item in relations) or ("(no typed relation touches it)",)
        aliases = ", ".join(row.aliases) or "none"
        return OperationReport(
            ok=True,
            title=f"{row.label} — {row.relation_count} relation(s)",
            lines=lines,
            detail=f"aliases: {aliases}   confidence: {row.confidence:.2f}",
            data={
                "concept": row.to_primitive(),
                "relations": [item.to_primitive() for item in relations],
            },
        )

    def relations(self, label: str, *, limit: int = 50) -> tuple[RelationRow, ...]:
        """Every typed edge touching a concept, with its direction and confidence."""
        if limit < 1:
            return ()
        concept = self._concept(label)
        if concept is None:
            return ()
        ontology = self.controller.ontology
        labels = {item.id: item.label for item in ontology.concepts.values()}
        rows: list[RelationRow] = []
        for relation in ontology.relations.values():
            if relation.source_id == concept.id:
                direction = "outgoing"
                source = concept.label
                target = labels.get(relation.target_id, relation.target_id)
            elif relation.target_id == concept.id:
                direction = "incoming"
                source = labels.get(relation.source_id, relation.source_id)
                target = concept.label
            else:
                continue
            rows.append(
                RelationRow(
                    source=source,
                    relation_type=relation.relation_type,
                    target=target,
                    confidence=relation.confidence,
                    direction=direction,
                )
            )
        rows.sort(key=lambda item: (item.direction, item.relation_type, item.source, item.target))
        return tuple(rows[:limit])

    def causal(self, source: str, target: str, *, max_depth: int = 3) -> OperationReport:
        """The strongest directed causal chain the graph states between two concepts."""
        start = self._concept(source)
        end = self._concept(target)
        if start is None or end is None:
            missing = source if start is None else target
            return OperationReport(
                ok=False,
                title=f"No concept named {missing!r}",
                detail="A causal path needs two concepts the graph actually holds.",
            )
        from core.causal_paths import causal_graph_from_ontology
        from core.causal_reasoner import CausalReasoner

        graph = causal_graph_from_ontology(self.controller.ontology)
        chain = CausalReasoner().explain(
            graph, start.label, end.label, max_depth=max(1, max_depth)
        )
        if chain is None:
            return OperationReport(
                ok=False,
                title=f"No directed causal chain: {start.label} → {end.label}",
                detail=(
                    "The graph states no forward causal path here. An association "
                    "(measures, contains, is_a) is never reported as a cause."
                ),
                data={"source": start.label, "target": end.label, "hops": 0},
            )
        reasoner = CausalReasoner()
        sentence = reasoner.explain_chain(chain)
        return OperationReport(
            ok=True,
            title=f"Causal chain: {start.label} → {end.label}",
            lines=(sentence, " → ".join(chain.nodes)),
            detail=f"confidence {chain.confidence:.2f} over {len(chain.links)} link(s)",
            data={
                "source": start.label,
                "target": end.label,
                "hops": len(chain.links),
                "confidence": chain.confidence,
                "nodes": list(chain.nodes),
            },
        )

    def connection(self, source: str, target: str, *, max_hops: int = 3) -> OperationReport:
        """The shortest typed chain connecting two concepts (walked, not stored)."""
        from core.relation_paths import find_connection

        path = find_connection(
            self.controller.ontology, source, target, max_hops=max(1, max_hops)
        )
        if path is None:
            return OperationReport(
                ok=False,
                title=f"No connection found: {source} ↔ {target}",
                detail="No typed chain within the hop bound connects these concepts.",
                data={"source": source, "target": target, "hops": 0},
            )
        return OperationReport(
            ok=True,
            title=f"Connection: {source} ↔ {target}",
            lines=tuple(step.describe() for step in path.steps) or ("(same concept)",),
            detail=f"{path.hops} hop(s), confidence {path.confidence:.2f}",
            data={
                "source": source,
                "target": target,
                "hops": path.hops,
                "confidence": path.confidence,
                "steps": [step.describe() for step in path.steps],
            },
        )

    def grounded_answer(self, question: str) -> OperationReport:
        """Answer a question through the project's own grounded assistant.

        The answer is the assistant's, with its citations; the Studio never
        re-writes it. When no assistant was supplied the report says so plainly
        instead of substituting a guess.
        """
        if not question.strip():
            return OperationReport(ok=False, title="Ask a question first.")
        if self._ask is None:
            return OperationReport(
                ok=False,
                title="No grounded assistant is wired here.",
                detail=(
                    "Open the Cognition window from the chat window, or run "
                    "`python -m cli cognition ask` to use the project's own assistant."
                ),
            )
        try:
            text = self._ask(question).strip()
        except Exception as error:
            return OperationReport(
                ok=False,
                title="The grounded answer failed",
                detail=f"{type(error).__name__}: {error}",
            )
        if not text:
            return OperationReport(ok=False, title="The grounded answer was empty.")
        return OperationReport(
            ok=True,
            title="Grounded answer (cited)",
            detail=text,
            data={"question": question, "characters": len(text)},
        )

    # -- the capability catalogue (what each control does) -------------------

    def catalog(self, language: str = "en") -> tuple[str, ...]:
        """The whole capability catalogue as readable lines (English or Arabic)."""
        from core.cognition_catalog import catalog_lines

        return catalog_lines(language=language)

    def capability(self, key: str, language: str = "en") -> str:
        """One capability's description, or an honest note when it is unknown."""
        from core.cognition_catalog import capability

        cap = capability(key)
        if cap is None:
            return f"No catalogue entry for '{key}'."
        return cap.describe(language=language)

    # -- a whole honest demonstration ---------------------------------------

    def prove(self, *, ideas: int | None = None) -> tuple[OperationReport, ...]:
        """The whole loop in order: think, measure, learn, recall.

        This is the honest demonstration the window's **Prove the loop** button
        runs: it shows the mind thinking, the ten indicators measured, and the
        learning system acquiring a fact and recalling it. Nothing is asserted
        that the run did not do.
        """
        reports: list[OperationReport] = []
        reports.append(self.think(max_ideas=ideas))
        report = self.evaluate()
        reports.append(
            OperationReport(
                ok=True,
                title=f"Ten indicators — overall {report.overall:.3f}",
                lines=tuple(f"{LABELS[k]}: {report.scores[k]:.3f}" for k in INDICATORS),
            )
        )
        reports.append(
            self.learn(
                "acid stimulation increases permeability",
                source="corpus",
                confidence=0.9,
                verified=True,
            )
        )
        reports.append(OperationReport(ok=True, title=self.recall("permeability", limit=3).describe()))
        return tuple(reports)


__all__ = [
    "CognitiveService",
    "IdeaRow",
    "OperationReport",
    "ProgressionReport",
    "RecallReport",
    "StageRow",
]
