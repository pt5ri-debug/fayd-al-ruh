import {
  createOperationRequest,
  errorCategoryForHttpStatus,
  operationSpec,
  validateOperationResponse,
  type OperationError,
  type OperationErrorCategory,
} from '@/lib/backend/contract'

/**
 * The one backend operation this slice may call.
 *
 * It is a same-origin route on the desktop workspace server. That server
 * validates the envelope and reads the loopback Local API `GET /health`; the
 * React code never sees, stores, or sends the bearer token.
 */
export const HEALTH_ROUTE = '/api/health'
export const HEALTH_OPERATION = 'health.check' as const

export type HealthCheckState = 'connected' | 'unavailable' | 'unauthorized' | 'invalid' | 'failed'

export interface HealthResult {
  readonly status: 'ok'
  readonly service: string
  readonly contract_version: string
}

export interface HealthCheckResult {
  readonly state: HealthCheckState
  readonly result: HealthResult | null
  readonly error: OperationError | null
  readonly requestId: string | null
  readonly checkedAt: string
}

export interface HealthCheckOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
}

const RESULT_KEYS = new Set(['status', 'service', 'contract_version'])

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function syntax(message: string, category: OperationErrorCategory, code: OperationError['code']): OperationError {
  return {
    category,
    code,
    message,
    retryable: category !== 'invalid' && category !== 'unauthorized',
  }
}

function stateForCategory(category: OperationErrorCategory): HealthCheckState {
  switch (category) {
    case 'unavailable':
      return 'unavailable'
    case 'unauthorized':
      return 'unauthorized'
    case 'invalid':
      return 'invalid'
    case 'failed':
      return 'failed'
  }
}

function terminal(
  state: HealthCheckState,
  requestId: string | null,
  error: OperationError | null = null,
  result: HealthResult | null = null,
): HealthCheckResult {
  return {
    state,
    result,
    error,
    requestId,
    checkedAt: new Date().toISOString(),
  }
}

function failure(requestId: string | null, error: OperationError): HealthCheckResult {
  return terminal(stateForCategory(error.category), requestId, error)
}

function parseHealthResult(value: unknown): HealthResult | null {
  if (!isPlainObject(value) || Object.keys(value).length !== RESULT_KEYS.size) return null
  for (const key of Object.keys(value)) {
    if (!RESULT_KEYS.has(key)) return null
  }
  if (value.status !== 'ok') return null
  if (typeof value.service !== 'string' || value.service.length < 1 || value.service.length > 128) {
    return null
  }
  if (
    typeof value.contract_version !== 'string' ||
    value.contract_version.length < 1 ||
    value.contract_version.length > 64
  ) {
    return null
  }
  return {
    status: 'ok',
    service: value.service,
    contract_version: value.contract_version,
  }
}

function httpFailure(status: number, requestId: string): HealthCheckResult {
  const category = errorCategoryForHttpStatus(status)
  const code: OperationError['code'] =
    status === 401 || status === 403
      ? 'AUTH_REQUIRED'
      : status === 400 || status === 404 || status === 405 || status === 422
        ? 'INVALID_REQUEST'
        : status === 503 || status === 429 || status === 502 || status === 504
          ? 'UNAVAILABLE'
          : 'FAILED'
  return failure(
    requestId,
    syntax(
      status === 503
        ? 'The Python health service is unavailable.'
        : 'The Python health check did not succeed.',
      category,
      code,
    ),
  )
}

export async function checkHealth(options: HealthCheckOptions = {}): Promise<HealthCheckResult> {
  const spec = operationSpec(HEALTH_OPERATION)
  const timeoutMs = options.timeoutMs ?? spec.timeoutMs
  let request
  try {
    request = createOperationRequest(HEALTH_OPERATION, {}, { timeoutMs })
  } catch {
    return failure(
      null,
      syntax(
        'The requested health timeout is outside the versioned contract bounds.',
        'invalid',
        'INVALID_REQUEST',
      ),
    )
  }
  const fetcher = options.fetcher ?? globalThis.fetch?.bind(globalThis)
  if (!fetcher) {
    return failure(
      request.request_id,
      syntax(
        'This browser has no fetch implementation, so the Python health check cannot run.',
        'unavailable',
        'NOT_CONNECTED',
      ),
    )
  }

  const controller = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, timeoutMs)
  const onAbort = () => controller.abort()
  if (options.signal?.aborted) {
    clearTimeout(timer)
    return failure(
      request.request_id,
      syntax('The Python health check was cancelled before it started.', 'failed', 'CANCELLED'),
    )
  }
  options.signal?.addEventListener('abort', onAbort, { once: true })

  try {
    const response = await fetcher(HEALTH_ROUTE, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(request),
      signal: controller.signal,
      credentials: 'omit',
      cache: 'no-store',
      referrerPolicy: 'no-referrer',
    })

    let payload: unknown = null
    try {
      payload = await response.json()
    } catch {
      payload = null
    }

    if (!response.ok) {
      if (isPlainObject(payload) && payload.ok === false) {
        try {
          const parsed = validateOperationResponse(payload, {
            operation: HEALTH_OPERATION,
            requestId: request.request_id,
          })
          if (!parsed.ok) return failure(request.request_id, parsed.error)
        } catch {
          // The HTTP status remains the honest fallback for a malformed body.
        }
      }
      return httpFailure(response.status, request.request_id)
    }

    let envelope
    try {
      envelope = validateOperationResponse(payload, {
        operation: HEALTH_OPERATION,
        requestId: request.request_id,
      })
    } catch {
      return failure(
        request.request_id,
        syntax(
          'The Python health response did not match the versioned desktop contract.',
          'invalid',
          'INVALID_RESPONSE',
        ),
      )
    }
    if (!envelope.ok) return failure(request.request_id, envelope.error)

    const result = parseHealthResult(envelope.result)
    if (!result) {
      return failure(
        request.request_id,
        syntax(
          'The Python health response did not contain the documented public health fields.',
          'invalid',
          'INVALID_RESPONSE',
        ),
      )
    }
    return terminal('connected', request.request_id, null, result)
  } catch (error) {
    if (timedOut) {
      return failure(
        request.request_id,
        syntax(
          `The Python health check timed out after ${timeoutMs} ms.`,
          'failed',
          'TIMEOUT',
        ),
      )
    }
    if (options.signal?.aborted || (error instanceof Error && error.name === 'AbortError')) {
      return failure(
        request.request_id,
        syntax('The Python health check was cancelled.', 'failed', 'CANCELLED'),
      )
    }
    return failure(
      request.request_id,
      syntax(
        'The Python health endpoint is not reachable from this desktop workspace.',
        'unavailable',
        'NOT_CONNECTED',
      ),
    )
  } finally {
    clearTimeout(timer)
    options.signal?.removeEventListener('abort', onAbort)
  }
}
