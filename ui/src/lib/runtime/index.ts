import type { OperationId } from '@/lib/backend/contract'
import type { DesktopCallOptions, DesktopCallResult } from '@/lib/backend/desktop-call'
import { APPROVED_OPERATIONS, isApprovedOperation, type ApprovedOperation } from '@/lib/runtime/approved'
import { createBrowserRuntime } from '@/lib/runtime/browser'
import { detectRuntimeKind } from '@/lib/runtime/detect'
import { createTauriRuntime } from '@/lib/runtime/tauri'
import type { RuntimeBridge, RuntimeDescriptor } from '@/lib/runtime/types'

/**
 * The one place the runtime bridge is chosen, and the one call path the UI uses.
 *
 * Resolution happens once per window: the detected runtime kind picks the
 * implementation. `resolveRuntimeBridge` accepts an explicit bridge so a test —
 * or a future shell that really gains an approved bridge — can supply one
 * without any component changing.
 */
let current: RuntimeBridge | null = null

/**
 * Resolve — or install — the bridge for this window.
 *
 * An explicit bridge is installed and returned, so a test (or a future shell
 * that really gains an approved bridge) supplies one without any component
 * changing; with no argument the detected runtime is resolved once and reused.
 */
export function resolveRuntimeBridge(override?: RuntimeBridge | null): RuntimeBridge {
  if (override) {
    current = override
    return current
  }
  if (current) return current
  current = detectRuntimeKind() === 'tauri' ? createTauriRuntime() : createBrowserRuntime()
  return current
}

/** Drop the cached bridge. Used by tests and by a runtime that changes kind. */
export function resetRuntimeBridge(): void {
  current = null
}

export function runtimeDescriptor(): RuntimeDescriptor {
  return resolveRuntimeBridge().descriptor
}

export function runtimeSupports(operation: OperationId): boolean {
  return resolveRuntimeBridge().supports(operation)
}

export function approvedOperationsForRuntime(): readonly ApprovedOperation[] {
  const bridge = resolveRuntimeBridge()
  return APPROVED_OPERATIONS.filter((operation) => bridge.supports(operation))
}

/**
 * Invoke one approved read-only operation through the runtime in force.
 *
 * Each bridge refuses an id outside `APPROVED_OPERATIONS` itself, so the closed
 * operation set holds even if a caller casts a string, and no runtime can be
 * talked into a generic invoke.
 */
export async function invokeApprovedOperation<T>(
  operation: OperationId,
  parseResult: (value: unknown) => T | null,
  options: DesktopCallOptions = {},
): Promise<DesktopCallResult<T>> {
  return resolveRuntimeBridge().invoke<T>(operation, parseResult, options)
}

export { APPROVED_OPERATIONS, isApprovedOperation }
export type { ApprovedOperation }
export type { RuntimeBridge, RuntimeDescriptor, RuntimeKind } from '@/lib/runtime/types'
