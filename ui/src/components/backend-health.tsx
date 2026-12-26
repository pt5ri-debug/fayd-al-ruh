import { RefreshCw, ShieldCheck } from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { StatusIndicator, type StatusTone } from '@/components/ui/status-indicator'
import { useBackendHealth, type HealthStatus } from '@/lib/backend/health-provider'
import type { OperationErrorCode } from '@/lib/backend/contract'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'
import { cn } from '@/lib/utils'

const STATE_LABEL_KEYS: Readonly<Record<HealthStatus, TranslationKey>> = {
  idle: 'backend.health.state.idle',
  checking: 'backend.health.state.checking',
  connected: 'backend.health.state.connected',
  unavailable: 'backend.health.state.unavailable',
  unauthorized: 'backend.health.state.unauthorized',
  invalid: 'backend.health.state.invalid',
  failed: 'backend.health.state.failed',
}

const STATE_DETAIL_KEYS: Readonly<Record<HealthStatus, TranslationKey>> = {
  idle: 'backend.health.detail.idle',
  checking: 'backend.health.detail.checking',
  connected: 'backend.health.detail.connected',
  unavailable: 'backend.health.detail.unavailable',
  unauthorized: 'backend.health.detail.unauthorized',
  invalid: 'backend.health.detail.invalid',
  failed: 'backend.health.detail.failed',
}

const TONES: Readonly<Record<HealthStatus, StatusTone>> = {
  idle: 'neutral',
  checking: 'info',
  connected: 'success',
  unavailable: 'warning',
  unauthorized: 'danger',
  invalid: 'danger',
  failed: 'danger',
}

const ERROR_KEYS: Partial<Record<OperationErrorCode, TranslationKey>> = {
  NOT_CONNECTED: 'backend.health.reason.notConnected',
  UNAVAILABLE: 'backend.health.reason.unavailable',
  TIMEOUT: 'backend.health.reason.timeout',
  INVALID_RESPONSE: 'backend.health.reason.invalidResponse',
  AUTH_REQUIRED: 'backend.health.reason.authRequired',
  CANCELLED: 'backend.health.reason.cancelled',
  FAILED: 'backend.health.reason.failed',
}

const LIFECYCLE_KEYS: Readonly<Record<HealthStatus, TranslationKey>> = {
  idle: 'backend.lifecycle.state.unknown',
  checking: 'backend.lifecycle.state.starting',
  connected: 'backend.lifecycle.state.ready',
  unavailable: 'backend.lifecycle.state.unavailable',
  unauthorized: 'backend.lifecycle.state.failed',
  invalid: 'backend.lifecycle.state.failed',
  failed: 'backend.lifecycle.state.failed',
}

export interface BackendHealthIndicatorProps {
  className?: string
}

/** The shared header indicator; it never renders a count or a capability claim. */
export function BackendHealthIndicator({ className }: BackendHealthIndicatorProps) {
  const { t } = useI18n()
  const { snapshot } = useBackendHealth()
  return (
    <StatusIndicator
      label={t(STATE_LABEL_KEYS[snapshot.status])}
      tone={TONES[snapshot.status]}
      pulse={snapshot.status === 'checking'}
      className={className}
    />
  )
}

export interface BackendHealthPanelProps {
  className?: string
}

/** One reusable health panel used by Home and Settings. */
export function BackendHealthPanel({ className }: BackendHealthPanelProps) {
  const { locale, t } = useI18n()
  const { refresh, snapshot } = useBackendHealth()
  const errorKey = snapshot.error ? ERROR_KEYS[snapshot.error.code] : undefined
  const formatTime = (value: string | null): string => {
    const date = value ? new Date(value) : null
    return date && !Number.isNaN(date.getTime())
      ? new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'medium' }).format(date)
      : t('backend.health.neverChecked')
  }
  const checkedLabel = formatTime(snapshot.checkedAt)
  const lastSuccessLabel = formatTime(snapshot.lastSuccessAt)
  const lastFailureLabel = formatTime(snapshot.lastFailureAt)

  return (
    <Card className={cn('border-primary/20', className)}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('backend.health.title')}</CardTitle>
          </div>
          <div role="status" aria-live="polite">
            <StatusIndicator
              label={t(STATE_LABEL_KEYS[snapshot.status])}
              tone={TONES[snapshot.status]}
              pulse={snapshot.status === 'checking'}
            />
          </div>
        </div>
        <CardDescription>{t('backend.health.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="rounded-lg border bg-muted/25 p-3 text-sm leading-6 text-muted-foreground">
          <p>{t(STATE_DETAIL_KEYS[snapshot.status])}</p>
          {errorKey ? <p className="mt-1">{t(errorKey)}</p> : null}
          {snapshot.error ? (
            <p className="mt-1 break-words font-mono text-xs">{snapshot.error.message}</p>
          ) : null}
        </div>

        <dl className="grid gap-2 text-xs sm:grid-cols-2">
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lifecycle')}</dt>
            <dd className="font-mono text-foreground">
              {t(LIFECYCLE_KEYS[snapshot.status])}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lastChecked')}</dt>
            <dd className="font-mono text-foreground">{checkedLabel}</dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lastSuccess')}</dt>
            <dd className="font-mono text-foreground">{lastSuccessLabel}</dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lastFailure')}</dt>
            <dd className="font-mono text-foreground">{lastFailureLabel}</dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.operation')}</dt>
            <dd className="font-mono text-foreground">health.check</dd>
          </div>
          {snapshot.result ? (
            <>
              <div className="flex items-center justify-between gap-3 border-b pb-2 sm:col-span-2">
                <dt className="text-muted-foreground">{t('backend.health.service')}</dt>
                <dd className="break-all text-end font-mono text-foreground">
                  {snapshot.result.service}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 border-b pb-2 sm:col-span-2">
                <dt className="text-muted-foreground">{t('backend.health.contract')}</dt>
                <dd className="font-mono text-foreground">
                  DesktopOperationResponse.v{snapshot.result.contract_version}
                </dd>
              </div>
            </>
          ) : null}
        </dl>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => void refresh()}
            disabled={snapshot.status === 'checking'}
          >
            <RefreshCw
              className={cn('size-4', snapshot.status === 'checking' && 'animate-spin')}
              aria-hidden="true"
            />
            {t(snapshot.status === 'checking' ? 'backend.health.retrying' : 'backend.health.retry')}
          </Button>
          <p className="text-xs leading-5 text-muted-foreground">{t('backend.health.caveat')}</p>
        </div>
      </CardContent>
    </Card>
  )
}
