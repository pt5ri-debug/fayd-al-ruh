import { callDesktopOperation, type DesktopCallOptions, type DesktopCallResult } from '@/lib/backend/desktop-call'
import type { OperationId } from '@/lib/backend/contract'
import { isApprovedOperation } from '@/lib/runtime/approved'
import { descriptorFor } from '@/lib/runtime/detect'
import { refusal, type RuntimeBridge } from '@/lib/runtime/types'

export const BROWSER_DESCRIPTOR = descriptorFor('browser')

/**
 * The browser runtime: the approved same-origin read-only routes, nothing else.
 *
 * Every call goes through `callDesktopOperation`, which selects the route from
 * the closed contract table, sends no credential (`credentials: 'omit'`), and
 * validates the versioned envelope before a parser sees it. The adapter adds one
 * guard on top: an operation that is not in `APPROVED_OPERATIONS` is refused
 * here, before any request is built, so a caller cannot widen the surface.
 */
export function createBrowserRuntime(): RuntimeBridge {
  return {
    descriptor: BROWSER_DESCRIPTOR,
    supports: (operation: OperationId) => isApprovedOperation(operation),
    invoke: async <T>(
      operation: OperationId,
      parseResult: (value: unknown) => T | null,
      options: DesktopCallOptions = {},
    ): Promise<DesktopCallResult<T>> => {
      if (!isApprovedOperation(operation)) {
        return refusal<T>(
          `The browser runtime does not expose ${operation}. Only the approved read-only operations are reachable.`,
          'UNSUPPORTED_OPERATION',
        )
      }
      return callDesktopOperation<T>(operation, parseResult, options)
    },
  }
}
