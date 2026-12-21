import { describe, expect, it } from 'vitest'

import { backendStatus, isTauriRuntime } from '@/lib/backend/status'

describe('backend boundary', () => {
  it('reports the honest disconnected state and its blockers', () => {
    const status = backendStatus()
    expect(status.state).toBe('not-connected')
    expect(status.blockerKeys).toHaveLength(4)
    expect(status.blockerKeys).toContain('backend.reason.tokenBoundary')
    expect(status.nextStepKey).toBe('backend.dialog.nextStep')
  })

  it('detects the Tauri runtime marker without importing an IPC client', () => {
    expect(isTauriRuntime()).toBe(false)
    Object.defineProperty(window, '__TAURI_INTERNALS__', {
      configurable: true,
      value: {},
    })
    try {
      expect(isTauriRuntime()).toBe(true)
    } finally {
      delete (window as Window & { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__
    }
  })
})
