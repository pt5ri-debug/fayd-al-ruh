import { Info, Settings2, ShieldCheck } from 'lucide-react'

import { CapabilityStatusPanel } from '@/components/capability-status'
import { PreferencesForm } from '@/components/preferences-form'
import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { UnavailableState } from '@/components/ui/states'
import { APP_STACK, APP_VERSION } from '@/app/config'
import { CAPABILITIES } from '@/lib/backend/capabilities'
import { backendStatus } from '@/lib/backend/status'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

const BOUNDARIES: readonly TranslationKey[] = [
  'settings.boundaries.navigation',
  'settings.boundaries.noDatabase',
  'settings.boundaries.noToken',
  'settings.boundaries.natasha',
]

export interface SettingsWorkspaceProps {
  onOpenAbout: () => void
}

export function SettingsWorkspace({ onOpenAbout }: SettingsWorkspaceProps) {
  const { t } = useI18n()
  const status = backendStatus()

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('settings.eyebrow')}
        title={t('settings.title')}
        description={t('settings.description')}
        actions={
          <Button type="button" variant="outline" onClick={onOpenAbout}>
            <Info aria-hidden="true" />
            {t('settings.aboutAction')}
          </Button>
        }
      />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(18rem,0.9fr)]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Settings2 className="size-4 text-primary" aria-hidden="true" />
              <CardTitle>{t('settings.interface.title')}</CardTitle>
            </div>
            <CardDescription>{t('settings.interface.description')}</CardDescription>
          </CardHeader>
          <CardContent>
            <PreferencesForm />
          </CardContent>
        </Card>

        <div className="space-y-6">
          <UnavailableState
            title={t('settings.integration.title')}
            description={t('settings.integration.description')}
            details={status.blockerKeys.slice(0, 3).map((key) => t(key))}
          />

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                <CardTitle>{t('settings.boundaries.title')}</CardTitle>
              </div>
              <CardDescription>{t('settings.boundaries.description')}</CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="space-y-2.5 text-sm leading-6 text-muted-foreground">
                {BOUNDARIES.map((key) => (
                  <li key={key} className="flex gap-2">
                    <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" aria-hidden="true" />
                    <span>{t(key)}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{t('settings.build.title')}</CardTitle>
              <CardDescription>{t('settings.build.description')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex items-center justify-between gap-4 border-b pb-2">
                <span className="text-muted-foreground">{t('about.version')}</span>
                <span className="font-mono text-identifier">{APP_VERSION}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">{t('about.stack')}</span>
                <span className="min-w-0 break-words text-end">{APP_STACK}</span>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      <section aria-label={t('capability.map.title')} className="space-y-4">
        <SectionHeading
          title={t('capability.map.title')}
          description={t('capability.map.description')}
        />
        <CapabilityStatusPanel capabilities={CAPABILITIES} />
        <p className="text-xs leading-5 text-muted-foreground">{t('capability.map.note')}</p>
      </section>
    </div>
  )
}
