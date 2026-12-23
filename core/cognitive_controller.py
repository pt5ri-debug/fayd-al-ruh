from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from core.action import Action
from core.analogy import Analogy, AnalogyEngine
from core.arabic_glossary import apply_arabic_aliases
from core.belief import Belief
from core.belief_revision import BeliefRevision, BeliefRevisionEngine
from core.causal_discovery import CausalDiscovery
from core.causal_graph import CausalGraph
from core.causal_intervention import CausalIntervention, InterventionResult
from core.causal_link import CausalLink
from core.causal_paths import causal_graph_from_ontology
from core.causal_reasoner import CausalReasoner
from core.causal_validator import CausalValidator
from core.cognitive_context import ContextRegistry
from core.cognitive_evaluator import (
    CognitiveEvaluation,
    CognitiveEvaluator,
)
from core.cognitive_loop import (
    CognitiveLoop,
    CognitiveLoopResult,
)
from core.cognitive_report import CognitiveReport
from core.cognitive_state import CognitiveState
from core.cognitive_trace import CognitiveTrace
from core.concept import Concept
from core.conflict_resolver import ConflictResolution, ConflictResolver
from core.consistency_checker import ConsistencyChecker, ConsistencyReport
from core.counterfactual import Counterfactual
from core.counterfactual_reasoner import CounterfactualReasoner
from core.curiosity import Curiosity
from core.curriculum import CurriculumItem
from core.curriculum_knowledge import seed_curriculum
from core.decision_engine import DecisionEngine
from core.decision_trace import DecisionTrace
from core.domain_knowledge import domain_summary, seed_ontology
from core.entity_manager import EntityManager
from core.evaluation_suite import EvaluationSuite, QualityAssessment
from core.event_bus import (
    EVENT_CYCLE_FINISHED,
    EVENT_CYCLE_STARTED,
    EVENT_KNOWLEDGE_INTEGRATED,
    EVENT_KNOWLEDGE_REJECTED,
    EVENT_MEMORY_CONSOLIDATED,
    EVENT_MEMORY_STORED,
    EVENT_RELATION_LEARNED,
    EVENT_RESOURCE_DEFERRED,
    default_bus,
)
from core.evidence_manager import EvidenceManager
from core.evidence_processor import EvidencePolarity
from core.experiment import Experiment
from core.experiment_result import ExperimentResult
from core.experiment_runner import ExperimentRunner
from core.explanation import Explanation
from core.explanation_engine import ExplanationEngine
from core.goal import Goal, PlanStep
from core.introspection import BeliefExplanation, Introspection
from core.knowledge_graph import KnowledgeGraph
from core.knowledge_integration import KnowledgeIntegrator
from core.knowledge_query import KnowledgeQueryEngine
from core.knowledge_store import KnowledgeStore
from core.knowledge_validation import KnowledgeClaim, KnowledgeValidator, ValidationResult
from core.language_reasoner import LanguageReasoner
from core.learner import Learner, LearningCycle
from core.learning_metrics import LearningMetrics
from core.llm_reasoner import LLMReasoner, ModelAnalysis
from core.long_term_memory import LongTermMemory
from core.meaning_model import MeaningModel
from core.memory import CognitiveMemory, MemoryRecall
from core.memory_bridge import DurableCognitiveMemory
from core.memory_record import MemoryKind, MemoryRecord
from core.memory_retrieval import MemoryRetriever
from core.metacognition import Metacognition, MetacognitiveReport
from core.model_interface import CognitiveModel, ModelRequest, ModelResponse
from core.observation import Observation
from core.ontology import Ontology
from core.ontology_learner import OntologyDecay, OntologyFeedback, OntologyLearner, OntologyLearning
from core.ontology_reasoner import OntologyInference, OntologyReasoner
from core.ontology_retrieval import OntologyGuidedRetriever
from core.persistence import Persistence
from core.petroleum_corpus import seed_petroleum_corpus
from core.plan import Plan
from core.plan_evaluator import PlanEvaluation, PlanEvaluator
from core.planner import Planner
from core.prediction_error import PredictionError
from core.provenance import ProvenanceLedger, ProvenanceRecord, ProvenanceStage
from core.question_generator import QuestionGenerator
from core.reasoning_engine import ReasoningEngine
from core.reasoning_trace import ReasoningTrace
from core.relation_extraction import (
    ChunkSource,
    RelationExtraction,
    RelationExtractor,
    extract_from_store,
)
from core.relation_manager import RelationManager
from core.relation_polarity import PolarityConflict, find_polarity_conflicts
from core.resource_governor import ResourceGovernor
from core.retention_policy import RetentionPolicy
from core.safe_learning import LearningSandbox
from core.self_learning import SelfLearning, SelfLearningReport
from core.semantic_parser import SemanticParser
from core.snapshot import Snapshot
from core.state import State
from core.state_history import StateHistory
from core.structured_output import MODEL_OUTPUT_SCHEMA


@dataclass(frozen=True)
class CognitiveCycleResult:
    loop_result: CognitiveLoopResult
    metrics: LearningMetrics
    evaluation: CognitiveEvaluation
    report: CognitiveReport
    context_id: str | None = None

    @property
    def working_memory(self):
        """Relevant prior memories selected for this cognitive cycle."""
        return self.loop_result.recalled_memories


class CognitiveController:
    """
    Coordinates the complete cognitive process.

    The controller orchestrates the components but does not
    implement their internal reasoning logic.
    """

    def __init__(
        self,
        graph: KnowledgeGraph | None = None,
        memory: CognitiveMemory | None = None,
        state: CognitiveState | None = None,
        history: StateHistory | None = None,
        *,
        long_term_memory: LongTermMemory | None = None,
        memory_session: Any | None = None,
    ) -> None:

        self.graph = (
            graph
            if graph is not None
            else KnowledgeGraph()
        )

        self.memory = (
            memory
            if memory is not None
            else CognitiveMemory()
        )

        self.state = (
            state
            if state is not None
            else CognitiveState()
        )

        self.history = (
            history
            if history is not None
            else StateHistory()
        )

        # Phase 3-M: when durable memory is attached, the legacy memory the
        # cognitive loop uses must be the *same* memory, not a parallel store.
        # The bridge refreshes from the durable store on reads and writes through
        # it first, so a durable write is visible here and a legacy write is
        # persistent. A controller with neither stays a plain in-memory store.
        self.memory_session = memory_session
        self.long_term_memory = long_term_memory
        if self.memory_session is not None and self.long_term_memory is None:
            self.long_term_memory = self.memory_session.memory
        if self.long_term_memory is not None and not isinstance(
            self.memory, DurableCognitiveMemory
        ):
            self.memory = DurableCognitiveMemory(
                self.long_term_memory,
                local=self.memory if memory is not None else None,
                session=self.memory_session,
            )
            self.memory.persist_local_items()

        self.loop = CognitiveLoop(
            graph=self.graph,
            memory=self.memory,
            state=self.state,
        )

        self.evaluator = CognitiveEvaluator()
        self.causal_graph = CausalGraph()
        self.causal_reasoner = CausalReasoner()
        self.causal_validator = CausalValidator()
        self.causal_discovery = CausalDiscovery()
        self.causal_intervention = CausalIntervention()
        self.counterfactual_reasoner = CounterfactualReasoner()
        self.reasoning_engine = ReasoningEngine()
        self.curiosity = Curiosity()
        self.question_generator = QuestionGenerator()
        self.learner = Learner()
        self.belief_revision = BeliefRevisionEngine()
        self.consistency_checker = ConsistencyChecker()
        self.conflict_resolver = ConflictResolver()
        self.quality_suite = EvaluationSuite()
        self.planner = Planner()
        self.plan_evaluator = PlanEvaluator()
        self.decision_engine = DecisionEngine()
        self.experiment_runner = ExperimentRunner()
        self.ontology = Ontology()
        seed_ontology(self.ontology)
        seed_curriculum(self.ontology)
        seed_petroleum_corpus(self.ontology)
        # The Arabic frame: the project is Arabic-first, so the seeded labels gain
        # their Arabic aliases before any index is built, and an Arabic question
        # reaches the same graph an English one does.
        apply_arabic_aliases(self.ontology)
        # The seeded ontology states directed causal edges (``causes``, ``drives``,
        # ``controls``, ``prevents`` ...). Loading them into the controller's own
        # ``CausalGraph`` is what lets ``CausalReasoner``, ``CausalIntervention``,
        # and ``CounterfactualReasoner`` walk the *seeded* knowledge instead of an
        # empty graph -- the answer path already read the edges directly
        # (``core.causal_paths``), but nothing had ever put them where the causal
        # engine looks. Read-only: it copies existing edges, never invents one.
        self.causal_graph = causal_graph_from_ontology(self.ontology)
        self.ontology_reasoner = OntologyReasoner()
        self.ontology_retriever = OntologyGuidedRetriever(self.ontology, self.ontology_reasoner)
        self.ontology_learner = OntologyLearner(self.ontology)
        self.analogy_engine = AnalogyEngine(self.ontology)
        self.semantic_parser = SemanticParser()
        self.relation_extractor = RelationExtractor(self.ontology, self.ontology_learner)
        self.meaning_model = MeaningModel()
        self.language_reasoner = LanguageReasoner()
        self.metacognition = Metacognition()
        self.introspection_service = Introspection()
        self.self_learning = SelfLearning()
        self.explanation_engine = ExplanationEngine()
        self.learning_sandbox = LearningSandbox()
        self.contexts = ContextRegistry()
        self.provenance = ProvenanceLedger()

        # Phase 1 -- the cognitive core's own services. The event bus makes the
        # core observable without putting a decision on the bus (events are
        # notifications, never control flow); the governor arbitrates scarce
        # resources from the machine's real figures; the validation/integration
        # pair is the one controlled path from a proposed claim to a graph write;
        # the query engine is the one read surface over the graph; and the three
        # managers own the entity/relation/evidence lifecycle.
        self.events = default_bus()
        self.resource_governor = ResourceGovernor(on_decision=self._on_resource_decision)
        self.entity_manager = EntityManager(self.graph)
        self.relation_manager = RelationManager(self.graph)
        self.evidence_manager = EvidenceManager(self.graph)
        self.knowledge_query = KnowledgeQueryEngine(self.graph)
        self.knowledge_validator = KnowledgeValidator(
            known_relations=set(self.ontology.relations) if self.ontology.relations else None,
            ontology=self.ontology,
        )
        self.knowledge_integrator = KnowledgeIntegrator(
            ontology=self.ontology,
            learner=self.ontology_learner,
            validator=self.knowledge_validator,
            on_event=self._on_integration,
        )

        # Phase 2: the durable long-term memory. It is optional -- a controller
        # built without one behaves exactly as before -- and when present it is
        # the four-category memory (working, episodic, semantic, procedural) over
        # one SQLite store, read through the one retrieval interface. The memory
        # is *linked* to the Phase-1 core, never a competing graph: a semantic
        # memory references the core's entities/relations/evidence.
        self.memory_retriever = (
            MemoryRetriever(self.long_term_memory, graph=self.graph)
            if self.long_term_memory is not None
            else None
        )

        # Phase 3: cognitive and experience-based learning. Built lazily through a
        # property, so a controller that never learns pays nothing and every
        # existing caller is unchanged. The pipelines reuse the Phase-1 core (the
        # validator and the transactional integrator) and the Phase-2 memory (an
        # experience is an episodic memory), never a competing store.
        self._learning_coordinator: Any = None
        self._learning_store: Any = None
        self._learning_data_root: str | None = None

    def _publish_memory(self, name: str, payload: dict) -> None:
        """Publish a memory lifecycle event, if the core has an event bus."""
        events = getattr(self, "events", None)
        if events is not None:
            events.publish(name, payload, source="memory")

    def reason(
        self,
        model: CognitiveModel,
        request: ModelRequest,
    ) -> ModelResponse:
        """Delegate language/multimodal reasoning to an injected model.

        The controller adds current episodic context but never grants the
        model autonomous tools or system access.
        """
        return model.generate(self._enrich_request(request))

    def _enrich_request(self, request: ModelRequest) -> ModelRequest:
        context = tuple(
            item.item.content
            for item in self.memory.recall(
                " ".join(part.value for part in request.inputs if part.modality == "text") or "context",
                item_types=("observation",),
                minimum_relevance=0.01,
            )
            if isinstance(item.item.content, str)
        )
        return ModelRequest(
            inputs=request.inputs,
            system_instruction=request.system_instruction,
            context=tuple(request.context) + context + (domain_summary(self.metacognition.self_model),),
            response_schema=request.response_schema,
        )

    def analyze_with_model(
        self,
        model: CognitiveModel,
        request: ModelRequest,
        belief: Belief | None = None,
    ) -> ModelAnalysis:
        """Force structured model output and register it through validation layers.

        The model is prompted for a strict JSON schema (concepts, evidence,
        hypotheses, questions, plans). Results are validated and registered by
        :class:`LLMReasoner`; the model cannot mutate belief confidence/status
        or execute tools.
        """
        structured_request = ModelRequest(
            inputs=request.inputs,
            system_instruction=request.system_instruction,
            context=request.context,
            response_schema=MODEL_OUTPUT_SCHEMA,
        )
        return LLMReasoner(self).analyze(model, structured_request, belief)

    def assess_quality(self) -> QualityAssessment:
        return self.quality_suite.assess(self.graph, self.memory, self.state)

    def explain_cause(self, cause: str, effect: str):
        """Return the strongest directed explanation currently supported."""
        return self.causal_reasoner.explain(
            self.causal_graph,
            cause,
            effect,
        )

    def discover_causal_candidates(self, ordered_events: list[str]):
        """Return candidates only; validate them before adding causal links."""
        return self.causal_discovery.discover(ordered_events)

    def intervene_without(self, cause: str, effect: str) -> InterventionResult:
        return self.causal_intervention.predict_without(self.causal_graph, cause, effect)

    def counterfactual(self, cause: str, effect: str) -> Counterfactual:
        return self.counterfactual_reasoner.what_if_not(self.causal_graph, cause, effect)

    def discover_questions(self, limit: int = 5):
        """Find high-priority uncertainty in current beliefs and phrase questions."""
        gaps = self.curiosity.discover(self.state.beliefs.values())
        return self.question_generator.generate(gaps, limit=limit)

    def open_inquiries(self, limit: int = 5):
        """Turn current information gaps into trackable, answerable inquiries."""
        gaps = self.curiosity.discover(self.state.beliefs.values())
        return self.question_generator.open_inquiries(gaps, limit=limit)

    def recall_episodes(self, query: str, limit: int = 5):
        """Retrieve past experiences through semantic relevance and association."""
        return self.memory.recall_episodes(query, limit=limit)

    def apply_memory_decay(self, rate: float = .01):
        """Apply the forgetting curve to stored experiences."""
        return self.memory.apply_decay(rate)

    def prune_memory(self, policy: RetentionPolicy | None = None):
        """Apply a long-term retention policy and evict items that fall outside it."""
        return self.memory.apply_retention(policy or RetentionPolicy())

    def learn_from_prediction_error(
        self,
        belief: Belief,
        prediction_error: PredictionError,
        action: str | None = None,
    ) -> LearningCycle:
        """Apply the new online learning system from one verified outcome."""
        self.state.add_belief(belief)
        cycle = self.learner.learn_from_prediction(belief, prediction_error, action)
        self.contexts.add_learning_target(prediction_error.id, belief.id)

        context = self.contexts.for_prediction(prediction_error.prediction_id)
        context_id = context.id if context is not None else None
        self._record_provenance(
            ProvenanceRecord.from_artifact(
                prediction_error,
                ProvenanceStage.PREDICTION_ERROR,
                source="outcome",
                context_id=context_id,
                parent_ids=[prediction_error.prediction_id],
            )
        )
        self._record_provenance(
            ProvenanceRecord.from_artifact(
                belief,
                ProvenanceStage.LEARNING,
                context_id=context_id,
                parent_ids=[prediction_error.id],
                metadata={"action": action} if action is not None else None,
            )
        )
        return cycle

    def add_causal_link(self, link: CausalLink) -> None:
        """Add an evidenced causal claim and retain its originating contexts."""
        self.causal_graph.add_link(link)
        contexts = self.contexts.add_causal_link(link)
        context_id = contexts[0].id if contexts else None
        self._record_provenance(
            ProvenanceRecord.from_artifact(
                link,
                ProvenanceStage.CAUSAL_LINK,
                context_id=context_id,
                evidence_ids=list(link.evidence_ids),
            )
        )

    def _record_provenance(self, record: ProvenanceRecord) -> None:
        """Attach a central provenance record; never overwrite existing data."""
        self.provenance.record(record)

    def provenance_for(self, entity_id: str) -> ProvenanceRecord | None:
        """Return the latest provenance record for an entity, if any."""
        return self.provenance.get(entity_id)

    def provenance_history(self, entity_id: str) -> list[ProvenanceRecord]:
        """Return the full provenance chain for an entity."""
        return self.provenance.history(entity_id)

    def validate_contexts(self) -> list[str]:
        """Verify that context references still resolve after cross-layer transitions."""
        return self.contexts.validate(self.graph, self.state)

    def revise_belief(self, belief_id: str) -> BeliefRevision:
        """Recompute confidence and uncertainty from all attached evidence."""
        belief = self.graph.get_belief(belief_id)
        if belief is None:
            raise KeyError(f"Unknown belief: {belief_id}")
        revision = self.belief_revision.revise(
            belief,
            self.graph.get_belief_evidence(belief_id),
        )
        self.state.add_belief(belief)
        return revision

    def check_consistency(self) -> ConsistencyReport:
        return self.consistency_checker.check(self.state.beliefs.values())

    def find_relation_conflicts(self) -> list[PolarityConflict]:
        """Every pair of typed relations in the ontology that assert the opposite.

        A typed relation is directional, so ``porosity --increases--> permeability``
        and ``porosity --reduces--> permeability`` cannot both be true. This scans
        the *graph* (not the beliefs) for such pairs, using the declared polarity
        of the relation types, and returns them as a preview -- it never edits the
        ontology. The confidence-carrying relations a text taught through
        :meth:`learn_extracted_relations` are exactly the ones this can catch.
        """
        return find_polarity_conflicts(self.ontology.relations.values())

    def resolve_conflict(self, conflict_index: int = 0) -> ConflictResolution:
        report = self.check_consistency()
        if conflict_index < 0 or conflict_index >= len(report.conflicts):
            raise IndexError("Unknown belief conflict.")
        return self.conflict_resolver.resolve(report.conflicts[conflict_index])

    def create_plan(
        self,
        initial_state: State,
        goal: Goal,
        actions: list[Action],
    ) -> Plan | None:
        return self.planner.create_plan(initial_state, goal, actions)

    def order_plan_steps(self, goal: Goal, steps: list[PlanStep]) -> list[PlanStep]:
        """Topologically order an explicit task plan for a goal."""
        return self.planner.order_steps(goal, steps)

    def evaluate_plan(
        self,
        plan: Plan,
        goal: Goal,
        observed_state: State,
    ) -> PlanEvaluation:
        return self.plan_evaluator.evaluate(plan, goal, observed_state)

    def decide(self, state: State, goal: Goal, actions: list[Action]) -> DecisionTrace:
        """Compare declared action alternatives; selection has no side effects."""
        return self.decision_engine.decide(state, goal, actions)

    def run_experiment(self, experiment: Experiment, source, belief: Belief | None = None, action: str | None = None):
        """Complete experiment -> prediction-error -> optional belief-learning loop."""
        result: ExperimentResult = self.experiment_runner.run(experiment, source)
        learning = self.learner.learn_from_prediction(belief, result.prediction_error, action) if belief is not None else None
        return result, learning

    def bind_entity_to_concept(self, entity_id: str, concept: Concept) -> None:
        """Ground an instance in the knowledge graph to a reusable meaning."""
        entity = self.graph.get_entity(entity_id)
        if entity is None:
            raise KeyError(f"Unknown entity: {entity_id}")
        if concept.id not in self.ontology.concepts:
            self.ontology.add_concept(concept)
        entity.metadata["concept_id"] = concept.id
        entity.touch()

    def introspect(self) -> MetacognitiveReport:
        return self.metacognition.assess(self.state)

    @property
    def identity(self) -> str:
        """The declared domain identity this system reasons from."""
        return domain_summary(self.metacognition.self_model)

    def infer_ontology_relation(self, source_label: str, target_label: str, relation_type: str) -> OntologyInference | None:
        """Return an explicit or derived relation between two named concepts.

        The relation need not be stored: ``OntologyReasoner`` composes the seeded
        relations to derive it, and the result carries its composing steps and a
        propagated confidence. Derived relations are never asserted into the graph.
        """
        sources = self.ontology.find_concepts(source_label)
        targets = self.ontology.find_concepts(target_label)
        if not sources or not targets:
            return None
        return self.ontology_reasoner.infer(self.ontology, sources[0].id, targets[0].id, relation_type)

    def derive_ontology_relations(self) -> tuple[OntologyInference, ...]:
        """Return every relation the seeded ontology entails but does not store."""
        return self.ontology_reasoner.derive(self.ontology)

    def analogize(self, base_key: str, target_key: str) -> Analogy:
        """Align two seeded disciplines by their relations, never by their names.

        The returned analogy carries its matched relations, the base relations it
        could *not* map, and the candidate inferences it suggests for the target.
        Nothing is asserted: an analogy proposes a hypothesis for the target.
        """
        return self.analogy_engine.between_disciplines(base_key, target_key)

    def analogies_for(self, target_key: str, limit: int = 5) -> tuple[Analogy, ...]:
        """Every discipline ranked as a meaningful analogy for ``target_key``."""
        return self.analogy_engine.rank_for(target_key, limit=limit)

    def analogize_concepts(self, base_label: str, target_label: str, hops: int = 1) -> Analogy:
        """Align two concepts by their relational neighbourhoods.

        This is the analogy over the project's real knowledge: the two concepts
        are compared by *how they are embedded in the graph* -- what measures
        them, what they affect, what they contain -- never by their names. The
        result reports what mapped, what did not, and the candidate inferences for
        the target; nothing is asserted.
        """
        return self.analogy_engine.between_concepts(base_label, target_label, hops)

    def analogous_concepts(self, label: str, limit: int = 5) -> tuple[Analogy, ...]:
        """The concepts most analogous to ``label`` by their relational structure."""
        return self.analogy_engine.neighbours_of(label, limit=limit)

    def recall_with_ontology(self, query: str, *, item_types: tuple[str, ...] = ("observation",), limit: int = 5) -> list[MemoryRecall]:
        """Recall memory items that connect to the query through ontology relations.

        Combines ordinary lexical/semantic recall with a bounded walk over the
        seeded (and derived) relations, so an item grounding a merely related
        concept is reachable even without a shared word. The returned recalls
        carry the relational score in ``semantic_similarity``.
        """
        self.memory.sync()
        allowed = set(item_types)
        items = {
            item.item_id: self.memory._text_for(item.content)
            for item in self.memory._items.values()
            if item.item_type in allowed
        }
        base = {
            recall.item.item_id: recall.relevance
            for recall in self.memory.recall(query, item_types=item_types, limit=max(limit * 4, self.memory.size))
        }
        matches = self.ontology_retriever.rank(items, query, base_scores=base, limit=limit)
        recalls: list[MemoryRecall] = []
        for match in matches:
            item = self.memory.get(match.item_id)
            if item is None:
                continue
            recalls.append(
                MemoryRecall(
                    item=item,
                    relevance=round(max(base.get(match.item_id, 0.0), match.score), 6),
                    activation=round(match.score, 6),
                    semantic_similarity=round(match.score, 6),
                    linked_relation=match.link,
                )
            )
        return recalls

    def learn_ontology_from_observation(self, text: str) -> OntologyLearning:
        """Extend the ontology with weak relations from an observed text.

        Records an ``associated_with`` relation between every pair of known
        concepts grounded in ``text``, unless the pair already has an explicit
        relation. Learning uses only concepts the ontology already holds, so no
        meaning is invented, and the weak relation never overrides seeded
        knowledge. The retriever cache is invalidated so later recall sees the
        new links.
        """
        learning = self.ontology_learner.observe(text)
        if learning.changed:
            self.ontology_retriever.invalidate()
        return learning

    def extract_relations(self, text: str) -> RelationExtraction:
        """Read typed candidate relations out of ``text`` without changing the graph.

        The extractor matches the sentence's own verb phrases onto the ontology's
        relation types (see :mod:`core.relation_extraction`), so a reader gets
        *which* concepts are related and *how*, not only that they co-occur. This
        is a read-only preview: :meth:`learn_extracted_relations` is what writes.
        """
        return self.relation_extractor.extract(text)

    def learn_extracted_relations(self, text: str) -> OntologyLearning:
        """Extract typed relations from ``text`` and fold them into the ontology.

        Each candidate joins the graph through :class:`OntologyLearner`, so it is
        bounded by the learner's ceiling and can never override a seeded relation,
        and both endpoints must already be concepts. The retriever cache is
        invalidated when anything changed, so later recall sees the new links.
        """
        learning = self.relation_extractor.apply(text)
        if learning.changed:
            self.ontology_retriever.invalidate()
        return learning

    def learn_extracted_relations_from_store(self, store: ChunkSource, *, limit: int | None = None) -> OntologyLearning:
        """Read typed relations from a knowledge store and fold them into the graph.

        Streams the store one chunk at a time (see
        :func:`core.relation_extraction.extract_from_store`), so a large ingested
        corpus is read without materialising it, and every relation still passes
        through the learner's ceiling and the known-concept rule.
        """
        extraction = extract_from_store(store, self.relation_extractor, limit=limit)
        added: list[tuple[str, str, str]] = []
        reinforced: list[tuple[str, str, float]] = []
        for relation in extraction.relations:
            learning = self.ontology_learner.observe_relation(
                relation.source, relation.target, relation.relation_type, relation.confidence
            )
            added.extend(learning.added)
            reinforced.extend(learning.reinforced)
        if added or reinforced:
            self.ontology_retriever.invalidate()
        return OntologyLearning(
            concepts=tuple(
                dict.fromkeys(
                    name
                    for relation in extraction.relations
                    for name in (relation.source, relation.target)
                )
            ),
            added=tuple(added),
            reinforced=tuple(reinforced),
            skipped=extraction.unmatched,
        )

    def decay_ontology_learning(self, amount: float | None = None) -> OntologyDecay:
        """Weaken learned ontology relations through disuse, dropping any that fade out.

        Seeded relations are untouched: only ``associated_with`` links learned from
        observations decay. The retriever cache is invalidated when anything changes.
        """
        decay = self.ontology_learner.decay(amount)
        if decay.changed:
            self.ontology_retriever.invalidate()
        return decay

    def reinforce_ontology_relation(self, source_label: str, target_label: str, amount: float | None = None) -> float:
        """Strengthen a learned relation between two concepts after successful use."""
        confidence = self.ontology_learner.reinforce(source_label, target_label, amount)
        self.ontology_retriever.invalidate()
        return confidence

    def feedback_ontology_recall(
        self,
        recall: MemoryRecall,
        *,
        useful: bool,
        amount: float | None = None,
    ) -> OntologyFeedback | None:
        """Credit or blame the learned link that produced a recall.

        A recall reached through a learned relation is reinforced when it turned
        out useful and weakened when it did not, so the graph is shaped by the
        outcomes of its own retrievals. Recalls with no learned link (direct or
        seeded) are left untouched, and seeded relations are never reshaped.
        """
        if recall.linked_relation is None:
            return None
        source_id, relation_type, target_id = recall.linked_relation
        relation = self.ontology_learner.relation_by_triple(source_id, relation_type, target_id)
        if relation is None or not self.ontology_learner.is_learned(relation.id):
            return None
        feedback = self.ontology_learner.apply_feedback(relation.id, useful=useful, amount=amount)
        self.ontology_retriever.invalidate()
        return feedback

    def explain_belief(self, belief_id: str) -> BeliefExplanation:
        belief = self.graph.get_belief(belief_id)
        if belief is None:
            raise KeyError(f"Unknown belief: {belief_id}")
        return self.introspection_service.explain_belief(
            belief,
            self.graph.get_belief_evidence(belief_id),
        )

    def assess_self_learning(self, curriculum: list[CurriculumItem], mastered: set[str]) -> SelfLearningReport:
        """Produce a next learning topic and reviewable improvement proposals."""
        quality = self.assess_quality()
        metrics = LearningMetrics.calculate(self.state, self.history)
        return self.self_learning.assess(curriculum, mastered, metrics.average_prediction_error, quality.memory_retrieval)

    def create_snapshot(self, name: str, persistence: Persistence) -> Snapshot:
        """Persist a verifiable graph-and-memory snapshot through a chosen adapter."""
        self.memory.sync()
        return KnowledgeStore(persistence).snapshot(
            name,
            self.graph,
            self.memory,
            self.state,
            self.contexts,
            self.causal_graph,
            self.provenance,
        )

    def restore_snapshot(self, name: str, persistence: Persistence) -> bool:
        """Restore a verified snapshot while preserving graph, memory, state, and contexts.

        The restore is committed as one controller-state swap. Every graph-bound
        consumer is rebuilt before the method returns, and a failure while
        rebinding restores the previous controller state rather than leaving a
        mixture of old and restored graph references.
        """
        restored = KnowledgeStore(persistence).restore_snapshot(name)
        if restored is None:
            return False

        previous = (
            self.graph,
            self.memory,
            self.state,
            self.contexts,
            self.causal_graph,
            self.provenance,
            self.loop,
            self.entity_manager,
            self.relation_manager,
            self.evidence_manager,
            self.knowledge_query,
            self.memory_retriever,
            self._learning_coordinator,
            getattr(self, "_proactive_mind", None),
        )
        new_memory: Any = restored.memory
        if self.long_term_memory is not None:
            new_memory = DurableCognitiveMemory(
                self.long_term_memory,
                local=restored.memory,
                session=self.memory_session,
            )
        try:
            self.graph = restored.graph
            self.memory = new_memory
            self.state = restored.state
            self.contexts = restored.contexts
            self.causal_graph = restored.causal_graph
            self.provenance = restored.provenance
            self._rebind_graph_consumers()
            if self.long_term_memory is not None and isinstance(
                self.memory, DurableCognitiveMemory
            ):
                self.memory.persist_local_items()
        except Exception:
            (
                self.graph,
                self.memory,
                self.state,
                self.contexts,
                self.causal_graph,
                self.provenance,
                self.loop,
                self.entity_manager,
                self.relation_manager,
                self.evidence_manager,
                self.knowledge_query,
                self.memory_retriever,
                self._learning_coordinator,
                proactive_mind,
            ) = previous
            self._proactive_mind = proactive_mind
            raise
        return True

    def _rebind_graph_consumers(self) -> None:
        """Point every graph-bound consumer at ``self.graph``.

        Restoring a snapshot replaces the graph object. Managers, the query
        engine, the retriever, the cognitive loop, the cached learning
        coordinator, and the proactive mind all retain graph references, so the
        controller must rebuild them together. Leaving any one behind creates a
        split-brain controller that writes to, or reads from, the old graph.
        """
        self.loop = CognitiveLoop(self.graph, self.memory, self.state)
        self.entity_manager = EntityManager(self.graph)
        self.relation_manager = RelationManager(self.graph)
        self.evidence_manager = EvidenceManager(self.graph)
        self.knowledge_query = KnowledgeQueryEngine(self.graph)
        self.memory_retriever = (
            MemoryRetriever(self.long_term_memory, graph=self.graph)
            if self.long_term_memory is not None
            else None
        )
        # A coordinator captured the old graph and old memory. Rebuild it on
        # the next learning() call, preserving its owner, store, and data root.
        self._learning_coordinator = None
        # The proactive mind captured the old causal graph.
        self._proactive_mind = None

    def explain(self, conclusion: str, evidence_ids: list[str] | None = None, reasoning_trace: ReasoningTrace | None = None, decision_trace: DecisionTrace | None = None, causal: tuple[str, ...] = ()) -> Explanation:
        evidence = [self.graph.evidence[item_id] for item_id in (evidence_ids or []) if item_id in self.graph.evidence]
        return self.explanation_engine.explain(conclusion, evidence, reasoning_trace, decision_trace, causal)

    def process(
        self,
        observation: Observation,
        belief: Belief,
        polarity: EvidencePolarity,
    ) -> CognitiveCycleResult:

        self.events.publish(
            EVENT_CYCLE_STARTED,
            {"observation": observation.id, "belief": belief.id},
        )
        loop_result = self.loop.observe(
            observation=observation,
            belief=belief,
            polarity=polarity,
        )

        if loop_result.evidence_id is None:
            raise RuntimeError("Cognitive loop did not produce evidence context.")
        evidence = self.graph.get_evidence(loop_result.evidence_id)
        if evidence is None:
            raise RuntimeError("Cognitive loop produced unregistered evidence.")
        context = self.contexts.start(observation, evidence, belief.id)

        self._record_provenance(
            ProvenanceRecord.from_artifact(
                observation,
                ProvenanceStage.OBSERVATION,
                context_id=context.id,
                evidence_ids=[evidence.id],
            )
        )
        self._record_provenance(
            ProvenanceRecord.from_artifact(
                evidence,
                ProvenanceStage.EVIDENCE,
                context_id=context.id,
                evidence_ids=[evidence.id],
                parent_ids=[observation.id],
            )
        )
        self._record_provenance(
            ProvenanceRecord.from_artifact(
                belief,
                ProvenanceStage.BELIEF,
                context_id=context.id,
                evidence_ids=[evidence.id],
                parent_ids=[evidence.id],
            )
        )

        trace = CognitiveTrace(
            observation_id=observation.id,
        )

        trace.set_belief(
            belief.id
        )

        for pattern in loop_result.patterns:
            trace.add_pattern(
                pattern.key
            )

        for hypothesis in loop_result.hypotheses:
            trace.add_hypothesis(
                hypothesis.id
            )

        for prediction in loop_result.predictions:
            trace.add_prediction(
                prediction.id
            )
            self.contexts.add_prediction(observation.id, prediction.id)
            self._record_provenance(
                ProvenanceRecord.from_artifact(
                    prediction,
                    ProvenanceStage.PREDICTION,
                    source=observation.source,
                    context_id=context.id,
                    evidence_ids=[evidence.id],
                    parent_ids=[belief.id],
                )
            )

        self.state.add_trace(
            trace
        )

        self.history.record(
            self.state
        )

        metrics = LearningMetrics.calculate(
            state=self.state,
            history=self.history,
        )

        evaluation = self.evaluator.evaluate(
            metrics
        )

        report = CognitiveReport.generate(
            state=self.state,
            metrics=metrics,
            evaluation=evaluation,
        )

        result = CognitiveCycleResult(
            loop_result=loop_result,
            metrics=metrics,
            evaluation=evaluation,
            report=report,
            context_id=context.id,
        )
        self.events.publish(
            EVENT_CYCLE_FINISHED,
            {"observation": observation.id, "belief": belief.id, "context": context.id},
        )
        return result

    def evaluate_prediction(
        self,
        prediction_id: str,
        belief: Belief,
        actual_result: float,
    ) -> CognitiveCycleResult:

        prediction = self.state.predictions.get(
            prediction_id
        )

        if prediction is None:
            raise KeyError(
                f"Unknown prediction: {prediction_id}"
            )

        prediction_error, _ = self.loop.evaluate_prediction(
            prediction=prediction,
            belief=belief,
            actual_result=actual_result,
        )
        context = self.contexts.add_prediction_error(prediction_error)

        self.history.record(
            self.state
        )

        metrics = LearningMetrics.calculate(
            state=self.state,
            history=self.history,
        )

        evaluation = self.evaluator.evaluate(
            metrics
        )

        report = CognitiveReport.generate(
            state=self.state,
            metrics=metrics,
            evaluation=evaluation,
        )

        return CognitiveCycleResult(
            loop_result=CognitiveLoopResult(
                observation=None,
                patterns=[],
                hypotheses=[],
                predictions=[prediction],
                prediction_errors=[
                    prediction_error
                ],
                learning_results=[],
                recalled_memories=[],
            ),
            metrics=metrics,
            evaluation=evaluation,
            report=report,
            context_id=context.id if context is not None else None,
        )

    # -- Autonomous cognitive layer (cognition/) ---------------------------
    # The proactive mind, the cognitive learning system, and the staged trainer
    # are built lazily and share this controller's own ontology and causal graph,
    # so the autonomous layer reasons over the *same* knowledge the answer path
    # does -- never a second graph. Nothing here is constructed until it is used,
    # so a caller that never touches it pays nothing.

    def proactive_mind(self):
        """The Proactive Mind over this controller's ontology (built once)."""
        mind = getattr(self, "_proactive_mind", None)
        if mind is None:
            from cognition.proactive_mind import ProactiveMind, load_scheduler_state
            from cognition.scheduler import ThoughtScheduler

            mind = ProactiveMind(
                self.ontology,
                causal_graph=self.causal_graph,
                scheduler=ThoughtScheduler(state=load_scheduler_state()),
            )
            self._proactive_mind = mind
        return mind

    def cognitive_learning(self):
        """The six-memory cognitive learning system (built once)."""
        learning = getattr(self, "_cognitive_learning", None)
        if learning is None:
            from cognition.learning_system import CognitiveLearningSystem

            learning = CognitiveLearningSystem()
            self._cognitive_learning = learning
        return learning

    def question_bank(self):
        """The mind's own question bank over this graph (built once).

        Two hundred distinct, non-repeating questions are drawn from it (see
        :mod:`cognition.question_bank`), built from the graph's own edges and the
        project's authored question sets -- so a question always names a relation
        the graph states or a topic the corpus covers.
        """
        bank = getattr(self, "_question_bank", None)
        if bank is None:
            from cognition.question_bank import build_bank

            bank = build_bank(self.ontology)
            self._question_bank = bank
        return bank

    def next_questions(self, *, count: int = 200, record: bool = False):
        """The next ``count`` questions the mind has not asked yet.

        Fresh questions are preferred and the batch never repeats within itself;
        when the bank is exhausted the least-recently-asked are re-offered. With
        ``record=True`` the returned questions are marked asked, so the next call
        starts where this one stopped.
        """
        from cognition.question_bank import QuestionLog, next_questions

        log = getattr(self, "_question_log", None)
        if log is None:
            log = QuestionLog()
            self._question_log = log
        return next_questions(self.ontology, count=count, log=log, record=record)

    def study(self, *, count: int = 200, on_turn=None, assistant=None, measure_indicators: bool = True):
        """Run one self-study session over the project's own knowledge.

        The mind asks ``count`` of its own questions, reads the grounded
        assistant's cited answer to each, folds what it reads into its memories,
        and returns a :class:`cognition.study.StudyResult` carrying every turn and
        a measured benefit report. ``on_turn`` is called with each
        :class:`cognition.study.StudyTurn` as it is produced, so a surface can
        stream the questions and answers live.
        """
        from cognition.study import StudySession

        session = StudySession(
            self,
            assistant=assistant,
            log=getattr(self, "_question_log", None),
            measure_indicators=measure_indicators,
        )
        return session.run(count=count, on_turn=on_turn)

    def think(self, *, goals: tuple[Goal, ...] = (), max_ideas: int | None = None):
        """Run one proactive thinking cycle and return its record."""
        return self.proactive_mind().cycle(goals=goals, max_ideas=max_ideas)

    def pending_ideas(self, *, limit: int = 20):
        """The ideas the mind has produced that are not yet facts."""
        return self.proactive_mind().pending_ideas(limit=limit)

    def cognitive_status(self) -> dict:
        """A readable snapshot of the autonomous layer (for the UI and CLI)."""
        return self.proactive_mind().status()

    def autonomous_curriculum(self):
        """The adaptive curriculum over the staged trainer (built once)."""
        curriculum = getattr(self, "_autonomous_curriculum", None)
        if curriculum is None:
            from cognition.curriculum import AutonomousCurriculum

            curriculum = AutonomousCurriculum()
            self._autonomous_curriculum = curriculum
        return curriculum

    def consolidate_learning(self):
        """Consolidate the learning system's raw experience into knowledge."""
        return self.cognitive_learning().consolidate()

    def metacognition_status(self) -> dict:
        """The mind's model of its own thinking (which strategies pay off)."""
        return self.proactive_mind().metacognition.status()

    # -- widening the mind's reach (knowledge depth) -----------------------
    # The cognition layer's "maximal knowledge" half: measure how much of the
    # project's own knowledge the graph holds, harvest typed relations from text
    # the project has ingested, and bridge disciplines. Every one of these reads
    # this controller's own ontology -- never a second graph -- and the only
    # writing path goes through the same bounded learner every other write uses.

    def knowledge_depth(self):
        """How much of the project's own knowledge the graph actually holds."""
        from cognition.knowledge_depth import knowledge_depth

        return knowledge_depth(self.ontology)

    def harvest_relations(self, *, limit: int | None = None, write: bool = False, store=None, on_progress=None):
        """Read typed relations from ingested text and (optionally) learn them.

        Delegates to :func:`cognition.knowledge_depth.harvest_relations`, so the
        extraction is the project's own pattern matcher and the write is bounded by
        the learner's ceiling. ``write=False`` is a preview.
        """
        from cognition.knowledge_depth import harvest_relations

        return harvest_relations(
            self, limit=limit, write=write, store=store, on_progress=on_progress
        )

    def discipline_bridges(self, *, source: str = "", target: str = "", max_hops: int = 3, limit: int = 5):
        """Shortest typed chains between one discipline's concepts and another's."""
        from cognition.knowledge_depth import discipline_bridges

        return discipline_bridges(
            self.ontology, source=source, target=target, max_hops=max_hops, limit=limit
        )

    def arabic_reach(self):
        """How far the project reaches in Arabic, over the graph and the bank."""
        from cognition.knowledge_depth import arabic_reach

        return arabic_reach(self.ontology, bank=self.question_bank())

    def asking_loop(
        self,
        *,
        student=None,
        teacher=None,
        count: int | None = None,
        on_turn=None,
        learn_relations: bool = True,
    ):
        """The learner-asks-the-teacher loop over this controller's own knowledge.

        **Fayd Al-Ruh the learner** invents a question, the linked model -- **Fayd
        Al-Ruh the teacher** -- answers it, the answer is verified against *this*
        controller's graph and folded into *this* controller's cognitive learning,
        and the loop continues with a different question until the caller stops it
        or ``count`` is reached. The loop is built over the controller's own
        ontology, learning system, and bounded relation learner, so it can never
        create a second graph or a second memory.

        ``student`` and ``teacher`` are :class:`cognition.teacher_student.ModelBackend`
        s; the defaults are the project's own trained model (the learner) and a
        real local model (the teacher). A caller with its own mouths passes
        :class:`cognition.backends.AssistantBackend` wrappers instead.
        """
        from cognition.asking import AskingLoop
        from cognition.backends import build_backends
        from cognition.question_bank import QuestionLog

        if student is None or teacher is None:
            default_student, default_teacher = build_backends()
            student = student or default_student
            teacher = teacher or default_teacher
        if teacher is None:
            raise ValueError(
                "No teacher model is available. Install one (see `python -m cli models`)."
            )
        # A durable log of what has been asked, so the loop does not repeat a
        # question across runs either (created once, like next_questions' own).
        log = getattr(self, "_question_log", None)
        if log is None:
            log = QuestionLog()
            self._question_log = log
        return AskingLoop(
            student,
            teacher,
            ontology=self.ontology,
            learning=self.cognitive_learning(),
            learn_relations=self.learn_extracted_relations if learn_relations else None,
            questions=self.question_bank(),
            log=log,
            on_turn=on_turn,
        )

    # -- Phase 1: the cognitive core's services ----------------------------

    def integrate_knowledge(self, claim: KnowledgeClaim):
        """Validate and store one claim through the one controlled path.

        This is the public face of :class:`~core.knowledge_integration.KnowledgeIntegrator`:
        the claim is validated (structure, semantics, evidence, contradiction,
        temporal), and -- only if it is *storable* -- written into the graph
        transactionally. A rejected or unsupported claim is reported, never
        stored; a conflicting claim is stored **beside** the one it opposes, with
        the conflict reported. The controller publishes the outcome on its event
        bus, so an observer sees every integration without being called.
        """
        record = self.knowledge_integrator.integrate(claim, self.graph)
        if record.stored:
            self.events.publish(
                EVENT_KNOWLEDGE_INTEGRATED,
                {
                    "claim": record.claim,
                    "relation": record.relation_id,
                    "verdict": record.verdict,
                    "conflict": record.conflict,
                },
            )
        else:
            self.events.publish(
                EVENT_KNOWLEDGE_REJECTED,
                {"claim": record.claim, "verdict": record.verdict, "error": record.error},
            )
        return record

    def validate_claim(self, claim: KnowledgeClaim) -> ValidationResult:
        """Validate a claim **without writing it** -- the read-only half."""
        return self.knowledge_validator.validate(claim, graph=self.graph)

    def query(self) -> KnowledgeQueryEngine:
        """The read surface over the graph (entity, relation, path, evidence)."""
        return self.knowledge_query

    def cognitive_core_status(self) -> dict:
        """A snapshot of the Phase-1 core: events, resources, and graph counts."""
        return {
            "events": self.events.describe(),
            "resources": self.resource_governor.snapshot(),
            "graph": self.knowledge_query.statistics(),
            "integrator": self.knowledge_integrator.describe(),
        }

    # -- Phase 2: the long-term memory -------------------------------------

    def remember(
        self,
        content: str,
        *,
        kind: MemoryKind | str = MemoryKind.EPISODIC,
        summary: str = "",
        source: str = "system",
        source_reference: str = "",
        confidence: float = 0.5,
        importance: float = 0.5,
        entities: tuple[str, ...] = (),
        relations: tuple[tuple[str, str, str], ...] = (),
        evidence_ids: tuple[str, ...] = (),
        task_refs: tuple[str, ...] = (),
        tags: tuple[str, ...] = (),
        metadata: dict | None = None,
        record_id: str | None = None,
        created_at: datetime | None = None,
        valid_from: datetime | None = None,
        valid_until: datetime | None = None,
    ) -> MemoryRecord | None:
        """Capture one memory into the durable long-term memory.

        Returns ``None`` when no long-term memory is attached (a controller built
        without one behaves exactly as before), so a caller can call it
        unconditionally. The capture is published on the event bus, so an
        observer sees every memory without being called.

        ``record_id`` and the timestamps are the supported lifecycle fields a
        caller may supply; verification is deliberately **not** a capture
        parameter -- only an explicit verify call may trust a record.
        """
        lifecycle: dict[str, Any] = {
            "record_id": record_id,
            "created_at": created_at,
            "valid_from": valid_from,
            "valid_until": valid_until,
        }
        if self.memory_session is not None:
            record = self.memory_session.remember(
                content,
                kind=kind,
                summary=summary,
                source=source,
                source_reference=source_reference,
                confidence=confidence,
                importance=importance,
                entities=entities,
                relations=relations,
                evidence_ids=evidence_ids,
                task_refs=task_refs,
                tags=tags,
                metadata=metadata,
                **lifecycle,
            )
        elif self.long_term_memory is None:
            return None
        else:
            record = self.long_term_memory.capture(
                content,
                kind=kind,
                summary=summary,
                source=source,
                source_reference=source_reference,
                confidence=confidence,
                importance=importance,
                entities=entities,
                relations=relations,
                evidence_ids=evidence_ids,
                task_refs=task_refs,
                tags=tags,
                metadata=metadata,
                **lifecycle,
            )
        if isinstance(self.memory, DurableCognitiveMemory):
            self.memory.adopt(record)
        self._publish_memory(
            EVENT_MEMORY_STORED,
            {"record_id": record.record_id, "kind": record.kind.value, "source": record.source},
        )
        return record

    def recall(
        self,
        query: str,
        *,
        kinds: tuple[MemoryKind | str, ...] | None = None,
        limit: int = 20,
        include_archived: bool = False,
    ):
        """Retrieve the memories most relevant to ``query``.

        Returns an empty report when no long-term memory is attached, so the
        method is safe to call on any controller.
        """
        if self.memory_session is not None:
            return self.memory_session.recall(
                query, kinds=kinds, limit=limit, include_archived=include_archived
            )
        if self.memory_retriever is None:
            from core.memory_retrieval import RetrievalReport

            return RetrievalReport(query=query)
        return self.memory_retriever.retrieve(
            query, kinds=kinds, limit=limit, include_archived=include_archived
        )

    def consolidate_memory(self, *, minimum_importance: float = 0.5):
        """Promote the working memory worth keeping into episodic memory."""
        if self.long_term_memory is None:
            from core.long_term_memory import PromotionReport

            return PromotionReport()
        if self.memory_session is not None:
            report = self.memory_session.promote_working(
                minimum_importance=minimum_importance
            )
        else:
            report = self.long_term_memory.promote_working(
                minimum_importance=minimum_importance
            )
        self.memory.sync()
        if report.changed:
            self._publish_memory(
                EVENT_MEMORY_CONSOLIDATED,
                {"promoted": list(report.promoted)},
            )
        return report

    def long_term_memory_status(self) -> dict:
        """A snapshot of the long-term memory, or an honest "not attached"."""
        if self.long_term_memory is None:
            return {"attached": False, "reason": "no long-term memory is attached."}
        status = self.long_term_memory.status()
        return {
            "attached": True,
            "owner": status.owner,
            "counts": status.counts,
            "working": status.working,
            "archived": status.archived,
            "schema_version": status.schema_version,
        }

    # -- Phase 3: cognitive and experience-based learning ------------------

    def learning(
        self,
        *,
        data_root: str | None = None,
        store=None,
    ):
        """This controller's learning coordinator (built once, lazily).

        The coordinator reuses this controller's own graph, ontology, learner,
        validator, integrator, and long-term memory, so learning acts on the
        **same** knowledge the rest of the architecture reads -- never a second
        graph. ``data_root``/``store`` are the test seam: a test passes a temporary
        folder so no real data is touched.
        """
        if self._learning_coordinator is None:
            from core.learning_coordinator import LearningCoordinator

            owner = (
                self.memory_session.actor
                if self.memory_session is not None
                else "fayd_al_ruh"
            )
            self._learning_coordinator = LearningCoordinator(
                owner,
                graph=self.graph,
                ontology=self.ontology,
                learner=self.ontology_learner,
                memory=self.long_term_memory,
                store=store or self._learning_store,
                data_root=data_root or self._learning_data_root,
                session=self.memory_session,
            )
        return self._learning_coordinator

    def learn_knowledge(self, text: str, *, source: str = "system", source_reference: str = "", confidence: float = 0.5):
        """Learn a knowledge item through the Phase-1 core (validate, then store)."""
        result = self.learning().learn_knowledge(
            text, source=source, source_reference=source_reference, confidence=confidence
        )
        self._publish_learning(result)
        return result

    def learn_claim(self, claim: KnowledgeClaim, *, source: str | None = None, source_reference: str = ""):
        """Learn one structured claim through the one controlled path."""
        result = self.learning().learn_claim(claim, source=source, source_reference=source_reference)
        self._publish_learning(result)
        return result

    def learn_experience(self, experience):
        """Capture and evaluate one experience through the Phase-2 memory."""
        result = self.learning().learn_experience(experience)
        self._publish_learning(result)
        return result

    def record_feedback(self, kind: str, subject: str, **kwargs):
        """Process one feedback record (explicit or inferred)."""
        return self.learning().record_feedback(kind, subject, **kwargs)

    def extract_learning_patterns(self, *, limit: int = 500):
        """Extract versioned procedures from the stored experiences."""
        result = self.learning().extract_patterns(limit=limit)
        if result.changed:
            self._publish_learning(result)
        return result

    def learning_status(self) -> dict:
        """A snapshot of the Phase-3 learning system, or an honest "not built"."""
        if self._learning_coordinator is None:
            return {"built": False, "reason": "no learning coordinator has been used yet."}
        status = self._learning_coordinator.status()
        return {
            "built": True,
            "owner": status.owner,
            "events": status.events,
            "counts": status.counts,
            "procedures": status.procedures,
            "trusted_procedures": status.trusted_procedures,
            "lessons": status.lessons,
            "feedback": status.feedback,
            "version": status.version,
        }

    def _publish_learning(self, result) -> None:
        """Forward a learning act onto the event bus, so it is observable."""
        events = getattr(self, "events", None)
        if events is None:
            return
        for event in getattr(result, "events", ()):
            events.publish(
                "learning.recorded",
                {"kind": event.kind, "target": event.target, "outcome": event.outcome},
            )

    def _on_resource_decision(self, decision) -> None:
        """Forward a *deferral* onto the event bus, so a wait is visible."""
        if not decision.granted:
            self.events.publish(
                EVENT_RESOURCE_DEFERRED,
                {"label": decision.label, "reason": decision.reason.value, "detail": decision.detail},
            )

    def _on_integration(self, record) -> None:
        """Forward a learned relation onto the event bus (a knowledge event)."""
        if record.stored and record.relation_id:
            self.events.publish(
                EVENT_RELATION_LEARNED,
                {"claim": record.claim, "relation": record.relation_id},
            )
