import { afterEach, describe, expect, it, vi } from 'vitest'

import type { OperationId } from '@/lib/backend/contract'
import { createBrowserRuntime } from '@/lib/runtime/browser'
import { APPROVED_OPERATIONS } from '@/lib/runtime/approved'
import { createTauriRuntime, TAURI_BRIDGE_MESSAGE } from '@/lib/runtime/tauri'
import { BACKEND_ORIGIN } from '@/lib/runtime/types'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function envelope(operation: string, requestId: string, result: unknown): Response {
  return new Response(
    JSON.stringify({
      contract_version: '1.0',
      operation,
      request_id: requestId,
      ok: true,
      result,
    }),
    { status: 200, headers: { 'Content-Type': 'application/json' } },
  )
}

const APP_INFO = {
  name: 'Fayd Al-Ruh',
  version: '2.3.0',
  packaging: 'source',
  python_version: '3.13',
  default_interface: 'tkinter',
  offline: 'not_enforced',
}

describe('browser runtime', () => {
  it('reports itself authorized and supports every approved operation', () => {
    const runtime = createBrowserRuntime()
    expect(runtime.descriptor.bridge).toBe('authorized')
    for (const operation of APPROVED_OPERATIONS) expect(runtime.supports(operation)).toBe(true)
    expect(runtime.supports('memory.recall')).toBe(false)
  })

  it('calls the approved same-origin route with no credential and no owner', async () => {
    const calls: { url: string; init: RequestInit }[] = []
    const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      calls.push({ url: String(url), init: init ?? {} })
      const requestId = JSON.parse(String(init?.body)).request_id as string
      return envelope('app.info', requestId, APP_INFO)
    })
    vi.stubGlobal('fetch', fetcher)

    const runtime = createBrowserRuntime()
    const outcome = await runtime.invoke('app.info', (value) => value as typeof APP_INFO)

    expect(outcome.state).toBe('success')
    expect(calls).toHaveLength(1)
    expect(calls[0].url).toBe('/api/app/info')
    const init = calls[0].init
    expect(init.credentials).toBe('omit')
    const headers = new Headers(init.headers)
    expect(headers.get('Authorization')).toBeNull()
    const body = JSON.parse(String(init.body)) as Record<string, unknown>
    expect(Object.keys(body).sort()).toEqual(
      ['contract_version', 'operation', 'payload', 'request_id', 'timeout_ms'].sort(),
    )
    expect(JSON.stringify(body)).not.toMatch(/owner|token|bearer|authorization/i)
  })

  it('refuses an operation outside the approved set before any request is built', async () => {
    const fetcher = vi.fn()
    vi.stubGlobal('fetch', fetcher)
    const runtime = createBrowserRuntime()

    for (const operation of ['memory.recall', 'localApi.start', 'audit.list', 'characters.list']) {
      const outcome = await runtime.invoke(operation as OperationId, (value) => value)
      expect(outcome.state).toBe('invalid')
      expect(outcome.error?.code).toBe('UNSUPPORTED_OPERATION')
      expect(outcome.result).toBeNull()
    }
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('reports an absent backend as unavailable rather than as an empty success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('Failed to fetch')
      }),
    )
    const runtime = createBrowserRuntime()
    const outcome = await runtime.invoke('app.info', (value) => value)
    expect(outcome.state).toBe('unavailable')
    expect(outcome.error?.code).toBe('NOT_CONNECTED')
    expect(outcome.result).toBeNull()
  })

  it('rejects a body that does not match the documented result shape', async () => {
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = JSON.parse(String(init?.body)).request_id as string
      return envelope('app.info', requestId, { ...APP_INFO, token: 'leaked' })
    })
    vi.stubGlobal('fetch', fetcher)
    const runtime = createBrowserRuntime()
    const outcome = await runtime.invoke('app.info', (value) => {
      const record = value as Record<string, unknown>
      return 'token' in record ? null : (value as typeof APP_INFO)
    })
    expect(outcome.state).toBe('invalid')
    expect(outcome.error?.code).toBe('INVALID_RESPONSE')
  })

  it('marks backend data as backend origin, never as demo data', async () => {
    expect(BACKEND_ORIGIN).toBe('backend')
  })
})

describe('tauri runtime', () => {
  it('reports no authorized bridge and supports nothing', () => {
    const runtime = createTauriRuntime()
    expect(runtime.descriptor.kind).toBe('tauri')
    expect(runtime.descriptor.bridge).toBe('not-authorized')
    for (const operation of APPROVED_OPERATIONS) expect(runtime.supports(operation)).toBe(false)
  })

  it('answers every operation with a named unavailable, and opens no connection', async () => {
    const fetcher = vi.fn()
    vi.stubGlobal('fetch', fetcher)
    const runtime = createTauriRuntime()

    for (const operation of APPROVED_OPERATIONS) {
      const outcome = await runtime.invoke(operation, (value) => value)
      expect(outcome.state).toBe('unavailable')
      expect(outcome.error?.code).toBe('NOT_CONNECTED')
      expect(outcome.error?.message).toBe(TAURI_BRIDGE_MESSAGE)
      expect(outcome.result).toBeNull()
    }
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('does not touch the shell IPC surface even when it is present', async () => {
    const invoke = vi.fn()
    vi.stubGlobal('__TAURI_INTERNALS__', { invoke })
    const runtime = createTauriRuntime()
    await runtime.invoke('app.info', (value) => value)
    expect(invoke).not.toHaveBeenCalled()
    vi.unstubAllGlobals()
  })
})
