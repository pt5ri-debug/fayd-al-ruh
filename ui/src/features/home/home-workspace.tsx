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
import { BackendHealthPanel } from '@/components/backend-health'
import { BackendReadinessPanel } from '@/components/backend-readiness'
import { CapabilityOverview } from '@/components/capability-status'
import { ReadModelCard, ReadModelRows } from '@/components/workspace-read-model'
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
import { StatusIndicator } from '@/components/ui/status-indicator'
import { IntegrationDialog } from '@/features/home/integration-dialog'
import { isTauriRuntime } from '@/lib/backend/status'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import { loadHomeStatus, type LocalApiState } from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

export interface HomeWorkspaceProps {
  onOpenPreferences: () => void
  onNavigate?: (workspace: WorkspaceId) => void
}

const WORKSPACE_SHORTCUTS = WORKSPACES.filter((workspace) => workspace.id !== 'home')

const LOCAL_API_STATE_KEYS: Readonly<Record<LocalApiState, TranslationKey>> = {
  disabled: 'readmodel.localApi.disabled',
  stopped: 'readmodel.localApi.stopped',
  running: 'readmodel.localApi.running',
  starting: 'readmodel.localApi.starting',
  stopping: 'readmodel.localApi.stopping',
  unavailable: 'readmodel.localApi.unavailable',
  failed: 'readmodel.localApi.failed',
}

function HomeReadModelPanel() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadHomeStatus)
  const data = resource.data
  return (
    <ReadModelCard
      title={t('home.readmodel.title')}
      description={t('home.readmodel.description')}
      status={resource.status}
      checkedAt={resource.checkedAt}
      lastSuccessAt={resource.lastSuccessAt}
      error={resource.error}
      hasData={data !== null}
      onRefresh={() => void resource.refresh()}
    >
      {data ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t('home.readmodel.application')}
            </p>
            <ReadModelRows
              rows={[
                { label: t('app.info.version'), value: data.app.version, mono: true },
                {
                  label: t('app.info.packaging'),
                  value: t(data.app.packaging === 'source' ? 'app.info.packaging.source' : 'app.info.packaging.frozen'),
                },
                {
                  label: t('app.info.offline'),
                  value: t(
                    data.app.offline === 'enforced'
                      ? 'app.info.offline.enforced'
                      : data.app.offline === 'requested'
                        ? 'app.info.offline.requested'
                        : 'app.info.offline.not_enforced',
                  ),
                },
                { label: t('home.readmodel.defaultInterface'), value: data.app.default_interface, mono: true },
              ]}
            />
          </div>
          <div className="space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t('home.readmodel.runtime')}
            </p>
            <ReadModelRows
              rows={[
                {
                  label: t('home.readmodel.localApiState'),
                  value: t(LOCAL_API_STATE_KEYS[data.local_api.state]),
                },
                {
                  label: t('home.readmodel.localApiEndpoint'),
                  value: data.local_api.config_valid && data.local_api.host
                    ? `${data.local_api.host}:${data.local_api.port}`
                    : t('readmodel.notAvailable'),
                  mono: true,
                },
                {
                  label: t('home.readmodel.localApiToken'),
                  value: data.local_api.token_valid
                    ? t('readmodel.yes')
                    : data.local_api.token_provisioned
                      ? t('readmodel.token.invalid')
                      : t('readmodel.token.missing'),
                },
                {
                  label: t('home.readmodel.localApiManaged'),
                  value: data.local_api.managed ? t('readmodel.yes') : t('readmodel.no'),
                },
              ]}
            />
          </div>
          <div className="space-y-3 lg:col-span-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t('home.readmodel.summaries')}
            </p>
            <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
              <div className="rounded-lg border bg-muted/20 p-3 text-sm">
                <p className="text-muted-foreground">{t('home.readmodel.characters')}</p>
                <p className="mt-1 font-mono text-lg">{data.summaries.characters.total}</p>
                <p className="text-xs text-muted-foreground">
                  {formatMessage(t('home.readmodel.charactersBreakdown'), {
                    shareable: data.summaries.characters.shareable,
                    private: data.summaries.characters.private,
                    project: data.summaries.characters.project,
                  })}
                </p>
              </div>
              <div className="rounded-lg border bg-muted/20 p-3 text-sm">
                <p className="text-muted-foreground">{t('home.readmodel.memoryCategories')}</p>
                <p className="mt-1 font-mono text-lg">{data.summaries.memory_categories}</p>
              </div>
              <div className="rounded-lg border bg-muted/20 p-3 text-sm">
                <p className="text-muted-foreground">{t('home.readmodel.learningKinds')}</p>
                <p className="mt-1 font-mono text-lg">{data.summaries.learning_kinds}</p>
              </div>
              <div className="rounded-lg border bg-muted/20 p-3 text-sm">
                <p className="text-muted-foreground">{t('home.readmodel.studios')}</p>
                <p className="mt-1 font-mono text-lg">{data.summaries.studios.available}</p>
                <p className="text-xs text-muted-foreground">
                  {formatMessage(t('home.readmodel.studiosBreakdown'), {
                    total: data.summaries.studios.total,
                    gated: data.summaries.studios.gated,
                  })}
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </ReadModelCard>
  )
}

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

        <BackendHealthPanel />
        <BackendReadinessPanel />
        <HomeReadModelPanel />
        <Card>
          <CardHeader>
            <CardTitle>{t('home.status.backend.title')}</CardTitle>
            <CardDescription>{t('home.status.backend.description')}</CardDescription>
          </CardHeader>
          <CardContent>
            <Button type="button" size="sm" variant="outline" onClick={() => setIntegrationOpen(true)}>
              {t('home.status.backend.action')}
            </Button>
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
