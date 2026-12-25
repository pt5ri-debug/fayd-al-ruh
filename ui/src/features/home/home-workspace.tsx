import {
  ArrowRight,
  BadgeCheck,
  Database,
  Languages,
  LayoutDashboard,
  LockKeyhole,
  MonitorSmartphone,
  PlugZap,
  Server,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { useState } from 'react'

import { WORKSPACES, type WorkspaceId } from '@/app/workspaces'
import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { UnavailableState } from '@/components/ui/states'
import { StatusIndicator } from '@/components/ui/status-indicator'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { IntegrationDialog } from '@/features/home/integration-dialog'
import { backendStatus, isTauriRuntime } from '@/lib/backend/status'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

export interface HomeWorkspaceProps {
  onOpenPreferences: () => void
  onNavigate?: (workspace: WorkspaceId) => void
}

const INVENTORY: readonly { component: TranslationKey; purpose: TranslationKey }[] = [
  { component: 'home.inventory.buttons', purpose: 'home.inventory.buttonsPurpose' },
  { component: 'home.inventory.inputs', purpose: 'home.inventory.inputsPurpose' },
  { component: 'home.inventory.selects', purpose: 'home.inventory.selectsPurpose' },
  { component: 'home.inventory.dialogs', purpose: 'home.inventory.dialogsPurpose' },
  { component: 'home.inventory.menus', purpose: 'home.inventory.menusPurpose' },
  { component: 'home.inventory.cards', purpose: 'home.inventory.cardsPurpose' },
  { component: 'home.inventory.tables', purpose: 'home.inventory.tablesPurpose' },
  { component: 'home.inventory.states', purpose: 'home.inventory.statesPurpose' },
  { component: 'home.inventory.notifications', purpose: 'home.inventory.notificationsPurpose' },
]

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
          <Button type="button" variant="outline" onClick={onOpenPreferences}>
            {t('home.hero.primary')}
            <ArrowRight className="rtl:rotate-180" aria-hidden="true" />
          </Button>
        }
      />

      <Card className="overflow-hidden border-primary/20">
        <div className="fayd-grid fayd-hero-glow relative p-6 sm:p-8">
          <div className="max-w-3xl space-y-4">
            <Badge variant="secondary" className="gap-1.5">
              <Sparkles className="size-3.5" aria-hidden="true" />
              {t('home.hero.badge')}
            </Badge>
            <h2 className="text-balance text-2xl font-semibold tracking-tight sm:text-3xl">
              {t('home.hero.title')}
            </h2>
            <p className="max-w-2xl text-pretty text-sm leading-7 text-muted-foreground sm:text-base">
              {t('home.hero.body')}
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" onClick={onOpenPreferences}>
                {t('home.hero.primary')}
              </Button>
              <Button type="button" variant="outline" onClick={() => setIntegrationOpen(true)}>
                <PlugZap aria-hidden="true" />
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
        <div className="grid items-start gap-4 md:grid-cols-2 xl:grid-cols-4">
          <Card className="flex flex-col">
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
                <CardTitle>{t('home.status.backend.title')}</CardTitle>
                <StatusIndicator label={t(status.labelKey)} tone="warning" />
              </div>
              <CardDescription>{t(status.descriptionKey)}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto">
              <UnavailableState
                title={t('home.status.backend.label')}
                details={status.blockerKeys.map((key) => t(key))}
                action={
                  <Button type="button" size="sm" variant="outline" onClick={() => setIntegrationOpen(true)}>
                    {t('home.status.backend.action')}
                  </Button>
                }
              />
            </CardContent>
          </Card>

          <Card className="flex flex-col">
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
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

          <Card className="flex flex-col">
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
                <CardTitle>{t('home.status.shell.title')}</CardTitle>
                <StatusIndicator
                  label={t(desktopShell ? 'home.status.shell.desktop' : 'home.status.shell.browser')}
                  tone={desktopShell ? 'success' : 'info'}
                />
              </div>
              <CardDescription>{t('home.status.shell.description')}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto flex items-center gap-2 text-sm text-muted-foreground">
              <MonitorSmartphone className="size-4" aria-hidden="true" />
              {t(desktopShell ? 'home.status.shell.desktop' : 'home.status.shell.browser')}
            </CardContent>
          </Card>

          <Card className="flex flex-col">
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
                <CardTitle>{t('home.status.foundation.title')}</CardTitle>
                <StatusIndicator label={t('home.status.foundation.label')} tone="success" />
              </div>
              <CardDescription>{t('home.status.foundation.description')}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto flex items-center gap-2 text-sm text-muted-foreground">
              <BadgeCheck className="size-4 text-success" aria-hidden="true" />
              {t('home.inventory.available')}
            </CardContent>
          </Card>
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-[1.35fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <LayoutDashboard className="size-4 text-primary" aria-hidden="true" />
              <CardTitle>{t('home.inventory.title')}</CardTitle>
            </div>
            <CardDescription>{t('home.inventory.description')}</CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t('home.inventory.component')}</TableHead>
                  <TableHead>{t('home.inventory.purpose')}</TableHead>
                  <TableHead className="w-24">{t('home.inventory.status')}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {INVENTORY.map((row) => (
                  <TableRow key={row.component}>
                    <TableCell className="font-medium">{t(row.component)}</TableCell>
                    <TableCell className="text-muted-foreground">{t(row.purpose)}</TableCell>
                    <TableCell>
                      <Badge variant="success" className="whitespace-nowrap">
                        {t('home.inventory.available')}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Languages className="size-4 text-primary" aria-hidden="true" />
                <CardTitle>{t('home.workspaces.title')}</CardTitle>
              </div>
              <CardDescription>{t('home.workspaces.description')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {WORKSPACE_SHORTCUTS.map((item) => {
                const Icon = item.icon
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onNavigate(item.id)}
                    className="group flex w-full items-center gap-3 rounded-lg border border-transparent px-3 py-2.5 text-start text-sm transition-colors hover:border-border hover:bg-accent/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-muted/70 text-muted-foreground group-hover:bg-background group-hover:text-foreground">
                      <Icon className="size-4" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">{t(item.labelKey)}</span>
                      <span className="block truncate text-xs text-muted-foreground">
                        {t(item.descriptionKey)}
                      </span>
                    </span>
                    <ArrowRight className="size-4 shrink-0 text-muted-foreground rtl:rotate-180" aria-hidden="true" />
                  </button>
                )
              })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                <CardTitle>{t('home.boundaries.title')}</CardTitle>
              </div>
              <CardDescription>{t('home.boundaries.description')}</CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="space-y-3 text-sm leading-6 text-muted-foreground">
                {BOUNDARIES.map((key) => (
                  <li key={key} className="flex gap-2">
                    <LockKeyhole className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                    <span>{t(key)}</span>
                  </li>
                ))}
              </ul>
              <Separator className="my-4" />
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <Server className="size-4" aria-hidden="true" />
                <span className="text-identifier">127.0.0.1:8765</span>
                <span aria-hidden="true">·</span>
                <Database className="size-4" aria-hidden="true" />
                <span>{t('home.boundaries.sqlite')}</span>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      <IntegrationDialog open={integrationOpen} onOpenChange={setIntegrationOpen} />
    </div>
  )
}
