import {
  CircleSlash,
  LockKeyhole,
  PlugZap,
  ShieldCheck,
  type LucideIcon,
} from 'lucide-react'

import { WORKSPACES } from '@/app/workspaces'
import { Badge } from '@/components/ui/badge'
import {
  CAPABILITY_CLASSIFICATIONS,
  capabilitiesForWorkspace,
  capabilityWorkspaces,
  classificationCounts,
  type CapabilityClassification,
  type CapabilityDefinition,
} from '@/lib/backend/capabilities'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'
import { cn } from '@/lib/utils'

const CLASSIFICATION_LABEL_KEYS: Readonly<Record<CapabilityClassification, TranslationKey>> = {
  SAFE_TO_INTEGRATE: 'capability.classification.safe',
  CONTRACT_READY_APPROVAL_REQUIRED: 'capability.classification.contract',
  BLOCKED_BY_D07: 'capability.classification.d07',
  NOT_IMPLEMENTED: 'capability.classification.notImplemented',
}

const CLASSIFICATION_DETAIL_KEYS: Readonly<Record<CapabilityClassification, TranslationKey>> = {
  SAFE_TO_INTEGRATE: 'capability.classification.safe.detail',
  CONTRACT_READY_APPROVAL_REQUIRED: 'capability.classification.contract.detail',
  BLOCKED_BY_D07: 'capability.classification.d07.detail',
  NOT_IMPLEMENTED: 'capability.classification.notImplemented.detail',
}

const CLASSIFICATION_ICONS: Readonly<Record<CapabilityClassification, LucideIcon>> = {
  SAFE_TO_INTEGRATE: ShieldCheck,
  CONTRACT_READY_APPROVAL_REQUIRED: PlugZap,
  BLOCKED_BY_D07: LockKeyhole,
  NOT_IMPLEMENTED: CircleSlash,
}

const CLASSIFICATION_VARIANTS: Readonly<
  Record<CapabilityClassification, 'success' | 'info' | 'warning' | 'outline'>
> = {
  SAFE_TO_INTEGRATE: 'success',
  CONTRACT_READY_APPROVAL_REQUIRED: 'info',
  BLOCKED_BY_D07: 'warning',
  NOT_IMPLEMENTED: 'outline',
}

const GATE_KEYS: Readonly<Record<CapabilityDefinition['approvalGate'], TranslationKey>> = {
  none: 'capability.gate.none',
  'desktop-ipc': 'capability.gate.desktop',
  'token-boundary': 'capability.gate.token',
  'D-07': 'capability.gate.d07',
}

export interface CapabilityStatusPanelProps {
  capabilities: readonly CapabilityDefinition[]
  className?: string
}

/**
 * One reusable presentation of backend capability status.
 *
 * It reports the measured classification and the contract operation. It never
 * renders a success, a count, or a result that a real operation did not return.
 */
export function CapabilityStatusPanel({ capabilities, className }: CapabilityStatusPanelProps) {
  const { t } = useI18n()

  return (
    <ul className={cn('space-y-3', className)} aria-label={t('capability.title')}>
      {capabilities.map((capability) => {
        const Icon = CLASSIFICATION_ICONS[capability.classification]
        return (
          <li
            key={`${capability.workspace}:${capability.id}`}
            className="rounded-xl border bg-card p-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex min-w-0 items-start gap-3">
                <Icon className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <div className="min-w-0 space-y-1">
                  <code className="block break-all font-mono text-xs text-foreground">
                    {capability.id}
                  </code>
                  {capability.operation === null ? (
                    <p className="font-mono text-[0.7rem] leading-5 text-muted-foreground">
                      {t('capability.operation.none')}
                    </p>
                  ) : capability.operation !== capability.id ? (
                    <p className="font-mono text-[0.7rem] leading-5 text-muted-foreground">
                      {capability.operation}
                    </p>
                  ) : null}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {capability.live ? (
                  <Badge variant="success">{t('capability.connected')}</Badge>
                ) : null}
                <Badge variant={CLASSIFICATION_VARIANTS[capability.classification]}>
                  {t(CLASSIFICATION_LABEL_KEYS[capability.classification])}
                </Badge>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5 text-[0.7rem] text-muted-foreground">
              <span className="rounded-md border bg-muted/30 px-2 py-1">
                {t(capability.readOnly ? 'capability.access.read' : 'capability.access.write')}
              </span>
              <span className="rounded-md border bg-muted/30 px-2 py-1">
                {t(
                  capability.requiresActor
                    ? 'capability.actor.required'
                    : 'capability.actor.none',
                )}
              </span>
              <span className="rounded-md border bg-muted/30 px-2 py-1">
                {t(
                  capability.ownerScoped
                    ? 'capability.owner.scoped'
                    : 'capability.owner.none',
                )}
              </span>
              <span className="rounded-md border bg-muted/30 px-2 py-1">
                {t(GATE_KEYS[capability.approvalGate])}
              </span>
            </div>

            <p className="mt-3 text-xs leading-5 text-muted-foreground">
              {t(CLASSIFICATION_DETAIL_KEYS[capability.classification])}
            </p>
          </li>
        )
      })}
    </ul>
  )
}

export interface CapabilityOverviewProps {
  className?: string
}

/** A seven-workspace summary read from the same capability map. */
export function CapabilityOverview({ className }: CapabilityOverviewProps) {
  const { t } = useI18n()

  return (
    <div className={cn('grid gap-3 md:grid-cols-2 xl:grid-cols-3', className)}>
      {capabilityWorkspaces().map((workspaceId) => {
        const workspace = WORKSPACES.find((item) => item.id === workspaceId)
        if (!workspace) return null
        const capabilities = capabilitiesForWorkspace(workspaceId)
        const counts = classificationCounts(capabilities)
        return (
          <div key={workspaceId} className="rounded-xl border bg-card p-4">
            <div className="flex items-center justify-between gap-3">
              <p className="text-sm font-semibold">{t(workspace.labelKey)}</p>
              <span className="font-mono text-xs text-muted-foreground">{capabilities.length}</span>
            </div>
            <ul className="mt-3 space-y-1.5 text-xs text-muted-foreground">
              {CAPABILITY_CLASSIFICATIONS.map((classification) => (
                <li key={classification} className="flex items-center justify-between gap-3">
                  <span>{t(CLASSIFICATION_LABEL_KEYS[classification])}</span>
                  <span className="font-mono">{counts[classification]}</span>
                </li>
              ))}
            </ul>
          </div>
        )
      })}
    </div>
  )
}
