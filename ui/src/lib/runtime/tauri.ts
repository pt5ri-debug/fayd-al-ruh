import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import { descriptorFor } from '@/lib/runtime/detect'
import { refusal, type RuntimeBridge } from '@/lib/runtime/types'

export const TAURI_DESCRIPTOR = descriptorFor('tauri')

export const TAURI_BRIDGE_MESSAGE =
  'The desktop shell exposes no authorized Python bridge (D-07 is design-proposed), so this operation is not available in this window.'

/**
 * The Tauri runtime as it exists today: a shell with no IPC bridge.
 *
 * It deliberately exposes **no** operation and opens **no** connection — not
 * even the same-origin route, because the shell's CSP does not permit reaching
 * the local service and inventing an IPC command or a new allowed endpoint is
 * exactly what this build must not do. A read model therefore reports a named,
 * honest `unavailable` instead of an empty success.
 */
export function createTauriRuntime(): RuntimeBridge {
  return {
    descriptor: TAURI_DESCRIPTOR,
    // A narrower signature than the interface: this runtime accepts no
    // operation, so it names no parameter it would ignore.
    supports: () => false,
    invoke: async <T>(): Promise<DesktopCallResult<T>> =>
      refusal<T>(TAURI_BRIDGE_MESSAGE, 'NOT_CONNECTED'),
  }
}
