import { OPERATION_SPECS, type OperationId } from '@/lib/backend/contract'

/**
 * The closed set of operations any runtime may expose to the interface.
 *
 * An operation qualifies only when the versioned contract already marks it
 * read-only, owner-free, unauthenticated, and reachable through the approved
 * same-origin desktop route. That deliberately excludes every owner-scoped
 * memory operation, the audit trail, the character identity list, and the whole
 * Local API/token surface: they exist in the contract but no runtime bridge in
 * this build is allowed to reach them.
 */
export const APPROVED_OPERATIONS = [
  'health.check',
  'health.ready',
  'app.info',
  'app.features',
  'home.status',
  'conversation.status',
  'memory.status',
  'learning.status',
  'characters.catalog',
  'studios.status',
  'settings.status',
  'learning.curriculum',
] as const

export type ApprovedOperation = (typeof APPROVED_OPERATIONS)[number]

/**
 * Operations the versioned contract could still expose but an owner decision
 * excludes. `knowledge.search` is excluded by the owner's D-C decision (recorded
 * in R7-A0.09): the bridge serves no route for it, so no runtime in this build
 * may call it and no later contract change re-opens it by itself.
 */
export const OWNER_EXCLUDED_OPERATIONS = ['knowledge.search'] as const

const APPROVED = new Set<string>(APPROVED_OPERATIONS)
const OWNER_EXCLUDED = new Set<string>(OWNER_EXCLUDED_OPERATIONS)

export function isApprovedOperation(value: unknown): value is ApprovedOperation {
  return typeof value === 'string' && APPROVED.has(value)
}

/** True when the versioned contract says this operation is exposable. */
export function contractAllowsExposure(operation: OperationId): boolean {
  if (OWNER_EXCLUDED.has(operation)) return false
  const spec = OPERATION_SPECS[operation]
  return (
    spec.transport === 'desktop-operation' &&
    spec.readOnly &&
    !spec.requiresAuthentication &&
    spec.ownerPolicy === 'none' &&
    spec.path.startsWith('/api/')
  )
}

/**
 * The operations the contract allows but this build does not expose, with the
 * reason. It is read by the capability surface so a gap is named, not hidden.
 */
export const WITHHELD_OPERATIONS: readonly {
  readonly operation: OperationId
  readonly reasonKey:
    | 'runtime.withheld.ownerScoped'
    | 'runtime.withheld.localApi'
    | 'runtime.withheld.identity'
    | 'runtime.withheld.ownerDecision'
}[] = [
  { operation: 'knowledge.search', reasonKey: 'runtime.withheld.ownerDecision' },
  { operation: 'characters.list', reasonKey: 'runtime.withheld.identity' },
  { operation: 'memory.recall', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'memory.remember', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'memory.read', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'memory.correct', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'memory.archive', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'memory.promote', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'audit.list', reasonKey: 'runtime.withheld.ownerScoped' },
  { operation: 'localApi.status', reasonKey: 'runtime.withheld.localApi' },
  { operation: 'localApi.start', reasonKey: 'runtime.withheld.localApi' },
  { operation: 'localApi.stop', reasonKey: 'runtime.withheld.localApi' },
  { operation: 'localApi.token.provision', reasonKey: 'runtime.withheld.localApi' },
  { operation: 'localApi.token.rotate', reasonKey: 'runtime.withheld.localApi' },
]
