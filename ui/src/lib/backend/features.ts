import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import { invokeApprovedOperation } from '@/lib/runtime'
import { operationSpec } from '@/lib/backend/contract'

/** Fixed optional-runtime availability. It is not a persona or memory inventory. */
export const APP_FEATURES_OPERATION = 'app.features' as const
export const APP_FEATURES_ROUTE = operationSpec(APP_FEATURES_OPERATION).path

export type FeatureAvailability = 'available' | 'missing_packages' | 'needs_system'

export interface RuntimeFeature {
  readonly key: string
  readonly title: string
  readonly state: FeatureAvailability
}

export interface AppFeaturesResult {
  readonly features: readonly RuntimeFeature[]
}

export interface AppFeaturesOptions {
  readonly signal?: AbortSignal
  readonly timeoutMs?: number
  readonly fetcher?: typeof fetch
}

const STATES = new Set(['available', 'missing_packages', 'needs_system'])
const FEATURE_KEYS = new Set([
  'key',
  'title',
  'state',
])
const KEY_RE = /^[a-z0-9][a-z0-9.-]{0,63}$/

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseFeature(value: unknown): RuntimeFeature | null {
  if (!isPlainObject(value) || Object.keys(value).length !== FEATURE_KEYS.size) return null
  for (const key of Object.keys(value)) {
    if (!FEATURE_KEYS.has(key)) return null
  }
  if (typeof value.key !== 'string' || !KEY_RE.test(value.key)) return null
  if (typeof value.title !== 'string' || value.title.length < 1 || value.title.length > 128) {
    return null
  }
  if (typeof value.state !== 'string' || !STATES.has(value.state)) return null
  return {
    key: value.key,
    title: value.title,
    state: value.state as FeatureAvailability,
  }
}

function parseFeatures(value: unknown): AppFeaturesResult | null {
  if (!isPlainObject(value) || Object.keys(value).length !== 1) return null
  const rows = value.features
  if (!Array.isArray(rows) || rows.length > 32) return null
  const features: RuntimeFeature[] = []
  const seen = new Set<string>()
  for (const row of rows) {
    const feature = parseFeature(row)
    if (!feature || seen.has(feature.key)) return null
    seen.add(feature.key)
    features.push(feature)
  }
  return { features }
}

export async function loadAppFeatures(
  options: AppFeaturesOptions = {},
): Promise<DesktopCallResult<AppFeaturesResult>> {
  return invokeApprovedOperation(APP_FEATURES_OPERATION, parseFeatures, options)
}
