import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import { invokeApprovedOperation } from '@/lib/runtime'
import { operationSpec } from '@/lib/backend/contract'

/** Public application build metadata, read from the Python program itself. */
export const APP_INFO_OPERATION = 'app.info' as const
export const APP_INFO_ROUTE = operationSpec(APP_INFO_OPERATION).path

export type AppPackaging = 'source' | 'frozen'
export type AppOfflineState = 'enforced' | 'requested' | 'not_enforced'

export interface AppInfoResult {
  readonly name: string
  readonly version: string
  readonly packaging: AppPackaging
  readonly python_version: string
  readonly default_interface: 'tkinter'
  readonly offline: AppOfflineState
}

export interface AppInfoOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
}

const RESULT_KEYS = new Set([
  'name',
  'version',
  'packaging',
  'python_version',
  'default_interface',
  'offline',
])
const PACKAGING = new Set(['source', 'frozen'])
const OFFLINE = new Set(['enforced', 'requested', 'not_enforced'])
const PYTHON_VERSION_RE = /^\d{1,2}\.\d{1,2}$/
const VERSION_RE = /^[0-9A-Za-z][0-9A-Za-z.+_-]{0,63}$/

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseAppInfo(value: unknown): AppInfoResult | null {
  if (!isPlainObject(value) || Object.keys(value).length !== RESULT_KEYS.size) return null
  for (const key of Object.keys(value)) {
    if (!RESULT_KEYS.has(key)) return null
  }
  if (typeof value.name !== 'string' || value.name.length < 1 || value.name.length > 64) {
    return null
  }
  if (typeof value.version !== 'string' || !VERSION_RE.test(value.version)) return null
  if (typeof value.packaging !== 'string' || !PACKAGING.has(value.packaging)) return null
  if (typeof value.python_version !== 'string' || !PYTHON_VERSION_RE.test(value.python_version)) {
    return null
  }
  if (value.default_interface !== 'tkinter') return null
  if (typeof value.offline !== 'string' || !OFFLINE.has(value.offline)) return null
  return {
    name: value.name,
    version: value.version,
    packaging: value.packaging as AppPackaging,
    python_version: value.python_version,
    default_interface: 'tkinter',
    offline: value.offline as AppOfflineState,
  }
}

export async function loadAppInfo(
  options: AppInfoOptions = {},
): Promise<DesktopCallResult<AppInfoResult>> {
  return invokeApprovedOperation(APP_INFO_OPERATION, parseAppInfo, options)
}
