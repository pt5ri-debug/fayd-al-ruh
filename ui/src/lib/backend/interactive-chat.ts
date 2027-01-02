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
export const KNOWLEDGE_ASK_PATH = '/api/knowledge/ask'

export type InteractiveOperation =
  | 'chat.new_session'
  | 'chat.send_message'
  | 'chat.get_session'
  | 'chat.list_sessions'
  | 'characters.list_available'
  | 'characters.select'
  | 'knowledge.ask'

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
