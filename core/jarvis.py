"""Jarvis mode: one loop that listens, understands, acts, and speaks.

This is the layer the earlier phases were building toward. It does not add a new
reasoning core; it *orchestrates* the pieces that already exist:

* the grounded, cited assistant (:mod:`core.assistant`) answers questions;
* the natural-language router (:mod:`core.command_router`) turns a sentence into
  a sandboxed tool plan when -- and only when -- the intent is clear;
* the tool agent (:mod:`core.tool_agent`) runs that plan under every existing
  guarantee (allow-list, root confinement, capability and approval gates);
* speech I/O (:mod:`core.speech`) and the wake-word gate (:mod:`core.wake_word`)
  make it voice-first without ever widening the model's authority;
* user preferences (:mod:`core.preferences`) let it remember how to serve.

The four hard gates of the project stay in force: the sandbox, the groundedness
gate, the explicit-feedback rule, and the regression monitor. Jarvis mode can
refuse, fall back, and say plainly when it cannot do something -- it never lets a
sentence turn into an action the sandbox forbids.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from core.best_effort import best_effort
from core.command_router import NaturalLanguageRouter, RouteKind
from core.continuous_learning import ContinuousLearner, Feedback
from core.conversation import Conversation, ConversationMemory
from core.jarvis_controls import ControlIntent, JarvisControl, JarvisControls
from core.speech import AudioClip, Speaker, VoiceAssistant
from core.tool_agent import AgentRun, ToolAgent
from core.wake_word import AudioSpeechGate, WakeWordDetector

HELP_TEXT = (
    "Conversation controls: say 'stop' to mute my voice, 'speak' to turn it back "
    "on, 'repeat' to hear the last answer again, 'why' to hear how I reached it, "
    "'new conversation' to start over, "
    "'save' to persist this session, 'sessions' to list saved ones, 'web on' or "
    "'web off' to toggle internet lookups, 'tashkeel on'/'tashkeel off' to fully "
    "vocalize Arabic answers (or 'tashkeel colloquial' for the spoken form), "
    "'that's right' to confirm my last "
    "answer, 'that's wrong, it's ...' to correct it, 'remember that ...' to teach "
    "me a lasting fact, or 'help' for this list. "
    "Anything else, ask me a question or give me a command."
)

#: The same controls phrased for a text-only conversation, where there is no
#: voice to mute and nothing to replay out loud.
TEXT_HELP_TEXT = (
    "Conversation controls: type 'new conversation' to start over, 'save' to "
    "persist this session, 'sessions' to list saved ones, 'repeat' to show the "
    "last answer again, 'why' to show how I reached it, 'web on' or 'web off' to "
    "toggle internet lookups, 'tashkeel on'/'tashkeel off' to fully vocalize "
    "Arabic answers (or 'tashkeel colloquial' for the spoken form), "
    "'that's right' to confirm my last answer, 'that's wrong, it's ...' to correct "
    "it, 'remember that ...' to teach me a lasting fact, or 'quit' to leave. "
    "Anything else, ask me a question or give me a command."
)


def _web_note(used_web: bool, learned: bool) -> str:
    """The provenance line appended to a web-augmented answer."""
    if used_web and learned:
        return "Note: I searched the web, compared it with what I knew, and added the new knowledge."
    if used_web:
        return "Note: I answered this partly from the web, not only from what I knew."
    return "Note: I recorded a new fact in my own knowledge."


def _belief_lines(belief: object) -> tuple[str, ...]:
    """The evidence-weighed belief as readable lines, or ``()`` when there is none.

    Takes the answer's own ``AnswerBelief`` (``core.answer_belief``) through
    ``getattr`` so the turn carries only what the answer actually produced -- a
    question that asks no verdict yields no lines rather than a guessed belief.
    """
    if belief is None:
        return ()
    statement = getattr(belief, "statement", "")
    confidence = getattr(belief, "confidence", None)
    status = getattr(belief, "status", "")
    if not statement or confidence is None:
        return ()
    lines = [f"{statement} — confidence {confidence:.2f} ({status})"]
    lines.extend(
        f"supports: {line}" for line in getattr(belief, "supporting", ()) or ()
    )
    lines.extend(
        f"contradicts: {line}" for line in getattr(belief, "contradicting", ()) or ()
    )
    return tuple(lines)


def _temporal_lines(temporal: object) -> tuple[str, ...]:
    """The conversation's timeline as readable lines, or ``()`` when there is none.

    Takes the answer's own ``AnswerTemporal`` (``core.answer_temporal``) through
    ``getattr`` so the turn carries only what the answer actually produced -- a
    question that asks nothing temporal, or a conversation too short to have a
    timeline, yields no lines rather than a guessed one.
    """
    if temporal is None:
        return ()
    entries = getattr(temporal, "entries", ()) or ()
    if not entries:
        return ()
    lines = [f"{entry.role}: {entry.text}" for entry in entries]
    change = getattr(temporal, "change", "")
    relation = getattr(temporal, "relation", "")
    if change:
        lines.append(f"latest change: {change} ({relation})")
    pattern = getattr(temporal, "pattern", None)
    if pattern is not None:
        lines.append(
            f"pattern \"{pattern.description}\" x{pattern.occurrences} ({pattern.direction})"
        )
    prediction = getattr(temporal, "prediction", None)
    if prediction is not None:
        lines.append(f"next expected: {prediction.predicted_time.isoformat()}")
    return tuple(lines)


def _analogy_lines(analogy: object) -> tuple[str, ...]:
    """The structural comparison as readable lines, or ``()`` when there is none.

    Takes the answer's own ``AnswerAnalogy`` (``core.answer_analogy``) through
    ``getattr`` so the turn carries only what the answer actually produced -- a
    question that asks no comparison, or names fewer than two concepts, yields no
    lines rather than a guessed one.
    """
    if analogy is None:
        return ()
    matched = getattr(analogy, "matched", ()) or ()
    if not matched:
        return ()
    base = getattr(analogy, "base", "")
    target = getattr(analogy, "target", "")
    verdict = "meaningful analogy" if getattr(analogy, "meaningful", False) else "not an analogy"
    lines = [f"{base} ~ {target} ({verdict}, score {getattr(analogy, 'score', 0.0):.2f})"]
    lines.extend(f"matched: {line}" for line in matched)
    lines.extend(
        f"candidate: {source} --{relation}--> {target} (confidence {confidence:.2f})"
        for source, relation, target, confidence in getattr(analogy, "transferred", ())
    )
    return tuple(lines)


def _assistant_accepts_context(assistant: Any) -> bool:
    """Whether an assistant's own ``ask`` accepts an explicit context block.

    A character wrapper is transparent, so its wrapped mouth decides. A mouth
    that does not accept the parameter is still given the context through a
    temporary ``CONTEXT`` turn by :meth:`JarvisMode._ask`.
    """
    if assistant is None:
        return False
    if type(assistant).__name__ == "CharacterMouth":
        inner = getattr(assistant, "assistant", None)
        if inner is not None:
            return _assistant_accepts_context(inner)
    ask = getattr(assistant, "ask", None)
    if not callable(ask):
        return False
    try:
        from inspect import signature

        return "context" in signature(ask).parameters
    except (TypeError, ValueError):
        return False


@dataclass
class JarvisTurn:
    """The full record of one Jarvis exchange."""

    heard: str
    response: str
    woke: bool
    routed: str
    intent: str = ""
    answer_text: str = ""
    agent_run: AgentRun | None = None
    citations: tuple[str, ...] = field(default_factory=tuple)
    relation_facts: tuple[str, ...] = field(default_factory=tuple)
    """The knowledge graph's typed relations on the question's concepts, as
    readable lines (``porosity —increases→ permeability``). Rendered after the
    answer so a reader can tell a stored link from a cited sentence."""
    relation_conflicts: tuple[str, ...] = field(default_factory=tuple)
    """Contradictory claims the graph holds on the question's concepts, as
    readable lines. Rendered as an honest warning, never resolved for the user."""
    inferred: tuple[str, ...] = field(default_factory=tuple)
    """Relations the graph *entails* on the question's concepts, as readable lines
    with the steps they rest on. Rendered under a label that says they are derived,
    never stored, so a reader can tell an inference from a written claim."""
    connections: tuple[str, ...] = field(default_factory=tuple)
    """Chains of typed relations connecting the concepts the question names, as
    readable lines with each step's direction. Rendered under a label that says the
    chain was walked, never stored, so a reader can tell a multi-hop conclusion from
    a single written edge."""
    causal_paths: tuple[str, ...] = field(default_factory=tuple)
    """Directed causal chains the graph states between the question's concepts, as
    readable lines with the path and the mechanism. Rendered under a label that says
    the path is directed (cause → effect), so an association is never read as a
    cause."""
    plan: tuple[str, ...] = field(default_factory=tuple)
    """The ordered procedure the corpus states for a question that asks *how*, as
    readable numbered steps. Empty when the question asks no procedure, so a
    definitional question carries no plan rather than a guessed one."""
    decision: tuple[str, ...] = field(default_factory=tuple)
    """The ranked recommendation the graph states for a question that asks what to
    do, as readable lines (``acid_stimulation (increases, confidence 0.70)``).
    Empty when the question asks nothing to do, so a definitional question carries
    no recommendation rather than a guessed one."""
    belief: tuple[str, ...] = field(default_factory=tuple)
    """The evidence-weighed belief the graph supports for a question that asks
    *whether a claim holds*, as readable lines (the claim, its confidence and
    status, and the edges it rests on). Empty when the question asks no verdict, so
    a definitional question carries no belief rather than a guessed one."""
    lead: str = ""
    """The reasoning the question warranted, as it opens the answer body -- the
    strongest of the plan, decision, belief, and timeline bridges, already at the
    head of ``response`` (``core.answer_lead``). Empty when the question warranted
    no reasoning, so a definitional answer carries no lead rather than a guessed
    one. Carried separately so a machine-readable turn can show the reasoning *as
    the answer's own opening*, not only in the trailing ``reasoning_trace``."""
    temporal: tuple[str, ...] = field(default_factory=tuple)
    """The timeline the conversation holds for a question that asks *what changed*,
    as readable lines (each turn, the latest change, and any pattern the temporal
    reasoner found). Empty when the question asks nothing temporal or the
    conversation holds fewer than two turns, so a definitional question carries no
    timeline rather than a guessed one (``core.answer_temporal``)."""
    analogy: tuple[str, ...] = field(default_factory=tuple)
    """The structural comparison the graph holds for a question that asks how two
    things are alike, as readable lines (the engine's verdict, its matched
    relations, and its candidate inferences). Empty when the question asks no
    comparison or names fewer than two concepts, so a definitional question carries
    no comparison rather than a guessed one (``core.answer_analogy``)."""
    confidence: float = 0.0
    """The answer's confidence: the retrieved evidence weighed with the graph's own
    reasoning and its contradictions (``core.answer_confidence``). ``0.0`` when the
    turn carried no answer (a control, a silence, a tool run)."""
    confidence_note: str = ""
    """Why the confidence is what it is -- the evidence term, the graph support it
    gained, the contradiction penalty it lost. Rendered under a label that says it is
    a confidence, so a reader can see which term moved the number rather than taking
    a bare figure on trust. Empty when no answer was produced."""
    answer_model: str = ""
    """The readable name of the model that produced this answer (``core.answer_provenance``).
    Empty when no answer was produced, so a control or a tool run carries no model
    line rather than a guessed one. Rendered under a label so a reader always knows
    which model answered."""
    provenance: str = ""
    """The whole provenance block for this answer -- the answering model and the
    sources it used -- as one labelled, readable block. Empty when no answer was
    produced. Carried on the turn so every surface (the CLI, the GUI, the
    machine-readable payload) shows the same thing without recomputing it."""
    reasoning_trace: str = ""
    """The whole trace of *why* this answer -- what was read, what was derived, and
    how the confidence was reached -- as one ordered, labelled block
    (``core.reasoning_report``). Rendered under a heading that says it is the
    reasoning, so a reader sees the steps rather than taking the answer on trust.
    Empty when no answer was produced or the answer carried no trace."""
    memory_context: tuple[str, ...] = field(default_factory=tuple)
    """The authorized memories this turn actually put in front of the answer."""
    learning_context: tuple[str, ...] = field(default_factory=tuple)
    """The learned procedures/lessons this turn actually put in front of the answer."""
    context_status: str = ""
    """A content-free status line for the two optional context sources."""
    spoken: AudioClip | None = None
    playback_error: str = ""
    conversation_id: str = ""
    used_web: bool = False
    learned: bool = False


class JarvisMode:
    """A single conversational loop over the assistant, tools, and voice."""

    def __init__(
        self,
        assistant,
        *,
        router: NaturalLanguageRouter,
        agent: ToolAgent | None = None,
        voice: VoiceAssistant | None = None,
        wake: WakeWordDetector | None = None,
        gate: AudioSpeechGate | None = None,
        speaker: Speaker | None = None,
        memory: ConversationMemory | None = None,
        controls: JarvisControls | None = None,
        learner: ContinuousLearner | None = None,
        mute: bool = False,
        help_text: str = HELP_TEXT,
        on_preference=None,
        web_verifier_factory=None,
        polish: bool = True,
        context_service=None,
    ) -> None:
        self.assistant = assistant
        self.router = router
        self.agent = agent or ToolAgent(router.sandbox)
        self.voice = voice or VoiceAssistant(assistant)
        self.wake = wake or WakeWordDetector()
        self.gate = gate or AudioSpeechGate()
        self.speaker = speaker
        self.memory = memory or ConversationMemory()
        self.controls = controls or JarvisControls()
        self.learner = learner
        self.mute = mute
        self.help_text = help_text
        #: Called with ``(name, value)`` when a conversation control changes a
        #: preference, so ``web on`` is remembered across sessions.
        self._on_preference = on_preference
        #: Whether every answer is run through the shared linguistic polisher
        #: (:mod:`core.text_polish`), so a reply from *any* character reads cleanly.
        #: On by default; a caller that wants the raw mouth output can turn it off.
        self.polish = polish
        #: The :class:`~ai.chat.ModelSwitcher` driving this session, when one is
        #: attached (the GUI and CLI attach theirs). It is how the answer's
        #: provenance names the *selected* mouth's model rather than only whatever
        #: assistant happens to be current. ``None`` for a plain session.
        self.switcher: Any = None
        #: Builds the web verifier on first use. The assistant is created with
        #: search *off*, so nothing here touches the network or builds a verifier
        #: until the user actually turns it on -- and it is built lazily, on the
        #: first ``web on``, rather than at startup.
        self._web_verifier_factory = web_verifier_factory
        #: Optional authorized Memory + Learning context for this conversation.
        #: It is read before each answer; ``None`` keeps the old behaviour exactly.
        self.context_service = context_service
        self.last_context = None
        self._last_context_error = ""
        self._conversation: Conversation | None = None
        # The last answer's reasoning trace, kept so the ``why`` control can repeat
        # it on demand. Held as text (not the whole answer) so nothing else is kept
        # alive and a new conversation drops it.
        self._last_reasoning = ""

    @property
    def conversation(self) -> Conversation:
        """The current session, created on first use so follow-ups keep context."""
        if self._conversation is None:
            self._conversation = self.memory.start("Jarvis session")
        return self._conversation

    def reset_conversation(self) -> Conversation:
        """Start a new memory session, leaving earlier turns behind."""
        self._conversation = self.memory.start("Jarvis session")
        self._last_reasoning = ""
        return self._conversation

    def handle_in_isolation(
        self, utterance: str, *, require_wake: bool = False, speak: bool = False
    ) -> JarvisTurn:
        """Answer one question in a temporary conversation, then restore the session.

        A knowledge question must not append itself to the user's conversation, and
        must not be answered with its history. The temporary conversation is created
        in memory only -- it is never saved -- and the previous conversation, the
        last reasoning trace, and the context status are restored even when the
        answer raises.
        """
        previous_conversation = self._conversation
        previous_reasoning = self._last_reasoning
        previous_context = self.last_context
        previous_context_error = self._last_context_error
        temporary = self.memory.start("Knowledge question")
        self._conversation = temporary
        try:
            return self.handle(utterance, require_wake=require_wake, speak=speak)
        finally:
            self._conversation = previous_conversation
            self._last_reasoning = previous_reasoning
            self.last_context = previous_context
            self._last_context_error = previous_context_error
            self.memory.discard(temporary.id)

    def save_session(self) -> str:
        """Persist the current session. Returns a status line.

        Saving is a no-op when the memory has no store, and it reports a write
        failure instead of raising, so a read-only data directory cannot crash a
        spoken turn.
        """
        if not self.memory.persistent:
            return "This session is not persistent (no store is configured)."
        try:
            self.memory.save(self.conversation)
        except OSError as error:
            return f"Could not save this conversation: {error}"
        return f"Saved this conversation as {self.conversation.id}."

    def resume_session(self, conversation_id: str) -> bool:
        """Make a saved session current. Returns whether it was found."""
        conversation = self.memory.load(conversation_id)
        if conversation is None:
            return False
        self._conversation = conversation
        return True

    def list_sessions(self) -> tuple[str, ...]:
        """The ids of sessions saved with a persistent store."""
        if not self.memory.persistent:
            return ()
        return tuple(self.memory.list_saved())

    def handle(self, utterance: str, *, require_wake: bool = False, speak: bool = True) -> JarvisTurn:
        """Process one utterance end to end and return the recorded turn."""
        text = utterance.strip()
        if not text:
            raise ValueError("Cannot handle an empty utterance.")

        woke = True
        if require_wake:
            match = self.wake.detect(text)
            if not match.woke:
                return JarvisTurn(
                    heard=text,
                    response="",
                    woke=False,
                    routed="ignored",
                )
            text = match.remainder or text

        control = self.controls.match(text)
        if control is not None:
            return self._handle_control(control, utterance, speak=speak)

        routed = self.router.route(text)
        if routed.kind is RouteKind.TOOL and routed.plan is not None:
            run = self.agent.run(routed.plan)
            response = self._describe_run(run)
            conversation = self.conversation
            conversation.add_user(text)
            conversation.add_assistant(response)
            self.memory.save(conversation)
            return JarvisTurn(
                heard=utterance.strip(),
                response=response,
                woke=woke,
                routed="tool",
                agent_run=run,
                spoken=self._speak(response, speak),
                conversation_id=conversation.id,
            )

        conversation = self.conversation
        context = self._build_context(text, conversation)
        answer = self._ask(text, conversation, context)
        response = answer.text
        used_web = bool(getattr(answer, "used_web", False))
        learned = bool(getattr(answer, "learned", False))
        # The answer passes through the shared linguistic polisher, so a reply from
        # *any* character -- not only the companion -- reads cleanly, and an Arabic
        # reply is fully vocalized when the user asked for it. The reasoning
        # *layers* (facts, plan, verdict, ...) are rendered below from the answer
        # object and are left alone: they are data, and their exact form is pinned
        # by tests, so polishing is applied to the answer body and the lead only.
        lead = getattr(getattr(answer, "lead", None), "describe", lambda: "")()
        if self.polish:
            polished = self._polish(answer.text, text)
            response = polished
            if lead:
                lead = self._polish(lead, text)
        if used_web or learned:
            response = f"{response}\n\n{_web_note(used_web, learned)}"
        facts = tuple(
            fact.describe() for fact in getattr(answer, "relation_facts", ()) or ()
        )
        conflicts = tuple(
            conflict.describe() for conflict in getattr(answer, "relation_conflicts", ()) or ()
        )
        inferences = tuple(
            item.explain() for item in getattr(answer, "inferred", ()) or ()
        )
        connections = tuple(
            item.describe() for item in getattr(answer, "connections", ()) or ()
        )
        causal = tuple(
            item.describe() for item in getattr(answer, "causal_paths", ()) or ()
        )
        plan = tuple(
            f"{index}. {step}"
            for index, step in enumerate(
                getattr(getattr(answer, "plan", None), "steps", ()) or (), start=1
            )
        )
        decision = tuple(
            f"{option} ({relation}, confidence {confidence:.2f})"
            for option, relation, confidence in (
                getattr(getattr(answer, "decision", None), "options", ()) or ()
            )
        )
        belief = _belief_lines(getattr(answer, "belief", None))
        temporal = _temporal_lines(getattr(answer, "temporal", None))
        analogy = _analogy_lines(getattr(answer, "analogy", None))
        report = getattr(answer, "confidence_report", None)
        confidence_note = report.describe() if report is not None else ""
        trace = getattr(answer, "reasoning", None)
        reasoning_trace = trace.describe() if trace is not None else ""
        self._last_reasoning = reasoning_trace
        # What answered, and what the answer rests on. The mouth is read from the
        # switcher when the session carries one (the GUI/CLI sessions do), so the
        # line names the model the user actually selected; a plain JarvisMode
        # falls back to the assistant's own describe().
        provenance = self._provenance(answer, text, used_web=used_web, learned=learned)
        return JarvisTurn(
            heard=utterance.strip(),
            response=response,
            woke=woke,
            routed="answer",
            answer_text=response,
            citations=answer.citations,
            relation_facts=facts,
            relation_conflicts=conflicts,
            inferred=inferences,
            connections=connections,
            causal_paths=causal,
            plan=plan,
            decision=decision,
            belief=belief,
            lead=lead,
            temporal=temporal,
            analogy=analogy,
            confidence=float(getattr(answer, "confidence", 0.0) or 0.0),
            confidence_note=confidence_note,
            answer_model=provenance.model_label,
            provenance=provenance.describe(include_sources=False),
            reasoning_trace=reasoning_trace,
            memory_context=tuple(
                item.line() for item in (getattr(context, "memory_items", ()) or ())
            ),
            learning_context=tuple(
                item.line() for item in (getattr(context, "learning_items", ()) or ())
            ),
            context_status=(context.describe() if context is not None else self._last_context_error),
            spoken=self._speak(response, speak),
            conversation_id=conversation.id,
            used_web=used_web,
            learned=learned,
        )

    def _build_context(self, question: str, conversation: Conversation):
        """Build the optional authorized Memory + Learning context for one turn.

        A context failure is recorded as a type-only status and never breaks the
        answer: memory and learning are optional sources, not prerequisites for a
        conversation. ``last_context`` is kept so a caller (or a test) can inspect
        what the turn actually used.
        """
        service = self.context_service
        if service is None:
            self._last_context_error = ""
            self.last_context = None
            return None
        try:
            context = service.build(question, conversation=conversation)
        except Exception as error:  # optional source: never fail the conversation
            self._last_context_error = f"context unavailable: {type(error).__name__}"
            self.last_context = None
            return None
        self._last_context_error = ""
        self.last_context = context
        return context

    def _ask(self, question: str, conversation: Conversation, context) -> Any:
        """Ask the current assistant, carrying the context the turn may use.

        The grounded assistant accepts an explicit ``context`` block, which is
        added to its model request. A mouth that does not expose that parameter
        reads a ``CONTEXT`` turn instead (Ultron, Vision, Banner, and Cloud already
        do); the turn is removed afterwards so it never becomes permanent history.
        """
        block = context.prompt_block() if context is not None else ""
        if not block.strip():
            return self.assistant.ask(question, conversation=conversation)
        if _assistant_accepts_context(self.assistant):
            return self.assistant.ask(question, conversation=conversation, context=block)
        turn = conversation.add_context(block)
        try:
            return self.assistant.ask(question, conversation=conversation)
        finally:
            conversation.remove_context(turn)

    def _polish(self, text: str, question: str) -> str:
        """Run one answer body through the shared linguistic polisher.

        The language is the *question's* own language (the answer is expected to
        match it), and the tashkeel setting is the saved preference. The polish is
        presentation-only and idempotent; a failure here is best-effort, so a
        problem in the polisher can never break an answer -- the raw text is kept.
        """
        if not text.strip():
            return text
        with best_effort("polish the answer"):
            from companion.language import detect_language_of

            from core.text_polish import polish_answer

            language = detect_language_of(question, default="ar")
            return polish_answer(text, language=language).text
        return text

    def _handle_tashkeel_control(self, control: JarvisControl) -> str:
        """Turn full Arabic vocalization on or off, and choose its form.

        The choice is persisted when a preference hook is wired, so ``tashkeel on``
        survives a restart. ``tashkeel colloquial`` switches to the spoken form
        (lexical vowels only); ``tashkeel formal`` back to the classical one.
        """
        tokens = control.phrase.split()
        if "colloquial" in tokens or control.phrase in {"تشكيل عامي"}:
            self._set_tashkeel(True, "colloquial")
            return "Tashkeel on (colloquial): Arabic answers will carry the spoken vowels, no case endings."
        if "formal" in tokens or control.phrase in {"تشكيل فصيح"}:
            self._set_tashkeel(True, "formal")
            return "Tashkeel on (formal): Arabic answers will be fully vocalized, with case endings."
        if "off" in tokens or control.phrase in {"بدون تشكيل", "أزل التشكيل"}:
            self._set_tashkeel(False, None)
            return "Tashkeel off: Arabic answers will be written without vowel marks."
        # A bare ``tashkeel``/``vocalize`` toggles the current setting.
        from core.text_polish import resolve_tashkeel

        enabled, mode = resolve_tashkeel()
        self._set_tashkeel(not enabled, mode)
        if enabled:
            return "Tashkeel off: Arabic answers will be written without vowel marks."
        return f"Tashkeel on ({mode}): Arabic answers will be fully vocalized."

    def _set_tashkeel(self, enabled: bool, mode: str | None) -> None:
        """Persist a tashkeel choice through the preference hook, best-effort."""
        if self._on_preference is None:
            return
        with best_effort("persist the tashkeel preference"):
            self._on_preference("tashkeel", enabled)
            if mode is not None:
                self._on_preference("tashkeel_mode", mode)

    def _provenance(
        self,
        answer,
        question: str,
        *,
        used_web: bool,
        learned: bool,
    ):
        """Build the answer's provenance from what already exists.

        The model is named through :func:`core.answer_provenance.describe_answer_model`,
        which asks the answering assistant's own ``describe()`` first. The
        *retrieval-only* flag is true exactly when the grounded assistant answered
        without a model, so a cited answer says which model wrote the prose and an
        extractive one says it rests on the corpus rather than naming a model that
        never ran.
        """
        from core.answer_provenance import answer_provenance

        assistant = self.assistant
        mouth = ""
        switcher = getattr(self, "switcher", None)
        if switcher is not None:
            mouth = getattr(switcher, "mouth", "") or ""
        citations = tuple(getattr(answer, "citations", ()) or ())
        retrieval_only = not getattr(answer, "used_model", False)
        return answer_provenance(
            assistant,
            mouth=mouth,
            citations=citations,
            used_web=used_web,
            learned=learned,
            retrieval_only=retrieval_only,
            question=question,
        )

    def handle_audio(self, clip: AudioClip, *, require_wake: bool = True, speak: bool = True) -> JarvisTurn:
        """Transcribe a clip, then handle it (respecting the speech gate)."""
        if require_wake and not self.gate.has_speech(clip):
            return JarvisTurn(heard="", response="", woke=False, routed="silence")
        heard = self.voice.recognizer.transcribe(clip)
        return self.handle(heard, require_wake=require_wake, speak=speak)

    def _handle_control(self, control: JarvisControl, utterance: str, *, speak: bool) -> JarvisTurn:
        """Act on a conversation-level control without touching the sandbox."""
        intent = control.intent
        if intent is ControlIntent.MUTE:
            self.mute = True
            return self._control_turn(utterance, intent, "Muted. Say 'speak' when you want my voice back.", None)
        if intent is ControlIntent.SPEAK:
            self.mute = False
            response = "Voice on."
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.REPEAT:
            last = self.conversation.last_assistant_message()
            if last is None:
                return self._control_turn(utterance, intent, "There is nothing to repeat yet.", None)
            return self._control_turn(
                utterance, intent, last.text, self._speak(last.text, speak), citations=last.citations
            )
        if intent is ControlIntent.RESET:
            self.reset_conversation()
            response = "Started a new conversation."
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.SAVE:
            response = self.save_session()
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.SESSIONS:
            ids = self.list_sessions()
            if not ids:
                response = "No saved sessions yet."
            else:
                response = "Saved sessions: " + ", ".join(ids)
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.WEB:
            response = self._handle_web_control(control)
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.TASHKEEL:
            response = self._handle_tashkeel_control(control)
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.CONFIRM:
            response = self._handle_feedback(control.utterance, confirmed=True)
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.CORRECT:
            response = self._handle_feedback(control.utterance, confirmed=False, correction=control.correction)
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.REMEMBER:
            response = self._handle_remember(control.remembered)
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        if intent is ControlIntent.WHY:
            if not self._last_reasoning:
                response = "There is no recent answer to explain yet."
            else:
                response = self._last_reasoning
            return self._control_turn(utterance, intent, response, self._speak(response, speak))
        # HELP is the remaining control.
        return self._control_turn(utterance, intent, self.help_text, self._speak(self.help_text, speak))

    def _handle_feedback(
        self,
        utterance: str,
        *,
        confirmed: bool,
        correction: str = "",
    ) -> str:
        """Fold explicit feedback on the last answer into the corpus.

        Teaching needs two things that come from outside the conversation: the
        last exchange to attach the verdict to, and a learner whose store feeds
        the assistant's own retrieval. When either is missing we say so plainly
        rather than recording feedback that could never change an answer.
        """
        if self.learner is None:
            return "Feedback is not enabled in this session, so I cannot record that."
        exchange = self.conversation.last_exchange()
        if exchange is None:
            return "There is no recent answer to confirm or correct."
        question, answer = exchange
        statement = answer if confirmed else correction
        try:
            step = self.learner.learn(
                Feedback(
                    question=question,
                    answer=answer,
                    confirmed=confirmed,
                    correction=correction,
                )
            )
        except ValueError as error:
            return f"Could not record that feedback: {error}"
        # Also read a *typed* relation out of the confirmed/corrected statement and
        # carry it across sessions (Gap 8), so a relation taught here is in the
        # graph the next time the program starts.
        self._learn_relation(statement)
        self._record_exchange(utterance, statement)
        learning_note = self._record_context_feedback(
            question, answer, confirmed=confirmed, correction=correction
        )
        suffix = f" {learning_note}" if learning_note else ""
        outcome = step.update
        if outcome is not None and outcome.action in {"added", "reinforced"}:
            return (
                f"Thank you -- I recorded that ({outcome.action}). I will use it next time."
                f"{suffix}"
            )
        if outcome is not None and outcome.action == "rejected":
            return (
                "Thank you -- I recorded your verdict, but I did not add the "
                f"statement ({outcome.reason}).{suffix}"
            )
        return f"Thank you -- I recorded your feedback.{suffix}"

    def _record_context_feedback(
        self, question: str, answer: str, *, confirmed: bool, correction: str = ""
    ) -> str:
        """Record explicit feedback in the authorized learning context, if wired.

        This is deliberately separate from the conversation result: the exchange
        has already been recorded, and a learning-store failure is reported as a
        note rather than turning a successful feedback turn into a failure.
        """
        service = self.context_service
        if service is None:
            return ""
        report = service.record_feedback(
            question=question,
            answer=answer,
            confirmed=confirmed,
            correction=correction,
        )
        if report.ok:
            return ""
        return f"(Learning context: {report.error})"

    def _handle_remember(self, fact: str) -> str:
        """Teach the answering character one durable fact, and say so honestly.

        The fact is written through the answering assistant's own ``remember_fact``
        (the character wrapper supplies it, and re-renders its standing instruction
        so the next reply can use the fact). An assistant without that method -- a
        plain grounded assistant in a scripted session -- is told so plainly rather
        than pretending the fact was stored.
        """
        text = (fact or "").strip()
        if not text:
            return "Tell me what to remember, like 'remember that the field is in the north.'"
        remember = getattr(self.assistant, "remember_fact", None)
        if remember is None:
            service = self.context_service
            if service is None:
                return "This session's assistant has no memory to store that in."
            report = service.remember_explicit(text)
            if report.ok:
                return f"Remembered: {text}" if report.changed else f"I already had that: {text}"
            return f"Could not remember that: {report.error}"
        try:
            stored = bool(remember(text))
        except (ValueError, OSError) as error:
            return f"Could not remember that: {error}"
        if stored:
            return f"Remembered: {text}"
        return "I already had that."

    def _handle_web_control(self, control: JarvisControl) -> str:
        """Turn the assistant's internet lookups on or off, honestly.

        The choice is persisted when a preference hook is wired, so ``web on``
        survives a restart instead of having to be repeated every session. Turning
        it *on* builds the verifier on the spot when the session was created with
        search off (the default), so a window can offer the toggle even though the
        assistant started without one.
        """
        assistant = self.assistant
        tokens = control.phrase.split()
        enable = not ("off" in tokens or control.phrase == "offline")
        if enable:
            if getattr(assistant, "web", None) is None and self._web_verifier_factory is not None:
                with best_effort("build the internet-lookup verifier"):
                    assistant.web = self._web_verifier_factory()
            if getattr(assistant, "web", None) is None:
                return "Internet lookups are not configured in this session."
            assistant.web_enabled = True
        else:
            assistant.web_enabled = False
        if self._on_preference is not None:
            with best_effort("remember the internet-lookup preference"):
                self._on_preference("web", enable)
        if enable:
            return "Internet lookups are on: I will search, compare, and learn trusted answers."
        return "Internet lookups are off: I will answer only from what I already know."

    # ------------------------------------------------- internet lookup toggle

    @property
    def web_available(self) -> bool:
        """True when this session can reach the internet at all.

        A verifier is either already wired (the session started with search on) or
        buildable on demand (a factory was supplied), so a window can show a real
        toggle instead of a dead control.
        """
        if getattr(self.assistant, "web", None) is not None:
            return True
        return self._web_verifier_factory is not None

    @property
    def web_enabled(self) -> bool:
        """True when the assistant will actually search the internet right now."""
        return bool(getattr(self.assistant, "web_enabled", False))

    def set_web(self, enabled: bool) -> bool:
        """Turn internet lookups on or off and return the state now in force.

        This is the programmatic twin of the ``web on``/``web off`` control, so a
        window's toggle and a typed control do exactly the same thing: it builds
        the verifier on first enable, persists the choice through the preference
        hook, and reports honestly (``False``) when search cannot be configured.
        """
        if not enabled:
            self.assistant.web_enabled = False
            if self._on_preference is not None:
                with best_effort("remember the internet-lookup preference"):
                    self._on_preference("web", False)
            return False
        if getattr(self.assistant, "web", None) is None and self._web_verifier_factory is not None:
            with best_effort("build the internet-lookup verifier"):
                self.assistant.web = self._web_verifier_factory()
        if getattr(self.assistant, "web", None) is None:
            return False
        self.assistant.web_enabled = True
        if self._on_preference is not None:
            with best_effort("remember the internet-lookup preference"):
                self._on_preference("web", True)
        return True

    def _record_exchange(self, feedback: str, statement: str) -> None:
        """Append the feedback turn, refreshing the retriever when one is wired."""
        conversation = self.conversation
        conversation.add_user(feedback)
        conversation.add_assistant(statement)
        self._refresh_knowledge()
        self.memory.save(conversation)

    def _learn_relation(self, statement: str) -> None:
        """Read a typed relation out of a confirmed/corrected statement, best-effort.

        Delegates to the assistant's own ``learn_from_text`` (so the same
        extractor, learner ceiling, and carry store are used everywhere); a custom
        assistant without that method is left alone, exactly like
        ``_refresh_knowledge``.
        """
        learn = getattr(self.assistant, "learn_from_text", None)
        if not callable(learn):
            return
        try:
            learn(statement)
        except (ValueError, KeyError):
            return

    def _refresh_knowledge(self) -> None:
        """Rebuild the assistant's retrieval index from its document store.

        A new or changed document is only visible to retrieval after the
        retriever re-indexes, so teaching would otherwise not affect the next
        answer. Best-effort: a custom assistant without a retriever is left alone.
        """
        retriever = getattr(self.assistant, "retriever", None)
        index_document = getattr(retriever, "index_document", None)
        if index_document is None:
            return
        documents = getattr(getattr(retriever, "documents", None), "documents", None)
        if not callable(documents):
            return
        for document in documents():
            try:
                index_document(document)
            except (ValueError, KeyError):
                continue

    def _control_turn(
        self,
        utterance: str,
        intent: ControlIntent,
        response: str,
        spoken: AudioClip | None,
        *,
        citations: tuple[str, ...] = (),
    ) -> JarvisTurn:
        return JarvisTurn(
            heard=utterance.strip(),
            response=response,
            woke=True,
            routed="control",
            intent=intent.value,
            citations=citations,
            spoken=spoken,
            conversation_id=self.conversation.id,
        )

    def _speak(self, text: str, speak: bool) -> AudioClip | None:
        if not speak or self.mute:
            return None
        return self.voice.synthesizer.synthesize(text)

    def play(self, turn: JarvisTurn) -> str:
        """Play a turn's spoken clip. Returns an error message, or "" on success.

        Playback is best-effort and never raises: a missing or failing player
        leaves the text answer intact and reports why.
        """
        if turn.spoken is None or self.speaker is None:
            return ""
        try:
            self.speaker.play(turn.spoken)
        except ValueError as error:
            turn.playback_error = str(error)
            return turn.playback_error
        return ""

    @staticmethod
    def _describe_run(run: AgentRun) -> str:
        if not run.steps:
            return "I could not run that request."
        if run.succeeded:
            last = run.steps[-1]
            return f"Done: {last.result.output}"
        failed = next(step for step in run.steps if not step.result.ok)
        return f"I could not do that: {failed.result.error}"


__all__ = ["HELP_TEXT", "TEXT_HELP_TEXT", "JarvisMode", "JarvisTurn"]
