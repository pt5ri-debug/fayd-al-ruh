"""Integration tests for conversation + authorized memory + learning context.

These tests exercise the real services: a real :class:`MemorySession` over an
isolated temporary data root, a real :class:`LearningCoordinator` over the same
owner, and the real :class:`JarvisMode` loop with a recording assistant. They
pin the properties the task requires: an empty source differs from an
unavailable one, a failure in one source never breaks the conversation, a
private owner is deferred rather than opened, writes are explicit and
idempotent, and the context actually reaches the model request.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from core.assistant import AssistantAnswer, GroundedAssistant
from core.command_router import NaturalLanguageRouter
from core.conversation import Conversation
from core.conversation_context import (
    DEFERRED_PRIVATE_MEMORY,
    SYSTEM_SHARED_OWNER,
    ConversationContextService,
)
from core.experience_learning import ExperienceRecord
from core.jarvis import JarvisMode
from core.learning_coordinator import LearningCoordinator
from core.learning_isolation import LearningAccessError
from core.memory_api import open_session
from core.model_interface import ModelResponse
from core.rag import RetrievedPassage
from core.tools import build_sandbox


def _session(tmp_path: Path, actor: str = "fayd_al_ruh"):
    return open_session(actor, data_root=tmp_path)


def _coordinator(tmp_path: Path, session):
    return LearningCoordinator(
        session.actor,
        memory=session.memory,
        session=session,
        data_root=tmp_path,
    )


def _remember(session, text: str = "Porosity is the void fraction of a rock."):
    return session.remember(
        text,
        kind="semantic",
        summary=text[:50],
        source="document",
        source_reference="doc:porosity",
        confidence=0.8,
        entities=("porosity",),
    )


def _experience(goal: str, outcome: str = "core analysis") -> ExperienceRecord:
    return ExperienceRecord(
        goal=goal,
        outcome=outcome,
        success=True,
        approach="measure the core and cross-check the log",
        importance=0.8,
        confidence=0.8,
        scope="petrophysics",
    )


def test_context_builds_authorized_memory_and_learning_blocks(tmp_path) -> None:
    session = _session(tmp_path)
    record = _remember(session)
    coordinator = _coordinator(tmp_path, session)
    coordinator.learn_experience(_experience("measure porosity"))

    service = ConversationContextService(
        actor="fayd_al_ruh",
        memory_session=session,
        learning_coordinator=coordinator,
    )
    before = session.count()
    context = service.build("porosity")

    assert context.memory_available is True
    assert context.memory_empty is False
    assert context.learning_available is True
    assert context.memory_owners[0] == "fayd_al_ruh"
    assert any(item.record_id == record.record_id for item in context.memory_items)
    assert any("measure porosity" in item.text for item in context.learning_items)
    block = context.prompt_block()
    assert "Authorized memory" in block
    assert "Learning context" in block
    assert "porosity" in block.lower()
    # A build is a read: no new memory record is written.
    assert session.count() == before


def test_empty_memory_is_distinct_from_unavailable_memory(tmp_path) -> None:
    session = _session(tmp_path)
    empty = ConversationContextService(actor="fayd_al_ruh", memory_session=session).build(
        "porosity"
    )
    assert empty.memory_available is True
    assert empty.memory_empty is True
    assert empty.memory_error == ""

    unavailable = ConversationContextService(actor="fayd_al_ruh").build("porosity")
    assert unavailable.memory_available is False
    assert unavailable.memory_empty is False
    assert "no authorized memory session" in unavailable.memory_error


def test_learning_unavailable_does_not_block_memory_or_conversation(tmp_path) -> None:
    session = _session(tmp_path)
    _remember(session)
    service = ConversationContextService(
        actor="fayd_al_ruh",
        memory_session=session,
        learning_coordinator=None,
    )
    context = service.build("porosity")
    assert context.memory_available is True
    assert context.learning_available is False
    assert "no learning coordinator" in context.learning_error
    assert "Authorized memory" in context.prompt_block()
    assert "Learning context" not in context.prompt_block()


def test_both_sources_unavailable_are_reported_separately() -> None:
    context = ConversationContextService(actor="fayd_al_ruh").build("porosity")
    assert context.memory_available is False
    assert context.learning_available is False
    assert "memory" in context.memory_error
    assert "learning" in context.learning_error
    assert context.prompt_block() == ""
    assert "memory unavailable" in context.describe()
    assert "learning unavailable" in context.describe()


def test_natasha_is_deferred_and_never_opened(tmp_path) -> None:
    session = _session(tmp_path)
    service = ConversationContextService(actor="fayd_al_ruh", memory_session=session)
    context = service.build("private memory")

    assert DEFERRED_PRIVATE_MEMORY in context.deferred
    assert "natasha" not in {item.owner for item in context.memory_items}
    assert "natasha" not in session.readable_owners()


def test_explicit_memory_write_is_idempotent_and_not_automatic(tmp_path) -> None:
    session = _session(tmp_path)
    service = ConversationContextService(actor="fayd_al_ruh", memory_session=session)

    service.build("porosity")
    assert session.count() == 0  # a turn never writes automatically

    first = service.remember_explicit("The field is in the north.", kind="semantic")
    second = service.remember_explicit("The field is in the north.", kind="semantic")
    assert first.ok is True
    assert first.changed is True
    assert second.ok is True
    assert second.changed is False
    assert session.count() == 1


def test_explicit_feedback_reports_learning_success_and_failure(tmp_path) -> None:
    session = _session(tmp_path)
    coordinator = _coordinator(tmp_path, session)
    service = ConversationContextService(
        actor="fayd_al_ruh",
        memory_session=session,
        learning_coordinator=coordinator,
    )

    recorded = service.record_feedback(
        question="What is porosity?",
        answer="Porosity is the void fraction.",
        confirmed=True,
    )
    assert recorded.ok is True
    assert recorded.changed is True
    assert recorded.record_id

    repeated = service.record_feedback(
        question="What is porosity?",
        answer="Porosity is the void fraction.",
        confirmed=True,
    )
    assert repeated.ok is True
    assert repeated.changed is False

    unavailable = ConversationContextService(
        actor="fayd_al_ruh",
        memory_session=session,
    ).record_feedback(
        question="What is porosity?",
        answer="Porosity is the void fraction.",
        confirmed=True,
    )
    assert unavailable.ok is False
    assert "no learning coordinator" in unavailable.error


def test_a_failed_memory_read_is_reported_without_content(tmp_path) -> None:
    class _BrokenSession:
        actor = "fayd_al_ruh"

        def readable_owners(self):
            return ("fayd_al_ruh",)

        def recall(self, *args, **kwargs):
            raise OSError("/private/path/memory.sqlite3 is unreadable")

    context = ConversationContextService(
        actor="fayd_al_ruh",
        memory_session=_BrokenSession(),  # type: ignore[arg-type]
    ).build("porosity")
    assert context.memory_available is False
    assert "OSError" in context.memory_error
    assert "private/path" not in context.memory_error


def test_system_shared_is_read_only_and_not_an_owner(tmp_path) -> None:
    session = _session(tmp_path)
    service = ConversationContextService(actor="fayd_al_ruh", memory_session=session)
    context = service.build("porosity")
    assert context.system_shared_read_only is True
    assert SYSTEM_SHARED_OWNER not in session.readable_owners()
    with pytest.raises(LearningAccessError):
        session.remember("not allowed", owner=SYSTEM_SHARED_OWNER)


class _RecordingAssistant:
    """A mouth that accepts an explicit context block and records it."""

    def __init__(self) -> None:
        self.contexts: list[str] = []
        self.questions: list[str] = []

    def describe(self) -> str:
        return "recording assistant"

    def ask(self, question: str, *, conversation: Conversation, context: str = "", **kwargs):
        self.questions.append(question)
        self.contexts.append(context)
        conversation.add_user(question)
        conversation.add_assistant("recorded")
        return AssistantAnswer(
            text="recorded",
            citations=(),
            passages=(),
            confidence=0.0,
            used_model=True,
            conversation_id=conversation.id,
        )


class _ContextTurnAssistant(_RecordingAssistant):
    """A mouth without a ``context`` parameter that reads a CONTEXT turn."""

    def ask(self, question: str, *, conversation: Conversation, **kwargs):
        self.questions.append(question)
        self.contexts.append(conversation.render_context())
        conversation.add_user(question)
        conversation.add_assistant("recorded")
        return AssistantAnswer(
            text="recorded",
            citations=(),
            passages=(),
            confidence=0.0,
            used_model=True,
            conversation_id=conversation.id,
        )


def _mode(assistant, context_service) -> JarvisMode:
    sandbox = build_sandbox(Path("/tmp") / "fayd-context-sandbox", read_only=True)
    return JarvisMode(
        assistant,
        router=NaturalLanguageRouter(sandbox),
        memory=None,
        context_service=context_service,
    )


def test_jarvis_carries_context_to_an_assistant_that_accepts_it(tmp_path) -> None:
    session = _session(tmp_path)
    _remember(session)
    assistant = _RecordingAssistant()
    mode = _mode(
        assistant,
        ConversationContextService(actor="fayd_al_ruh", memory_session=session),
    )

    turn = mode.handle("porosity", speak=False)
    assert turn.routed == "answer"
    assert assistant.contexts and "Authorized memory" in assistant.contexts[0]
    assert turn.memory_context
    assert "Authorized memory" not in mode.conversation.render()


def test_jarvis_carries_context_as_a_temporary_turn_for_other_mouths(tmp_path) -> None:
    session = _session(tmp_path)
    _remember(session)
    assistant = _ContextTurnAssistant()
    mode = _mode(
        assistant,
        ConversationContextService(actor="fayd_al_ruh", memory_session=session),
    )

    mode.handle("porosity", speak=False)
    assert assistant.contexts and "Authorized memory" in assistant.contexts[0]
    assert mode.conversation.context_messages() == ()


def test_jarvis_keeps_answering_when_the_context_source_is_unavailable(tmp_path) -> None:
    assistant = _RecordingAssistant()
    mode = _mode(assistant, ConversationContextService(actor="fayd_al_ruh"))
    turn = mode.handle("porosity", speak=False)
    assert turn.routed == "answer"
    assert assistant.contexts == [""]
    assert "memory unavailable" in turn.context_status


def test_for_owner_builds_a_working_service(tmp_path) -> None:
    service = ConversationContextService.for_owner("fayd_al_ruh", data_root=tmp_path)
    assert service.memory_session is not None
    assert service.learning_coordinator is not None
    context = service.build("porosity")
    assert context.memory_available is True
    assert context.learning_available is True


def test_for_owner_fails_closed_for_a_private_actor(tmp_path) -> None:
    service = ConversationContextService.for_owner("natasha", data_root=tmp_path)
    assert service.memory_session is None
    context = service.build("porosity")
    assert context.memory_available is False
    assert "no authorized memory session" in context.memory_error


def test_build_session_wires_context_by_default_and_can_turn_it_off() -> None:
    from ai.jarvis import build_session

    mode = build_session(text_only=True)
    assert mode.context_service is not None
    assert mode.context_service.actor == "fayd_al_ruh"

    off = build_session(text_only=True, context_integration=False)
    assert off.context_service is None


def test_grounded_assistant_puts_context_into_the_model_request() -> None:
    class _Retriever:
        ontology = None

        def retrieve(self, question: str, *, limit: int = 4):
            return [
                RetrievedPassage(
                    doc_id="doc:1",
                    title="Porosity",
                    text="Porosity is the void fraction of a rock.",
                    source="manual",
                    score=0.9,
                    signal="lexical",
                )
            ]

    class _Model:
        model_name = "recording-model"

        def __init__(self) -> None:
            self.request = None

        def generate(self, request):
            self.request = request
            return ModelResponse(
                text="Porosity is the void fraction of a rock.",
                confidence=0.8,
                model_name="recording-model",
            )

    model = _Model()
    assistant = GroundedAssistant(_Retriever(), model=model)  # type: ignore[arg-type]
    conversation = Conversation(title="context")
    assistant.ask("What is porosity?", conversation=conversation, context="MEMORY-MARKER")
    assert model.request is not None
    assert any("MEMORY-MARKER" in part for part in model.request.context)


def test_build_session_data_root_isolates_memory_and_context(tmp_path) -> None:
    """A session built for one data folder must not read or write the global one."""
    from ai.jarvis import build_session

    mode = build_session(data_root=tmp_path, text_only=True)
    assert mode.context_service is not None
    turn = mode.handle("what is porosity?", speak=False)
    assert turn.routed == "answer"
    assert mode.save_session().startswith("Saved")
    assert (tmp_path / "jarvis").exists()
    assert (tmp_path / "memory").exists()
