import type { WorkspaceId } from '@/app/workspaces'

import type { OperationId } from '@/lib/backend/contract'

/**
 * How a real backend capability relates to this React workspace.
 *
 * `SAFE_TO_INTEGRATE` means the Python operation exists and its authorization
 * semantics are established, with no owner selection in the request. Only the
 * explicitly marked ``live`` entries are connected; every other connected claim
 * still needs an approved desktop bridge.
 */
export type CapabilityClassification =
  | 'SAFE_TO_INTEGRATE'
  | 'CONTRACT_READY_APPROVAL_REQUIRED'
  | 'BLOCKED_BY_D07'
  | 'NOT_IMPLEMENTED'

export type CapabilityApprovalGate = 'none' | 'desktop-ipc' | 'token-boundary' | 'D-07'

export interface CapabilityDefinition {
  readonly id: string
  readonly workspace: WorkspaceId
  readonly operation: OperationId | null
  readonly classification: CapabilityClassification
  readonly readOnly: boolean
  readonly requiresActor: boolean
  readonly ownerScoped: boolean
  readonly approvalGate: CapabilityApprovalGate
  /** True only for an operation this build really calls. */
  readonly live?: boolean
}

export const CAPABILITY_CLASSIFICATIONS: readonly CapabilityClassification[] = [
  'SAFE_TO_INTEGRATE',
  'CONTRACT_READY_APPROVAL_REQUIRED',
  'BLOCKED_BY_D07',
  'NOT_IMPLEMENTED',
]

/**
 * The capability map measured against the real Python call sites.
 *
 * An operation id is present only when a real Python/HTTP operation exists.
 * `null` means no versioned operation exists yet, so the UI must not imply one.
 * R7-A0.05 connects thirteen read-only operations. D-07 is the trusted
 * profile-to-owner mapping and remains DESIGN PROPOSED — ACCEPTANCE PENDING.
 */
export const CAPABILITIES: readonly CapabilityDefinition[] = [
  {
    id: 'home.health',
    workspace: 'home',
    operation: 'health.check',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'home.readiness',
    workspace: 'home',
    operation: 'health.ready',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'home.dashboard',
    workspace: 'home',
    operation: 'home.status',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'conversation.service-status',
    workspace: 'conversation',
    operation: 'conversation.status',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'conversation.ask',
    workspace: 'conversation',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: true,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'conversation.history',
    workspace: 'conversation',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: true,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'none',
  },
  {
    id: 'memory.architecture',
    workspace: 'memory',
    operation: 'memory.status',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'memory.identities',
    workspace: 'memory',
    operation: 'characters.list',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: true,
    requiresActor: true,
    ownerScoped: false,
    approvalGate: 'desktop-ipc',
  },
  {
    id: 'memory.recall',
    workspace: 'memory',
    operation: 'memory.recall',
    classification: 'BLOCKED_BY_D07',
    readOnly: true,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'memory.remember',
    workspace: 'memory',
    operation: 'memory.remember',
    classification: 'BLOCKED_BY_D07',
    readOnly: false,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'memory.audit',
    workspace: 'memory',
    operation: 'audit.list',
    classification: 'BLOCKED_BY_D07',
    readOnly: true,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'memory.knowledge-search',
    workspace: 'memory',
    operation: 'knowledge.search',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'learning.operational-status',
    workspace: 'learning',
    operation: 'learning.status',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'learning.curriculum-browser',
    workspace: 'learning',
    operation: 'learning.curriculum',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'learning.review',
    workspace: 'learning',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'none',
  },
  {
    id: 'learning.training',
    workspace: 'learning',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'none',
  },
  {
    id: 'learning.evaluation',
    workspace: 'learning',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: true,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'none',
  },
  {
    id: 'characters.catalog',
    workspace: 'characters',
    operation: 'characters.catalog',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'characters.identities',
    workspace: 'characters',
    operation: 'characters.list',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: true,
    requiresActor: true,
    ownerScoped: false,
    approvalGate: 'desktop-ipc',
  },
  {
    id: 'characters.config',
    workspace: 'characters',
    operation: null,
    classification: 'BLOCKED_BY_D07',
    readOnly: false,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'characters.memory',
    workspace: 'characters',
    operation: null,
    classification: 'BLOCKED_BY_D07',
    readOnly: true,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'studios.runtime-status',
    workspace: 'studios',
    operation: 'studios.status',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'studios.code',
    workspace: 'studios',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'studios.presentation',
    workspace: 'studios',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'studios.docs',
    workspace: 'studios',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'studios.scene',
    workspace: 'studios',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'studios.training',
    workspace: 'studios',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'studios.romance',
    workspace: 'studios',
    operation: null,
    classification: 'BLOCKED_BY_D07',
    readOnly: false,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'studios.workplace',
    workspace: 'studios',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
  {
    id: 'studios.knowledge-base',
    workspace: 'studios',
    operation: null,
    classification: 'BLOCKED_BY_D07',
    readOnly: false,
    requiresActor: true,
    ownerScoped: true,
    approvalGate: 'D-07',
  },
  {
    id: 'settings.runtime-status',
    workspace: 'settings',
    operation: 'settings.status',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'settings.app-info',
    workspace: 'settings',
    operation: 'app.info',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'settings.runtime-features',
    workspace: 'settings',
    operation: 'app.features',
    classification: 'SAFE_TO_INTEGRATE',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
    live: true,
  },
  {
    id: 'settings.api-status',
    workspace: 'settings',
    operation: 'localApi.status',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: true,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'desktop-ipc',
  },
  {
    id: 'settings.api-start',
    workspace: 'settings',
    operation: 'localApi.start',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'desktop-ipc',
  },
  {
    id: 'settings.api-stop',
    workspace: 'settings',
    operation: 'localApi.stop',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'desktop-ipc',
  },
  {
    id: 'settings.token-provision',
    workspace: 'settings',
    operation: 'localApi.token.provision',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'token-boundary',
  },
  {
    id: 'settings.token-rotate',
    workspace: 'settings',
    operation: 'localApi.token.rotate',
    classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'token-boundary',
  },
  {
    id: 'settings.python-preferences',
    workspace: 'settings',
    operation: null,
    classification: 'NOT_IMPLEMENTED',
    readOnly: false,
    requiresActor: false,
    ownerScoped: false,
    approvalGate: 'none',
  },
]

const WORKSPACE_ORDER: readonly WorkspaceId[] = [
  'home',
  'conversation',
  'memory',
  'learning',
  'characters',
  'studios',
  'settings',
]

const BY_WORKSPACE: Readonly<Record<WorkspaceId, readonly CapabilityDefinition[]>> = {
  home: CAPABILITIES.filter((item) => item.workspace === 'home'),
  conversation: CAPABILITIES.filter((item) => item.workspace === 'conversation'),
  memory: CAPABILITIES.filter((item) => item.workspace === 'memory'),
  learning: CAPABILITIES.filter((item) => item.workspace === 'learning'),
  characters: CAPABILITIES.filter((item) => item.workspace === 'characters'),
  studios: CAPABILITIES.filter((item) => item.workspace === 'studios'),
  settings: CAPABILITIES.filter((item) => item.workspace === 'settings'),
}

export function capabilitiesForWorkspace(workspace: WorkspaceId): readonly CapabilityDefinition[] {
  return BY_WORKSPACE[workspace]
}

export function capabilityById(id: string): CapabilityDefinition | undefined {
  return CAPABILITIES.find((item) => item.id === id)
}

export function capabilityWorkspaces(): readonly WorkspaceId[] {
  return WORKSPACE_ORDER
}

export function classificationCounts(
  capabilities: readonly CapabilityDefinition[] = CAPABILITIES,
): Readonly<Record<CapabilityClassification, number>> {
  const counts: Record<CapabilityClassification, number> = {
    SAFE_TO_INTEGRATE: 0,
    CONTRACT_READY_APPROVAL_REQUIRED: 0,
    BLOCKED_BY_D07: 0,
    NOT_IMPLEMENTED: 0,
  }
  for (const capability of capabilities) counts[capability.classification] += 1
  return counts
}

const CLASSIFICATION_SEVERITY: Readonly<Record<CapabilityClassification, number>> = {
  SAFE_TO_INTEGRATE: 0,
  CONTRACT_READY_APPROVAL_REQUIRED: 1,
  BLOCKED_BY_D07: 2,
  NOT_IMPLEMENTED: 3,
}

export function highestClassification(
  capabilities: readonly CapabilityDefinition[],
): CapabilityClassification | null {
  if (capabilities.length === 0) return null
  return capabilities.reduce<CapabilityClassification>(
    (highest, item) =>
      CLASSIFICATION_SEVERITY[item.classification] > CLASSIFICATION_SEVERITY[highest]
        ? item.classification
        : highest,
    capabilities[0].classification,
  )
}
