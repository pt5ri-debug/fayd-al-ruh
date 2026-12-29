import { describe, expect, it } from 'vitest'

import { describeRuntime, detectRuntimeKind, type RuntimeScope } from '@/lib/runtime/detect'

const SHELL_MARKERS: readonly RuntimeScope[] = [
  { __TAURI_INTERNALS__: { invoke: () => undefined } },
  { __TAURI__: { core: {} } },
  { isTauri: true },
]

const BROWSERS: readonly RuntimeScope[] = [
  {},
  { __TAURI_INTERNALS__: undefined, __TAURI__: undefined, isTauri: false },
]

describe('runtime detection', () => {
  it.each(SHELL_MARKERS)('detects the desktop shell from its own marker (%o)', (scope) => {
    expect(detectRuntimeKind(scope)).toBe('tauri')
  })

  it.each(BROWSERS)('detects an ordinary browser (%o)', (scope) => {
    expect(detectRuntimeKind(scope)).toBe('browser')
  })

  it('treats a null marker as absent rather than as a shell', () => {
    expect(detectRuntimeKind({ __TAURI_INTERNALS__: null, __TAURI__: null })).toBe('browser')
  })

  it('never claims a shell for a non-true isTauri value', () => {
    expect(detectRuntimeKind({ isTauri: 'yes' as unknown as boolean })).toBe('browser')
  })

  it('reports the shell as having no authorized bridge, and names the reason', () => {
    const descriptor = describeRuntime({ __TAURI_INTERNALS__: {} })
    expect(descriptor.kind).toBe('tauri')
    expect(descriptor.bridge).toBe('not-authorized')
    expect(descriptor.reasonKey).toBe('runtime.mode.tauriReason')
  })

  it('reports the browser as authorized and names no reason', () => {
    const descriptor = describeRuntime({})
    expect(descriptor.kind).toBe('browser')
    expect(descriptor.bridge).toBe('authorized')
    expect(descriptor.reasonKey).toBeNull()
  })
})
