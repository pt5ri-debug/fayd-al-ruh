import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import { invokeApprovedOperation } from '@/lib/runtime'
import {
  operationSpec,
  type OperationError,
} from '@/lib/backend/contract'

/**
 * The health operation uses one fixed same-origin route.
 *
 * The Python bridge validates the envelope and reads the loopback Local API
 * ``GET /health``; React never sees, stores, or sends the bearer token.
 */
export const HEALTH_OPERATION = 'health.check' as const
export const HEALTH_ROUTE = operationSpec(HEALTH_OPERATION).path

export type HealthCheckState = 'connected' | 'unavailable' | 'unauthorized' | 'invalid' | 'failed'

export interface HealthResult {
  readonly status: 'ok'
  readonly service: string
  readonly contract_version: string
}

export interface HealthCheckResult {
  readonly state: HealthCheckState
  readonly result: HealthResult | null
  readonly error: OperationError | null
  readonly requestId: string | null
  readonly checkedAt: string
}

export interface HealthCheckOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
}

const RESULT_KEYS = new Set(['status', 'service', 'contract_version'])

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseHealthResult(value: unknown): HealthResult | null {
  if (!isPlainObject(value) || Object.keys(value).length !== RESULT_KEYS.size) return null
  for (const key of Object.keys(value)) {
    if (!RESULT_KEYS.has(key)) return null
  }
  if (value.status !== 'ok') return null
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
    status: 'ok',
    service: value.service,
    contract_version: value.contract_version,
  }
}

function toHealthResult(
  call: DesktopCallResult<HealthResult>,
): HealthCheckResult {
  return {
    state: call.state === 'success' ? 'connected' : call.state,
    result: call.result,
    error: call.error,
    requestId: call.requestId,
    checkedAt: call.checkedAt,
  }
}

export async function checkHealth(
  options: HealthCheckOptions = {},
): Promise<HealthCheckResult> {
  return toHealthResult(
    await invokeApprovedOperation(HEALTH_OPERATION, parseHealthResult, options),
  )
}
