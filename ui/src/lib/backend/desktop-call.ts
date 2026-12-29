import {
  createOperationRequest,
  errorCategoryForHttpStatus,
  operationSpec,
  validateOperationResponse,
  type OperationError,
  type OperationErrorCategory,
  type OperationId,
} from '@/lib/backend/contract'

/**
 * One call path for the approved same-origin desktop operations.
 *
 * The operation id selects the route from the closed contract table. A caller
 * cannot pass a URL, a Python function name, an owner, or a token. The adapter
 * validates the response envelope and then the operation-specific result.
 */
export type DesktopCallState = 'success' | 'unavailable' | 'unauthorized' | 'invalid' | 'failed'

export interface DesktopCallResult<T> {
  readonly state: DesktopCallState
  readonly result: T | null
  readonly error: OperationError | null
  readonly requestId: string | null
  readonly checkedAt: string
}

export interface DesktopCallOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
  readonly payload?: Readonly<Record<string, unknown>>
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function syntax(
  message: string,
  category: OperationErrorCategory,
  code: OperationError['code'],
): OperationError {
  return {
    category,
    code,
    message,
    retryable: category !== 'invalid' && category !== 'unauthorized',
  }
}

function stateForCategory(category: OperationErrorCategory): DesktopCallState {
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

function terminal<T>(
  state: DesktopCallState,
  requestId: string | null,
  error: OperationError | null = null,
  result: T | null = null,
): DesktopCallResult<T> {
  return {
    state,
    result,
    error,
    requestId,
    checkedAt: new Date().toISOString(),
  }
}

function failure<T>(requestId: string | null, error: OperationError): DesktopCallResult<T> {
  return terminal(stateForCategory(error.category), requestId, error)
}

function httpFailure<T>(status: number, requestId: string): DesktopCallResult<T> {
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
        ? 'The local Python service is unavailable.'
        : 'The Python operation did not succeed.',
      category,
      code,
    ),
  )
}

export async function callDesktopOperation<T>(
  operation: OperationId,
  parseResult: (value: unknown) => T | null,
  options: DesktopCallOptions = {},
): Promise<DesktopCallResult<T>> {
  const spec = operationSpec(operation)
  if (spec.transport !== 'desktop-operation' || !spec.path.startsWith('/api/')) {
    return failure(
      null,
      syntax(
        'This operation has no approved same-origin desktop route.',
        'invalid',
        'UNSUPPORTED_OPERATION',
      ),
    )
  }

  const timeoutMs = options.timeoutMs ?? spec.timeoutMs
  let request
  try {
    request = createOperationRequest(
      operation,
      options.payload ? { ...options.payload } : {},
      { timeoutMs },
    )
  } catch {
    return failure(
      null,
      syntax(
        'The requested timeout is outside the versioned contract bounds.',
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
        'This browser has no fetch implementation, so the Python operation cannot run.',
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
      syntax('The Python operation was cancelled before it started.', 'failed', 'CANCELLED'),
    )
  }
  options.signal?.addEventListener('abort', onAbort, { once: true })

  try {
    const response = await fetcher(spec.path, {
      method: spec.method,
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
            operation,
            requestId: request.request_id,
          })
          if (!parsed.ok) return failure(request.request_id, parsed.error)
        } catch {
          // The HTTP status remains the honest fallback for a malformed body.
        }
      }
      // No versioned envelope came back at all: this origin does not serve the
      // route (a viewing-only preview, a plain static host, an older server).
      // That is unreachable, not a rejected request — but a credential refusal
      // stays a credential refusal even when the body is not JSON.
      if (!isPlainObject(payload) && response.status !== 401 && response.status !== 403) {
        return failure(
          request.request_id,
          syntax(
            `This origin does not serve the ${operation} route, so the Python operation is unavailable here.`,
            'unavailable',
            'NOT_CONNECTED',
          ),
        )
      }
      return httpFailure(response.status, request.request_id)
    }

    let envelope
    try {
      envelope = validateOperationResponse(payload, {
        operation,
        requestId: request.request_id,
      })
    } catch {
      return failure(
        request.request_id,
        syntax(
          'The Python response did not match the versioned desktop contract.',
          'invalid',
          'INVALID_RESPONSE',
        ),
      )
    }
    if (!envelope.ok) return failure(request.request_id, envelope.error)

    const result = parseResult(envelope.result)
    if (result === null) {
      return failure(
        request.request_id,
        syntax(
          'The Python response did not match the documented public result shape.',
          'invalid',
          'INVALID_RESPONSE',
        ),
      )
    }
    return terminal('success', request.request_id, null, result)
  } catch (error) {
    if (timedOut) {
      return failure(
        request.request_id,
        syntax(
          `The Python operation timed out after ${timeoutMs} ms.`,
          'failed',
          'TIMEOUT',
        ),
      )
    }
    if (options.signal?.aborted || (error instanceof Error && error.name === 'AbortError')) {
      return failure(
        request.request_id,
        syntax('The Python operation was cancelled.', 'failed', 'CANCELLED'),
      )
    }
    return failure(
      request.request_id,
      syntax(
        'The Python desktop route is not reachable from this workspace.',
        'unavailable',
        'NOT_CONNECTED',
      ),
    )
  } finally {
    clearTimeout(timer)
    options.signal?.removeEventListener('abort', onAbort)
  }
}
