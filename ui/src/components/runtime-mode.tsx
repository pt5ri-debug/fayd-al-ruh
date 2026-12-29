import { MonitorSmartphone } from 'lucide-react'

import { ReadModelRows } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { APPROVED_OPERATIONS } from '@/lib/runtime/approved'
import { approvedOperationsForRuntime, runtimeDescriptor } from '@/lib/runtime'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

/**
 * Which runtime this window is running in, and what it may therefore reach.
 *
 * Both values are measured, never assumed: the kind comes from the shell's own
 * injected marker, and the operation count comes from the resolved bridge. A
 * window with no bridge says so instead of reporting an empty success.
 */
export function RuntimeModeCard({ className }: { className?: string }) {
  const { t } = useI18n()
  const descriptor = runtimeDescriptor()
  const available = approvedOperationsForRuntime()
  const authorized = descriptor.bridge === 'authorized'
  const kindKey: TranslationKey =
    descriptor.kind === 'tauri' ? 'runtime.kind.tauri' : 'runtime.kind.browser'

  return (
    <Card className={className}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <MonitorSmartphone className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('runtime.mode.title')}</CardTitle>
          </div>
          <StatusIndicator
            label={
              authorized
                ? t('runtime.mode.bridge.authorized')
                : t('runtime.mode.bridge.notAuthorized')
            }
            tone={authorized ? 'success' : 'warning'}
          />
        </div>
        <CardDescription>{t('runtime.mode.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ReadModelRows
          rows={[
            { label: t('runtime.mode.kind'), value: t(kindKey) },
            {
              label: t('runtime.mode.operations'),
              value: formatMessage(t('runtime.mode.count'), {
                count: String(available.length),
                total: String(APPROVED_OPERATIONS.length),
              }),
              mono: true,
            },
            {
              label: t('runtime.mode.origin'),
              value: t('runtime.mode.origin.backend'),
            },
          ]}
        />
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={authorized ? 'info' : 'warning'}>
            {descriptor.kind === 'browser' ? 'HTTP' : 'Tauri 2'}
          </Badge>
          <Badge variant="outline">{t('runtime.mode.readonly')}</Badge>
        </div>
        {descriptor.reasonKey ? (
          <p className="rounded-lg border bg-muted/25 p-3 text-sm text-muted-foreground">
            {t(descriptor.reasonKey)}
          </p>
        ) : (
          <p className="rounded-lg border bg-muted/25 p-3 text-sm text-muted-foreground">
            {t('runtime.mode.browserNote')}
          </p>
        )}
        <p className="text-xs leading-5 text-muted-foreground">{t('runtime.mode.note')}</p>
      </CardContent>
    </Card>
  )
}
