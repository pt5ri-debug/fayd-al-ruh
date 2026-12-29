import { afterEach, describe, expect, it, vi } from 'vitest'

import { loadAppInfo } from '@/lib/backend/app-info'
import {
  approvedOperationsForRuntime,
  invokeApprovedOperation,
  resetRuntimeBridge,
  resolveRuntimeBridge,
  runtimeDescriptor,
  runtimeSupports,
} from '@/lib/runtime'
import { APPROVED_OPERATIONS } from '@/lib/runtime/approved'
import type { RuntimeBridge } from '@/lib/runtime/types'

const APP_INFO = {
  name: 'Fayd Al-Ruh',
  version: '2.3.0',
  packaging: 'source',
  python_version: '3.13',
  default_interface: 'tkinter',
  offline: 'not_enforced',
}

function fakeBridge(descriptor: RuntimeBridge['descriptor']): RuntimeBridge {
  return {
    descriptor,
    supports: () => false,
    invoke: async () => ({
      state: 'unavailable',
      result: null,
      error: {
        category: 'unavailable',
        code: 'NOT_CONNECTED',
        message: 'stub',
        retryable: true,
      },
      requestId: null,
      checkedAt: '2026-12-29T00:00:00.000Z',
    }),
  }
}

afterEach(() => {
  resetRuntimeBridge()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('runtime resolution', () => {
  it('resolves the browser runtime in an ordinary window', () => {
    resetRuntimeBridge()
    expect(runtimeDescriptor().kind).toBe('browser')
    expect(approvedOperationsForRuntime()).toHaveLength(APPROVED_OPERATIONS.length)
  })

  it('resolves the tauri runtime when the shell marker is present', () => {
    vi.stubGlobal('__TAURI_INTERNALS__', {})
    resetRuntimeBridge()
    expect(runtimeDescriptor().kind).toBe('tauri')
    expect(runtimeDescriptor().bridge).toBe('not-authorized')
    expect(approvedOperationsForRuntime()).toHaveLength(0)
    expect(runtimeSupports('app.info')).toBe(false)
  })

  it('accepts an explicit bridge without any component changing', async () => {
    const bridge = fakeBridge({ kind: 'browser', bridge: 'authorized', reasonKey: null })
    resolveRuntimeBridge(bridge)
    const outcome = await invokeApprovedOperation('app.info', (value) => value)
    expect(outcome.state).toBe('unavailable')
    expect(outcome.error?.message).toBe('stub')
  })

  it('routes the real loaders through the resolved runtime', async () => {
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const requestId = JSON.parse(String(init?.body)).request_id as string
      return new Response(
        JSON.stringify({
          contract_version: '1.0',
          operation: 'app.info',
          request_id: requestId,
          ok: true,
          result: APP_INFO,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      )
    })
    vi.stubGlobal('fetch', fetcher)
    resetRuntimeBridge()

    const outcome = await loadAppInfo()
    expect(outcome.state).toBe('success')
    expect(outcome.result?.name).toBe('Fayd Al-Ruh')
    expect(fetcher).toHaveBeenCalledTimes(1)
  })

  it('makes the same loader honest in the desktop shell', async () => {
    const fetcher = vi.fn()
    vi.stubGlobal('fetch', fetcher)
    vi.stubGlobal('__TAURI_INTERNALS__', {})
    resetRuntimeBridge()

    const outcome = await loadAppInfo()
    expect(outcome.state).toBe('unavailable')
    expect(outcome.error?.code).toBe('NOT_CONNECTED')
    expect(fetcher).not.toHaveBeenCalled()
  })
})
