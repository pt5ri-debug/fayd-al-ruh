/**
 * The authenticated, same-origin interactive conversation surface.
 *
 * This is deliberately separate from `desktop-call.ts` and the read-only
 * operation contract: these operations change state, are owner-scoped, and are
 * authenticated by an **HttpOnly session cookie** minted by the loopback
 * Python server. React never sees the cookie, a token, a bearer header, or an
 * owner id; the browser sends the cookie automatically with
 * `credentials: 'same-origin'`.
 *
 * Every route is fixed. A caller cannot pass a URL, an operation name, an
 * owner, a model, or a token. The operation names are the DA-03 chat/character
 * names the Python bridge serves, plus the grounded ``knowledge.ask`` answer.
 * ``knowledge.ask`` is a cited conversation turn, not the raw corpus search the
 * owner decision D-C keeps excluded.
 */

import { DESKTOP_CONTRACT_VERSION, createRequestId } from '@/lib/backend/contract'

export const CHAT_NEW_SESSION_PATH = '/api/chat/new_session'
export const CHAT_SEND_MESSAGE_PATH = '/api/chat/send_message'
export const CHAT_GET_SESSION_PATH = '/api/chat/get_session'
export const CHAT_LIST_SESSIONS_PATH = '/api/chat/list_sessions'
export const CHARACTERS_LIST_AVAILABLE_PATH = '/api/characters/list_available'
export const CHARACTERS_SELECT_PATH = '/api/characters/select'
export const MAX_FACT_CHARS = 2_000

export const CHARACTERS_RUNTIME_PATH = '/api/characters/runtime'
export const CHARACTERS_DETAIL_PATH = '/api/characters/detail'
export const CHARACTERS_REMEMBER_PATH = '/api/characters/remember'
export const KNOWLEDGE_ASK_PATH = '/api/knowledge/ask'
export const LEARNING_CATALOG_PATH = '/api/learning/catalog'
export const LEARNING_LESSON_PATH = '/api/learning/lesson'
export const LEARNING_START_PATH = '/api/learning/start'
export const LEARNING_ANSWER_PATH = '/api/learning/answer'
export const LEARNING_PROGRESS_PATH = '/api/learning/progress'
export const LEARNING_RESUME_PATH = '/api/learning/resume'

export type InteractiveOperation =
  | 'chat.new_session'
  | 'chat.send_message'
  | 'chat.get_session'
  | 'chat.list_sessions'
  | 'characters.list_available'
  | 'characters.select'
  | 'characters.runtime'
  | 'characters.detail'
  | 'characters.remember'
  | 'knowledge.ask'
  | 'learning.catalog'
  | 'learning.lesson'
  | 'learning.start'
  | 'learning.answer'
  | 'learning.progress'
  | 'learning.resume'

export type InteractiveState = 'success' | 'unavailable' | 'unauthorized' | 'invalid' | 'failed'

export interface InteractiveError {
  readonly code: string
  readonly message: string
  readonly retryable: boolean
  readonly category: string
}

export interface InteractiveResult<T> {
  readonly state: InteractiveState
  readonly result: T | null
  readonly error: InteractiveError | null
  readonly requestId: string | null
}

export interface ChatCharacter {
  readonly key: string
  readonly name: string
  readonly role: string
  readonly mouth: string
  readonly private: boolean
  readonly available: boolean
  readonly reason: string
}

export interface ChatMessage {
  readonly id: string
  readonly role: 'user' | 'assistant'
  readonly text: string
  readonly citations: readonly string[]
  readonly created_at: string
}

export interface ChatSession {
  readonly character: string
  readonly characters: readonly ChatCharacter[]
  readonly history: readonly ChatMessage[]
}

export interface ChatReply extends ChatSession {
  readonly conversation_id: string
  readonly answer_model: string
  readonly provenance: string
  readonly citations: readonly string[]
  readonly used_web: boolean
  readonly learned: boolean
  readonly context_note: string
}

export interface KnowledgeAnswer extends ChatReply {
  readonly answer_text: string
  readonly relation_facts: readonly string[]
  readonly relation_conflicts: readonly string[]
  readonly inferred: readonly string[]
  readonly connections: readonly string[]
  readonly causal_paths: readonly string[]
  readonly confidence: number
  readonly confidence_note: string
  readonly reasoning_trace: string
}

export interface CharacterRuntimeRow {
  readonly key: string
  readonly name: string
  readonly role: string
  readonly mouth: string
  readonly private: boolean
  readonly available: boolean
  readonly reason: string
  readonly ready: boolean
  readonly readiness: 'ready' | 'model-missing' | 'needs-key' | 'private'
  readonly readiness_detail: string
  readonly readiness_hint: string
  readonly model: string
  readonly model_key: string
  readonly facts: number
  readonly exchanges: number
  readonly records: number
  readonly active: boolean
}

export interface CharacterConversationSummary {
  readonly id: string
  readonly messages: number
  readonly active_character: string
}

export interface CharactersRuntimeSnapshot {
  readonly active: string
  readonly conversation: CharacterConversationSummary
  readonly characters: readonly CharacterRuntimeRow[]
}

export interface CharacterMemoryStats {
  readonly facts: number
  readonly exchanges: number
  readonly records: number
  readonly episodic: number
  readonly semantic: number
  readonly procedural: number
  readonly durable_total: number
  readonly all_total: number
}

export interface CharacterMemoryEntry {
  readonly kind: string
  readonly text: string
  readonly provenance: string
  readonly at: string
  readonly store: string
  readonly record_id: string
  readonly confidence: number
  readonly verification: string
}

export interface CharacterMemoryView {
  readonly allowed: boolean
  readonly reason: string
  readonly stats: CharacterMemoryStats
  readonly entries: readonly CharacterMemoryEntry[]
}

export interface CharacterLearningRecord {
  readonly record_id: string
  readonly status: string
  readonly text: string
  readonly source_type: string
  readonly confidence: number
  readonly created_at: string
}

export interface CharacterLearningView {
  readonly allowed: boolean
  readonly reason: string
  readonly stats: {
    readonly total: number
    readonly by_status: Readonly<Record<string, number>>
    readonly by_source: Readonly<Record<string, number>>
    readonly latest: string
  }
  readonly records: readonly CharacterLearningRecord[]
}

export interface CharacterConfigView {
  readonly name: string
  readonly description: string
  readonly role: string
  readonly active: boolean
  readonly personality: {
    readonly traits: readonly string[]
    readonly communication_style: string
    readonly reasoning_style: string
    readonly formality: number
    readonly emotional_expression: number
    readonly response_length: string
    readonly preferred_language: string
    readonly rules: readonly string[]
    readonly objectives: readonly string[]
  }
  readonly model: {
    readonly key: string
    readonly provider: string
    readonly model: string
    readonly temperature: number
    readonly top_p: number
    readonly context_length: number
    readonly max_tokens: number
    readonly active: boolean
  }
  readonly voice: {
    readonly engine: string
    readonly voice: string
    readonly language: string
    readonly speed: number
    readonly pitch: number
    readonly volume: number
    readonly active: boolean
  }
  readonly learning: {
    readonly enabled: boolean
    readonly mode: string
    readonly learn_from_model: boolean
    readonly learn_from_internet: boolean
    readonly effective_sharing: boolean
  }
  readonly knowledge: {
    readonly limit: number
    readonly max_chars: number
    readonly passage_chars: number
    readonly effective_training: boolean
  }
}

export interface CharacterDetail {
  readonly active: string
  readonly conversation: CharacterConversationSummary
  readonly character: CharacterRuntimeRow
  readonly config: CharacterConfigView | null
  readonly memory: CharacterMemoryView
  readonly learning: CharacterLearningView
  readonly created?: boolean
}

export interface LearningProgram {
  readonly key: string
  readonly title: string
  readonly title_ar: string
  readonly course_count: number
  readonly lesson_count: number
}

export interface LearningCourse {
  readonly key: string
  readonly title: string
  readonly title_ar: string
  readonly category: string
  readonly category_ar: string
  readonly concept_count: number
  readonly relation_count: number
  readonly lesson_count: number
  readonly exercise_count: number
}

export interface LearningCatalog {
  readonly programs: readonly LearningProgram[]
  readonly courses: readonly LearningCourse[]
  readonly summary: {
    readonly programs: number
    readonly courses: number
    readonly lessons: number
    readonly exercises: number
  }
}

export interface LearningObjective {
  readonly label: string
  readonly label_ar: string
}

export interface LearningReference {
  readonly key: string
  readonly title: string
  readonly title_ar: string
  readonly definition: string
  readonly formulas: readonly string[]
  readonly procedures: readonly string[]
  readonly standards: readonly string[]
}

export interface LearningExercise {
  readonly id: string
  readonly prompt: string
  readonly prompt_ar: string
  readonly options: readonly { readonly id: string; readonly label: string }[]
  readonly relation_type: string
  readonly citation: string
}

export interface LearningFeedback {
  readonly correct: boolean
  readonly selected: string
  readonly expected: string
  readonly explanation: string
  readonly explanation_ar: string
  readonly citation: string
}

export interface LearningSessionView {
  readonly session_id: string
  readonly course_key: string
  readonly course_title: string
  readonly status: 'active' | 'completed'
  readonly score: number
  readonly answered: number
  readonly total: number
  readonly percent: number
  readonly created_at: string
  readonly updated_at: string
  readonly exercise: LearningExercise | null
  readonly feedback: LearningFeedback | null
  readonly completed?: boolean
}

export interface LearningSessionSummary {
  readonly session_id: string
  readonly course_key: string
  readonly course_title: string
  readonly status: 'active' | 'completed'
  readonly score: number
  readonly answered: number
  readonly total: number
  readonly percent: number
  readonly created_at: string
  readonly updated_at: string
}

export interface LearningProgress {
  readonly sessions: readonly LearningSessionSummary[]
  readonly summary: {
    readonly sessions: number
    readonly completed: number
    readonly average_percent: number
  }
}

export interface LearningLesson {
  readonly course: {
    readonly key: string
    readonly title: string
    readonly title_ar: string
    readonly category: string
    readonly category_ar: string
  }
  readonly objectives: readonly LearningObjective[]
  readonly sections: readonly {
    readonly key: string
    readonly title: string
    readonly lines: readonly { readonly text: string; readonly text_ar: string }[]
  }[]
  readonly references: readonly LearningReference[]
  readonly exercises: readonly LearningExercise[]
}

interface RequestOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
}

const DEFAULT_TIMEOUT_MS = 60_000
const MAX_MESSAGE_CHARS = 4_000

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'string')
}

function isCharacter(value: unknown): value is ChatCharacter {
  return (
    isObject(value) &&
    typeof value.key === 'string' &&
    typeof value.name === 'string' &&
    typeof value.role === 'string' &&
    typeof value.mouth === 'string' &&
    typeof value.private === 'boolean' &&
    typeof value.available === 'boolean' &&
    typeof value.reason === 'string'
  )
}

function isMessage(value: unknown): value is ChatMessage {
  return (
    isObject(value) &&
    typeof value.id === 'string' &&
    (value.role === 'user' || value.role === 'assistant') &&
    typeof value.text === 'string' &&
    isStringArray(value.citations) &&
    typeof value.created_at === 'string'
  )
}

function parseSession(value: unknown): ChatSession | null {
  if (!isObject(value) || typeof value.character !== 'string') return null
  if (!Array.isArray(value.characters) || !value.characters.every(isCharacter)) return null
  if (!Array.isArray(value.history) || !value.history.every(isMessage)) return null
  return {
    character: value.character,
    characters: value.characters,
    history: value.history,
  }
}

function parseReply(value: unknown): ChatReply | null {
  const session = parseSession(value)
  if (session === null || !isObject(value)) return null
  if (typeof value.conversation_id !== 'string') return null
  if (typeof value.answer_model !== 'string') return null
  if (typeof value.provenance !== 'string') return null
  if (!isStringArray(value.citations)) return null
  if (typeof value.used_web !== 'boolean') return null
  if (typeof value.learned !== 'boolean') return null
  if (typeof value.context_note !== 'string') return null
  return {
    ...session,
    conversation_id: value.conversation_id,
    answer_model: value.answer_model,
    provenance: value.provenance,
    citations: value.citations,
    used_web: value.used_web,
    learned: value.learned,
    context_note: value.context_note,
  }
}

function parseKnowledgeAnswer(value: unknown): KnowledgeAnswer | null {
  const reply = parseReply(value)
  if (reply === null || !isObject(value)) return null
  if (typeof value.answer_text !== 'string') return null
  if (!isStringArray(value.relation_facts)) return null
  if (!isStringArray(value.relation_conflicts)) return null
  if (!isStringArray(value.inferred)) return null
  if (!isStringArray(value.connections)) return null
  if (!isStringArray(value.causal_paths)) return null
  if (typeof value.confidence !== 'number' || !Number.isFinite(value.confidence)) return null
  if (typeof value.confidence_note !== 'string') return null
  if (typeof value.reasoning_trace !== 'string') return null
  return {
    ...reply,
    answer_text: value.answer_text,
    relation_facts: value.relation_facts,
    relation_conflicts: value.relation_conflicts,
    inferred: value.inferred,
    connections: value.connections,
    causal_paths: value.causal_paths,
    confidence: value.confidence,
    confidence_note: value.confidence_note,
    reasoning_trace: value.reasoning_trace,
  }
}

function parseSessions(value: unknown): { sessions: readonly string[] } | null {
  if (!isObject(value) || !isStringArray(value.sessions)) return null
  return { sessions: value.sessions }
}

function parseCharacters(value: unknown): { characters: readonly ChatCharacter[] } | null {
  if (!isObject(value) || !Array.isArray(value.characters)) return null
  if (!value.characters.every(isCharacter)) return null
  return { characters: value.characters }
}

function isNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function isCountRecord(value: unknown): value is Record<string, number> {
  return isObject(value) && Object.values(value).every(isNumber)
}

function isCharacterRuntimeRow(value: unknown): value is CharacterRuntimeRow {
  return (
    isObject(value) &&
    typeof value.key === 'string' &&
    typeof value.name === 'string' &&
    typeof value.role === 'string' &&
    typeof value.mouth === 'string' &&
    typeof value.private === 'boolean' &&
    typeof value.available === 'boolean' &&
    typeof value.reason === 'string' &&
    typeof value.ready === 'boolean' &&
    (value.readiness === 'ready' ||
      value.readiness === 'model-missing' ||
      value.readiness === 'needs-key' ||
      value.readiness === 'private') &&
    typeof value.readiness_detail === 'string' &&
    typeof value.readiness_hint === 'string' &&
    typeof value.model === 'string' &&
    typeof value.model_key === 'string' &&
    isNumber(value.facts) &&
    isNumber(value.exchanges) &&
    isNumber(value.records) &&
    typeof value.active === 'boolean'
  )
}

function parseConversationSummary(value: unknown): CharacterConversationSummary | null {
  if (!isObject(value) || typeof value.id !== 'string') return null
  if (!isNumber(value.messages) || typeof value.active_character !== 'string') return null
  return {
    id: value.id,
    messages: value.messages,
    active_character: value.active_character,
  }
}

function parseCharactersRuntime(value: unknown): CharactersRuntimeSnapshot | null {
  if (!isObject(value) || typeof value.active !== 'string') return null
  const conversation = parseConversationSummary(value.conversation)
  if (conversation === null) return null
  if (!Array.isArray(value.characters) || !value.characters.every(isCharacterRuntimeRow)) {
    return null
  }
  return {
    active: value.active,
    conversation,
    characters: value.characters,
  }
}

function parseMemoryStats(value: unknown): CharacterMemoryStats | null {
  if (!isObject(value)) return null
  if (
    !isNumber(value.facts) ||
    !isNumber(value.exchanges) ||
    !isNumber(value.records) ||
    !isNumber(value.episodic) ||
    !isNumber(value.semantic) ||
    !isNumber(value.procedural) ||
    !isNumber(value.durable_total) ||
    !isNumber(value.all_total)
  ) {
    return null
  }
  return {
    facts: value.facts,
    exchanges: value.exchanges,
    records: value.records,
    episodic: value.episodic,
    semantic: value.semantic,
    procedural: value.procedural,
    durable_total: value.durable_total,
    all_total: value.all_total,
  }
}

function isMemoryEntry(value: unknown): value is CharacterMemoryEntry {
  return (
    isObject(value) &&
    typeof value.kind === 'string' &&
    typeof value.text === 'string' &&
    typeof value.provenance === 'string' &&
    typeof value.at === 'string' &&
    typeof value.store === 'string' &&
    typeof value.record_id === 'string' &&
    isNumber(value.confidence) &&
    typeof value.verification === 'string'
  )
}

function parseMemoryView(value: unknown): CharacterMemoryView | null {
  if (!isObject(value) || typeof value.allowed !== 'boolean') return null
  if (typeof value.reason !== 'string') return null
  const stats = parseMemoryStats(value.stats)
  if (stats === null || !Array.isArray(value.entries) || !value.entries.every(isMemoryEntry)) {
    return null
  }
  return { allowed: value.allowed, reason: value.reason, stats, entries: value.entries }
}

function isLearningRecord(value: unknown): value is CharacterLearningRecord {
  return (
    isObject(value) &&
    typeof value.record_id === 'string' &&
    typeof value.status === 'string' &&
    typeof value.text === 'string' &&
    typeof value.source_type === 'string' &&
    isNumber(value.confidence) &&
    typeof value.created_at === 'string'
  )
}

function parseLearningView(value: unknown): CharacterLearningView | null {
  if (!isObject(value) || typeof value.allowed !== 'boolean') return null
  if (typeof value.reason !== 'string' || !isObject(value.stats)) return null
  const stats = value.stats
  if (
    !isNumber(stats.total) ||
    !isCountRecord(stats.by_status) ||
    !isCountRecord(stats.by_source) ||
    typeof stats.latest !== 'string'
  ) {
    return null
  }
  if (!Array.isArray(value.records) || !value.records.every(isLearningRecord)) return null
  return {
    allowed: value.allowed,
    reason: value.reason,
    stats: {
      total: stats.total,
      by_status: stats.by_status,
      by_source: stats.by_source,
      latest: stats.latest,
    },
    records: value.records,
  }
}

function parseConfigView(value: unknown): CharacterConfigView | null {
  if (!isObject(value)) return null
  if (
    typeof value.name !== 'string' ||
    typeof value.description !== 'string' ||
    typeof value.role !== 'string' ||
    typeof value.active !== 'boolean' ||
    !isObject(value.personality) ||
    !isObject(value.model) ||
    !isObject(value.voice) ||
    !isObject(value.learning) ||
    !isObject(value.knowledge)
  ) {
    return null
  }
  const personality = value.personality
  const model = value.model
  const voice = value.voice
  const learning = value.learning
  const knowledge = value.knowledge
  if (
    !isStringArray(personality.traits) ||
    typeof personality.communication_style !== 'string' ||
    typeof personality.reasoning_style !== 'string' ||
    !isNumber(personality.formality) ||
    !isNumber(personality.emotional_expression) ||
    typeof personality.response_length !== 'string' ||
    typeof personality.preferred_language !== 'string' ||
    !isStringArray(personality.rules) ||
    !isStringArray(personality.objectives) ||
    typeof model.key !== 'string' ||
    typeof model.provider !== 'string' ||
    typeof model.model !== 'string' ||
    !isNumber(model.temperature) ||
    !isNumber(model.top_p) ||
    !isNumber(model.context_length) ||
    !isNumber(model.max_tokens) ||
    typeof model.active !== 'boolean' ||
    typeof voice.engine !== 'string' ||
    typeof voice.voice !== 'string' ||
    typeof voice.language !== 'string' ||
    !isNumber(voice.speed) ||
    !isNumber(voice.pitch) ||
    !isNumber(voice.volume) ||
    typeof voice.active !== 'boolean' ||
    typeof learning.enabled !== 'boolean' ||
    typeof learning.mode !== 'string' ||
    typeof learning.learn_from_model !== 'boolean' ||
    typeof learning.learn_from_internet !== 'boolean' ||
    typeof learning.effective_sharing !== 'boolean' ||
    !isNumber(knowledge.limit) ||
    !isNumber(knowledge.max_chars) ||
    !isNumber(knowledge.passage_chars) ||
    typeof knowledge.effective_training !== 'boolean'
  ) {
    return null
  }
  return {
    name: value.name,
    description: value.description,
    role: value.role,
    active: value.active,
    personality: {
      traits: personality.traits,
      communication_style: personality.communication_style,
      reasoning_style: personality.reasoning_style,
      formality: personality.formality,
      emotional_expression: personality.emotional_expression,
      response_length: personality.response_length,
      preferred_language: personality.preferred_language,
      rules: personality.rules,
      objectives: personality.objectives,
    },
    model: {
      key: model.key,
      provider: model.provider,
      model: model.model,
      temperature: model.temperature,
      top_p: model.top_p,
      context_length: model.context_length,
      max_tokens: model.max_tokens,
      active: model.active,
    },
    voice: {
      engine: voice.engine,
      voice: voice.voice,
      language: voice.language,
      speed: voice.speed,
      pitch: voice.pitch,
      volume: voice.volume,
      active: voice.active,
    },
    learning: {
      enabled: learning.enabled,
      mode: learning.mode,
      learn_from_model: learning.learn_from_model,
      learn_from_internet: learning.learn_from_internet,
      effective_sharing: learning.effective_sharing,
    },
    knowledge: {
      limit: knowledge.limit,
      max_chars: knowledge.max_chars,
      passage_chars: knowledge.passage_chars,
      effective_training: knowledge.effective_training,
    },
  }
}

function parseCharacterDetail(value: unknown): CharacterDetail | null {
  if (!isObject(value) || typeof value.active !== 'string') return null
  const conversation = parseConversationSummary(value.conversation)
  if (conversation === null) return null
  if (!isCharacterRuntimeRow(value.character)) return null
  const config = value.config === null ? null : parseConfigView(value.config)
  if (value.config !== null && config === null) return null
  const memory = parseMemoryView(value.memory)
  if (memory === null) return null
  const learning = parseLearningView(value.learning)
  if (learning === null) return null
  return {
    active: value.active,
    conversation,
    character: value.character,
    config,
    memory,
    learning,
    ...(typeof value.created === 'boolean' ? { created: value.created } : {}),
  }
}

function parseLearningCatalog(value: unknown): LearningCatalog | null {
  if (!isObject(value)) return null
  if (!Array.isArray(value.programs) || !Array.isArray(value.courses)) return null
  const programs = value.programs.filter((item): item is LearningProgram =>
    isObject(item) &&
    typeof item.key === 'string' &&
    typeof item.title === 'string' &&
    typeof item.title_ar === 'string' &&
    isNumber(item.course_count) &&
    isNumber(item.lesson_count),
  )
  const courses = value.courses.filter((item): item is LearningCourse =>
    isObject(item) &&
    typeof item.key === 'string' &&
    typeof item.title === 'string' &&
    typeof item.title_ar === 'string' &&
    typeof item.category === 'string' &&
    typeof item.category_ar === 'string' &&
    isNumber(item.concept_count) &&
    isNumber(item.relation_count) &&
    isNumber(item.lesson_count) &&
    isNumber(item.exercise_count),
  )
  if (programs.length !== value.programs.length || courses.length !== value.courses.length) return null
  if (!isObject(value.summary)) return null
  const summary = value.summary
  if (
    !isNumber(summary.programs) ||
    !isNumber(summary.courses) ||
    !isNumber(summary.lessons) ||
    !isNumber(summary.exercises)
  ) {
    return null
  }
  return {
    programs,
    courses,
    summary: {
      programs: summary.programs,
      courses: summary.courses,
      lessons: summary.lessons,
      exercises: summary.exercises,
    },
  }
}

function parseExercise(value: unknown): LearningExercise | null {
  if (!isObject(value)) return null
  if (typeof value.id !== 'string' || typeof value.prompt !== 'string') return null
  if (typeof value.prompt_ar !== 'string' || typeof value.relation_type !== 'string') return null
  if (typeof value.citation !== 'string' || !Array.isArray(value.options)) return null
  const options = value.options.filter(
    (item): item is { id: string; label: string } =>
      isObject(item) && typeof item.id === 'string' && typeof item.label === 'string',
  )
  if (options.length !== value.options.length || options.length < 2) return null
  return {
    id: value.id,
    prompt: value.prompt,
    prompt_ar: value.prompt_ar,
    options,
    relation_type: value.relation_type,
    citation: value.citation,
  }
}

function parseFeedback(value: unknown): LearningFeedback | null {
  if (!isObject(value)) return null
  if (
    typeof value.correct !== 'boolean' ||
    typeof value.selected !== 'string' ||
    typeof value.expected !== 'string' ||
    typeof value.explanation !== 'string' ||
    typeof value.explanation_ar !== 'string' ||
    typeof value.citation !== 'string'
  ) {
    return null
  }
  return {
    correct: value.correct,
    selected: value.selected,
    expected: value.expected,
    explanation: value.explanation,
    explanation_ar: value.explanation_ar,
    citation: value.citation,
  }
}

function parseSessionView(value: unknown): LearningSessionView | null {
  if (!isObject(value)) return null
  if (
    typeof value.session_id !== 'string' ||
    typeof value.course_key !== 'string' ||
    typeof value.course_title !== 'string' ||
    (value.status !== 'active' && value.status !== 'completed') ||
    !isNumber(value.score) ||
    !isNumber(value.answered) ||
    !isNumber(value.total) ||
    !isNumber(value.percent) ||
    typeof value.created_at !== 'string' ||
    typeof value.updated_at !== 'string'
  ) {
    return null
  }
  const exercise = value.exercise === null ? null : parseExercise(value.exercise)
  if (value.exercise !== null && exercise === null) return null
  const feedback = value.feedback === null ? null : parseFeedback(value.feedback)
  if (value.feedback !== null && feedback === null) return null
  return {
    session_id: value.session_id,
    course_key: value.course_key,
    course_title: value.course_title,
    status: value.status,
    score: value.score,
    answered: value.answered,
    total: value.total,
    percent: value.percent,
    created_at: value.created_at,
    updated_at: value.updated_at,
    exercise,
    feedback,
    ...(typeof value.completed === 'boolean' ? { completed: value.completed } : {}),
  }
}

function parseLearningLesson(value: unknown): LearningLesson | null {
  if (!isObject(value) || !isObject(value.course)) return null
  const course = value.course
  if (
    typeof course.key !== 'string' ||
    typeof course.title !== 'string' ||
    typeof course.title_ar !== 'string' ||
    typeof course.category !== 'string' ||
    typeof course.category_ar !== 'string'
  ) {
    return null
  }
  if (!Array.isArray(value.objectives) || !Array.isArray(value.sections)) return null
  if (!Array.isArray(value.references) || !Array.isArray(value.exercises)) return null
  const objectives = value.objectives.filter(
    (item): item is LearningObjective =>
      isObject(item) && typeof item.label === 'string' && typeof item.label_ar === 'string',
  )
  if (objectives.length !== value.objectives.length) return null
  const sections = value.sections.filter(
    (item): item is LearningLesson['sections'][number] =>
      isObject(item) &&
      typeof item.key === 'string' &&
      typeof item.title === 'string' &&
      Array.isArray(item.lines) &&
      item.lines.every(
        (line) => isObject(line) && typeof line.text === 'string' && typeof line.text_ar === 'string',
      ),
  )
  if (sections.length !== value.sections.length) return null
  const references = value.references.filter(
    (item): item is LearningReference =>
      isObject(item) &&
      typeof item.key === 'string' &&
      typeof item.title === 'string' &&
      typeof item.title_ar === 'string' &&
      typeof item.definition === 'string' &&
      isStringArray(item.formulas) &&
      isStringArray(item.procedures) &&
      isStringArray(item.standards),
  )
  if (references.length !== value.references.length) return null
  const exercises = value.exercises.map(parseExercise)
  if (exercises.some((exercise) => exercise === null)) return null
  return {
    course: {
      key: course.key,
      title: course.title,
      title_ar: course.title_ar,
      category: course.category,
      category_ar: course.category_ar,
    },
    objectives,
    sections,
    references,
    exercises: exercises as LearningExercise[],
  }
}

function parseLearningProgress(value: unknown): LearningProgress | null {
  if (!isObject(value) || !Array.isArray(value.sessions) || !isObject(value.summary)) return null
  const sessions = value.sessions.filter((item): item is LearningSessionSummary =>
    isObject(item) &&
    typeof item.session_id === 'string' &&
    typeof item.course_key === 'string' &&
    typeof item.course_title === 'string' &&
    (item.status === 'active' || item.status === 'completed') &&
    isNumber(item.score) &&
    isNumber(item.answered) &&
    isNumber(item.total) &&
    isNumber(item.percent) &&
    typeof item.created_at === 'string' &&
    typeof item.updated_at === 'string',
  )
  if (sessions.length !== value.sessions.length) return null
  const summary = value.summary
  if (!isNumber(summary.sessions) || !isNumber(summary.completed) || !isNumber(summary.average_percent)) {
    return null
  }
  return {
    sessions,
    summary: {
      sessions: summary.sessions,
      completed: summary.completed,
      average_percent: summary.average_percent,
    },
  }
}

function errorFor(status: number, payload: unknown): InteractiveError {
  if (isObject(payload) && isObject(payload.error)) {
    const error = payload.error
    if (typeof error.code === 'string' && typeof error.message === 'string') {
      return {
        code: error.code,
        message: error.message,
        retryable: Boolean(error.retryable),
        category: typeof error.category === 'string' ? error.category : 'failed',
      }
    }
  }
  if (status === 401 || status === 403) {
    return {
      code: 'AUTH_REQUIRED',
      message: 'The interactive session is not authorized. Reopen the Conversation workspace.',
      retryable: false,
      category: 'unauthorized',
    }
  }
  if (status === 400 || status === 422) {
    return {
      code: 'INVALID_REQUEST',
      message: 'The conversation request was not valid.',
      retryable: false,
      category: 'invalid',
    }
  }
  return {
    code: status >= 500 ? 'UNAVAILABLE' : 'FAILED',
    message: 'The Python conversation engine did not answer.',
    retryable: status >= 500 || status === 429,
    category: status >= 500 ? 'unavailable' : 'failed',
  }
}

function stateFor(error: InteractiveError): InteractiveState {
  if (error.category === 'unauthorized') return 'unauthorized'
  if (error.category === 'unavailable') return 'unavailable'
  if (error.category === 'invalid') return 'invalid'
  return 'failed'
}

async function callInteractive<T>(
  path: string,
  operation: InteractiveOperation,
  payload: Readonly<Record<string, unknown>>,
  parse: (value: unknown) => T | null,
  options: RequestOptions = {},
): Promise<InteractiveResult<T>> {
  const requestId = createRequestId()
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS
  const fetcher = options.fetcher ?? globalThis.fetch?.bind(globalThis)
  if (!fetcher) {
    return {
      state: 'unavailable',
      result: null,
      error: {
        code: 'NOT_CONNECTED',
        message: 'This browser has no fetch implementation, so the conversation cannot run.',
        retryable: true,
        category: 'unavailable',
      },
      requestId,
    }
  }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  const onAbort = () => controller.abort()
  if (options.signal?.aborted) {
    clearTimeout(timer)
    return {
      state: 'failed',
      result: null,
      error: { code: 'CANCELLED', message: 'The message was cancelled.', retryable: false, category: 'failed' },
      requestId,
    }
  }
  options.signal?.addEventListener('abort', onAbort, { once: true })
  try {
    const response = await fetcher(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        contract_version: DESKTOP_CONTRACT_VERSION,
        operation,
        request_id: requestId,
        timeout_ms: timeoutMs,
        payload: { ...payload },
      }),
      credentials: 'same-origin',
      cache: 'no-store',
      referrerPolicy: 'no-referrer',
      signal: controller.signal,
    })
    let body: unknown = null
    try {
      body = await response.json()
    } catch {
      body = null
    }
    if (!response.ok) {
      const error = errorFor(response.status, body)
      return { state: stateFor(error), result: null, error, requestId }
    }
    if (
      !isObject(body) ||
      body.contract_version !== DESKTOP_CONTRACT_VERSION ||
      body.operation !== operation ||
      body.request_id !== requestId ||
      body.ok !== true
    ) {
      return {
        state: 'invalid',
        result: null,
        error: {
          code: 'INVALID_RESPONSE',
          message: 'The Python response did not match the interactive conversation contract.',
          retryable: false,
          category: 'invalid',
        },
        requestId,
      }
    }
    const parsed = parse(body.result)
    if (parsed === null) {
      return {
        state: 'invalid',
        result: null,
        error: {
          code: 'INVALID_RESPONSE',
          message: 'The Python response did not match the documented result shape.',
          retryable: false,
          category: 'invalid',
        },
        requestId,
      }
    }
    return { state: 'success', result: parsed, error: null, requestId }
  } catch (error) {
    const aborted = options.signal?.aborted || (error instanceof Error && error.name === 'AbortError')
    return {
      state: aborted ? 'failed' : 'unavailable',
      result: null,
      error: aborted
        ? {
            code: 'TIMEOUT',
            message: 'The conversation engine did not answer before the timeout.',
            retryable: true,
            category: 'unavailable',
          }
        : {
            code: 'NOT_CONNECTED',
            message: 'The Python conversation service is not reachable from this workspace.',
            retryable: true,
            category: 'unavailable',
          },
      requestId,
    }
  } finally {
    clearTimeout(timer)
    options.signal?.removeEventListener('abort', onAbort)
  }
}

export function startNewChat(options: RequestOptions = {}): Promise<InteractiveResult<ChatSession>> {
  return callInteractive(CHAT_NEW_SESSION_PATH, 'chat.new_session', {}, parseSession, options)
}

export function getChatSession(options: RequestOptions = {}): Promise<InteractiveResult<ChatSession>> {
  return callInteractive(CHAT_GET_SESSION_PATH, 'chat.get_session', {}, parseSession, options)
}

export function sendChatMessage(
  message: string,
  character: string,
  options: RequestOptions = {},
): Promise<InteractiveResult<ChatReply>> {
  const text = message.trim()
  if (!text) {
    return Promise.resolve({
      state: 'invalid',
      result: null,
      error: { code: 'EMPTY_MESSAGE', message: 'Type a message before sending.', retryable: false, category: 'invalid' },
      requestId: null,
    })
  }
  if (text.length > MAX_MESSAGE_CHARS) {
    return Promise.resolve({
      state: 'invalid',
      result: null,
      error: {
        code: 'MESSAGE_TOO_LONG',
        message: `A message may be at most ${MAX_MESSAGE_CHARS} characters.`,
        retryable: false,
        category: 'invalid',
      },
      requestId: null,
    })
  }
  return callInteractive(
    CHAT_SEND_MESSAGE_PATH,
    'chat.send_message',
    { message: text, character },
    parseReply,
    options,
  )
}

export function askKnowledge(
  question: string,
  options: RequestOptions = {},
): Promise<InteractiveResult<KnowledgeAnswer>> {
  const text = question.trim()
  if (!text) {
    return Promise.resolve({
      state: 'invalid',
      result: null,
      error: {
        code: 'EMPTY_QUESTION',
        message: 'Type a knowledge question before asking.',
        retryable: false,
        category: 'invalid',
      },
      requestId: null,
    })
  }
  if (text.length > MAX_MESSAGE_CHARS) {
    return Promise.resolve({
      state: 'invalid',
      result: null,
      error: {
        code: 'QUESTION_TOO_LONG',
        message: `A knowledge question may be at most ${MAX_MESSAGE_CHARS} characters.`,
        retryable: false,
        category: 'invalid',
      },
      requestId: null,
    })
  }
  return callInteractive(
    KNOWLEDGE_ASK_PATH,
    'knowledge.ask',
    { question: text },
    parseKnowledgeAnswer,
    options,
  )
}

export function selectChatCharacter(
  character: string,
  options: RequestOptions = {},
): Promise<InteractiveResult<ChatSession>> {
  return callInteractive(
    CHARACTERS_SELECT_PATH,
    'characters.select',
    { character },
    parseSession,
    options,
  )
}

export function listChatCharacters(
  options: RequestOptions = {},
): Promise<InteractiveResult<{ characters: readonly ChatCharacter[] }>> {
  return callInteractive(
    CHARACTERS_LIST_AVAILABLE_PATH,
    'characters.list_available',
    {},
    parseCharacters,
    options,
  )
}

export function listChatSessions(
  options: RequestOptions = {},
): Promise<InteractiveResult<{ sessions: readonly string[] }>> {
  return callInteractive(CHAT_LIST_SESSIONS_PATH, 'chat.list_sessions', {}, parseSessions, options)
}

let sessionBootstrap: Promise<InteractiveError | null> | null = null

async function ensureInteractiveSession(): Promise<InteractiveError | null> {
  if (sessionBootstrap) return sessionBootstrap
  sessionBootstrap = (async () => {
    const existing = await getChatSession()
    if (existing.state === 'success') return null
    const opened = await startNewChat()
    return opened.state === 'success' ? null : opened.error
  })().finally(() => {
    sessionBootstrap = null
  })
  return sessionBootstrap
}

/**
 * Read the live Characters runtime from Python.
 *
 * The interactive cookie is opened on demand, exactly like Conversation and
 * Learning, so a fresh Characters tab can read real memory and learning counts
 * without first visiting Conversation.
 */
export async function loadCharactersRuntime(
  options: RequestOptions = {},
): Promise<InteractiveResult<CharactersRuntimeSnapshot>> {
  const sessionError = await ensureInteractiveSession()
  if (sessionError) {
    return { state: stateFor(sessionError), result: null, error: sessionError, requestId: null }
  }
  return callInteractive(
    CHARACTERS_RUNTIME_PATH,
    'characters.runtime',
    {},
    parseCharactersRuntime,
    options,
  )
}

export async function loadCharacterDetail(
  character: string,
  query = '',
  options: RequestOptions = {},
): Promise<InteractiveResult<CharacterDetail>> {
  const sessionError = await ensureInteractiveSession()
  if (sessionError) {
    return { state: stateFor(sessionError), result: null, error: sessionError, requestId: null }
  }
  return callInteractive(
    CHARACTERS_DETAIL_PATH,
    'characters.detail',
    { character, query },
    parseCharacterDetail,
    options,
  )
}

export async function rememberCharacterFact(
  character: string,
  fact: string,
  options: RequestOptions = {},
): Promise<InteractiveResult<CharacterDetail>> {
  const text = fact.trim()
  if (!text) {
    return Promise.resolve({
      state: 'invalid',
      result: null,
      error: { code: 'EMPTY_FACT', message: 'Type a fact to remember.', retryable: false, category: 'invalid' },
      requestId: null,
    })
  }
  if (text.length > MAX_FACT_CHARS) {
    return Promise.resolve({
      state: 'invalid',
      result: null,
      error: {
        code: 'FACT_TOO_LONG',
        message: `A fact may be at most ${MAX_FACT_CHARS} characters.`,
        retryable: false,
        category: 'invalid',
      },
      requestId: null,
    })
  }
  const sessionError = await ensureInteractiveSession()
  if (sessionError) {
    return { state: stateFor(sessionError), result: null, error: sessionError, requestId: null }
  }
  return callInteractive(
    CHARACTERS_REMEMBER_PATH,
    'characters.remember',
    { character, fact: text },
    parseCharacterDetail,
    options,
  )
}

/**
 * Read the real learning catalog from the authored curriculum.
 *
 * The interactive cookie is opened on demand, exactly like the conversation
 * workspace: a fresh Learning tab can start an activity without first visiting
 * Conversation.
 */
export async function loadLearningCatalog(
  options: RequestOptions = {},
): Promise<InteractiveResult<LearningCatalog>> {
  const sessionError = await ensureInteractiveSession()
  if (sessionError) {
    return { state: stateFor(sessionError), result: null, error: sessionError, requestId: null }
  }
  return callInteractive(
    LEARNING_CATALOG_PATH,
    'learning.catalog',
    {},
    parseLearningCatalog,
    options,
  )
}

export async function loadLearningLesson(
  course: string,
  language: 'en' | 'ar',
  options: RequestOptions = {},
): Promise<InteractiveResult<LearningLesson>> {
  return callInteractive(
    LEARNING_LESSON_PATH,
    'learning.lesson',
    { course, language },
    parseLearningLesson,
    options,
  )
}

export async function startLearning(
  course: string,
  language: 'en' | 'ar',
  options: RequestOptions = {},
): Promise<InteractiveResult<LearningSessionView>> {
  return callInteractive(
    LEARNING_START_PATH,
    'learning.start',
    { course, language },
    parseSessionView,
    options,
  )
}

export async function answerLearning(
  sessionId: string,
  exerciseId: string,
  optionId: string,
  options: RequestOptions = {},
): Promise<InteractiveResult<LearningSessionView>> {
  return callInteractive(
    LEARNING_ANSWER_PATH,
    'learning.answer',
    { session_id: sessionId, exercise_id: exerciseId, option_id: optionId },
    parseSessionView,
    options,
  )
}

export async function loadLearningProgress(
  options: RequestOptions = {},
): Promise<InteractiveResult<LearningProgress>> {
  return callInteractive(
    LEARNING_PROGRESS_PATH,
    'learning.progress',
    {},
    parseLearningProgress,
    options,
  )
}

export async function resumeLearning(
  sessionId: string,
  options: RequestOptions = {},
): Promise<InteractiveResult<LearningSessionView>> {
  return callInteractive(
    LEARNING_RESUME_PATH,
    'learning.resume',
    { session_id: sessionId },
    parseSessionView,
    options,
  )
}
