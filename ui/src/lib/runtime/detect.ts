import type { RuntimeDescriptor, RuntimeKind } from '@/lib/runtime/types'

/**
 * Which runtime is this window really running in?
 *
 * Tauri 2 installs `__TAURI_INTERNALS__` on the window (older builds and some
 * configurations expose `__TAURI__` or `isTauri`), so the check reads those
 * globals rather than sniffing the user agent — a browser can claim any agent
 * string, but it cannot forge the shell's injected object without already
 * running inside the shell.
 */
export interface RuntimeScope {
  readonly __TAURI_INTERNALS__?: unknown
  readonly __TAURI__?: unknown
  readonly isTauri?: unknown
}

function defaultScope(): RuntimeScope {
  const candidate = globalThis as unknown as RuntimeScope
  return candidate ?? {}
}

export function detectRuntimeKind(scope: RuntimeScope | undefined = defaultScope()): RuntimeKind {
  if (!scope) return 'browser'
  if (scope.__TAURI_INTERNALS__ !== undefined && scope.__TAURI_INTERNALS__ !== null) return 'tauri'
  if (scope.__TAURI__ !== undefined && scope.__TAURI__ !== null) return 'tauri'
  if (scope.isTauri === true) return 'tauri'
  return 'browser'
}

/**
 * The one statement of what each runtime may reach.
 *
 * The desktop shell registers no custom IPC command and its CSP does not reach
 * the local service, so it has no authorized path to the Python routes; the
 * browser has the approved same-origin read-only routes. Neither is inferred
 * from a request succeeding — both adapters take their descriptor from here, so
 * the panel and the bridge can never disagree.
 */
export function descriptorFor(kind: RuntimeKind): RuntimeDescriptor {
  return kind === 'tauri'
    ? { kind, bridge: 'not-authorized', reasonKey: 'runtime.mode.tauriReason' }
    : { kind, bridge: 'authorized', reasonKey: null }
}

export function describeRuntime(
  scope: RuntimeScope | undefined = defaultScope(),
): RuntimeDescriptor {
  return descriptorFor(detectRuntimeKind(scope))
}
