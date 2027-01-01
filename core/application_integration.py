"""Application-wide service integration and end-to-end workflow checks.

The project already has working services for conversation, characters, memory,
learning, models, studios, cognition, and the three interfaces. What was missing
was one place that answers, with evidence, *which of them are actually wired and
usable together* -- and that can execute a small set of real workflows without
starting a server, loading model weights, or touching a private store.

This module is deliberately a **composition**. It does not create a
second assistant, character registry, memory store, or studio engine; it calls
the existing services and reports what they returned. ``status()`` writes
nothing; ``verify()`` lets the existing context service create the main model's
own memory/learning stores under the configured root, and the Presentation check
writes only to a temporary folder removed when it finishes.

Honest by construction:

* a missing store is reported as ``unavailable`` or ``degraded`` with the real
  next step, never as a zero or a fabricated success;
* a private owner is reported as ``deferred`` under D-07 and is never opened;
* a workflow that cannot run is ``unavailable`` or ``blocked``, not "passed";
* the report carries counts and state, never a memory record, a token, a path
  to private data, or a model's private prompt.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from core.learning_isolation import MAIN_MODEL_OWNER, PRIVATE_OWNERS, is_private, owner_for
from core.paths import bundle_root, data_dir
from core.storage_registry import StoragePathError, StorageRegistry

STATUS_READY = "ready"
STATUS_DEGRADED = "degraded"
STATUS_UNAVAILABLE = "unavailable"
STATUS_BLOCKED = "blocked"
STATUS_DEFERRED = "deferred"

OPERATIONAL_STATES = frozenset({STATUS_READY, STATUS_DEGRADED, STATUS_DEFERRED})

#: The service keys a caller can rely on. The order is the order the report
#: draws, and it follows the application's own layers.
SERVICE_KEYS: tuple[str, ...] = (
    "python-core",
    "conversation",
    "characters",
    "memory",
    "learning",
    "models",
    "studios",
    "knowledge",
    "surfaces",
    "browser-bridge",
    "governance",
)

WORKFLOW_KEYS: tuple[str, ...] = (
    "characters.catalog",
    "conversation.context",
    "conversation.answer",
    "studio.docs",
    "studio.docs.answer",
    "studio.presentation",
    "studio.romance.model",
    "cognition.knowledge",
    "models.routing",
    "privacy.boundaries",
    "surfaces.independent",
)


@dataclass(frozen=True)
class ServiceStatus:
    """One existing application service, as it really is on this machine."""

    key: str
    title: str
    component: str
    status: str
    detail: str
    next_step: str = ""
    evidence: str = ""
    blocked_by: str = ""
    dependencies: tuple[str, ...] = ()

    @property
    def operational(self) -> bool:
        """True when the service can be used (ready, degraded, or deferred)."""
        return self.status in OPERATIONAL_STATES

    @property
    def ready(self) -> bool:
        return self.status == STATUS_READY

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "title": self.title,
            "component": self.component,
            "status": self.status,
            "detail": self.detail,
            "next_step": self.next_step,
            "evidence": self.evidence,
            "blocked_by": self.blocked_by,
            "dependencies": list(self.dependencies),
        }

    def describe(self) -> str:
        suffix = f" -> {self.next_step}" if self.next_step else ""
        return f"[{self.status}] {self.title}: {self.detail}{suffix}"


@dataclass(frozen=True)
class WorkflowResult:
    """One real application workflow, and the evidence it produced."""

    key: str
    title: str
    status: str
    detail: str
    evidence: str = ""
    data: Mapping[str, object] = field(default_factory=dict)
    blocked_by: str = ""

    @property
    def ok(self) -> bool:
        return self.status == STATUS_READY

    @property
    def operational(self) -> bool:
        return self.status in OPERATIONAL_STATES

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "title": self.title,
            "status": self.status,
            "detail": self.detail,
            "evidence": self.evidence,
            "data": dict(self.data),
            "blocked_by": self.blocked_by,
        }

    def describe(self) -> str:
        suffix = f" ({self.evidence})" if self.evidence else ""
        return f"[{self.status}] {self.title}: {self.detail}{suffix}"


@dataclass(frozen=True)
class IntegrationReport:
    """The state of the application's services and the workflows it ran."""

    services: tuple[ServiceStatus, ...]
    workflows: tuple[WorkflowResult, ...] = ()
    generated_at: str = ""

    @property
    def ok(self) -> bool:
        """True when every service and every workflow is operational.

        ``degraded`` is allowed: a missing optional model or an empty knowledge
        base is an honest limitation, not a broken integration. A workflow that
        is ``unavailable`` or ``blocked`` fails the report.
        """
        return bool(self.services) and all(
            service.operational for service in self.services
        ) and all(workflow.operational for workflow in self.workflows)

    @property
    def blocked(self) -> bool:
        items: tuple[ServiceStatus | WorkflowResult, ...] = (
            *self.services,
            *self.workflows,
        )
        return any(item.status == STATUS_BLOCKED for item in items)

    @property
    def ready_services(self) -> tuple[ServiceStatus, ...]:
        return tuple(service for service in self.services if service.ready)

    @property
    def unavailable_services(self) -> tuple[ServiceStatus, ...]:
        return tuple(service for service in self.services if not service.operational)

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "blocked": self.blocked,
            "generated_at": self.generated_at,
            "services": [service.as_dict() for service in self.services],
            "workflows": [workflow.as_dict() for workflow in self.workflows],
        }

    def describe(self) -> str:
        lines = [
            "Application integration",
            f"  generated: {self.generated_at or 'unknown'}",
            f"  overall: {'PASS' if self.ok else 'BLOCKED' if self.blocked else 'PARTIAL'}",
            "",
            "Services",
        ]
        lines.extend(f"  {service.describe()}" for service in self.services)
        if self.workflows:
            lines.append("")
            lines.append("Workflows")
            lines.extend(f"  {workflow.describe()}" for workflow in self.workflows)
        return "\n".join(lines)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _status(
    key: str,
    title: str,
    component: str,
    status: str,
    detail: str,
    *,
    next_step: str = "",
    evidence: str = "",
    blocked_by: str = "",
    dependencies: Iterable[str] = (),
) -> ServiceStatus:
    return ServiceStatus(
        key=key,
        title=title,
        component=component,
        status=status,
        detail=detail,
        next_step=next_step,
        evidence=evidence,
        blocked_by=blocked_by,
        dependencies=tuple(dependencies),
    )


def _workflow(
    key: str,
    title: str,
    status: str,
    detail: str,
    *,
    evidence: str = "",
    data: Mapping[str, object] | None = None,
    blocked_by: str = "",
) -> WorkflowResult:
    return WorkflowResult(
        key=key,
        title=title,
        status=status,
        detail=detail,
        evidence=evidence,
        data=dict(data or {}),
        blocked_by=blocked_by,
    )


class ApplicationIntegrationService:
    """Compose the existing services and prove the real workflows work.

    Every collaborator is injectable (``assistant``, ``character_registry``,
    ``context_service``, ``model_manager``, ``launcher``, ``docs_studio``,
    ``presentation``) so a test can drive the whole engine without a display, a
    server, model weights, or a user database. The defaults are the project's
    real services, built lazily.
    """

    def __init__(
        self,
        root: str | Path | None = None,
        *,
        project_root: str | Path | None = None,
        assistant: Any | None = None,
        character_registry: Any | None = None,
        context_service: Any | None = None,
        model_manager: Any | None = None,
        launcher: Any | None = None,
        docs_studio: Any | None = None,
        presentation: Any | None = None,
        ask: Callable[[str], Any] | None = None,
    ) -> None:
        self.root = Path(root) if root is not None else data_dir()
        self.project_root = (
            Path(project_root) if project_root is not None else bundle_root()
        )
        self._assistant = assistant
        self._assistant_loaded = assistant is not None
        self._character_registry = character_registry
        self._context_service = context_service
        self._model_manager = model_manager
        self._launcher = launcher
        self._docs_studio = docs_studio
        self._presentation = presentation
        self._ask = ask

    # ------------------------------------------------------------ collaborators

    @property
    def assistant(self) -> Any:
        """The project's grounded assistant (built once, no model weights)."""
        if not self._assistant_loaded:
            from storage.json_store import JsonStore

            from core.assistant import build_default_assistant
            from core.knowledge_carry import LearnedKnowledgeStore

            # Carry the learned relations of the *same* data folder the check is
            # reading, so a temporary root never borrows the real folder's graph.
            learned = LearnedKnowledgeStore(JsonStore(self.root / "learned-knowledge"))
            self._assistant = build_default_assistant(learned=learned)
            self._assistant_loaded = True
        return self._assistant

    @property
    def character_registry(self) -> Any:
        if self._character_registry is None:
            from core.character_registry import CharacterRegistry

            self._character_registry = CharacterRegistry(data_root=self.root)
        return self._character_registry

    @property
    def context_service(self) -> Any:
        if self._context_service is None:
            from core.conversation_context import ConversationContextService

            self._context_service = ConversationContextService.for_owner(
                MAIN_MODEL_OWNER, data_root=self.root
            )
        return self._context_service

    @property
    def model_manager(self) -> Any:
        if self._model_manager is None:
            from core.model_manager import model_manager

            # The project's own trained checkpoint is registered by the default
            # manager. Passing the same data folder explicitly is a *different*
            # constructor path in the manager, so it would otherwise miss that
            # registration and report "no ready model" for a machine that has one.
            self._model_manager = (
                model_manager() if self.root == data_dir() else model_manager(self.root)
            )
        return self._model_manager

    @property
    def launcher(self) -> Any:
        if self._launcher is None:
            from core.application_launcher import UnifiedLauncher

            self._launcher = UnifiedLauncher(self.project_root)
        return self._launcher

    @property
    def docs_studio(self) -> Any:
        if self._docs_studio is None:
            from gui.docs_studio import DocsStudioService

            self._docs_studio = DocsStudioService(root=self.root)
        return self._docs_studio

    @property
    def presentation(self) -> Any:
        if self._presentation is None:
            from gui.presentation import PresentationService

            self._presentation = PresentationService(root=self.root)
        return self._presentation

    # ------------------------------------------------------------ service checks

    def service_statuses(self) -> tuple[ServiceStatus, ...]:
        """Read every service's real state, in the application's own order."""
        checks = {
            "python-core": self._check_python_core,
            "conversation": self._check_conversation,
            "characters": self._check_characters,
            "memory": self._check_memory,
            "learning": self._check_learning,
            "models": self._check_models,
            "studios": self._check_studios,
            "knowledge": self._check_knowledge,
            "surfaces": self._check_surfaces,
            "browser-bridge": self._check_browser_bridge,
            "governance": self._check_governance,
        }
        rows: list[ServiceStatus] = []
        for key in SERVICE_KEYS:
            try:
                rows.append(checks[key]())
            except Exception as error:  # a probe must report, never crash the page
                rows.append(
                    _status(
                        key,
                        key.replace("-", " ").title(),
                        "application",
                        STATUS_UNAVAILABLE,
                        f"The check could not run: {type(error).__name__}",
                        next_step="Inspect the service's own error and retry.",
                    )
                )
        return tuple(rows)

    def status(self) -> IntegrationReport:
        """The service checks only (no workflow writes anything)."""
        return IntegrationReport(self.service_statuses(), (), _now())

    def verify(self) -> IntegrationReport:
        """Run every real workflow and return the complete evidence report."""
        return IntegrationReport(self.service_statuses(), self.workflows(), _now())

    # ------------------------------------------------------------ workflows

    def _workflow_runners(self) -> dict[str, Callable[[], WorkflowResult]]:
        """The one workflow table, so the batch and single-key paths cannot drift."""
        return {
            "characters.catalog": self._workflow_character_catalog,
            "conversation.context": self._workflow_conversation_context,
            "conversation.answer": self._workflow_conversation_answer,
            "studio.docs": self._workflow_docs_studio,
            "studio.docs.answer": self._workflow_docs_answer,
            "studio.presentation": self._workflow_presentation,
            "studio.romance.model": self._workflow_romance_model,
            "cognition.knowledge": self._workflow_cognition_knowledge,
            "models.routing": self._workflow_model_routing,
            "privacy.boundaries": self._workflow_privacy,
            "surfaces.independent": self._workflow_surfaces,
        }

    def workflows(self) -> tuple[WorkflowResult, ...]:
        """Run the real application workflows, each independently."""
        runners = self._workflow_runners()
        results: list[WorkflowResult] = []
        for key in WORKFLOW_KEYS:
            try:
                results.append(runners[key]())
            except Exception as error:
                results.append(
                    _workflow(
                        key,
                        key.replace(".", " ").title(),
                        STATUS_UNAVAILABLE,
                        f"The workflow raised {type(error).__name__}.",
                    )
                )
        return tuple(results)

    def run_workflow(self, key: str) -> WorkflowResult:
        """Run one workflow by key; an unknown key is a ``KeyError``."""
        return self._workflow_runners()[key]()

    # ------------------------------------------------------------ checks

    def _check_python_core(self) -> ServiceStatus:
        from core.version import __version__

        return _status(
            "python-core",
            "Python core",
            "core",
            STATUS_READY,
            f"The project's core imports and reports version {__version__}.",
            evidence=f"core.version.__version__ = {__version__}",
        )

    def _check_conversation(self) -> ServiceStatus:
        description = getattr(self.assistant, "describe", lambda: "")()
        if not description:
            return _status(
                "conversation",
                "Conversation and grounded answers",
                "ai",
                STATUS_DEGRADED,
                "The assistant is present but does not describe itself.",
                next_step="Open the chat window and inspect the session status.",
            )
        return _status(
            "conversation",
            "Conversation and grounded answers",
            "ai",
            STATUS_READY,
            description,
            evidence="the assistant's own describe()",
        )

    def _check_characters(self) -> ServiceStatus:
        keys = tuple(self.character_registry.keys())
        if not keys:
            return _status(
                "characters",
                "Character system",
                "characters",
                STATUS_UNAVAILABLE,
                "The character registry returned no owner.",
                next_step="Run the Characters window or `python -m cli characters list`.",
            )
        private = tuple(key for key in keys if is_private(key))
        return _status(
            "characters",
            "Character system",
            "characters",
            STATUS_READY,
            f"{len(keys)} owner(s): {len(keys) - len(private)} shareable and "
            f"{len(private)} private.",
            evidence="core.character_registry.CharacterRegistry.keys()",
        )

    def _check_memory(self) -> ServiceStatus:
        path = self._memory_path()
        if path is not None and path.is_file():
            return _status(
                "memory",
                "Long-term memory",
                "memory",
                STATUS_READY,
                "The main model's memory database is present.",
                evidence="StorageRegistry.memory_path(MAIN_MODEL_OWNER)",
            )
        return _status(
            "memory",
            "Long-term memory",
            "memory",
            STATUS_DEGRADED,
            "No durable memory database yet; the conversation still answers without it.",
            next_step="Start a conversation with memory enabled, or open the Memory page.",
        )

    def _check_learning(self) -> ServiceStatus:
        path = self._learning_path()
        if path is not None and path.is_file():
            return _status(
                "learning",
                "Learning coordinator",
                "learning",
                STATUS_READY,
                "The main model's learning store is present.",
                evidence="StorageRegistry.learning_path(MAIN_MODEL_OWNER)",
            )
        return _status(
            "learning",
            "Learning coordinator",
            "learning",
            STATUS_DEGRADED,
            "No durable learning store yet; explicit learning can create one.",
            next_step="Use `python -m cli learning status` or the Learning page.",
        )

    def _check_models(self) -> ServiceStatus:
        from core.language_models import all_language_models

        pairs = all_language_models()
        models = {model.key: model for _mouth, model in pairs}
        ready = tuple(model for model in models.values() if model.available)
        if ready:
            return _status(
                "models",
                "Model catalog and routing",
                "models",
                STATUS_READY,
                f"{len(ready)} of {len(models)} distinct catalog models are present on disk.",
                evidence="core.language_models.all_language_models()",
            )
        return _status(
            "models",
            "Model catalog and routing",
            "models",
            STATUS_DEGRADED,
            f"The catalog knows {len(models)} model(s), but none is present on disk.",
            next_step="Open the Model Manager, or run `python -m cli models list`.",
        )

    def _check_studios(self) -> ServiceStatus:
        from core.optional_deps import status

        features = ("docs", "pptx", "presentation", "coder", "training")
        rows: list[str] = []
        available = 0
        for key in features:
            try:
                feature_status = status(key)
            except Exception:
                rows.append(f"{key}: unknown")
                continue
            if feature_status.available:
                available += 1
            rows.append(f"{key}: {'available' if feature_status.available else 'missing'}")
        state = STATUS_READY if available else STATUS_DEGRADED
        return _status(
            "studios",
            "Studios",
            "studios",
            state,
            f"{available} of {len(features)} studio runtimes are ready.",
            next_step="" if available else "Install a studio runtime: `python -m cli deps`.",
            evidence=", ".join(rows),
        )

    def _check_knowledge(self) -> ServiceStatus:
        from core.knowledge_index import KnowledgeTextIndex

        root = self.root / "knowledge_base"
        index = KnowledgeTextIndex(root)
        if index.exists():
            return _status(
                "knowledge",
                "Knowledge base",
                "knowledge",
                STATUS_READY,
                "The bulk knowledge base and its fast index are present.",
                evidence=f"knowledge_base/{index.path.name}",
            )
        if root.exists() and any(root.iterdir()):
            return _status(
                "knowledge",
                "Knowledge base",
                "knowledge",
                STATUS_DEGRADED,
                "The bulk knowledge base is present but has no fast index.",
                next_step="Build the index with `python -m cli knowledge build-index`.",
            )
        return _status(
            "knowledge",
            "Knowledge base",
            "knowledge",
            STATUS_DEGRADED,
            "No bulk knowledge base is present; the seeded corpus still answers.",
            next_step="Build it with `python -m cli knowledge build` when needed.",
        )

    def _check_surfaces(self) -> ServiceStatus:
        report = self.launcher.statuses()
        available = tuple(status for status in report.statuses if status.available)
        ready = tuple(status for status in report.statuses if status.ready)
        state = STATUS_READY if len(available) == len(report.statuses) else STATUS_DEGRADED
        return _status(
            "surfaces",
            "Three independent interfaces",
            "interfaces",
            state,
            f"{len(available)} of {len(report.statuses)} interfaces can start here; "
            f"{len(ready)} report readiness evidence.",
            next_step="" if available else "Run `python -m cli launcher status`.",
            evidence=", ".join(f"{item.key}={item.state}" for item in report.statuses),
        )

    def _check_browser_bridge(self) -> ServiceStatus:
        from api.desktop_routes import BRIDGE_ROUTES, EXCLUDED_ROUTES

        if len(BRIDGE_ROUTES) != 12:
            return _status(
                "browser-bridge",
                "React Web Browser Bridge",
                "interfaces",
                STATUS_BLOCKED,
                f"The bridge exposes {len(BRIDGE_ROUTES)} route(s), not the approved 12.",
                next_step="Restore the closed route table before shipping.",
                blocked_by="contract",
            )
        return _status(
            "browser-bridge",
            "React Web Browser Bridge",
            "interfaces",
            STATUS_READY,
            f"{len(BRIDGE_ROUTES)} approved same-origin read routes; "
            f"{len(EXCLUDED_ROUTES)} excluded route(s) remain unreachable.",
            evidence="api.desktop_routes.BRIDGE_ROUTES",
        )

    def _check_governance(self) -> ServiceStatus:
        return _status(
            "governance",
            "D-07 owner authorization",
            "governance",
            STATUS_DEFERRED,
            "D-07 remains DESIGN PROPOSED — ACCEPTANCE PENDING; owner-scoped "
            "writes and private memory stay deferred.",
            next_step="The owner decides D-07 separately; this build does not bypass it.",
            blocked_by="D-07",
        )

    # ------------------------------------------------------------ workflows

    def _workflow_character_catalog(self) -> WorkflowResult:
        keys = tuple(self.character_registry.keys())
        if not keys:
            return _workflow(
                "characters.catalog",
                "Character discovery",
                STATUS_UNAVAILABLE,
                "No character owner was discovered.",
            )
        names: list[str] = []
        for key in keys:
            config = self.character_registry.load(key)
            names.append(config.general.name)
        return _workflow(
            "characters.catalog",
            "Character discovery",
            STATUS_READY,
            f"Discovered {len(keys)} owners and read each one's public name.",
            evidence=", ".join(names[:8]),
            data={"keys": list(keys), "count": len(keys)},
        )

    def _workflow_conversation_context(self) -> WorkflowResult:
        context = self.context_service.build("porosity and permeability")
        if context.memory_available or context.learning_available:
            status = STATUS_READY
            detail = (
                f"Built a context with {len(context.memory_items)} memory item(s) "
                f"and {len(context.learning_items)} learning item(s)."
            )
        else:
            status = STATUS_DEGRADED
            detail = "The context service is wired, but both sources are empty."
        return _workflow(
            "conversation.context",
            "Memory and learning context",
            status,
            detail,
            evidence=context.describe(),
            data={
                "memory_available": context.memory_available,
                "learning_available": context.learning_available,
                "memory_items": len(context.memory_items),
                "learning_items": len(context.learning_items),
                "deferred": list(context.deferred),
            },
        )

    def _workflow_conversation_answer(self) -> WorkflowResult:
        answer = (self._ask or self.assistant.ask)("What is porosity?")
        if isinstance(answer, str):
            text = answer
            citations: tuple[str, ...] = ()
        else:
            text = str(getattr(answer, "text", "") or "")
            citations = tuple(getattr(answer, "citations", ()) or ())
        if not text.strip():
            return _workflow(
                "conversation.answer",
                "Grounded answer",
                STATUS_UNAVAILABLE,
                "The answer path returned no text.",
            )
        return _workflow(
            "conversation.answer",
            "Grounded answer",
            STATUS_READY if citations else STATUS_DEGRADED,
            f"Answered with {len(citations)} citation(s).",
            evidence=text.strip().splitlines()[0][:160],
            data={
                "characters": len(text),
                "citations": len(citations),
                "confidence": float(getattr(answer, "confidence", 0.0) or 0.0),
            },
        )

    def _grounded_text(self, question: str) -> str:
        """Normalise an assistant answer into text with its sources.

        The injected ``ask`` may return a string or the project's own answer
        object; either way the grounded path gets the same readable text, and
        the citations are carried rather than dropped.
        """
        answer = (self._ask or self.assistant.ask)(question)
        if isinstance(answer, str):
            return answer
        text = str(getattr(answer, "text", "") or "")
        citations = tuple(getattr(answer, "citations", ()) or ())
        if citations:
            text += "\n\nSources:\n" + "\n".join(f"  - {item}" for item in citations)
        return text

    def _workflow_docs_studio(self) -> WorkflowResult:
        path = self._document_for_studio()
        if path is None:
            return _workflow(
                "studio.docs",
                "Doc's Studio document reader",
                STATUS_UNAVAILABLE,
                "No readable text file was found for the studio check.",
            )
        opened = self.docs_studio.open_document(path)
        text = self.docs_studio.document_text(opened.key)
        if not text.strip():
            return _workflow(
                "studio.docs",
                "Doc's Studio document reader",
                STATUS_DEGRADED,
                "The document opened but contained no readable text.",
            )
        return _workflow(
            "studio.docs",
            "Doc's Studio document reader",
            STATUS_READY,
            f"Opened {path.name} and read {len(text)} character(s).",
            evidence=f"{path.name}: {len(text)} characters",
            data={"file": path.name, "characters": len(text)},
        )

    def _workflow_presentation(self) -> WorkflowResult:
        """Build, approve, and export a real deck in an isolated temporary store."""
        with TemporaryDirectory(prefix="fayd-integration-") as folder:
            from gui.presentation import PresentationService

            service = PresentationService(root=folder)
            schedule = (
                "Day 1 — Porosity\n- Definition and measurement\n"
                "Day 2 — Permeability\n- Darcy's law and measurement"
            )
            build = service.build_from_schedule(
                "Integration deck",
                schedule,
                text=(
                    "Porosity is the fraction of bulk volume that is void. "
                    "Permeability is the rock's ability to transmit a fluid, "
                    "described by Darcy's law."
                ),
            )
            service.approve_slides(build.project_id)
            service.approve_content(build.project_id)
            exported = service.export(
                build.project_id, path=Path(folder) / "integration-deck.pptx"
            )
            written = bool(exported.ok and exported.path and Path(exported.path).is_file())
        return _workflow(
            "studio.presentation",
            "Presentation Studio build and export",
            STATUS_READY if written else STATUS_DEGRADED,
            (
                f"Drafted {build.drafted} slide(s) from {build.topic_count} schedule "
                f"topic(s), approved them, and exported a {exported.engine or 'deck'} "
                f"file ({exported.slide_count} slide(s))."
            ),
            evidence=f"{exported.filename or 'deck'} · {exported.size_bytes} bytes",
            data={
                "project_id": build.project_id,
                "drafted": build.drafted,
                "topics": build.topic_count,
                "slides": exported.slide_count,
                "engine": exported.engine,
                "written": written,
            },
        )

    def _workflow_docs_answer(self) -> WorkflowResult:
        """Ask the grounded assistant a question and keep its citations."""
        path = self._document_for_studio()
        if path is None:
            return _workflow(
                "studio.docs.answer",
                "Doc's Studio grounded answer",
                STATUS_UNAVAILABLE,
                "No readable text file was found for the studio check.",
            )
        opened = self.docs_studio.open_document(path)
        self.docs_studio.set_ask(self._grounded_text)
        answer = self.docs_studio.ask_grounded(opened.key, "What is porosity?")
        if not answer.ok or not answer.text.strip():
            return _workflow(
                "studio.docs.answer",
                "Doc's Studio grounded answer",
                STATUS_DEGRADED,
                answer.message or "The grounded assistant returned no text.",
            )
        cited = "Sources:" in answer.text or "[" in answer.text
        return _workflow(
            "studio.docs.answer",
            "Doc's Studio grounded answer",
            STATUS_READY if cited else STATUS_DEGRADED,
            f"Answered with {len(answer.text)} character(s){' and citations' if cited else ''}.",
            evidence=answer.text.splitlines()[0][:160],
            data={
                "file": path.name,
                "characters": len(answer.text),
                "cited": cited,
                "header": answer.header,
            },
        )

    def _workflow_romance_model(self) -> WorkflowResult:
        """Create a companion in an isolated store and read its model's live state."""
        with TemporaryDirectory(prefix="fayd-integration-romance-") as folder:
            from gui.romance import RomanceStudioService

            from core.romance.routing import CompanionModelRouter

            router = CompanionModelRouter(self.model_manager)
            service = RomanceStudioService(root=folder, router=router)
            service.create_character("Integration check", fictional_age=30)
            health = service.model_health()
        if health is None:
            return _workflow(
                "studio.romance.model",
                "Romance Studio model readiness",
                STATUS_UNAVAILABLE,
                "The model subsystem is not available on this build.",
            )
        return _workflow(
            "studio.romance.model",
            "Romance Studio model readiness",
            STATUS_READY if health.ready else STATUS_DEGRADED,
            health.describe(),
            evidence=health.key or "no model installed",
            data={
                "key": health.key,
                "ready": health.ready,
                "loaded": health.loaded,
                "runtime": health.runtime,
                "detail": health.detail,
            },
        )

    def _workflow_cognition_knowledge(self) -> WorkflowResult:
        """Search the graph, read a concept, and walk a causal chain."""
        with TemporaryDirectory(prefix="fayd-integration-cognition-") as folder:
            from gui.cognition import CognitiveService

            service = CognitiveService(data_root=Path(folder))
            rows = service.concepts("porosity", limit=3)
            detail = service.concept(rows[0].label) if rows else None
            causal = service.causal("waterflood", "production", max_depth=3)
        if not rows:
            return _workflow(
                "cognition.knowledge",
                "Cognition knowledge surface",
                STATUS_UNAVAILABLE,
                "The concept search returned nothing for porosity.",
            )
        return _workflow(
            "cognition.knowledge",
            "Cognition knowledge surface",
            STATUS_READY if detail is not None and detail.ok else STATUS_DEGRADED,
            (
                f"Found {len(rows)} concept(s); read {rows[0].label} with "
                f"{rows[0].relation_count} relation(s); "
                f"{'walked a causal chain' if causal.ok else 'reported no causal chain'}."
            ),
            evidence=detail.title if detail is not None else rows[0].describe(),
            data={
                "concepts": len(rows),
                "first": rows[0].to_primitive(),
                "causal": bool(causal.ok),
            },
        )

    def _workflow_model_routing(self) -> WorkflowResult:
        selected = self.model_manager.select_for_task("chat")
        if selected is None:
            return _workflow(
                "models.routing",
                "Model routing",
                STATUS_DEGRADED,
                "No ready model can answer the chat task on this machine.",
                evidence="core.model_manager.ModelManager.select_for_task('chat')",
            )
        title = getattr(selected.record, "display_name", "") or selected.model_id
        return _workflow(
            "models.routing",
            "Model routing",
            STATUS_READY,
            f"Selected {title} for the chat task.",
            evidence=selected.status_line,
            data={"model": selected.model_id, "engine": selected.record.engine},
        )

    def _workflow_privacy(self) -> WorkflowResult:
        from core.knowledge_sharing import KnowledgeSharing

        sharing = KnowledgeSharing(data_root=self.root)
        private = tuple(sorted(PRIVATE_OWNERS))
        refused = [key for key in private if not sharing.can_read(key)]
        deferred = tuple(
            owner for owner in private if owner_for(owner) in PRIVATE_OWNERS
        )
        if len(refused) != len(private):
            return _workflow(
                "privacy.boundaries",
                "Privacy boundaries",
                STATUS_BLOCKED,
                "A private owner was readable through the sharing policy.",
                blocked_by="isolation",
            )
        return _workflow(
            "privacy.boundaries",
            "Privacy boundaries",
            STATUS_READY,
            f"{len(private)} private owner(s) are refused before any store is opened.",
            evidence="KnowledgeSharing.can_read() is false for every private owner",
            data={"private_owners": list(deferred), "refused": refused},
        )

    def _workflow_surfaces(self) -> WorkflowResult:
        report = self.launcher.statuses()
        keys = tuple(status.key for status in report.statuses)
        if len(keys) != 3:
            return _workflow(
                "surfaces.independent",
                "Independent surfaces",
                STATUS_BLOCKED,
                f"The launcher reported {len(keys)} surface(s), not three.",
                blocked_by="launcher",
            )
        return _workflow(
            "surfaces.independent",
            "Independent surfaces",
            STATUS_READY,
            "The launcher reports Tkinter, React Web, and React Desktop independently.",
            evidence=", ".join(f"{item.key}={item.state}" for item in report.statuses),
            data={"surfaces": list(keys)},
        )

    # ------------------------------------------------------------ helpers

    def _memory_path(self) -> Path | None:
        try:
            registry = StorageRegistry(data_root=self.root)
            return registry.memory_path(MAIN_MODEL_OWNER)
        except (StoragePathError, OSError, ValueError, KeyError):
            return None

    def _learning_path(self) -> Path | None:
        try:
            registry = StorageRegistry(data_root=self.root)
            return registry.learning_path(MAIN_MODEL_OWNER)
        except (StoragePathError, OSError, ValueError, KeyError):
            return None

    def _document_for_studio(self) -> Path | None:
        for candidate in (
            self.project_root / "README.md",
            self.project_root / "core" / "version.py",
            self.project_root / "requirements.txt",
        ):
            if candidate.is_file():
                return candidate
        return None


__all__ = [
    "OPERATIONAL_STATES",
    "SERVICE_KEYS",
    "STATUS_BLOCKED",
    "STATUS_DEFERRED",
    "STATUS_DEGRADED",
    "STATUS_READY",
    "STATUS_UNAVAILABLE",
    "WORKFLOW_KEYS",
    "ApplicationIntegrationService",
    "IntegrationReport",
    "ServiceStatus",
    "WorkflowResult",
]
