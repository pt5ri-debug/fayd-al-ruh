import { RefreshCw } from 'lucide-react'
import type { ReactNode } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { EmptyState, UnavailableState } from '@/components/ui/states'
import { StatusIndicator, type StatusTone } from '@/components/ui/status-indicator'
import type { OperationError } from '@/lib/backend/contract'
import type { DesktopResourceStatus } from '@/lib/backend/use-desktop-resource'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'
import { cn } from '@/lib/utils'

const STATUS_KEYS: Readonly<Record<DesktopResourceStatus, TranslationKey>> = {
  idle: 'readmodel.state.idle',
  loading: 'readmodel.state.loading',
  success: 'readmodel.state.ready',
  unavailable: 'readmodel.state.unavailable',
  unauthorized: 'readmodel.state.unauthorized',
  invalid: 'readmodel.state.invalid',
  failed: 'readmodel.state.failed',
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

export interface ReadModelRow {
  readonly label: string
  readonly value: ReactNode
  readonly mono?: boolean
}

export function ReadModelRows({ rows, className }: { rows: readonly ReadModelRow[]; className?: string }) {
  return (
    <dl className={cn('grid gap-2 text-sm', className)}>
      {rows.map((row) => (
        <div
          key={row.label}
          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b pb-2 last:border-b-0 last:pb-0"
        >
          <dt className="text-muted-foreground">{row.label}</dt>
          <dd className={cn('text-end', row.mono ? 'font-mono text-identifier' : 'font-medium')}>
            {row.value}
          </dd>
        </div>
      ))}
    </dl>
  )
}

export function ReadModelBadge({
  label,
  tone = 'outline',
}: {
  label: string
  tone?: 'default' | 'secondary' | 'outline' | 'success' | 'warning' | 'info' | 'destructive'
}) {
  return <Badge variant={tone}>{label}</Badge>
}

export interface ReadModelCardProps {
  readonly title: string
  readonly description: string
  readonly status: DesktopResourceStatus
  readonly checkedAt: string | null
  readonly lastSuccessAt: string | null
  readonly error: OperationError | null
  readonly hasData: boolean
  readonly empty?: boolean
  readonly emptyTitle?: string
  readonly emptyDescription?: string
  readonly onRefresh: () => void
  readonly children: ReactNode
  readonly className?: string
}

/**
 * One consistent shell for every workspace read model.
 *
 * It never shows a success badge without real data, never replaces an error with
 * a placeholder result, and always names when the last successful read happened.
 */
export function ReadModelCard({
  title,
  description,
  status,
  checkedAt,
  lastSuccessAt,
  error,
  hasData,
  empty = false,
  emptyTitle,
  emptyDescription,
  onRefresh,
  children,
  className,
}: ReadModelCardProps) {
  const { t } = useI18n()
  const loading = status === 'loading'
  const showError = !loading && !hasData
  const lastRead = lastSuccessAt ?? checkedAt

  return (
    <Card className={cn('border-primary/20', className)}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <CardTitle>{title}</CardTitle>
          <div role="status" aria-live="polite">
            <StatusIndicator
              label={t(STATUS_KEYS[status])}
              tone={TONES[status]}
              pulse={loading}
            />
          </div>
        </div>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading && !hasData ? (
          <p className="text-sm text-muted-foreground">{t('readmodel.loading')}</p>
        ) : null}
        {showError ? (
          <UnavailableState
            title={t('readmodel.unavailable.title')}
            description={error?.message ? t('readmodel.unavailable.description') : t('readmodel.unavailable.description')}
            details={error ? [t(STATUS_KEYS[status])] : undefined}
          />
        ) : null}
        {hasData && empty && emptyTitle ? (
          <EmptyState
            title={emptyTitle}
            description={emptyDescription}
          />
        ) : null}
        {hasData && !empty ? children : null}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={onRefresh}
            disabled={loading}
          >
            <RefreshCw className={cn('size-4', loading && 'animate-spin')} aria-hidden="true" />
            {t('readmodel.refresh')}
          </Button>
          <p className="text-xs leading-5 text-muted-foreground">
            {lastRead
              ? formatMessage(t('readmodel.lastRead'), { at: lastRead })
              : t('readmodel.notRead')}
          </p>
        </div>
      </CardContent>
    </Card>
  )
}
