import type { OperationId } from '@/lib/backend/contract'

/**
 * A test-only implementation of the same-origin read models.
 *
 * The UI tests exercise the real client parsers and the real workspace
 * components; this fixture only supplies the Python responses the browser
 * cannot reach in jsdom. It is never imported by application code.
 */

const APP_INFO = {
  name: 'Fayd Al-Ruh',
  version: '2.3.0',
  packaging: 'source',
  python_version: '3.13',
  default_interface: 'tkinter',
  offline: 'not_enforced',
}

const LOCAL_API = {
  enabled: false,
  config_valid: true,
  state: 'disabled',
  running: false,
  ready: false,
  managed: false,
  host: '127.0.0.1',
  port: 8765,
  token_provisioned: false,
  token_valid: false,
}

const FEATURES = [
  { key: 'pdf', title: 'PDF support', state: 'available' },
  { key: 'ocr', title: 'OCR support', state: 'missing_packages' },
  { key: 'pptx', title: 'PowerPoint export engine', state: 'available' },
  { key: 'image', title: 'Learned image backend', state: 'missing_packages' },
  { key: 'docs', title: 'Doc Studio vision model', state: 'missing_packages' },
  { key: 'presentation', title: 'Presentation authoring model', state: 'missing_packages' },
  { key: 'piper', title: 'Piper', state: 'available' },
  { key: 'qwen-asr', title: 'Qwen3 ASR', state: 'missing_packages' },
  { key: 'qwen-tts', title: 'Qwen3 TTS', state: 'missing_packages' },
  { key: 'audio.cpp', title: 'audio.cpp', state: 'missing_packages' },
  { key: 'training', title: 'Model training', state: 'available' },
]

const CHARACTERS = [
  { key: 'sources', name: 'Jarvis', role: 'the grounded assistant', scope: 'shareable' },
  { key: 'ultron', name: 'Ultron', role: 'the general local model', scope: 'shareable' },
  { key: 'vision', name: 'Vision', role: 'the petroleum specialist', scope: 'shareable' },
  { key: 'banner', name: 'Banner', role: 'the presentation instructor', scope: 'shareable' },
  { key: 'natasha', name: 'Natasha', role: 'the companion', scope: 'private' },
  { key: 'hakeem', name: 'Hakeem', role: 'the scholar', scope: 'shareable' },
  { key: 'cloud', name: 'Cloud', role: 'the remote model', scope: 'shareable' },
  { key: 'model', name: 'Fayd Al-Ruh Model', role: 'the project model', scope: 'project' },
]

const MEMORY = {
  storage: { present: true, schema_version: 1 },
  categories: [
    { key: 'working', durable: false },
    { key: 'episodic', durable: true },
    { key: 'semantic', durable: true },
    { key: 'procedural', durable: true },
  ],
  knowledge: { base_present: true, index_present: true },
  access: { owner_scoped_reads: 'blocked_by_d07', private_owner_excluded: true },
}

const LEARNING = {
  storage: { present: true, schema_version: 1 },
  kinds: [
    { key: 'knowledge' },
    { key: 'experience' },
    { key: 'feedback' },
    { key: 'pattern' },
    { key: 'procedure' },
    { key: 'rollback' },
  ],
  training: { state: 'available' },
  privacy: { shareable_owners: 6, private_owners: 1, private_owner_excluded: true },
  aggregate: { available: true, owner_scoped_reads: 'blocked_by_d07' },
}

const STUDIOS = {
  studios: [
    { key: 'code', state: 'available', feature: 'coder' },
    { key: 'presentation', state: 'available', feature: 'pptx' },
    { key: 'docs', state: 'needs_system', feature: 'docs' },
    { key: 'knowledge', state: 'available', feature: '' },
    { key: 'training', state: 'available', feature: 'training' },
    { key: 'scene', state: 'available', feature: '' },
    { key: 'romance', state: 'gated', feature: '' },
    { key: 'workplace', state: 'available', feature: '' },
  ],
}

const HOME = {
  app: APP_INFO,
  local_api: LOCAL_API,
  summaries: {
    characters: { total: 8, shareable: 6, private: 1, project: 1 },
    memory_categories: 4,
    learning_kinds: 6,
    studios: { total: 8, available: 6, gated: 1 },
    features: { available: 4, total: 11 },
  },
  services: { health: 'unavailable', readiness: 'unavailable' },
}

const CONVERSATION = {
  services: [
    { key: 'grounded_answers', state: 'available', owner_scoped: false, blocked_by: '' },
    { key: 'local_model_answers', state: 'available', owner_scoped: false, blocked_by: '' },
    { key: 'cloud_answers', state: 'approval_required', owner_scoped: false, blocked_by: '' },
    { key: 'message_submission', state: 'blocked', owner_scoped: true, blocked_by: 'D-07' },
    { key: 'conversation_history', state: 'blocked', owner_scoped: true, blocked_by: 'D-07' },
  ],
  boundaries: { token_in_react: false, history_exposed: false, owner_selected: false },
}

const KNOWLEDGE_SEARCH = {
  query: 'porosity',
  available: true,
  results: [
    {
      title: 'Porosity',
      snippet: 'Porosity is the fraction of a rock volume occupied by pores.',
      source: 'project-corpus',
      category: 'petrophysics',
      score: 0.91,
    },
  ],
}

const CURRICULUM = {
  courses: [
    { key: 'math', label: 'Mathematics', category: 'Foundations', concepts: 7, relations: 5 },
    { key: 'physics', label: 'Physics', category: 'Foundations', concepts: 5, relations: 4 },
    {
      key: 'reservoir',
      label: 'Reservoir Engineering',
      category: 'Petroleum disciplines',
      concepts: 5,
      relations: 4,
    },
  ],
  categories: [
    { label: 'Foundations', courses: 2 },
    { label: 'Petroleum disciplines', courses: 1 },
  ],
  summary: { courses: 3, concepts: 17, relations: 13 },
}

const SETTINGS = {
  app: APP_INFO,
  local_api: LOCAL_API,
  features: { available: 4, total: 11 },
  data: {
    data_root_present: true,
    memory_store_present: true,
    learning_store_present: true,
    knowledge_base_present: true,
  },
}

const RESULTS: Partial<Record<OperationId, unknown>> = {
  'health.check': { status: 'ok', service: 'fayd-al-ruh-local-api', contract_version: '1.0' },
  'health.ready': { status: 'ready', service: 'fayd-al-ruh-local-api', contract_version: '1.0' },
  'app.info': APP_INFO,
  'app.features': { features: FEATURES },
  'home.status': HOME,
  'conversation.status': CONVERSATION,
  'memory.status': MEMORY,
  'learning.status': LEARNING,
  'characters.catalog': CHARACTERS,
  'studios.status': STUDIOS,
  'settings.status': SETTINGS,
  'knowledge.search': KNOWLEDGE_SEARCH,
  'learning.curriculum': CURRICULUM,
}

export function backendFixtureResult(operation: OperationId): unknown {
  return structuredClone(RESULTS[operation])
}

const ROUTES: Readonly<Record<string, OperationId>> = {
  '/api/health': 'health.check',
  '/api/health/ready': 'health.ready',
  '/api/app/info': 'app.info',
  '/api/app/features': 'app.features',
  '/api/home/status': 'home.status',
  '/api/conversation/status': 'conversation.status',
  '/api/memory/status': 'memory.status',
  '/api/learning/status': 'learning.status',
  '/api/characters/catalog': 'characters.catalog',
  '/api/studios/status': 'studios.status',
  '/api/settings/status': 'settings.status',
  '/api/knowledge/search': 'knowledge.search',
  '/api/learning/curriculum': 'learning.curriculum',
}

function responseFor(url: string, init?: RequestInit): Response {
  const path = new URL(url, 'http://127.0.0.1').pathname
  const operation = ROUTES[path]
  const body = init?.body ? JSON.parse(String(init.body)) as { request_id?: string } : {}
  if (!operation || !(operation in RESULTS)) {
    return {
      ok: false,
      status: 404,
      json: async () => ({ ok: false }),
    } as Response
  }
  return {
    ok: true,
    status: 200,
    json: async () => ({
      contract_version: '1.0',
      operation,
      request_id: body.request_id ?? 'req-fixture-0001',
      ok: true,
      result: RESULTS[operation],
    }),
  } as Response
}

export function installBackendFixture(): void {
  const fetcher = (async (input: RequestInfo | URL, init?: RequestInit) =>
    responseFor(String(input), init)) as typeof fetch
  Object.defineProperty(globalThis, 'fetch', {
    configurable: true,
    writable: true,
    value: fetcher,
  })
}
