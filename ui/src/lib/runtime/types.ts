import type { OperationId } from '@/lib/backend/contract'
import type { DesktopCallOptions, DesktopCallResult } from '@/lib/backend/desktop-call'

/**
 * The runtime abstraction between the React UI and any Python backend.
 *
 * The UI never calls `fetch`, never imports Tauri, and never decides whether a
 * call is allowed. It asks a `RuntimeBridge` for one of the approved read-only
 * operations; the bridge for the runtime this window is really running in
 * answers. There is no generic invoke, no arbitrary URL, and no operation id a
 * caller can invent: `ApprovedOperation` is a closed union (see `approved.ts`).
 */

export type RuntimeKind = 'tauri' | 'browser'

/**
 * `authorized` means this runtime has an approved path to the Python read-only
 * routes. `not-authorized` means it deliberately has none — the desktop shell
 * exposes no IPC bridge, so it must say so instead of guessing.
 */
export type RuntimeBridgeState = 'authorized' | 'not-authorized'

export interface RuntimeDescriptor {
  readonly kind: RuntimeKind
  readonly bridge: RuntimeBridgeState
  /** A stable, translatable reason key for a bridge that is not authorized. */
  readonly reasonKey: 'runtime.mode.tauriReason' | null
}

export interface RuntimeBridge {
  readonly descriptor: RuntimeDescriptor
  /** True only for an approved operation this runtime can really call. */
  readonly supports: (operation: OperationId) => boolean
  /** The one call path. It must never reach a non-approved operation. */
  readonly invoke: <T>(
    operation: OperationId,
    parseResult: (value: unknown) => T | null,
    options?: DesktopCallOptions,
  ) => Promise<DesktopCallResult<T>>
}

/**
 * Where a rendered figure came from.
 *
 * This build shows backend read models only. `demo` exists so a future preview
 * surface has to label itself instead of passing placeholder numbers off as the
 * application's own state; no adapter here ever returns it.
 */
export type DataOrigin = 'backend' | 'demo'

export const BACKEND_ORIGIN: DataOrigin = 'backend'

export function refusal<T>(
  message: string,
  code: 'NOT_CONNECTED' | 'UNSUPPORTED_OPERATION' = 'UNSUPPORTED_OPERATION',
): DesktopCallResult<T> {
  return {
    state: code === 'NOT_CONNECTED' ? 'unavailable' : 'invalid',
    result: null,
    error: {
      category: code === 'NOT_CONNECTED' ? 'unavailable' : 'invalid',
      code,
      message,
      retryable: code === 'NOT_CONNECTED',
    },
    requestId: null,
    checkedAt: new Date().toISOString(),
  }
}
