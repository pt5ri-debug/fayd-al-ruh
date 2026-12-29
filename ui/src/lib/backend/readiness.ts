import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import { invokeApprovedOperation } from '@/lib/runtime'
import { operationSpec, type OperationError } from '@/lib/backend/contract'

/** The Local API readiness operation, served by one fixed same-origin route. */
export const READINESS_OPERATION = 'health.ready' as const
export const READINESS_ROUTE = operationSpec(READINESS_OPERATION).path

export type ReadinessState = 'ready' | 'unavailable' | 'unauthorized' | 'invalid' | 'failed'

export interface ReadinessResult {
  readonly status: 'ready'
  readonly service: string
  readonly contract_version: string
}

export interface ReadinessCheckResult {
  readonly state: ReadinessState
  readonly result: ReadinessResult | null
  readonly error: OperationError | null
  readonly requestId: string | null
  readonly checkedAt: string
}

export interface ReadinessCheckOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
}

const RESULT_KEYS = new Set(['status', 'service', 'contract_version'])

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseReadinessResult(value: unknown): ReadinessResult | null {
  if (!isPlainObject(value) || Object.keys(value).length !== RESULT_KEYS.size) return null
  for (const key of Object.keys(value)) {
    if (!RESULT_KEYS.has(key)) return null
  }
  if (value.status !== 'ready') return null
  if (typeof value.service !== 'string' || value.service.length < 1 || value.service.length > 128) {
    return null
  }
  if (
    typeof value.contract_version !== 'string' ||
    value.contract_version.length < 1 ||
    value.contract_version.length > 64
  ) {
    return null
  }
  return {
    status: 'ready',
    service: value.service,
    contract_version: value.contract_version,
  }
}

function toReadinessResult(
  call: DesktopCallResult<ReadinessResult>,
): ReadinessCheckResult {
  return {
    state: call.state === 'success' ? 'ready' : call.state,
    result: call.result,
    error: call.error,
    requestId: call.requestId,
    checkedAt: call.checkedAt,
  }
}

export async function checkReadiness(
  options: ReadinessCheckOptions = {},
): Promise<ReadinessCheckResult> {
  return toReadinessResult(
    await invokeApprovedOperation(READINESS_OPERATION, parseReadinessResult, options),
  )
}
