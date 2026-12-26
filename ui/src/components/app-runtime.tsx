import { Cpu, PackageCheck, RefreshCw } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { StatusIndicator, type StatusTone } from '@/components/ui/status-indicator'
import { loadAppFeatures, type AppFeaturesResult, type FeatureAvailability } from '@/lib/backend/features'
import { loadAppInfo, type AppInfoResult } from '@/lib/backend/app-info'
import {
  useDesktopResource,
  type DesktopLoader,
  type DesktopResourceStatus,
} from '@/lib/backend/use-desktop-resource'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'
import { cn } from '@/lib/utils'

const INFO_STATE_KEYS: Readonly<Record<DesktopResourceStatus, TranslationKey>> = {
  idle: 'app.info.state.idle',
  loading: 'app.info.state.loading',
  success: 'app.info.state.ready',
  unavailable: 'app.info.state.error',
  unauthorized: 'app.info.state.error',
  invalid: 'app.info.state.error',
  failed: 'app.info.state.error',
}

const FEATURE_STATE_KEYS: Readonly<Record<DesktopResourceStatus, TranslationKey>> = {
  idle: 'app.features.state.idle',
  loading: 'app.features.state.loading',
  success: 'app.features.state.ready',
  unavailable: 'app.features.state.error',
  unauthorized: 'app.features.state.error',
  invalid: 'app.features.state.error',
  failed: 'app.features.state.error',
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

const AVAILABILITY_LABELS: Readonly<Record<FeatureAvailability, TranslationKey>> = {
  available: 'app.features.state.available',
  missing_packages: 'app.features.state.missing_packages',
  needs_system: 'app.features.state.needs_system',
}

const AVAILABILITY_VARIANTS: Readonly<
  Record<FeatureAvailability, 'success' | 'warning' | 'outline'>
> = {
  available: 'success',
  missing_packages: 'warning',
  needs_system: 'outline',
}

function infoRows(
  info: AppInfoResult,
  t: (key: TranslationKey) => string,
): readonly { label: TranslationKey; value: string; mono?: boolean }[] {
  return [
    { label: 'app.info.name', value: info.name },
    { label: 'app.info.version', value: info.version, mono: true },
    {
      label: 'app.info.packaging',
      value: t(
        info.packaging === 'source' ? 'app.info.packaging.source' : 'app.info.packaging.frozen',
      ),
    },
    { label: 'app.info.python', value: info.python_version, mono: true },
    { label: 'app.info.interface', value: info.default_interface, mono: true },
    {
      label: 'app.info.offline',
      value: t(
        info.offline === 'enforced'
          ? 'app.info.offline.enforced'
          : info.offline === 'requested'
            ? 'app.info.offline.requested'
            : 'app.info.offline.not_enforced',
      ),
    },
  ]
}

/** Public Python build metadata. It never shows a path, owner, or credential. */
export interface AppInfoPanelProps {
  className?: string
  load?: DesktopLoader<AppInfoResult>
}

export function AppInfoPanel({ className, load }: AppInfoPanelProps) {
  const { t } = useI18n()
  const resource = useDesktopResource(load ?? loadAppInfo)

  return (
    <Card className={cn('border-primary/20', className)}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Cpu className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('app.info.title')}</CardTitle>
          </div>
          <div role="status" aria-live="polite">
            <StatusIndicator
              label={t(INFO_STATE_KEYS[resource.status])}
              tone={TONES[resource.status]}
              pulse={resource.status === 'loading'}
            />
          </div>
        </div>
        <CardDescription>{t('app.info.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {resource.status === 'loading' && resource.data === null ? (
          <p className="text-sm text-muted-foreground">{t('app.info.loading')}</p>
        ) : null}
        {resource.data ? (
          <dl className="grid gap-2 text-sm">
            {infoRows(resource.data, t).map((row) => (
              <div
                key={row.label}
                className="flex items-center justify-between gap-4 border-b pb-2 last:border-b-0 last:pb-0"
              >
                <dt className="text-muted-foreground">{t(row.label)}</dt>
                <dd className={cn('text-end', row.mono ? 'font-mono text-identifier' : 'font-medium')}>
                  {row.value}
                </dd>
              </div>
            ))}
          </dl>
        ) : null}
        {resource.status !== 'loading' && !resource.data ? (
          <p className="rounded-lg border bg-muted/25 p-3 text-sm text-muted-foreground">
            {t('app.info.unavailable')}
          </p>
        ) : null}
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
            {t('app.info.retry')}
          </Button>
          <p className="text-xs leading-5 text-muted-foreground">{t('app.info.caveat')}</p>
        </div>
      </CardContent>
    </Card>
  )
}

/** The fixed optional-runtime feature list; it is not a connectivity claim. */
export interface RuntimeFeaturesPanelProps {
  className?: string
  load?: DesktopLoader<AppFeaturesResult>
}

export function RuntimeFeaturesPanel({ className, load }: RuntimeFeaturesPanelProps) {
  const { t } = useI18n()
  const resource = useDesktopResource(load ?? loadAppFeatures)
  const features = resource.data?.features ?? []
  const available = features.filter((feature) => feature.state === 'available').length

  return (
    <Card className={cn('border-primary/20', className)}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <PackageCheck className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('app.features.title')}</CardTitle>
          </div>
          <div role="status" aria-live="polite">
            <StatusIndicator
              label={t(FEATURE_STATE_KEYS[resource.status])}
              tone={TONES[resource.status]}
              pulse={resource.status === 'loading'}
            />
          </div>
        </div>
        <CardDescription>{t('app.features.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {resource.status === 'loading' && features.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t('app.features.loading')}</p>
        ) : null}
        {features.length > 0 ? (
          <>
            <p className="text-sm text-muted-foreground">
              {formatMessage(t('app.features.summary'), {
                available,
                total: features.length,
              })}
            </p>
            <ul className="grid gap-2 md:grid-cols-2">
              {features.map((feature) => (
                <li
                  key={feature.key}
                  className="flex items-center justify-between gap-3 rounded-lg border bg-muted/20 p-3 text-sm"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{feature.title}</span>
                    <code className="block truncate font-mono text-xs text-muted-foreground">
                      {feature.key}
                    </code>
                  </span>
                  <Badge variant={AVAILABILITY_VARIANTS[feature.state]}>
                    {t(AVAILABILITY_LABELS[feature.state])}
                  </Badge>
                </li>
              ))}
            </ul>
          </>
        ) : null}
        {resource.status !== 'loading' && features.length === 0 ? (
          <p className="rounded-lg border bg-muted/25 p-3 text-sm text-muted-foreground">
            {t('app.features.empty')}
          </p>
        ) : null}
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
            {t('app.features.retry')}
          </Button>
          <p className="text-xs leading-5 text-muted-foreground">
            {t('app.features.caveat')}
          </p>
        </div>
      </CardContent>
    </Card>
  )
}
