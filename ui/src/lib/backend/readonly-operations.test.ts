import { afterEach, describe, expect, it, vi } from 'vitest'

import { loadAppInfo, APP_INFO_OPERATION, APP_INFO_ROUTE } from '@/lib/backend/app-info'
import { callDesktopOperation } from '@/lib/backend/desktop-call'
import {
  APP_FEATURES_OPERATION,
  APP_FEATURES_ROUTE,
  loadAppFeatures,
} from '@/lib/backend/features'
import { checkReadiness, READINESS_OPERATION, READINESS_ROUTE } from '@/lib/backend/readiness'

function requestIdFrom(body: string): string {
  return JSON.parse(body).request_id as string
}

function envelope(operation: string, requestId: string, result: unknown) {
  return {
    contract_version: '1.0',
    operation,
    request_id: requestId,
    ok: true,
    result,
  }
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('read-only desktop operations', () => {
  it('uses the approved same-origin routes and no owner or token', async () => {
    const calls: { url: string; init: RequestInit }[] = []
    const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      calls.push({ url: String(url), init: init ?? {} })
      const requestId = requestIdFrom(String(init?.body))
      const path = String(url)
      if (path === READINESS_ROUTE) {
        return jsonResponse(
          envelope(READINESS_OPERATION, requestId, {
            status: 'ready',
            service: 'fayd-al-ruh-local-api',
            contract_version: '1.0',
          }),
        )
      }
      if (path === APP_INFO_ROUTE) {
        return jsonResponse(
          envelope(APP_INFO_OPERATION, requestId, {
            name: 'Fayd Al-Ruh',
            version: '2.3.0',
            packaging: 'source',
            python_version: '3.13',
            default_interface: 'tkinter',
            offline: 'not_enforced',
          }),
        )
      }
      return jsonResponse(
        envelope(APP_FEATURES_OPERATION, requestId, {
          features: [
            { key: 'pdf', title: 'PDF support', state: 'available' },
            { key: 'ocr', title: 'OCR support', state: 'missing_packages' },
          ],
        }),
      )
    })

    const readiness = await checkReadiness({ fetcher: fetcher as typeof fetch })
    const info = await loadAppInfo({ fetcher: fetcher as typeof fetch })
    const features = await loadAppFeatures({ fetcher: fetcher as typeof fetch })

    expect(readiness.state).toBe('ready')
    expect(info.state).toBe('success')
    expect(info.result?.version).toBe('2.3.0')
    expect(features.state).toBe('success')
    expect(features.result?.features).toHaveLength(2)
    expect(calls.map((call) => call.url)).toEqual([
      READINESS_ROUTE,
      APP_INFO_ROUTE,
      APP_FEATURES_ROUTE,
    ])
    expect(READINESS_ROUTE).toBe('/api/health/ready')
    expect(APP_INFO_ROUTE).toBe('/api/app/info')
    expect(APP_FEATURES_ROUTE).toBe('/api/app/features')
    for (const call of calls) {
      expect(call.init.method).toBe('POST')
      expect(call.init.credentials).toBe('omit')
      expect(call.init.cache).toBe('no-store')
      expect(call.init.referrerPolicy).toBe('no-referrer')
      const request = JSON.parse(String(call.init.body))
      expect(request.payload).toEqual({})
      expect(JSON.stringify(request)).not.toMatch(
        /owner|actor|token|authorization|bearer|natasha|hakeem/i,
      )
    }
  })

  it('refuses an operation with no approved same-origin route', async () => {
    const fetcher = vi.fn()
    const result = await callDesktopOperation(
      'memory.recall',
      () => 'unexpected',
      { fetcher: fetcher as unknown as typeof fetch },
    )
    expect(result.state).toBe('invalid')
    expect(result.error?.code).toBe('UNSUPPORTED_OPERATION')
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('rejects a readiness result that is not the documented ready shape', async () => {
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = requestIdFrom(String(init?.body))
      return jsonResponse(
        envelope(READINESS_OPERATION, requestId, {
          status: 'ok',
          service: 'fayd-al-ruh-local-api',
          contract_version: '1.0',
        }),
      )
    })
    const result = await checkReadiness({ fetcher: fetcher as typeof fetch })
    expect(result.state).toBe('invalid')
    expect(result.error?.code).toBe('INVALID_RESPONSE')
  })

  it('rejects an application result that leaks an owner or a path', async () => {
    for (const extra of [
      { owner: 'natasha' },
      { path: '/home/user/.fayd' },
      { token: 'secret' },
    ]) {
      const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
        const requestId = requestIdFrom(String(init?.body))
        return jsonResponse(
          envelope(APP_INFO_OPERATION, requestId, {
            name: 'Fayd Al-Ruh',
            version: '2.3.0',
            packaging: 'source',
            python_version: '3.13',
            default_interface: 'tkinter',
            offline: 'not_enforced',
            ...extra,
          }),
        )
      })
      const result = await loadAppInfo({ fetcher: fetcher as typeof fetch })
      expect(result.state).toBe('invalid')
      expect(result.result).toBeNull()
    }
  })

  it('rejects a duplicate or malformed runtime feature list', async () => {
    const duplicate = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = requestIdFrom(String(init?.body))
      return jsonResponse(
        envelope(APP_FEATURES_OPERATION, requestId, {
          features: [
            { key: 'pdf', title: 'PDF support', state: 'available' },
            { key: 'pdf', title: 'PDF again', state: 'available' },
          ],
        }),
      )
    })
    expect((await loadAppFeatures({ fetcher: duplicate as typeof fetch })).state).toBe(
      'invalid',
    )

    const malformed = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = requestIdFrom(String(init?.body))
      return jsonResponse(
        envelope(APP_FEATURES_OPERATION, requestId, {
          features: [{ key: 'pdf', title: 'PDF support', state: 'connected' }],
        }),
      )
    })
    expect((await loadAppFeatures({ fetcher: malformed as typeof fetch })).state).toBe(
      'invalid',
    )
  })

  it('reports a server failure envelope honestly', async () => {
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = requestIdFrom(String(init?.body))
      return jsonResponse(
        {
          contract_version: '1.0',
          operation: APP_INFO_OPERATION,
          request_id: requestId,
          ok: false,
          error: {
            category: 'unavailable',
            code: 'UNAVAILABLE',
            message: 'The Python program could not read its own metadata.',
            retryable: true,
          },
        },
        503,
      )
    })
    const result = await loadAppInfo({ fetcher: fetcher as typeof fetch })
    expect(result.state).toBe('unavailable')
    expect(result.error?.code).toBe('UNAVAILABLE')
  })

  it('aborts a read-only operation that exceeds its timeout', async () => {
    vi.useFakeTimers()
    const fetcher = vi.fn(
      (_url: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'))
          })
        }),
    )
    const pending = loadAppInfo({ fetcher: fetcher as typeof fetch, timeoutMs: 250 })
    await vi.advanceTimersByTimeAsync(300)
    const result = await pending
    expect(result.state).toBe('failed')
    expect(result.error?.code).toBe('TIMEOUT')
  })
})
