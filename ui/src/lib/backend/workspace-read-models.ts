import type { AppInfoResult } from '@/lib/backend/app-info'
import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import { invokeApprovedOperation, type ApprovedOperation } from '@/lib/runtime'

/**
 * Safe, backend-backed read models for the seven workspaces.
 *
 * Every operation here is read-only and owner-free. The parsers reject any
 * extra field, any unknown state, and any result that does not match the exact
 * public shape. No token, token path, memory record, or character-private
 * detail is accepted by these types.
 */

export const HOME_STATUS_OPERATION = 'home.status' as const
export const CONVERSATION_STATUS_OPERATION = 'conversation.status' as const
export const MEMORY_STATUS_OPERATION = 'memory.status' as const
export const LEARNING_STATUS_OPERATION = 'learning.status' as const
export const CHARACTERS_CATALOG_OPERATION = 'characters.catalog' as const
export const STUDIOS_STATUS_OPERATION = 'studios.status' as const
export const SETTINGS_STATUS_OPERATION = 'settings.status' as const
export const KNOWLEDGE_SEARCH_OPERATION = 'knowledge.search' as const
export const LEARNING_CURRICULUM_OPERATION = 'learning.curriculum' as const

export type LocalApiState =
  | 'disabled'
  | 'stopped'
  | 'running'
  | 'starting'
  | 'stopping'
  | 'unavailable'
  | 'failed'

export type FeatureState = 'available' | 'missing_packages' | 'needs_system' | 'unavailable'
export type CharacterScope = 'shareable' | 'private' | 'project'
export type StudioState =
  | 'available'
  | 'missing_packages'
  | 'needs_system'
  | 'unavailable'
  | 'gated'
  | 'empty'
export type ServiceState = 'connected' | 'unavailable'
export type ConversationState =
  | 'available'
  | 'runtime_missing'
  | 'no_model'
  | 'unavailable'
  | 'approval_required'
  | 'blocked'

export interface LocalApiStatus {
  readonly enabled: boolean
  readonly config_valid: boolean
  readonly state: LocalApiState
  readonly running: boolean
  readonly ready: boolean
  readonly managed: boolean
  readonly host: '' | '127.0.0.1' | '::1'
  readonly port: number
  readonly token_provisioned: boolean
  readonly token_valid: boolean
}

export interface CharacterCatalogEntry {
  readonly key: string
  readonly name: string
  readonly role: string
  readonly scope: CharacterScope
}

export interface HomeStatusResult {
  readonly app: AppInfoResult
  readonly local_api: LocalApiStatus
  readonly summaries: {
    readonly characters: {
      readonly total: number
      readonly shareable: number
      readonly private: number
      readonly project: number
    }
    readonly memory_categories: number
    readonly learning_kinds: number
    readonly studios: {
      readonly total: number
      readonly available: number
      readonly gated: number
    }
    readonly features: { readonly available: number; readonly total: number }
  }
  readonly services: { readonly health: ServiceState; readonly readiness: ServiceState }
}

export interface ConversationStatusResult {
  readonly services: readonly {
    readonly key: string
    readonly state: ConversationState
    readonly owner_scoped: boolean
    readonly blocked_by: '' | 'D-07'
  }[]
  readonly boundaries: {
    readonly token_in_react: false
    readonly history_exposed: false
    readonly owner_selected: false
  }
}

export interface MemoryStatusResult {
  readonly storage: { readonly present: boolean; readonly schema_version: number }
  readonly categories: readonly { readonly key: string; readonly durable: boolean }[]
  readonly knowledge: { readonly base_present: boolean; readonly index_present: boolean }
  readonly access: {
    readonly owner_scoped_reads: 'blocked_by_d07'
    readonly private_owner_excluded: true
  }
}

export interface LearningStatusResult {
  readonly storage: { readonly present: boolean; readonly schema_version: number }
  readonly kinds: readonly { readonly key: string }[]
  readonly training: { readonly state: FeatureState }
  readonly privacy: {
    readonly shareable_owners: number
    readonly private_owners: number
    readonly private_owner_excluded: true
  }
  readonly aggregate: {
    readonly available: boolean
    readonly owner_scoped_reads: 'blocked_by_d07'
  }
}

export interface StudioStatusResult {
  readonly studios: readonly {
    readonly key: string
    readonly state: StudioState
    readonly feature: string
  }[]
}

export interface KnowledgeHit {
  readonly title: string
  readonly snippet: string
  readonly source: string
  readonly category: string
  readonly score: number
}

export interface KnowledgeSearchResult {
  readonly query: string
  readonly available: boolean
  readonly results: readonly KnowledgeHit[]
}

export interface CurriculumCourse {
  readonly key: string
  readonly label: string
  readonly category: string
  readonly concepts: number
  readonly relations: number
}

export interface LearningCurriculumResult {
  readonly courses: readonly CurriculumCourse[]
  readonly categories: readonly { readonly label: string; readonly courses: number }[]
  readonly summary: {
    readonly courses: number
    readonly concepts: number
    readonly relations: number
  }
}

export interface SettingsStatusResult {
  readonly app: AppInfoResult
  readonly local_api: LocalApiStatus
  readonly features: { readonly available: number; readonly total: number }
  readonly data: {
    readonly data_root_present: boolean
    readonly memory_store_present: boolean
    readonly learning_store_present: boolean
    readonly knowledge_base_present: boolean
  }
}

export interface ReadModelOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
  readonly payload?: Readonly<Record<string, unknown>>
}

type LoaderOptions = ReadModelOptions

const APP_INFO_KEYS = new Set([
  'name',
  'version',
  'packaging',
  'python_version',
  'default_interface',
  'offline',
])
const LOCAL_API_KEYS = new Set([
  'enabled',
  'config_valid',
  'state',
  'running',
  'ready',
  'managed',
  'host',
  'port',
  'token_provisioned',
  'token_valid',
])
const LOCAL_API_STATES = new Set<LocalApiState>([
  'disabled',
  'stopped',
  'running',
  'starting',
  'stopping',
  'unavailable',
  'failed',
])
const SERVICE_STATES = new Set<ServiceState>(['connected', 'unavailable'])
const FEATURE_STATES = new Set<FeatureState>([
  'available',
  'missing_packages',
  'needs_system',
  'unavailable',
])
const CHARACTER_KEYS = new Set(['key', 'name', 'role', 'scope'])
const CHARACTER_SCOPES = new Set<CharacterScope>(['shareable', 'private', 'project'])
const MEMORY_KEYS = new Set(['storage', 'categories', 'knowledge', 'access'])
const MEMORY_STORAGE_KEYS = new Set(['present', 'schema_version'])
const MEMORY_CATEGORY_KEYS = new Set(['key', 'durable'])
const MEMORY_KNOWLEDGE_KEYS = new Set(['base_present', 'index_present'])
const MEMORY_ACCESS_KEYS = new Set(['owner_scoped_reads', 'private_owner_excluded'])
const LEARNING_KEYS = new Set(['storage', 'kinds', 'training', 'privacy', 'aggregate'])
const LEARNING_STORAGE_KEYS = new Set(['present', 'schema_version'])
const LEARNING_KIND_KEYS = new Set(['key'])
const LEARNING_TRAINING_KEYS = new Set(['state'])
const LEARNING_PRIVACY_KEYS = new Set([
  'shareable_owners',
  'private_owners',
  'private_owner_excluded',
])
const LEARNING_AGGREGATE_KEYS = new Set(['available', 'owner_scoped_reads'])
const STUDIOS_KEYS = new Set(['studios'])
const STUDIO_KEYS = new Set(['key', 'state', 'feature'])
const STUDIO_STATES = new Set<StudioState>([
  'available',
  'missing_packages',
  'needs_system',
  'unavailable',
  'gated',
  'empty',
])
const CONVERSATION_KEYS = new Set(['services', 'boundaries'])
const CONVERSATION_SERVICE_KEYS = new Set(['key', 'state', 'owner_scoped', 'blocked_by'])
const CONVERSATION_STATES = new Set<ConversationState>([
  'available',
  'runtime_missing',
  'no_model',
  'unavailable',
  'approval_required',
  'blocked',
])
const CONVERSATION_BOUNDARY_KEYS = new Set([
  'token_in_react',
  'history_exposed',
  'owner_selected',
])
const HOME_KEYS = new Set(['app', 'local_api', 'summaries', 'services'])
const HOME_SUMMARY_KEYS = new Set([
  'characters',
  'memory_categories',
  'learning_kinds',
  'studios',
  'features',
])
const HOME_CHARACTER_SUMMARY_KEYS = new Set(['total', 'shareable', 'private', 'project'])
const HOME_STUDIO_SUMMARY_KEYS = new Set(['total', 'available', 'gated'])
const HOME_FEATURE_SUMMARY_KEYS = new Set(['available', 'total'])
const SETTINGS_KEYS = new Set(['app', 'local_api', 'features', 'data'])
const SETTINGS_FEATURE_KEYS = new Set(['available', 'total'])
const SETTINGS_DATA_KEYS = new Set([
  'data_root_present',
  'memory_store_present',
  'learning_store_present',
  'knowledge_base_present',
])
const KNOWLEDGE_SEARCH_KEYS = new Set(['query', 'available', 'results'])
const KNOWLEDGE_HIT_KEYS = new Set(['title', 'snippet', 'source', 'category', 'score'])
const CURRICULUM_KEYS = new Set(['courses', 'categories', 'summary'])
const CURRICULUM_COURSE_KEYS = new Set(['key', 'label', 'category', 'concepts', 'relations'])
const CURRICULUM_CATEGORY_KEYS = new Set(['label', 'courses'])
const CURRICULUM_SUMMARY_KEYS = new Set(['courses', 'concepts', 'relations'])

const CATALOG_KEYS = ['sources', 'ultron', 'vision', 'banner', 'natasha', 'hakeem', 'cloud', 'model']
const MEMORY_CATEGORIES: readonly { key: string; durable: boolean }[] = [
  { key: 'working', durable: false },
  { key: 'episodic', durable: true },
  { key: 'semantic', durable: true },
  { key: 'procedural', durable: true },
]
const LEARNING_KINDS = ['knowledge', 'experience', 'feedback', 'pattern', 'procedure', 'rollback']
const STUDIO_KEYS_ORDER = [
  'code',
  'presentation',
  'docs',
  'knowledge',
  'training',
  'scene',
  'romance',
  'workplace',
]
const CONVERSATION_KEYS_ORDER = [
  'grounded_answers',
  'local_model_answers',
  'cloud_answers',
  'message_submission',
  'conversation_history',
]

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function exactKeys(value: unknown, keys: ReadonlySet<string>): value is Record<string, unknown> {
  return isPlainObject(value) && Object.keys(value).length === keys.size && Object.keys(value).every((key) => keys.has(key))
}

function isText(value: unknown, maximum = 240): value is string {
  return typeof value === 'string' && value.length >= 1 && value.length <= maximum
}

function isBool(value: unknown): value is boolean {
  return typeof value === 'boolean'
}

function isInt(value: unknown, minimum = 0, maximum = 100): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= minimum && value <= maximum
}

function parseAppInfo(value: unknown): AppInfoResult | null {
  if (!exactKeys(value, APP_INFO_KEYS)) return null
  if (!isText(value.name, 64) || !isText(value.version, 64)) return null
  if (value.packaging !== 'source' && value.packaging !== 'frozen') return null
  if (!isText(value.python_version, 8)) return null
  if (value.default_interface !== 'tkinter') return null
  if (value.offline !== 'enforced' && value.offline !== 'requested' && value.offline !== 'not_enforced') {
    return null
  }
  return {
    name: value.name,
    version: value.version,
    packaging: value.packaging,
    python_version: value.python_version,
    default_interface: 'tkinter',
    offline: value.offline,
  }
}

function parseLocalApi(value: unknown): LocalApiStatus | null {
  if (!exactKeys(value, LOCAL_API_KEYS)) return null
  if (!isBool(value.enabled) || !isBool(value.config_valid)) return null
  if (!LOCAL_API_STATES.has(value.state as LocalApiState)) return null
  if (!isBool(value.running) || !isBool(value.ready) || !isBool(value.managed)) return null
  if (value.host !== '' && value.host !== '127.0.0.1' && value.host !== '::1') return null
  if (!isInt(value.port, 0, 65_535)) return null
  if (!isBool(value.token_provisioned) || !isBool(value.token_valid)) return null
  return {
    enabled: value.enabled,
    config_valid: value.config_valid,
    state: value.state as LocalApiState,
    running: value.running,
    ready: value.ready,
    managed: value.managed,
    host: value.host,
    port: value.port,
    token_provisioned: value.token_provisioned,
    token_valid: value.token_valid,
  }
}

function parseFeatureSummary(value: unknown): { available: number; total: number } | null {
  if (!exactKeys(value, HOME_FEATURE_SUMMARY_KEYS)) return null
  if (!isInt(value.available, 0, 64) || !isInt(value.total, 0, 64)) return null
  if (value.available > value.total) return null
  return { available: value.available, total: value.total }
}

function parseHomeStatus(value: unknown): HomeStatusResult | null {
  if (!exactKeys(value, HOME_KEYS)) return null
  const app = parseAppInfo(value.app)
  const localApi = parseLocalApi(value.local_api)
  if (!app || !localApi) return null
  if (!exactKeys(value.summaries, HOME_SUMMARY_KEYS)) return null
  const summaries = value.summaries
  if (!exactKeys(summaries.characters, HOME_CHARACTER_SUMMARY_KEYS)) return null
  const characterSummary = summaries.characters as Record<string, unknown>
  if (!Object.values(characterSummary).every((item) => isInt(item, 0, 64))) return null
  const characters = characterSummary as {
    total: number
    shareable: number
    private: number
    project: number
  }
  if (characters.total !== characters.shareable + characters.private + characters.project) return null
  if (!isInt(summaries.memory_categories, 0, 16) || !isInt(summaries.learning_kinds, 0, 16)) return null
  if (!exactKeys(summaries.studios, HOME_STUDIO_SUMMARY_KEYS)) return null
  const studioSummary = summaries.studios as Record<string, unknown>
  if (!Object.values(studioSummary).every((item) => isInt(item, 0, 64))) return null
  const studios = studioSummary as { total: number; available: number; gated: number }
  const features = parseFeatureSummary(summaries.features)
  if (!features) return null
  if (!exactKeys(value.services, new Set(['health', 'readiness']))) return null
  const services = value.services as Record<string, unknown>
  if (!SERVICE_STATES.has(services.health as ServiceState) || !SERVICE_STATES.has(services.readiness as ServiceState)) return null
  return {
    app,
    local_api: localApi,
    summaries: {
      characters,
      memory_categories: summaries.memory_categories,
      learning_kinds: summaries.learning_kinds,
      studios,
      features,
    },
    services: { health: services.health as ServiceState, readiness: services.readiness as ServiceState },
  }
}

function parseConversationStatus(value: unknown): ConversationStatusResult | null {
  if (!exactKeys(value, CONVERSATION_KEYS)) return null
  if (!Array.isArray(value.services) || value.services.length !== CONVERSATION_KEYS_ORDER.length) return null
  const services: {
    key: string
    state: ConversationState
    owner_scoped: boolean
    blocked_by: '' | 'D-07'
  }[] = []
  for (const [index, row] of value.services.entries()) {
    if (!exactKeys(row, CONVERSATION_SERVICE_KEYS)) return null
    if (row.key !== CONVERSATION_KEYS_ORDER[index]) return null
    if (!CONVERSATION_STATES.has(row.state as ConversationState)) return null
    if (!isBool(row.owner_scoped)) return null
    if (row.blocked_by !== '' && row.blocked_by !== 'D-07') return null
    services.push({
      key: row.key,
      state: row.state as ConversationState,
      owner_scoped: row.owner_scoped,
      blocked_by: row.blocked_by,
    })
  }
  if (!exactKeys(value.boundaries, CONVERSATION_BOUNDARY_KEYS)) return null
  if (Object.values(value.boundaries).some((item) => item !== false)) return null
  return {
    services,
    boundaries: {
      token_in_react: false,
      history_exposed: false,
      owner_selected: false,
    },
  }
}

function parseMemoryStatus(value: unknown): MemoryStatusResult | null {
  if (!exactKeys(value, MEMORY_KEYS)) return null
  if (!exactKeys(value.storage, MEMORY_STORAGE_KEYS)) return null
  if (!isBool(value.storage.present) || !isInt(value.storage.schema_version, 0, 100)) return null
  if (!Array.isArray(value.categories) || value.categories.length !== MEMORY_CATEGORIES.length) return null
  const categories: { key: string; durable: boolean }[] = []
  for (const [index, row] of value.categories.entries()) {
    if (!exactKeys(row, MEMORY_CATEGORY_KEYS)) return null
    if (row.key !== MEMORY_CATEGORIES[index].key || row.durable !== MEMORY_CATEGORIES[index].durable) return null
    categories.push({ key: row.key, durable: row.durable })
  }
  if (!exactKeys(value.knowledge, MEMORY_KNOWLEDGE_KEYS)) return null
  if (!isBool(value.knowledge.base_present) || !isBool(value.knowledge.index_present)) return null
  if (!exactKeys(value.access, MEMORY_ACCESS_KEYS)) return null
  if (value.access.owner_scoped_reads !== 'blocked_by_d07' || value.access.private_owner_excluded !== true) {
    return null
  }
  return {
    storage: { present: value.storage.present, schema_version: value.storage.schema_version },
    categories,
    knowledge: {
      base_present: value.knowledge.base_present,
      index_present: value.knowledge.index_present,
    },
    access: { owner_scoped_reads: 'blocked_by_d07', private_owner_excluded: true },
  }
}

function parseLearningStatus(value: unknown): LearningStatusResult | null {
  if (!exactKeys(value, LEARNING_KEYS)) return null
  if (!exactKeys(value.storage, LEARNING_STORAGE_KEYS)) return null
  if (!isBool(value.storage.present) || !isInt(value.storage.schema_version, 0, 100)) return null
  if (!Array.isArray(value.kinds) || value.kinds.length !== LEARNING_KINDS.length) return null
  const kinds: { key: string }[] = []
  for (const [index, row] of value.kinds.entries()) {
    if (!exactKeys(row, LEARNING_KIND_KEYS) || row.key !== LEARNING_KINDS[index]) return null
    kinds.push({ key: row.key })
  }
  if (!exactKeys(value.training, LEARNING_TRAINING_KEYS)) return null
  if (!FEATURE_STATES.has(value.training.state as FeatureState)) return null
  if (!exactKeys(value.privacy, LEARNING_PRIVACY_KEYS)) return null
  if (!isInt(value.privacy.shareable_owners, 0, 32) || !isInt(value.privacy.private_owners, 0, 32)) {
    return null
  }
  if (value.privacy.private_owner_excluded !== true) return null
  if (!exactKeys(value.aggregate, LEARNING_AGGREGATE_KEYS)) return null
  if (!isBool(value.aggregate.available) || value.aggregate.owner_scoped_reads !== 'blocked_by_d07') {
    return null
  }
  return {
    storage: { present: value.storage.present, schema_version: value.storage.schema_version },
    kinds,
    training: { state: value.training.state as FeatureState },
    privacy: {
      shareable_owners: value.privacy.shareable_owners,
      private_owners: value.privacy.private_owners,
      private_owner_excluded: true,
    },
    aggregate: { available: value.aggregate.available, owner_scoped_reads: 'blocked_by_d07' },
  }
}

function parseCharacterCatalog(value: unknown): CharacterCatalogEntry[] | null {
  if (!Array.isArray(value) || value.length !== CATALOG_KEYS.length) return null
  const rows: CharacterCatalogEntry[] = []
  for (const [index, row] of value.entries()) {
    if (!exactKeys(row, CHARACTER_KEYS)) return null
    if (row.key !== CATALOG_KEYS[index] || !isText(row.name, 128) || !isText(row.role, 240)) return null
    if (!CHARACTER_SCOPES.has(row.scope as CharacterScope)) return null
    rows.push({
      key: row.key,
      name: row.name,
      role: row.role,
      scope: row.scope as CharacterScope,
    })
  }
  return rows
}

function parseStudioStatus(value: unknown): StudioStatusResult | null {
  if (!exactKeys(value, STUDIOS_KEYS)) return null
  if (!Array.isArray(value.studios) || value.studios.length !== STUDIO_KEYS_ORDER.length) return null
  const studios: StudioStatusResult['studios'][number][] = []
  for (const [index, row] of value.studios.entries()) {
    if (!exactKeys(row, STUDIO_KEYS)) return null
    if (row.key !== STUDIO_KEYS_ORDER[index]) return null
    if (!STUDIO_STATES.has(row.state as StudioState)) return null
    if (typeof row.feature !== 'string' || row.feature.length > 32) return null
    studios.push({ key: row.key, state: row.state as StudioState, feature: row.feature })
  }
  return { studios }
}

function parseSettingsStatus(value: unknown): SettingsStatusResult | null {
  if (!exactKeys(value, SETTINGS_KEYS)) return null
  const app = parseAppInfo(value.app)
  const localApi = parseLocalApi(value.local_api)
  if (!app || !localApi) return null
  if (!exactKeys(value.features, SETTINGS_FEATURE_KEYS)) return null
  if (!isInt(value.features.available, 0, 64) || !isInt(value.features.total, 0, 64)) return null
  if (value.features.available > value.features.total) return null
  if (!exactKeys(value.data, SETTINGS_DATA_KEYS)) return null
  const data = value.data as Record<string, unknown>
  if (Object.values(data).some((item) => !isBool(item))) return null
  return {
    app,
    local_api: localApi,
    features: { available: value.features.available, total: value.features.total },
    data: {
      data_root_present: data.data_root_present as boolean,
      memory_store_present: data.memory_store_present as boolean,
      learning_store_present: data.learning_store_present as boolean,
      knowledge_base_present: data.knowledge_base_present as boolean,
    },
  }
}

function parseKnowledgeSearch(value: unknown): KnowledgeSearchResult | null {
  if (!exactKeys(value, KNOWLEDGE_SEARCH_KEYS)) return null
  if (!isText(value.query, 120) || !isBool(value.available)) return null
  if (!Array.isArray(value.results) || value.results.length > 8) return null
  const results: KnowledgeHit[] = []
  for (const row of value.results) {
    if (!exactKeys(row, KNOWLEDGE_HIT_KEYS)) return null
    if (!isText(row.title, 200) || !isText(row.snippet, 500)) return null
    if (!isText(row.source, 64) || typeof row.category !== 'string' || row.category.length > 64) {
      return null
    }
    if (typeof row.score !== 'number' || !Number.isFinite(row.score) || row.score < 0 || row.score > 1) {
      return null
    }
    results.push({
      title: row.title,
      snippet: row.snippet,
      source: row.source,
      category: row.category,
      score: row.score,
    })
  }
  if (!value.available && results.length > 0) return null
  return { query: value.query, available: value.available, results }
}

function parseLearningCurriculum(value: unknown): LearningCurriculumResult | null {
  if (!exactKeys(value, CURRICULUM_KEYS)) return null
  if (!Array.isArray(value.courses) || value.courses.length < 1 || value.courses.length > 128) {
    return null
  }
  const seen = new Set<string>()
  const courses: CurriculumCourse[] = []
  let totalConcepts = 0
  let totalRelations = 0
  for (const row of value.courses) {
    if (!exactKeys(row, CURRICULUM_COURSE_KEYS)) return null
    if (!isText(row.key, 64) || seen.has(row.key)) return null
    if (!isText(row.label, 128) || !isText(row.category, 64)) return null
    if (!isInt(row.concepts, 0, 1000) || !isInt(row.relations, 0, 1000)) return null
    seen.add(row.key)
    totalConcepts += row.concepts
    totalRelations += row.relations
    courses.push({
      key: row.key,
      label: row.label,
      category: row.category,
      concepts: row.concepts,
      relations: row.relations,
    })
  }
  if (!Array.isArray(value.categories) || value.categories.length < 1 || value.categories.length > 64) {
    return null
  }
  const categories: { label: string; courses: number }[] = []
  let categoryTotal = 0
  for (const row of value.categories) {
    if (!exactKeys(row, CURRICULUM_CATEGORY_KEYS)) return null
    if (!isText(row.label, 64) || !isInt(row.courses, 0, 128)) return null
    categoryTotal += row.courses
    categories.push({ label: row.label, courses: row.courses })
  }
  if (categoryTotal !== courses.length) return null
  if (!exactKeys(value.summary, CURRICULUM_SUMMARY_KEYS)) return null
  if (!isInt(value.summary.courses, 0, 128)) return null
  if (!isInt(value.summary.concepts, 0, 100_000)) return null
  if (!isInt(value.summary.relations, 0, 100_000)) return null
  if (value.summary.courses !== courses.length) return null
  if (value.summary.concepts !== totalConcepts || value.summary.relations !== totalRelations) return null
  return {
    courses,
    categories,
    summary: {
      courses: value.summary.courses,
      concepts: value.summary.concepts,
      relations: value.summary.relations,
    },
  }
}

async function load<T>(
  operation: ApprovedOperation,
  parser: (value: unknown) => T | null,
  options: LoaderOptions,
): Promise<DesktopCallResult<T>> {
  return invokeApprovedOperation(operation, parser, options)
}

export function loadHomeStatus(options: LoaderOptions = {}) {
  return load(HOME_STATUS_OPERATION, parseHomeStatus, options)
}

export function loadConversationStatus(options: LoaderOptions = {}) {
  return load(CONVERSATION_STATUS_OPERATION, parseConversationStatus, options)
}

export function loadMemoryStatus(options: LoaderOptions = {}) {
  return load(MEMORY_STATUS_OPERATION, parseMemoryStatus, options)
}

export function loadLearningStatus(options: LoaderOptions = {}) {
  return load(LEARNING_STATUS_OPERATION, parseLearningStatus, options)
}

export function loadCharacterCatalog(options: LoaderOptions = {}) {
  return load(CHARACTERS_CATALOG_OPERATION, parseCharacterCatalog, options)
}

export function loadStudioStatus(options: LoaderOptions = {}) {
  return load(STUDIOS_STATUS_OPERATION, parseStudioStatus, options)
}

export function loadSettingsStatus(options: LoaderOptions = {}) {
  return load(SETTINGS_STATUS_OPERATION, parseSettingsStatus, options)
}

export function loadKnowledgeSearch(
  query: string,
  limit: number,
  options: LoaderOptions = {},
) {
  return load(KNOWLEDGE_SEARCH_OPERATION, parseKnowledgeSearch, {
    ...options,
    payload: { query, limit },
  })
}

export function loadLearningCurriculum(options: LoaderOptions = {}) {
  return load(LEARNING_CURRICULUM_OPERATION, parseLearningCurriculum, options)
}
