import {
  BadgeCheck,
  BrainCircuit,
  LockKeyhole,
  MessagesSquare,
  MonitorSmartphone,
  PlugZap,
  Settings2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { useState } from 'react'

import { WORKSPACES, type WorkspaceId } from '@/app/workspaces'
import { CapabilityOverview } from '@/components/capability-status'
import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { WorkspaceLinkCard } from '@/components/layout/workspace-link-card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { UnavailableState } from '@/components/ui/states'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { IntegrationDialog } from '@/features/home/integration-dialog'
import { backendStatus, isTauriRuntime } from '@/lib/backend/status'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

export interface HomeWorkspaceProps {
  onOpenPreferences: () => void
  onNavigate?: (workspace: WorkspaceId) => void
}

const WORKSPACE_SHORTCUTS = WORKSPACES.filter((workspace) => workspace.id !== 'home')

const BOUNDARIES: readonly TranslationKey[] = [
  'home.boundaries.navigation',
  'home.boundaries.privileged',
  'home.boundaries.sqlite',
  'home.boundaries.natasha',
  'home.boundaries.token',
]

export function HomeWorkspace({ onOpenPreferences, onNavigate = () => {} }: HomeWorkspaceProps) {
  const { direction, locale, t } = useI18n()
  const [integrationOpen, setIntegrationOpen] = useState(false)
  const status = backendStatus()
  const desktopShell = isTauriRuntime()

  return (
    <div id="home" className="space-y-8">
      <PageHeader
        eyebrow={t('home.eyebrow')}
        title={t('home.title')}
        description={t('home.description')}
        actions={
          <>
            <Button type="button" variant="outline" onClick={onOpenPreferences}>
              <Settings2 aria-hidden="true" />
              {t('profile.preferences')}
            </Button>
            <Button type="button" variant="outline" onClick={() => setIntegrationOpen(true)}>
              <PlugZap aria-hidden="true" />
              {t('home.header.integration')}
            </Button>
          </>
        }
      />

      <Card className="overflow-hidden border-primary/20">
        <div className="fayd-grid fayd-hero-glow relative p-5 sm:p-8">
          <div className="max-w-3xl space-y-4">
            <Badge variant="secondary" className="gap-1.5">
              <Sparkles className="size-3.5" aria-hidden="true" />
              {t('home.hero.badge')}
            </Badge>
            <h2 className="text-balance text-xl font-semibold leading-tight tracking-tight sm:text-2xl lg:text-3xl">
              {t('home.hero.title')}
            </h2>
            <p className="max-w-2xl text-pretty text-sm leading-7 text-muted-foreground sm:text-base">
              {t('home.hero.body')}
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" onClick={() => onNavigate('conversation')}>
                <MessagesSquare aria-hidden="true" />
                {t('home.hero.primary')}
              </Button>
              <Button type="button" variant="outline" onClick={() => onNavigate('memory')}>
                <BrainCircuit aria-hidden="true" />
                {t('home.hero.secondary')}
              </Button>
            </div>
          </div>
        </div>
      </Card>

      <section aria-label={t('home.status.title')} className="space-y-4">
        <SectionHeading
          title={t('home.status.title')}
          description={t('home.status.description')}
        />

        <Card className="border-warning/25">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <CardTitle>{t('home.status.backend.title')}</CardTitle>
              <StatusIndicator label={t(status.labelKey)} tone="warning" />
            </div>
            <CardDescription>{t(status.descriptionKey)}</CardDescription>
          </CardHeader>
          <CardContent>
            <UnavailableState
              title={t('home.status.backend.label')}
              details={status.blockerKeys.map((key) => t(key))}
              detailsClassName="grid gap-x-8 gap-y-1 sm:grid-cols-2"
              action={
                <Button type="button" size="sm" variant="outline" onClick={() => setIntegrationOpen(true)}>
                  {t('home.status.backend.action')}
                </Button>
              }
            />
          </CardContent>
        </Card>

        <div className="grid gap-4 md:grid-cols-3">
          <Card className="flex h-full flex-col">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <CardTitle>{t('home.status.language.title')}</CardTitle>
                <StatusIndicator label={t('home.status.language.label')} tone="success" />
              </div>
              <CardDescription>{t('home.status.language.description')}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="outline">{t(locale === 'ar' ? 'language.arabic' : 'language.english')}</Badge>
                <Badge variant="secondary">{t(direction === 'rtl' ? 'language.rtl' : 'language.ltr')}</Badge>
              </div>
              <p className="mixed-text text-sm text-muted-foreground" dir="auto">
                porosity / <bdi>المسامية</bdi> · 3.5 mD · SPE
              </p>
            </CardContent>
          </Card>

          <Card className="flex h-full flex-col">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <CardTitle>{t('home.status.shell.title')}</CardTitle>
                <StatusIndicator
                  label={t(desktopShell ? 'home.status.shell.desktop' : 'home.status.shell.browser')}
                  tone={desktopShell ? 'success' : 'info'}
                />
              </div>
              <CardDescription>{t('home.status.shell.description')}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto flex items-center gap-2 text-sm text-muted-foreground">
              <MonitorSmartphone className="size-4 shrink-0" aria-hidden="true" />
              {t(desktopShell ? 'home.status.shell.desktop' : 'home.status.shell.browser')}
            </CardContent>
          </Card>

          <Card className="flex h-full flex-col">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <CardTitle>{t('home.status.local.title')}</CardTitle>
                <StatusIndicator label={t('home.status.local.label')} tone="success" />
              </div>
              <CardDescription>{t('home.status.local.description')}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto flex items-center gap-2 text-sm text-muted-foreground">
              <BadgeCheck className="size-4 shrink-0 text-success" aria-hidden="true" />
              {t('home.status.local.detail')}
            </CardContent>
          </Card>
        </div>
      </section>

      <section aria-label={t('capability.overview.title')} className="space-y-4">
        <SectionHeading
          title={t('capability.overview.title')}
          description={t('capability.overview.description')}
        />
        <Card>
          <CardContent className="pt-5">
            <CapabilityOverview />
            <p className="mt-4 text-xs leading-5 text-muted-foreground">
              {t('capability.description')}
            </p>
          </CardContent>
        </Card>
      </section>

      <section aria-label={t('home.workspaces.title')} className="space-y-4">
        <SectionHeading
          title={t('home.workspaces.title')}
          description={t('home.workspaces.description')}
        />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {WORKSPACE_SHORTCUTS.map((workspace) => (
            <WorkspaceLinkCard
              key={workspace.id}
              icon={workspace.icon}
              title={t(workspace.labelKey)}
              description={t(workspace.descriptionKey)}
              openLabel={t('home.workspaces.open')}
              href={`#/${workspace.id}`}
              onClick={() => onNavigate(workspace.id)}
            />
          ))}
        </div>
      </section>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('home.boundaries.title')}</CardTitle>
          </div>
          <CardDescription>{t('home.boundaries.description')}</CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-3 text-sm leading-6 text-muted-foreground md:grid-cols-2">
            {BOUNDARIES.map((key) => (
              <li key={key} className="flex gap-2 rounded-lg border bg-muted/20 p-3">
                <LockKeyhole className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <span>{t(key)}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <IntegrationDialog open={integrationOpen} onOpenChange={setIntegrationOpen} />
    </div>
  )
}
