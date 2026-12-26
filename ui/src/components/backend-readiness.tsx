import { RefreshCw, ServerCog } from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { StatusIndicator, type StatusTone } from '@/components/ui/status-indicator'
import type { OperationErrorCode } from '@/lib/backend/contract'
import { checkReadiness, type ReadinessResult } from '@/lib/backend/readiness'
import {
  useDesktopResource,
  type DesktopLoader,
  type DesktopResourceStatus,
} from '@/lib/backend/use-desktop-resource'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'
import { cn } from '@/lib/utils'

const STATE_LABEL_KEYS: Readonly<Record<DesktopResourceStatus, TranslationKey>> = {
  idle: 'backend.readiness.state.idle',
  loading: 'backend.readiness.state.checking',
  success: 'backend.readiness.state.ready',
  unavailable: 'backend.readiness.state.unavailable',
  unauthorized: 'backend.readiness.state.unauthorized',
  invalid: 'backend.readiness.state.invalid',
  failed: 'backend.readiness.state.failed',
}

const STATE_DETAIL_KEYS: Readonly<Record<DesktopResourceStatus, TranslationKey>> = {
  idle: 'backend.readiness.detail.idle',
  loading: 'backend.readiness.detail.checking',
  success: 'backend.readiness.detail.ready',
  unavailable: 'backend.readiness.detail.unavailable',
  unauthorized: 'backend.readiness.detail.unauthorized',
  invalid: 'backend.readiness.detail.invalid',
  failed: 'backend.readiness.detail.failed',
}

const TONES: Readonly<Record<DesktopResourceStatus, StatusTone>> = {
  idle: 'neutral',
  loading: 'info',
  success: 'success',
  unavailable: 'warning',
  unauthorized: 'danger',
  invalid: 'danger',
  failed: 'danger',
}

const loadReadiness: DesktopLoader<ReadinessResult> = async (options) => {
  const result = await checkReadiness(options)
  return {
    state: result.state === 'ready' ? 'success' : result.state,
    result: result.result,
    error: result.error,
    requestId: result.requestId,
    checkedAt: result.checkedAt,
  }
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

export interface BackendReadinessPanelProps {
  className?: string
  load?: DesktopLoader<ReadinessResult>
}

/** A real readiness probe, separate from health and honest about its scope. */
export function BackendReadinessPanel({ className, load }: BackendReadinessPanelProps) {
  const { locale, t } = useI18n()
  const resource = useDesktopResource(load ?? loadReadiness)
  const errorKey = resource.error ? ERROR_KEYS[resource.error.code] : undefined
  const formatTime = (value: string | null): string => {
    const date = value ? new Date(value) : null
    return date && !Number.isNaN(date.getTime())
      ? new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'medium' }).format(date)
      : t('backend.health.neverChecked')
  }

  return (
    <Card className={cn('border-primary/20', className)}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ServerCog className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('backend.readiness.title')}</CardTitle>
          </div>
          <div role="status" aria-live="polite">
            <StatusIndicator
              label={t(STATE_LABEL_KEYS[resource.status])}
              tone={TONES[resource.status]}
              pulse={resource.status === 'loading'}
            />
          </div>
        </div>
        <CardDescription>{t('backend.readiness.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="rounded-lg border bg-muted/25 p-3 text-sm leading-6 text-muted-foreground">
          <p>{t(STATE_DETAIL_KEYS[resource.status])}</p>
          {errorKey ? <p className="mt-1">{t(errorKey)}</p> : null}
          {resource.error ? (
            <p className="mt-1 break-words font-mono text-xs">{resource.error.message}</p>
          ) : null}
        </div>

        <dl className="grid gap-2 text-xs sm:grid-cols-2">
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lastChecked')}</dt>
            <dd className="font-mono text-foreground">{formatTime(resource.checkedAt)}</dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lastSuccess')}</dt>
            <dd className="font-mono text-foreground">{formatTime(resource.lastSuccessAt)}</dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-b pb-2">
            <dt className="text-muted-foreground">{t('backend.health.lastFailure')}</dt>
            <dd className="font-mono text-foreground">{formatTime(resource.lastFailureAt)}</dd>
          </div>
        </dl>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => void resource.refresh()}
            disabled={resource.status === 'loading'}
          >
            <RefreshCw
              className={cn('size-4', resource.status === 'loading' && 'animate-spin')}
              aria-hidden="true"
            />
            {t(
              resource.status === 'loading'
                ? 'backend.readiness.retrying'
                : 'backend.readiness.retry',
            )}
          </Button>
          <p className="text-xs leading-5 text-muted-foreground">
            {t('backend.readiness.caveat')}
          </p>
        </div>
      </CardContent>
    </Card>
  )
}
