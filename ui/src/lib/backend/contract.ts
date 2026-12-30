/**
 * The versioned desktop-to-Python contract foundation.
 *
 * This module defines the shape any authorized bridge must use. It does **not**
 * open a socket, import Tauri, read a token, or send a request itself. The
 * existing Python local API remains the authoritative implementation. Twelve
 * read-only operations have an approved same-origin route today (thirteen at
 * R7-A0.05; R7-A0.10 withdrew `knowledge.search` under the owner decision D-C);
 * every owner-scoped operation is still gated by the approval work documented in
 * `docs/architecture/R7_A0_01_BACKEND_INTEGRATION_FOUNDATION.md`.
 */

export const DESKTOP_CONTRACT_VERSION = '1.0' as const
export const MAX_REQUEST_BYTES = 1_048_576
export const MIN_OPERATION_TIMEOUT_MS = 250
export const MAX_OPERATION_TIMEOUT_MS = 60_000

export type DesktopContractVersion = typeof DESKTOP_CONTRACT_VERSION

/** Explicit, closed operation identifiers. There is no generic invoke command. */
export const OPERATION_IDS = [
  'health.check',
  'health.ready',
  'app.info',
  'app.features',
  'home.status',
  'conversation.status',
  'memory.status',
  'learning.status',
  'characters.catalog',
  'studios.status',
  'settings.status',
  'knowledge.search',
  'learning.curriculum',
  'characters.list',
  'memory.recall',
  'memory.remember',
  'memory.read',
  'memory.correct',
  'memory.archive',
  'memory.promote',
  'audit.list',
  'localApi.status',
  'localApi.start',
  'localApi.stop',
  'localApi.token.provision',
  'localApi.token.rotate',
] as const

export type OperationId = (typeof OPERATION_IDS)[number]

export type OperationTransport = 'desktop-operation' | 'http' | 'local-process'
export type OwnerPolicy = 'none' | 'server-resolved'

export interface OperationSpec {
  readonly id: OperationId
  readonly transport: OperationTransport
  readonly method: 'GET' | 'POST' | 'PATCH' | 'DELETE' | 'LOCAL'
  readonly path: string
  readonly readOnly: boolean
  readonly requiresAuthentication: boolean
  readonly ownerPolicy: OwnerPolicy
  readonly timeoutMs: number
  readonly maxTimeoutMs: number
  readonly cancellable: boolean
  readonly requestContract: string
  readonly responseContract: string
}

const operation = (spec: OperationSpec): OperationSpec => spec

/**
 * One table for the operations a future bridge may expose.
 *
 * `ownerPolicy: 'server-resolved'` means the request never carries an owner.
 * The trusted profile-to-owner mapping is D-07 and remains design-proposed;
 * this contract only records the boundary.
 */
export const OPERATION_SPECS: Readonly<Record<OperationId, OperationSpec>> = {
  'health.check': operation({
    id: 'health.check',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/health',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 1_500,
    maxTimeoutMs: 3_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'HealthCheckResult.v1',
  }),
  'health.ready': operation({
    id: 'health.ready',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/health/ready',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 2_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'HealthReadyResult.v1',
  }),
  'app.info': operation({
    id: 'app.info',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/app/info',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 2_000,
    maxTimeoutMs: 3_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'AppInfoResult.v1',
  }),
  'app.features': operation({
    id: 'app.features',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/app/features',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 2_000,
    maxTimeoutMs: 3_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'AppFeaturesResult.v1',
  }),
  'home.status': operation({
    id: 'home.status',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/home/status',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'HomeStatusResult.v1',
  }),
  'conversation.status': operation({
    id: 'conversation.status',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/conversation/status',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'ConversationStatusResult.v1',
  }),
  'memory.status': operation({
    id: 'memory.status',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/memory/status',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'MemoryStatusResult.v1',
  }),
  'learning.status': operation({
    id: 'learning.status',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/learning/status',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'LearningStatusResult.v1',
  }),
  'characters.catalog': operation({
    id: 'characters.catalog',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/characters/catalog',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'CharacterCatalogResult.v1',
  }),
  'studios.status': operation({
    id: 'studios.status',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/studios/status',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'StudioStatusResult.v1',
  }),
  'settings.status': operation({
    id: 'settings.status',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/settings/status',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'SettingsStatusResult.v1',
  }),
  'knowledge.search': operation({
    id: 'knowledge.search',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/knowledge/search',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'KnowledgeSearchResult.v1',
  }),
  'learning.curriculum': operation({
    id: 'learning.curriculum',
    transport: 'desktop-operation',
    method: 'POST',
    path: '/api/learning/curriculum',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 5_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'LearningCurriculumResult.v1',
  }),
  'characters.list': operation({
    id: 'characters.list',
    transport: 'http',
    method: 'GET',
    path: '/v1/characters',
    readOnly: true,
    requiresAuthentication: true,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 8_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'DesktopOperationResponse.v1',
  }),
  'memory.recall': operation({
    id: 'memory.recall',
    transport: 'http',
    method: 'POST',
    path: '/v1/memory/recall',
    readOnly: true,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 8_000,
    maxTimeoutMs: 20_000,
    cancellable: true,
    requestContract: 'MemoryQuery.v1',
    responseContract: 'MemorySearchResult.v1',
  }),
  'memory.remember': operation({
    id: 'memory.remember',
    transport: 'http',
    method: 'POST',
    path: '/v1/memory/remember',
    readOnly: false,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'MemoryRecord.v1',
    responseContract: 'MemoryRecord.v1',
  }),
  'memory.read': operation({
    id: 'memory.read',
    transport: 'http',
    method: 'GET',
    path: '/v1/memory/{record_id}',
    readOnly: true,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 5_000,
    maxTimeoutMs: 15_000,
    cancellable: true,
    requestContract: 'MemoryRecord.v1',
    responseContract: 'MemoryRecord.v1',
  }),
  'memory.correct': operation({
    id: 'memory.correct',
    transport: 'http',
    method: 'PATCH',
    path: '/v1/memory/{record_id}',
    readOnly: false,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'MemoryRecord.v1',
    responseContract: 'MemoryRecord.v1',
  }),
  'memory.archive': operation({
    id: 'memory.archive',
    transport: 'http',
    method: 'DELETE',
    path: '/v1/memory/{record_id}',
    readOnly: false,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'MemoryRecord.v1',
    responseContract: 'MemoryRecord.v1',
  }),
  'memory.promote': operation({
    id: 'memory.promote',
    transport: 'http',
    method: 'POST',
    path: '/v1/memory/promote',
    readOnly: false,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 15_000,
    maxTimeoutMs: 45_000,
    cancellable: false,
    requestContract: 'MemoryPromotionRequest.v1',
    responseContract: 'MemoryPromotionResult.v1',
  }),
  'audit.list': operation({
    id: 'audit.list',
    transport: 'http',
    method: 'GET',
    path: '/v1/audit',
    readOnly: true,
    requiresAuthentication: true,
    ownerPolicy: 'server-resolved',
    timeoutMs: 5_000,
    maxTimeoutMs: 15_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'AuditEvent.v1',
  }),
  'localApi.status': operation({
    id: 'localApi.status',
    transport: 'local-process',
    method: 'LOCAL',
    path: '',
    readOnly: true,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 3_000,
    maxTimeoutMs: 8_000,
    cancellable: true,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'DesktopOperationResponse.v1',
  }),
  'localApi.start': operation({
    id: 'localApi.start',
    transport: 'local-process',
    method: 'LOCAL',
    path: '',
    readOnly: false,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'DesktopOperationResponse.v1',
  }),
  'localApi.stop': operation({
    id: 'localApi.stop',
    transport: 'local-process',
    method: 'LOCAL',
    path: '',
    readOnly: false,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'DesktopOperationResponse.v1',
  }),
  'localApi.token.provision': operation({
    id: 'localApi.token.provision',
    transport: 'local-process',
    method: 'LOCAL',
    path: '',
    readOnly: false,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'DesktopOperationResponse.v1',
  }),
  'localApi.token.rotate': operation({
    id: 'localApi.token.rotate',
    transport: 'local-process',
    method: 'LOCAL',
    path: '',
    readOnly: false,
    requiresAuthentication: false,
    ownerPolicy: 'none',
    timeoutMs: 10_000,
    maxTimeoutMs: 30_000,
    cancellable: false,
    requestContract: 'DesktopOperationRequest.v1',
    responseContract: 'DesktopOperationResponse.v1',
  }),
}

export interface OperationRequest<T = Record<string, unknown>> {
  readonly contract_version: DesktopContractVersion
  readonly operation: OperationId
  readonly request_id: string
  readonly timeout_ms: number
  readonly payload: T
}

export type OperationErrorCategory = 'unavailable' | 'unauthorized' | 'invalid' | 'failed'

export type OperationErrorCode =
  | 'NOT_CONNECTED'
  | 'NOT_IMPLEMENTED'
  | 'UNSUPPORTED_OPERATION'
  | 'AUTH_REQUIRED'
  | 'OWNER_DENIED'
  | 'INVALID_REQUEST'
  | 'INVALID_RESPONSE'
  | 'IMPLICIT_IDENTITY'
  | 'CREDENTIAL_IN_PAYLOAD'
  | 'PAYLOAD_TOO_LARGE'
  | 'TIMEOUT'
  | 'CANCELLED'
  | 'CONFLICT'
  | 'UNAVAILABLE'
  | 'FAILED'

export interface OperationError {
  readonly category: OperationErrorCategory
  readonly code: OperationErrorCode
  readonly message: string
  readonly retryable: boolean
  readonly details?: Readonly<Record<string, unknown>>
}

export interface OperationSuccess<T = unknown> {
  readonly contract_version: DesktopContractVersion
  readonly operation: OperationId
  readonly request_id: string
  readonly ok: true
  readonly result: T
}

export interface OperationFailure {
  readonly contract_version: DesktopContractVersion
  readonly operation: OperationId
  readonly request_id: string
  readonly ok: false
  readonly error: OperationError
}

export type OperationResponse<T = unknown> = OperationSuccess<T> | OperationFailure

export type ContractValidationCode =
  | 'INVALID_REQUEST'
  | 'UNSUPPORTED_OPERATION'
  | 'IMPLICIT_IDENTITY'
  | 'CREDENTIAL_IN_PAYLOAD'
  | 'PAYLOAD_TOO_LARGE'

export class ContractValidationError extends Error {
  readonly code: ContractValidationCode

  constructor(message: string, code: ContractValidationCode = 'INVALID_REQUEST') {
    super(message)
    this.name = 'ContractValidationError'
    this.code = code
  }
}

const REQUEST_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$/
const REQUEST_KEYS = new Set(['contract_version', 'operation', 'request_id', 'timeout_ms', 'payload'])
const RESPONSE_SUCCESS_KEYS = new Set(['contract_version', 'operation', 'request_id', 'ok', 'result'])
const RESPONSE_FAILURE_KEYS = new Set(['contract_version', 'operation', 'request_id', 'ok', 'error'])
const ERROR_KEYS = new Set(['category', 'code', 'message', 'retryable', 'details'])

const ERROR_CATEGORIES: ReadonlySet<string> = new Set([
  'unavailable',
  'unauthorized',
  'invalid',
  'failed',
])
const ERROR_CODES: ReadonlySet<string> = new Set([
  'NOT_CONNECTED',
  'NOT_IMPLEMENTED',
  'UNSUPPORTED_OPERATION',
  'AUTH_REQUIRED',
  'OWNER_DENIED',
  'INVALID_REQUEST',
  'INVALID_RESPONSE',
  'IMPLICIT_IDENTITY',
  'CREDENTIAL_IN_PAYLOAD',
  'PAYLOAD_TOO_LARGE',
  'TIMEOUT',
  'CANCELLED',
  'CONFLICT',
  'UNAVAILABLE',
  'FAILED',
])

const CREDENTIAL_KEYS = new Set([
  'authorization',
  'bearer',
  'token',
  'access_token',
  'refresh_token',
  'id_token',
  'session_token',
  'gateway_token',
  'password',
  'passwd',
  'secret',
  'client_secret',
  'private_key',
  'api_key',
  'apikey',
  'credential',
  'credentials',
  'cookie',
])

const IDENTITY_KEYS = new Set(['owner', 'owner_id', 'target_owner', 'actor'])

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function normaliseKey(key: string): string {
  return key.trim().toLowerCase().replace(/[-\s]+/g, '_')
}

function findForbiddenKey(
  value: unknown,
  keys: ReadonlySet<string>,
  path = '$',
): string | null {
  if (Array.isArray(value)) {
    for (const [index, item] of value.entries()) {
      const found = findForbiddenKey(item, keys, `${path}[${index}]`)
      if (found) return found
    }
    return null
  }
  if (!isPlainObject(value)) return null
  for (const [key, child] of Object.entries(value)) {
    const normalised = normaliseKey(key)
    if (keys.has(normalised)) return `${path}.${key}`
    const found = findForbiddenKey(child, keys, `${path}.${key}`)
    if (found) return found
  }
  return null
}

function assertBoundedPayload(payload: Record<string, unknown>): void {
  const credential = findForbiddenKey(payload, CREDENTIAL_KEYS)
  if (credential) {
    throw new ContractValidationError(
      'The request payload must not carry a credential or token.',
      'CREDENTIAL_IN_PAYLOAD',
    )
  }
  const identity = findForbiddenKey(payload, IDENTITY_KEYS)
  if (identity) {
    throw new ContractValidationError(
      'The request payload must not select an owner or actor; the bridge resolves identity server-side.',
      'IMPLICIT_IDENTITY',
    )
  }
  let encoded: string
  try {
    encoded = JSON.stringify(payload)
  } catch {
    throw new ContractValidationError('The request payload must be JSON serialisable.')
  }
  if (new TextEncoder().encode(encoded).length > MAX_REQUEST_BYTES) {
    throw new ContractValidationError(
      `The request payload exceeds the ${MAX_REQUEST_BYTES}-byte bound.`,
      'PAYLOAD_TOO_LARGE',
    )
  }
}

function assertExactKeys(
  value: Record<string, unknown>,
  allowed: ReadonlySet<string>,
  label: string,
): void {
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) {
      throw new ContractValidationError(`${label} has an unsupported field: ${key}.`)
    }
  }
}

export function isOperationId(value: unknown): value is OperationId {
  return typeof value === 'string' && (OPERATION_IDS as readonly string[]).includes(value)
}

export function operationSpec(value: OperationId): OperationSpec {
  return OPERATION_SPECS[value]
}

export function createRequestId(): string {
  const cryptoObject = globalThis.crypto
  if (cryptoObject && typeof cryptoObject.randomUUID === 'function') {
    return cryptoObject.randomUUID()
  }
  return `req-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
}

export function createOperationRequest<T extends Record<string, unknown>>(
  id: OperationId,
  payload: T,
  options: { requestId?: string; timeoutMs?: number } = {},
): OperationRequest<T> {
  if (!isOperationId(id)) {
    throw new ContractValidationError('The operation identifier is not supported.', 'UNSUPPORTED_OPERATION')
  }
  const spec = operationSpec(id)
  const request: OperationRequest<T> = {
    contract_version: DESKTOP_CONTRACT_VERSION,
    operation: id,
    request_id: options.requestId ?? createRequestId(),
    timeout_ms: options.timeoutMs ?? spec.timeoutMs,
    payload,
  }
  return validateOperationRequest(request) as OperationRequest<T>
}

export function validateOperationRequest(value: unknown): OperationRequest {
  if (!isPlainObject(value)) {
    throw new ContractValidationError('The operation request must be a JSON object.')
  }
  assertExactKeys(value, REQUEST_KEYS, 'The operation request')
  if (value.contract_version !== DESKTOP_CONTRACT_VERSION) {
    throw new ContractValidationError(
      `This build supports desktop contract version ${DESKTOP_CONTRACT_VERSION}.`,
    )
  }
  if (!isOperationId(value.operation)) {
    throw new ContractValidationError('The operation identifier is not supported.', 'UNSUPPORTED_OPERATION')
  }
  if (typeof value.request_id !== 'string' || !REQUEST_ID_RE.test(value.request_id)) {
    throw new ContractValidationError('request_id must be a bounded correlation identifier.')
  }
  const spec = operationSpec(value.operation)
  if (
    typeof value.timeout_ms !== 'number' ||
    !Number.isInteger(value.timeout_ms) ||
    value.timeout_ms < MIN_OPERATION_TIMEOUT_MS ||
    value.timeout_ms > spec.maxTimeoutMs
  ) {
    throw new ContractValidationError(
      `timeout_ms must be an integer between ${MIN_OPERATION_TIMEOUT_MS} and ${spec.maxTimeoutMs} for ${value.operation}.`,
    )
  }
  if (!isPlainObject(value.payload)) {
    throw new ContractValidationError('The request payload must be a JSON object.')
  }
  assertBoundedPayload(value.payload)
  return value as unknown as OperationRequest
}

function validateOperationError(value: unknown): OperationError {
  if (!isPlainObject(value)) {
    throw new ContractValidationError('The operation error must be a JSON object.')
  }
  assertExactKeys(value, ERROR_KEYS, 'The operation error')
  if (typeof value.category !== 'string' || !ERROR_CATEGORIES.has(value.category)) {
    throw new ContractValidationError('The error category is not stable or supported.')
  }
  if (typeof value.code !== 'string' || !ERROR_CODES.has(value.code)) {
    throw new ContractValidationError('The error code is not stable or supported.')
  }
  if (typeof value.message !== 'string' || value.message.length < 1 || value.message.length > 500) {
    throw new ContractValidationError('The error message must be between 1 and 500 characters.')
  }
  if (typeof value.retryable !== 'boolean') {
    throw new ContractValidationError('retryable must be a boolean.')
  }
  if (value.details !== undefined && !isPlainObject(value.details)) {
    throw new ContractValidationError('error.details must be an object when present.')
  }
  return value as unknown as OperationError
}

export function validateOperationResponse(
  value: unknown,
  expected: { operation?: OperationId; requestId?: string } = {},
): OperationResponse {
  if (!isPlainObject(value)) {
    throw new ContractValidationError('The operation response must be a JSON object.')
  }
  if (value.contract_version !== DESKTOP_CONTRACT_VERSION) {
    throw new ContractValidationError(
      `This build supports desktop contract version ${DESKTOP_CONTRACT_VERSION}.`,
    )
  }
  if (!isOperationId(value.operation)) {
    throw new ContractValidationError('The response operation identifier is not supported.', 'UNSUPPORTED_OPERATION')
  }
  if (typeof value.request_id !== 'string' || !REQUEST_ID_RE.test(value.request_id)) {
    throw new ContractValidationError('The response request_id is not a bounded correlation identifier.')
  }
  if (expected.operation && value.operation !== expected.operation) {
    throw new ContractValidationError('The response operation does not match the request.')
  }
  if (expected.requestId && value.request_id !== expected.requestId) {
    throw new ContractValidationError('The response request_id does not match the request.')
  }
  if (value.ok === true) {
    assertExactKeys(value, RESPONSE_SUCCESS_KEYS, 'The successful response')
    if (!('result' in value)) {
      throw new ContractValidationError('A successful response must carry a result.')
    }
    return value as unknown as OperationSuccess
  }
  if (value.ok === false) {
    assertExactKeys(value, RESPONSE_FAILURE_KEYS, 'The failed response')
    validateOperationError(value.error)
    return value as unknown as OperationFailure
  }
  throw new ContractValidationError('The response must say whether the operation succeeded.')
}

export function errorCategoryForHttpStatus(status: number): OperationErrorCategory {
  if (status === 401 || status === 403) return 'unauthorized'
  if (status === 400 || status === 404 || status === 405 || status === 422) return 'invalid'
  if (status === 429 || status === 502 || status === 503 || status === 504) return 'unavailable'
  return 'failed'
}

export function operationFailure(
  id: OperationId,
  requestId: string,
  error: OperationError,
): OperationFailure {
  const failure: OperationFailure = {
    contract_version: DESKTOP_CONTRACT_VERSION,
    operation: id,
    request_id: requestId,
    ok: false,
    error,
  }
  validateOperationResponse(failure, { operation: id, requestId })
  return failure
}

export const NOT_CONNECTED_ERROR: OperationError = {
  category: 'unavailable',
  code: 'NOT_CONNECTED',
  message: 'The desktop workspace could not reach its Python health route.',
  retryable: true,
}

export function cancelledError(): OperationError {
  return {
    category: 'failed',
    code: 'CANCELLED',
    message: 'The operation was cancelled before it completed.',
    retryable: true,
  }
}

export function unsupportedOperationError(): OperationError {
  return {
    category: 'invalid',
    code: 'UNSUPPORTED_OPERATION',
    message: 'The requested operation is not part of the versioned contract.',
    retryable: false,
  }
}
