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

const CHAT_CHARACTERS = [
  { key: 'jarvis', name: 'Jarvis', role: 'Grounded sources', mouth: 'sources', private: false, available: true, reason: '' },
  { key: 'ultron', name: 'Ultron', role: 'General local model', mouth: 'ultron', private: false, available: true, reason: '' },
  { key: 'vision', name: 'Vision', role: 'Petroleum local model', mouth: 'vision', private: false, available: true, reason: '' },
  { key: 'banner', name: 'Banner', role: 'Presentation local model', mouth: 'banner', private: false, available: true, reason: '' },
  { key: 'natasha', name: 'Natasha', role: 'Companion', mouth: 'natasha', private: true, available: false, reason: 'Private memory owner: not available in the shared workspace.' },
  { key: 'hakeem', name: 'Hakeem', role: 'Scholar', mouth: 'hakeem', private: false, available: true, reason: '' },
  { key: 'cloud', name: 'Cloud', role: 'Remote model', mouth: 'cloud', private: false, available: true, reason: '' },
  { key: 'fayd_al_ruh', name: 'Fayd Al-Ruh Model', role: 'Project model', mouth: 'model', private: false, available: true, reason: '' },
]

function runtimeRow(
  key: string,
  name: string,
  role: string,
  mouth: string,
  privateOwner: boolean,
  ready: boolean,
  readiness: string,
  detail: string,
  hint: string,
  model: string,
  modelKey: string,
  facts: number,
  exchanges: number,
  records: number,
  active: boolean,
) {
  return {
    key,
    name,
    role,
    mouth,
    private: privateOwner,
    available: !privateOwner,
    reason: privateOwner ? 'Private memory owner: not available in the shared workspace.' : '',
    ready,
    readiness,
    readiness_detail: detail,
    readiness_hint: hint,
    model,
    model_key: modelKey,
    facts,
    exchanges,
    records,
    active,
  }
}

const RUNTIME_ROWS = [
  runtimeRow('jarvis', 'Jarvis', 'Grounded sources', 'sources', false, true, 'ready', 'The grounded source assistant uses the project corpus.', '', 'Project corpus (retrieval)', '', 2, 1, 3, true),
  runtimeRow('ultron', 'Ultron', 'General local model', 'ultron', false, false, 'model-missing', 'Qwen2.5 7B Instruct is not on disk.', 'Download a model for this character.', 'Qwen2.5 7B Instruct', 'qwen2.5-7b', 0, 0, 0, false),
  runtimeRow('vision', 'Vision', 'Petroleum local model', 'vision', false, false, 'model-missing', 'OGAI Reasoner is not on disk.', 'Download a model for this character.', 'OGAI Reasoner', 'ogai-reasoner', 0, 0, 0, false),
  runtimeRow('banner', 'Banner', 'Presentation local model', 'banner', false, false, 'model-missing', 'Qwen3 8B is not on disk.', 'Download a model for this character.', 'Qwen3 8B', 'qwen3-8b', 0, 0, 0, false),
  runtimeRow('natasha', 'Natasha', 'Companion', 'natasha', true, false, 'private', 'This character’s records are private to this workspace.', 'Choose a shareable character.', '', '', 0, 0, 0, false),
  runtimeRow('hakeem', 'Hakeem', 'Scholar', 'hakeem', false, false, 'model-missing', 'Qwen3.5 4B is not on disk.', 'Download a model for this character.', 'Qwen3.5 4B', 'qwen3.5-4b', 0, 0, 0, false),
  runtimeRow('cloud', 'Cloud', 'Remote model', 'cloud', false, false, 'needs-key', 'No cloud API key is set.', 'Set the provider key or stay local.', 'OpenAI · gpt-4o-mini', '', 0, 0, 0, false),
  runtimeRow('fayd_al_ruh', 'Fayd Al-Ruh Model', 'Project model', 'model', false, false, 'model-missing', 'The trained checkpoint is not on disk.', 'Train or install the checkpoint.', 'Fayd Al-Ruh trained model', 'fayd-local-llm', 0, 0, 0, false),
]

const CHAT_SESSION = { character: 'jarvis', characters: CHAT_CHARACTERS, history: [] }

const CHARACTER_DETAIL = {
  active: 'jarvis',
  conversation: { id: 'conv-fixture', messages: 2, active_character: 'jarvis' },
  character: RUNTIME_ROWS[0],
  config: {
    name: 'Jarvis',
    description: 'The grounded assistant',
    role: 'Grounded sources',
    active: true,
    personality: {
      traits: ['precise'],
      communication_style: 'clear',
      reasoning_style: 'evidence-led',
      formality: 0.5,
      emotional_expression: 0.4,
      response_length: 'balanced',
      preferred_language: 'match',
      rules: ['cite sources'],
      objectives: ['answer from evidence'],
    },
    model: { key: '', provider: '', model: '', temperature: 0.7, top_p: 0.95, context_length: 4096, max_tokens: 512, active: true },
    voice: { engine: 'system', voice: '', language: '', speed: 1, pitch: 0, volume: 1, active: true },
    learning: { enabled: true, mode: 'supervised', learn_from_model: true, learn_from_internet: false, effective_sharing: true },
    knowledge: { limit: 6, max_chars: 8000, passage_chars: 1200, effective_training: false },
  },
  memory: {
    allowed: true,
    reason: '',
    stats: { facts: 2, exchanges: 1, records: 3, episodic: 0, semantic: 0, procedural: 0, durable_total: 0, all_total: 6 },
    entries: [
      { kind: 'fact', text: 'The user works with core samples.', provenance: 'told', at: '', store: 'facts', record_id: '', confidence: 0, verification: '' },
    ],
  },
  learning: {
    allowed: true,
    reason: '',
    stats: { total: 3, by_status: { verified: 1, provisional: 2 }, by_source: { language_model: 3 }, latest: '2026-01-01T00:00:00Z' },
    records: [
      { record_id: 'r1', status: 'verified', text: 'Porosity measures void space.', source_type: 'language_model', confidence: 0.8, created_at: '2026-01-01T00:00:00Z' },
    ],
  },
}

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
    { key: 'message_submission', state: 'available', owner_scoped: true, blocked_by: '' },
    { key: 'conversation_history', state: 'available', owner_scoped: true, blocked_by: '' },
  ],
  boundaries: { token_in_react: false, history_exposed: true, owner_selected: false },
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
  'learning.curriculum': CURRICULUM,
}

export function backendFixtureResult(operation: OperationId): unknown {
  return structuredClone(RESULTS[operation])
}

let activeCharacter = 'jarvis'

function runtimeSnapshot() {
  return {
    active: activeCharacter,
    conversation: { id: 'conv-fixture', messages: 2, active_character: activeCharacter },
    characters: RUNTIME_ROWS.map((row) => ({ ...row, active: row.key === activeCharacter })),
  }
}

function interactiveEnvelope(operation: string, requestId: string, result: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => ({
      contract_version: '1.0',
      operation,
      request_id: requestId,
      ok: true,
      result,
    }),
  } as Response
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
  '/api/learning/curriculum': 'learning.curriculum',
}

function responseFor(url: string, init?: RequestInit): Response {
  const path = new URL(url, 'http://127.0.0.1').pathname
  const operation = ROUTES[path]
  const body = init?.body ? JSON.parse(String(init.body)) as { request_id?: string; operation?: string; payload?: Record<string, unknown> } : {}
  const requestId = body.request_id ?? 'req-fixture-0001'
  if (path === '/api/chat/get_session' || path === '/api/chat/new_session') {
    return interactiveEnvelope(body.operation ?? 'chat.get_session', requestId, {
      ...CHAT_SESSION,
      character: activeCharacter,
    })
  }
  if (path === '/api/characters/runtime') {
    return interactiveEnvelope('characters.runtime', requestId, runtimeSnapshot())
  }
  if (path === '/api/characters/select') {
    const requested = String(body.payload?.character ?? '')
    if (CHAT_CHARACTERS.some((character) => character.key === requested && character.available)) {
      activeCharacter = requested
    }
    return interactiveEnvelope('characters.select', requestId, {
      ...CHAT_SESSION,
      character: activeCharacter,
    })
  }
  if (path === '/api/characters/detail') {
    const requested = String(body.payload?.character ?? '')
    const row = RUNTIME_ROWS.find((character) => character.key === requested) ?? RUNTIME_ROWS[0]
    return interactiveEnvelope('characters.detail', requestId, {
      ...CHARACTER_DETAIL,
      active: activeCharacter,
      character: { ...row, active: row.key === activeCharacter },
    })
  }
  if (path === '/api/characters/remember') {
    const fact = String(body.payload?.fact ?? 'The user works with core samples.')
    return interactiveEnvelope('characters.remember', requestId, {
      ...CHARACTER_DETAIL,
      created: true,
      memory: {
        ...CHARACTER_DETAIL.memory,
        stats: { ...CHARACTER_DETAIL.memory.stats, facts: CHARACTER_DETAIL.memory.stats.facts + 1 },
        entries: [
          { kind: 'fact', text: fact, provenance: 'told', at: '', store: 'facts', record_id: '', confidence: 0, verification: '' },
          ...CHARACTER_DETAIL.memory.entries,
        ],
      },
    })
  }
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
  activeCharacter = 'jarvis'
  const fetcher = (async (input: RequestInfo | URL, init?: RequestInit) =>
    responseFor(String(input), init)) as typeof fetch
  Object.defineProperty(globalThis, 'fetch', {
    configurable: true,
    writable: true,
    value: fetcher,
  })
}
