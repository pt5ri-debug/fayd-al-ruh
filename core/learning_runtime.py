"""A real learning runtime over the project's authored curriculum and corpus.

The project already carries the *knowledge* a learner needs -- 48 authored
courses in :mod:`core.curriculum_knowledge` and 48 petroleum-corpus entries in
:mod:`core.petroleum_corpus` -- but it had no way to turn that knowledge into a
lesson, an activity, or an evaluated answer. This module is that missing layer.

It is deliberately a **thin composition**, never a second knowledge base:

* a *course* is one authored :class:`~core.curriculum_knowledge.CourseKnowledge`;
* its *objectives* are the course's own concepts;
* its *content* is the course's own relation sentences plus any corpus entry
  whose concepts overlap the course;
* its *exercises* are generated from the course's own relations, with the
  correct option being the relation's target. Nothing is invented: every
  prompt, option, explanation, and citation comes from the seed data.
* an *answer* is evaluated deterministically by the same Python engine, and the
  feedback names the relation and its source. This is a real evaluation, not a
  model's opinion and not a TypeScript or Rust reimplementation.

Progress is durable but bounded: one JSON document per session under the
git-ignored data folder (``<data>/learning_runtime/sessions``), written through
the project's own :class:`~core.storage.json_store.JsonStore`. There is no
database migration and no model training here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from storage.json_store import JsonStore

from core.arabic_prose import arabic_label, relation_arabic
from core.curriculum_knowledge import CourseKnowledge, courses
from core.paths import data_dir
from core.petroleum_corpus import CorpusEntry, entries

#: The namespace and key prefix the session documents live under.
STORE_NAMESPACE = "sessions"
STORE_FOLDER = "learning_runtime"

#: A course whose relations are too few still gets a small activity.
MAX_EXERCISES = 8
MAX_OPTIONS = 4
MAX_SESSIONS = 64

STATUS_ACTIVE = "active"
STATUS_COMPLETED = "completed"

RELATION_LABELS: dict[str, str] = {
    "is_a": "is",
    "part_of": "is part of",
    "used_in": "is used in",
    "measures": "measures",
    "influences": "influences",
    "controls": "controls",
    "causes": "causes",
    "increases": "increases",
    "reduces": "reduces",
    "produces": "produces",
    "describes": "describes",
    "builds": "builds",
    "conserves": "conserves",
    "transports": "transports",
    "related_to": "is related to",
    "affects": "affects",
    "has": "has",
    "hosts": "hosts",
    "held_by": "is held by",
    "trains": "trains",
    "seeks": "seeks",
    "bounds": "bounds",
    "computes": "computes",
    "stores": "stores",
    "supports": "supports",
    "runs": "runs",
    "implements": "implements",
    "implemented_by": "is implemented by",
    "writes": "writes",
    "forms": "forms",
    "contains": "contains",
    "depends_on": "depends on",
}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _english(label: str) -> str:
    return str(label).replace("_", " ").strip() or str(label)


def _arabic(label: str) -> str:
    return arabic_label(str(label)) or _english(label)


def _relation_words(relation_type: str) -> str:
    return RELATION_LABELS.get(relation_type, relation_type.replace("_", " "))


QUESTION_TEMPLATES: dict[str, str] = {
    "is_a": "What is {source}?",
    "part_of": "What is {source} part of?",
    "used_in": "What is {source} used in?",
    "measures": "What does {source} measure?",
    "influences": "What does {source} influence?",
    "controls": "What does {source} control?",
    "causes": "What does {source} cause?",
    "increases": "What does {source} increase?",
    "reduces": "What does {source} reduce?",
    "produces": "What does {source} produce?",
    "describes": "What does {source} describe?",
    "builds": "What does {source} build?",
    "conserves": "What does {source} conserve?",
    "transports": "What does {source} transport?",
    "affects": "What does {source} affect?",
    "contains": "What does {source} contain?",
    "depends_on": "What does {source} depend on?",
    "held_by": "What holds {source} together?",
    "forms": "What does {source} form?",
    "hosts": "What does {source} host?",
    "has": "What does {source} have?",
    "trains": "What does {source} train?",
    "seeks": "What does {source} seek?",
    "bounds": "What does {source} bound?",
    "computes": "What does {source} compute?",
    "stores": "What does {source} store?",
    "supports": "What does {source} support?",
    "runs": "What does {source} run?",
    "implements": "What does {source} implement?",
    "implemented_by": "What implements {source}?",
    "writes": "What does {source} write?",
    "related_to": "What is {source} related to?",
}

CATEGORY_ARABIC: dict[str, str] = {
    "Foundations": "الأساسيات",
    "Earth Sciences": "علوم الأرض",
    "Engineering Science": "العلوم الهندسية",
    "Petroleum Disciplines": "تخصصات النفط",
}


def _category_arabic(label: str) -> str:
    return CATEGORY_ARABIC.get(label, _arabic(label))


def _question(source: str, relation_type: str, language: str) -> str:
    source_en = _english(source)
    source_ar = _arabic(source)
    if language == "ar":
        return (
            f"أي مفهوم يرتبط بـ{source_ar} بعلاقة «{relation_arabic(relation_type)}»؟"
        )
    template = QUESTION_TEMPLATES.get(relation_type)
    if template is not None:
        return template.format(source=source_en)
    return f"Which concept is related to {source_en} by '{_relation_words(relation_type)}'?"


@dataclass(frozen=True)
class LearningExercise:
    """One deterministically generated multiple-choice exercise."""

    exercise_id: str
    prompt: str
    options: tuple[tuple[str, str], ...]
    correct_option_id: str
    relation_type: str
    source: str
    target: str
    explanation: str
    explanation_ar: str
    citation: str

    def public(self) -> dict[str, Any]:
        """The client-safe view: the options, but never the correct answer."""
        return {
            "id": self.exercise_id,
            "prompt": self.prompt,
            "prompt_ar": _question(self.source, self.relation_type, "ar"),
            "options": [{"id": key, "label": label} for key, label in self.options],
            "relation_type": self.relation_type,
            "citation": self.citation,
        }

    def to_primitive(self) -> dict[str, Any]:
        return {
            "exercise_id": self.exercise_id,
            "prompt": self.prompt,
            "options": [list(pair) for pair in self.options],
            "correct_option_id": self.correct_option_id,
            "relation_type": self.relation_type,
            "source": self.source,
            "target": self.target,
            "explanation": self.explanation,
            "explanation_ar": self.explanation_ar,
            "citation": self.citation,
        }

    @classmethod
    def from_primitive(cls, value: dict[str, Any]) -> LearningExercise:
        return cls(
            exercise_id=str(value["exercise_id"]),
            prompt=str(value["prompt"]),
            options=tuple((str(pair[0]), str(pair[1])) for pair in value["options"]),
            correct_option_id=str(value["correct_option_id"]),
            relation_type=str(value["relation_type"]),
            source=str(value["source"]),
            target=str(value["target"]),
            explanation=str(value["explanation"]),
            explanation_ar=str(value["explanation_ar"]),
            citation=str(value["citation"]),
        )


@dataclass
class LearningSession:
    """One learner's durable attempt at a course."""

    session_id: str
    course_key: str
    course_title: str
    exercises: tuple[LearningExercise, ...]
    answers: list[dict[str, Any]] = field(default_factory=list)
    current: int = 0
    status: str = STATUS_ACTIVE
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)

    @property
    def score(self) -> int:
        return sum(1 for answer in self.answers if answer.get("correct") is True)

    @property
    def answered(self) -> int:
        return len(self.answers)

    @property
    def total(self) -> int:
        return len(self.exercises)

    @property
    def percent(self) -> int:
        return round(100 * self.score / self.total) if self.total else 0

    def current_exercise(self) -> LearningExercise | None:
        if 0 <= self.current < len(self.exercises):
            return self.exercises[self.current]
        return None

    def to_primitive(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "course_key": self.course_key,
            "course_title": self.course_title,
            "exercises": [exercise.to_primitive() for exercise in self.exercises],
            "answers": list(self.answers),
            "current": self.current,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_primitive(cls, value: dict[str, Any]) -> LearningSession:
        return cls(
            session_id=str(value["session_id"]),
            course_key=str(value["course_key"]),
            course_title=str(value["course_title"]),
            exercises=tuple(
                LearningExercise.from_primitive(item) for item in value.get("exercises", [])
            ),
            answers=[dict(item) for item in value.get("answers", [])],
            current=int(value.get("current", 0)),
            status=str(value.get("status", STATUS_ACTIVE)),
            created_at=str(value.get("created_at", _now())),
            updated_at=str(value.get("updated_at", _now())),
        )

    def summary(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "course_key": self.course_key,
            "course_title": self.course_title,
            "status": self.status,
            "score": self.score,
            "answered": self.answered,
            "total": self.total,
            "percent": self.percent,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def public(self, *, feedback: dict[str, Any] | None = None) -> dict[str, Any]:
        exercise = self.current_exercise()
        return {
            **self.summary(),
            "exercise": exercise.public() if exercise is not None else None,
            "feedback": feedback,
        }


@dataclass(frozen=True)
class LearningLesson:
    """The real, citable content of one authored course."""

    course: CourseKnowledge
    objectives: tuple[tuple[str, str], ...]
    relation_lines: tuple[tuple[str, str], ...]
    references: tuple[CorpusEntry, ...]
    exercises: tuple[LearningExercise, ...]

    def public(self, language: str = "en") -> dict[str, Any]:
        course_title = self.course.label
        return {
            "course": {
                "key": self.course.key,
                "title": course_title,
                "title_ar": _arabic(course_title),
                "category": self.course.category,
                "category_ar": _category_arabic(self.course.category),
            },
            "objectives": [
                {"label": label, "label_ar": label_ar}
                for label, label_ar in self.objectives
            ],
            "sections": [
                {
                    "key": "relations",
                    "title": "Relations the course teaches" if language == "en" else "علاقات يعلّمها المقرر",
                    "lines": [
                        {"text": text, "text_ar": text_ar}
                        for text, text_ar in self.relation_lines
                    ],
                }
            ],
            "references": [
                {
                    "key": entry.key,
                    "title": entry.title,
                    "title_ar": _arabic(entry.title),
                    "definition": entry.definition,
                    "formulas": list(entry.formulas),
                    "procedures": list(entry.procedures),
                    "standards": list(entry.standards),
                }
                for entry in self.references
            ],
            "exercises": [exercise.public() for exercise in self.exercises],
        }


class LearningRuntime:
    """Turn the project's own curriculum into a lesson and an evaluated activity."""

    def __init__(
        self,
        *,
        root: Path | str | None = None,
        store: JsonStore | None = None,
        course_seed: tuple[CourseKnowledge, ...] | None = None,
        corpus_seed: tuple[CorpusEntry, ...] | None = None,
    ) -> None:
        self._root = Path(root) if root is not None else data_dir()
        self._store = store or JsonStore(self._root / STORE_FOLDER)
        self._courses = {course.key: course for course in (course_seed or courses())}
        self._corpus = tuple(corpus_seed if corpus_seed is not None else entries())
        self._corpus_by_concept: dict[str, list[CorpusEntry]] = {}
        for entry in self._corpus:
            for label, _aliases in entry.concepts:
                self._corpus_by_concept.setdefault(label, []).append(entry)

    # -- catalog and lesson ------------------------------------------------
    def catalog(self) -> dict[str, Any]:
        """Every authored program, course, and lesson, with real counts."""
        programs: dict[str, list[dict[str, Any]]] = {}
        course_rows: list[dict[str, Any]] = []
        total_exercises = 0
        for course in self._courses.values():
            exercises = self._exercises_for(course)
            total_exercises += len(exercises)
            row = {
                "key": course.key,
                "title": course.label,
                "title_ar": _arabic(course.label),
                "category": course.category,
                "category_ar": _category_arabic(course.category),
                "concept_count": len(course.concepts),
                "relation_count": len(course.relations),
                "lesson_count": 1,
                "exercise_count": len(exercises),
            }
            course_rows.append(row)
            programs.setdefault(course.category, []).append(row)
        program_rows = [
            {
                "key": category,
                "title": category,
                "title_ar": _category_arabic(category),
                "course_count": len(items),
                "lesson_count": len(items),
            }
            for category, items in programs.items()
        ]
        return {
            "programs": program_rows,
            "courses": course_rows,
            "summary": {
                "programs": len(program_rows),
                "courses": len(course_rows),
                "lessons": len(course_rows),
                "exercises": total_exercises,
            },
        }

    def lesson(self, course_key: str, *, language: str = "en") -> dict[str, Any]:
        """One course's objectives, relation content, references, and exercises."""
        course = self._course(course_key)
        lesson = self._lesson_for(course)
        return lesson.public(language="ar" if language == "ar" else "en")

    # -- sessions ----------------------------------------------------------
    def start(self, course_key: str, *, language: str = "en") -> dict[str, Any]:
        """Start a durable activity from the course's own exercises."""
        course = self._course(course_key)
        exercises = self._exercises_for(course)
        if not exercises:
            raise LearningRuntimeError(
                "NO_EXERCISES",
                f"The course {course.label!r} has no authored relation to practise.",
                status=409,
            )
        session = LearningSession(
            session_id=f"LS-{uuid4().hex[:12]}",
            course_key=course.key,
            course_title=course.label,
            exercises=exercises,
        )
        self._save(session)
        return session.public()

    def resume(self, session_id: str) -> dict[str, Any]:
        return self._load(session_id).public()

    def answer(
        self,
        session_id: str,
        exercise_id: str,
        option_id: str,
    ) -> dict[str, Any]:
        session = self._load(session_id)
        exercise = session.current_exercise()
        if exercise is None or exercise.exercise_id != exercise_id:
            raise LearningRuntimeError(
                "EXERCISE_NOT_CURRENT",
                "That exercise is not the one this session is waiting for.",
                status=409,
            )
        selected = str(option_id or "").strip()
        if selected not in {key for key, _label in exercise.options}:
            raise LearningRuntimeError(
                "UNKNOWN_OPTION",
                "Choose one of the options the exercise provides.",
                status=400,
            )
        correct = selected == exercise.correct_option_id
        selected_label = next(
            (label for key, label in exercise.options if key == selected), selected
        )
        expected_label = next(
            (label for key, label in exercise.options if key == exercise.correct_option_id),
            exercise.target,
        )
        session.answers.append(
            {
                "exercise_id": exercise.exercise_id,
                "option_id": selected,
                "correct": correct,
                "answered_at": _now(),
            }
        )
        session.current += 1
        session.updated_at = _now()
        completed = session.current >= session.total
        if completed:
            session.status = STATUS_COMPLETED
        self._save(session)
        feedback = {
            "correct": correct,
            "selected": selected_label,
            "expected": expected_label,
            "explanation": exercise.explanation,
            "explanation_ar": exercise.explanation_ar,
            "citation": exercise.citation,
        }
        payload = session.public(feedback=feedback)
        payload["completed"] = completed
        return payload

    def progress(self) -> dict[str, Any]:
        """Every durable session, newest first, with its measured score."""
        sessions: list[LearningSession] = []
        for key in self._store.list_keys(STORE_NAMESPACE):
            try:
                value = self._store.load(STORE_NAMESPACE, key)
                if isinstance(value, dict):
                    sessions.append(LearningSession.from_primitive(value))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        sessions.sort(key=lambda item: item.updated_at, reverse=True)
        rows = [session.summary() for session in sessions[:MAX_SESSIONS]]
        completed = [row for row in rows if row["status"] == STATUS_COMPLETED]
        average = (
            round(sum(int(row["percent"]) for row in completed) / len(completed))
            if completed
            else 0
        )
        return {
            "sessions": rows,
            "summary": {
                "sessions": len(rows),
                "completed": len(completed),
                "average_percent": average,
            },
        }

    # -- internals ---------------------------------------------------------
    def _course(self, course_key: str) -> CourseKnowledge:
        course = self._courses.get(str(course_key or "").strip())
        if course is None:
            raise LearningRuntimeError(
                "UNKNOWN_COURSE",
                f"Unknown course {course_key!r}.",
                status=400,
            )
        return course

    def _lesson_for(self, course: CourseKnowledge) -> LearningLesson:
        objectives = tuple((_english(label), _arabic(label)) for label, _ in course.concepts)
        lines = tuple(
            (
                f"{_english(source)} {_relation_words(relation_type)} {_english(target)}.",
                f"{_arabic(source)} {relation_arabic(relation_type)} {_arabic(target)}.",
            )
            for source, target, relation_type, _confidence in course.relations
        )
        return LearningLesson(
            course=course,
            objectives=objectives,
            relation_lines=lines,
            references=self._course_references(course),
            exercises=self._exercises_for(course),
        )

    def _course_references(self, course: CourseKnowledge) -> tuple[CorpusEntry, ...]:
        references: list[CorpusEntry] = []
        seen: set[str] = set()
        for label, _aliases in course.concepts:
            for entry in self._corpus_by_concept.get(label, ()):
                if entry.key not in seen:
                    seen.add(entry.key)
                    references.append(entry)
        return tuple(references)

    def _exercises_for(self, course: CourseKnowledge) -> tuple[LearningExercise, ...]:
        labels = [_english(label) for label, _ in course.concepts]
        options_pool = list(dict.fromkeys(labels))
        exercises: list[LearningExercise] = []
        for index, (source, target, relation_type, _confidence) in enumerate(course.relations[:MAX_EXERCISES]):
            correct = _english(target)
            distractors = [label for label in options_pool if label != correct][: MAX_OPTIONS - 1]
            # A relation whose target is a shared concept may not appear in the
            # course's own concept list; still offer the course's labels as
            # distractors and make room for the real target.
            if len(distractors) < MAX_OPTIONS - 1:
                for entry in self._corpus:
                    for label, _ in entry.concepts:
                        candidate = _english(label)
                        if candidate != correct and candidate not in distractors:
                            distractors.append(candidate)
                        if len(distractors) >= MAX_OPTIONS - 1:
                            break
                    if len(distractors) >= MAX_OPTIONS - 1:
                        break
            options = [correct, *distractors[: MAX_OPTIONS - 1]]
            # A stable order keyed on the exercise, so the same course always
            # produces the same options while the correct one is not always first.
            pivot = index % len(options)
            ordered = options[pivot:] + options[:pivot]
            keyed = tuple(
                (chr(ord("a") + position), label)
                for position, label in enumerate(ordered)
            )
            correct_option_id = next(
                key for key, label in keyed if label == correct
            )
            citation = f"Curriculum: {course.label}"
            matching = self._references_for(source, target, course)
            if matching:
                citation = f"Petroleum corpus: {matching[0].title}"
            exercises.append(
                LearningExercise(
                    exercise_id=f"{course.key}:{index + 1}",
                    prompt=_question(source, relation_type, "en"),
                    options=keyed,
                    correct_option_id=correct_option_id,
                    relation_type=relation_type,
                    source=_english(source),
                    target=correct,
                    explanation=(
                        f"{course.label}: {_english(source)} "
                        f"{_relation_words(relation_type)} {correct}."
                    ),
                    explanation_ar=(
                        f"{_arabic(course.label)}: {_arabic(source)} "
                        f"{relation_arabic(relation_type)} {_arabic(target)}."
                    ),
                    citation=citation,
                )
            )
        return tuple(exercises)

    def _references_for(
        self, source: str, target: str, course: CourseKnowledge
    ) -> tuple[CorpusEntry, ...]:
        cursor = {source, target}
        matches: list[CorpusEntry] = []
        for entry in self._corpus:
            labels = {label for label, _ in entry.concepts}
            if labels & cursor:
                matches.append(entry)
        if matches:
            return tuple(matches)
        # Fall back to the course's own references, which the lesson already
        # shows; the citation remains honest either way.
        return self._course_references(course)

    def _save(self, session: LearningSession) -> None:
        self._store.save(STORE_NAMESPACE, session.session_id, session.to_primitive())

    def _load(self, session_id: str) -> LearningSession:
        key = str(session_id or "").strip()
        try:
            value = self._store.load(STORE_NAMESPACE, key) if key else None
        except (OSError, ValueError, TypeError):
            value = None
        if not isinstance(value, dict):
            raise LearningRuntimeError(
                "UNKNOWN_SESSION",
                "The learning session does not exist on this machine.",
                status=404,
            )
        return LearningSession.from_primitive(value)


class LearningRuntimeError(Exception):
    """One honest, user-facing failure from the learning runtime."""

    def __init__(self, code: str, message: str, *, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


__all__ = [
    "MAX_EXERCISES",
    "MAX_OPTIONS",
    "MAX_SESSIONS",
    "STATUS_ACTIVE",
    "STATUS_COMPLETED",
    "LearningExercise",
    "LearningLesson",
    "LearningRuntime",
    "LearningRuntimeError",
    "LearningSession",
]
