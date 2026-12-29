import { afterEach, describe, expect, it, vi } from 'vitest'

import { checkHealth, HEALTH_OPERATION, HEALTH_ROUTE } from '@/lib/backend/health'

function successBody(requestId: string) {
  return {
    contract_version: '1.0',
    operation: HEALTH_OPERATION,
    request_id: requestId,
    ok: true,
    result: {
      status: 'ok',
      service: 'fayd-al-ruh-local-api',
      contract_version: '1.0',
    },
  }
}

function requestIdFrom(body: string): string {
  return JSON.parse(body).request_id as string
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('health adapter', () => {
  it('calls exactly the same-origin health route with a versioned envelope', async () => {
    const captured: { url?: string; init?: RequestInit } = {}
    const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      captured.url = String(url)
      captured.init = init
      const requestId = requestIdFrom(String(init?.body))
      return new Response(JSON.stringify(successBody(requestId)), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    })

    const result = await checkHealth({ fetcher: fetcher as typeof fetch })

    expect(result.state).toBe('connected')
    expect(result.result).toEqual({
      status: 'ok',
      service: 'fayd-al-ruh-local-api',
      contract_version: '1.0',
    })
    const request = JSON.parse(String(captured?.init?.body))
    expect(captured?.url).toBe(HEALTH_ROUTE)
    expect(request.operation).toBe('health.check')
    expect(request.contract_version).toBe('1.0')
    expect(request.payload).toEqual({})
    expect(JSON.stringify(request)).not.toMatch(/owner|actor|token|authorization|bearer/i)
    expect(captured?.init?.credentials).toBe('omit')
    expect(captured?.init?.cache).toBe('no-store')
  })

  it('reports a contract failure envelope from the server', async () => {
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = requestIdFrom(String(init?.body))
      return new Response(
        JSON.stringify({
          contract_version: '1.0',
          operation: HEALTH_OPERATION,
          request_id: requestId,
          ok: false,
          error: {
            category: 'unavailable',
            code: 'UNAVAILABLE',
            message: 'The local Python service is not reachable.',
            retryable: true,
          },
        }),
        { status: 503, headers: { 'Content-Type': 'application/json' } },
      )
    })

    const result = await checkHealth({ fetcher: fetcher as typeof fetch })
    expect(result.state).toBe('unavailable')
    expect(result.error?.code).toBe('UNAVAILABLE')
  })

  it('maps an unauthorized HTTP status without a body', async () => {
    const fetcher = vi.fn(async () => new Response(null, { status: 401 }))
    const result = await checkHealth({ fetcher: fetcher as typeof fetch })
    expect(result.state).toBe('unauthorized')
    expect(result.error?.code).toBe('AUTH_REQUIRED')
  })

  it('reports a route this origin does not serve as unavailable, not invalid', async () => {
    const staticHost = vi.fn(
      async () =>
        new Response('<!DOCTYPE HTML><html><body>404 Not found</body></html>', {
          status: 404,
          headers: { 'Content-Type': 'text/html' },
        }),
    )
    const result = await checkHealth({ fetcher: staticHost as typeof fetch })
    expect(result.state).toBe('unavailable')
    expect(result.error?.code).toBe('NOT_CONNECTED')
    expect(result.error?.message).toContain('does not serve the health.check route')
  })

  it('keeps a credential refusal an unauthorized answer even without a JSON body', async () => {
    const guarded = vi.fn(
      async () => new Response('<html>denied</html>', { status: 403, headers: { 'Content-Type': 'text/html' } }),
    )
    const result = await checkHealth({ fetcher: guarded as typeof fetch })
    expect(result.state).toBe('unauthorized')
    expect(result.error?.code).toBe('AUTH_REQUIRED')
  })

  it('rejects malformed JSON and malformed health fields', async () => {
    const malformedJson = vi.fn(
      async () => new Response('{not json', { status: 200, headers: { 'Content-Type': 'application/json' } }),
    )
    const first = await checkHealth({ fetcher: malformedJson as typeof fetch })
    expect(first.state).toBe('invalid')
    expect(first.error?.code).toBe('INVALID_RESPONSE')

    const extraField = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const body = successBody(requestIdFrom(String(init?.body)))
      return new Response(
        JSON.stringify({ ...body, result: { ...body.result, owner: 'natasha' } }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      )
    })
    const second = await checkHealth({ fetcher: extraField as typeof fetch })
    expect(second.state).toBe('invalid')
    expect(second.result).toBeNull()
  })

  it('rejects a response for another operation', async () => {
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const body = successBody(requestIdFrom(String(init?.body)))
      return new Response(JSON.stringify({ ...body, operation: 'memory.recall' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    })
    const result = await checkHealth({ fetcher: fetcher as typeof fetch })
    expect(result.state).toBe('invalid')
  })

  it('reports a missing endpoint as unavailable and never fakes a connection', async () => {
    const fetcher = vi.fn(async () => {
      throw new TypeError('fetch failed')
    })
    const result = await checkHealth({ fetcher: fetcher as typeof fetch })
    expect(result.state).toBe('unavailable')
    expect(result.error?.code).toBe('NOT_CONNECTED')
    expect(result.result).toBeNull()
  })

  it('aborts a check that exceeds its timeout', async () => {
    vi.useFakeTimers()
    const fetcher = vi.fn(
      (_url: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'))
          })
        }),
    )
    const pending = checkHealth({ fetcher: fetcher as typeof fetch, timeoutMs: 250 })
    await vi.advanceTimersByTimeAsync(300)
    const result = await pending
    expect(result.state).toBe('failed')
    expect(result.error?.code).toBe('TIMEOUT')
  })

  it('reports an external cancellation as cancelled, not unavailable', async () => {
    const controller = new AbortController()
    const fetcher = vi.fn(
      (_url: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'))
          })
        }),
    )
    const pending = checkHealth({ fetcher: fetcher as typeof fetch, signal: controller.signal })
    controller.abort()
    const result = await pending
    expect(result.state).toBe('failed')
    expect(result.error?.code).toBe('CANCELLED')
  })

  it('refuses a timeout outside the contract without calling the server', async () => {
    const fetcher = vi.fn()
    const result = await checkHealth({ fetcher: fetcher as unknown as typeof fetch, timeoutMs: 1 })
    expect(result.state).toBe('invalid')
    expect(result.error?.code).toBe('INVALID_REQUEST')
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('reports no fetch implementation honestly', async () => {
    vi.stubGlobal('fetch', undefined)
    const result = await checkHealth()
    expect(result.state).toBe('unavailable')
    expect(result.error?.code).toBe('NOT_CONNECTED')
  })
})
