import { ClipboardCopy, Cpu } from 'lucide-react'

import { ReadModelRows } from '@/components/workspace-read-model'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useNotifications } from '@/components/ui/notification'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { loadAppFeatures, type FeatureAvailability } from '@/lib/backend/features'
import { loadAppInfo } from '@/lib/backend/app-info'
import { approvedOperationsForRuntime, runtimeDescriptor } from '@/lib/runtime'
import { APPROVED_OPERATIONS } from '@/lib/runtime/approved'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

const AVAILABILITY_KEYS: Readonly<Record<FeatureAvailability, TranslationKey>> = {
  available: 'app.features.state.available',
  missing_packages: 'app.features.state.missing_packages',
  needs_system: 'app.features.state.needs_system',
}

/**
 * A copyable snapshot of what this build reports about itself.
 *
 * It is built only from `app.info` and `app.features` — the two authorized
 * read-only operations — and it deliberately contains **no** token, path
 * credential, owner identifier, or Local API state: those are not read here and
 * a copied report can be shared without leaking one.
 */
export function RuntimeDiagnosticsCard() {
  const { t } = useI18n()
  const { notify } = useNotifications()
  const info = useDesktopResource(loadAppInfo)
  const features = useDesktopResource(loadAppFeatures)

  const featureRows = features.data?.features ?? []
  const availableCount = featureRows.filter((feature) => feature.state === 'available').length
  const totalCount = featureRows.length
  const checkedAt = info.lastSuccessAt ?? features.lastSuccessAt

  const descriptor = runtimeDescriptor()
  const approvedCount = approvedOperationsForRuntime().length
  const runtimeKindLabel =
    descriptor.kind === 'tauri' ? t('runtime.kind.tauri') : t('runtime.kind.browser')

  const buildReport = (): string => {
    const lines = [
      `${t('diagnostics.heading')}: ${info.data?.name ?? t('readmodel.notAvailable')}`,
      `${t('runtime.mode.kind')}: ${runtimeKindLabel}`,
      `${t('runtime.mode.operations')}: ${formatMessage(t('runtime.mode.count'), {
        count: String(approvedCount),
        total: String(APPROVED_OPERATIONS.length),
      })}`,
      `${t('diagnostics.version')}: ${info.data?.version ?? t('readmodel.notAvailable')}`,
      `${t('diagnostics.packaging')}: ${info.data?.packaging ?? t('readmodel.notAvailable')}`,
      `${t('diagnostics.python')}: ${info.data?.python_version ?? t('readmodel.notAvailable')}`,
      `${t('diagnostics.offline')}: ${info.data?.offline ?? t('readmodel.notAvailable')}`,
      `${t('diagnostics.features')}: ${formatMessage(t('app.features.summary'), {
        available: availableCount,
        total: totalCount,
      })}`,
      ...featureRows.map((feature) => `- ${feature.key}: ${t(AVAILABILITY_KEYS[feature.state])}`),
      `${t('diagnostics.checkedAt')}: ${checkedAt ?? t('readmodel.notRead')}`,
      t('diagnostics.noSecrets'),
    ]
    return lines.join('\n')
  }

  const handleCopy = async () => {
    const report = buildReport()
    try {
      if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable')
      await navigator.clipboard.writeText(report)
      notify({ title: t('diagnostics.copied'), description: t('diagnostics.copiedDescription'), tone: 'success' })
    } catch {
      notify({ title: t('diagnostics.copyFailed'), description: t('diagnostics.copyFailedDescription'), tone: 'error' })
    }
  }

  const ready = info.status === 'success' || features.status === 'success'

  return (
    <Card className="border-primary/20">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Cpu className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('diagnostics.title')}</CardTitle>
          </div>
          <StatusIndicator
            label={ready ? t('diagnostics.ready') : t('diagnostics.pending')}
            tone={ready ? 'success' : 'warning'}
          />
        </div>
        <CardDescription>{t('diagnostics.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ReadModelRows
          rows={[
            {
              label: t('diagnostics.version'),
              value: info.data?.version ?? t('readmodel.notAvailable'),
              mono: true,
            },
            {
              label: t('diagnostics.packaging'),
              value: info.data?.packaging ?? t('readmodel.notAvailable'),
            },
            {
              label: t('diagnostics.python'),
              value: info.data?.python_version ?? t('readmodel.notAvailable'),
              mono: true,
            },
            {
              label: t('diagnostics.features'),
              value: features.data
                ? formatMessage(t('app.features.summary'), {
                    available: availableCount,
                    total: totalCount,
                  })
                : t('readmodel.notAvailable'),
            },
            { label: t('runtime.mode.kind'), value: runtimeKindLabel },
            {
              label: t('runtime.mode.operations'),
              value: formatMessage(t('runtime.mode.count'), {
                count: String(approvedCount),
                total: String(APPROVED_OPERATIONS.length),
              }),
              mono: true,
            },
            { label: t('runtime.mode.origin'), value: t('runtime.mode.origin.backend') },
          ]}
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button type="button" size="sm" variant="outline" onClick={() => void handleCopy()} disabled={!ready}>
            <ClipboardCopy className="size-4" aria-hidden="true" />
            {t('diagnostics.copy')}
          </Button>
          <p className="text-xs leading-5 text-muted-foreground">{t('diagnostics.noSecrets')}</p>
        </div>
      </CardContent>
    </Card>
  )
}
