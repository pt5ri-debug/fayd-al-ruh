import { lazy, Suspense, useEffect, useState } from 'react'

import { WORKSPACES, workspaceById, type WorkspaceId } from '@/app/workspaces'
import { AboutDialog } from '@/components/about-dialog'
import { AppHeader } from '@/components/app-header'
import { MainNav } from '@/components/main-nav'
import { PreferencesDialog } from '@/components/preferences-dialog'
import { LoadingState } from '@/components/ui/states'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { HomeWorkspace } from '@/features/home/home-workspace'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { readPreference, WORKSPACE_PREFERENCE, writePreference } from '@/lib/settings/local-preferences'

const ConversationWorkspace = lazy(() =>
  import('@/features/conversation/conversation-workspace').then((module) => ({
    default: module.ConversationWorkspace,
  })),
)
const MemoryWorkspace = lazy(() =>
  import('@/features/knowledge/memory-workspace').then((module) => ({
    default: module.MemoryWorkspace,
  })),
)
const LearningWorkspace = lazy(() =>
  import('@/features/learning/learning-workspace').then((module) => ({
    default: module.LearningWorkspace,
  })),
)
const CharactersWorkspace = lazy(() =>
  import('@/features/characters/characters-workspace').then((module) => ({
    default: module.CharactersWorkspace,
  })),
)
const StudiosWorkspace = lazy(() =>
  import('@/features/studios/studios-workspace').then((module) => ({
    default: module.StudiosWorkspace,
  })),
)
const SettingsWorkspace = lazy(() =>
  import('@/features/settings/settings-workspace').then((module) => ({
    default: module.SettingsWorkspace,
  })),
)

function workspaceFromHash(): WorkspaceId | null {
  const key = window.location.hash.replace(/^#\/?/, '')
  return WORKSPACES.some((workspace) => workspace.id === key) ? (key as WorkspaceId) : null
}

function initialWorkspace(): WorkspaceId {
  const fromHash = workspaceFromHash()
  if (fromHash) return fromHash
  const saved = readPreference(WORKSPACE_PREFERENCE, 'home')
  return WORKSPACES.some((workspace) => workspace.id === saved) ? (saved as WorkspaceId) : 'home'
}

function WorkspaceContent({
  workspace,
  onOpenPreferences,
  onOpenAbout,
  onNavigate,
}: {
  workspace: WorkspaceId
  onOpenPreferences: () => void
  onOpenAbout: () => void
  onNavigate: (workspace: WorkspaceId) => void
}) {
  switch (workspace) {
    case 'conversation':
      return <ConversationWorkspace />
    case 'memory':
      return <MemoryWorkspace />
    case 'learning':
      return <LearningWorkspace />
    case 'characters':
      return <CharactersWorkspace onNavigate={onNavigate} />
    case 'studios':
      return <StudiosWorkspace />
    case 'settings':
      return <SettingsWorkspace onOpenAbout={onOpenAbout} />
    case 'home':
    default:
      return <HomeWorkspace onOpenPreferences={onOpenPreferences} onNavigate={onNavigate} />
  }
}

export function AppShell() {
  const { t } = useI18n()
  const [preferencesOpen, setPreferencesOpen] = useState(false)
  const [aboutOpen, setAboutOpen] = useState(false)
  const [activeWorkspace, setActiveWorkspace] = useState<WorkspaceId>(initialWorkspace)

  useEffect(() => {
    const workspace = workspaceById(activeWorkspace)
    document.title = `${t(workspace.labelKey)} · ${t('app.name')}`
    writePreference(WORKSPACE_PREFERENCE, activeWorkspace)
    const hash = `#/${activeWorkspace}`
    if (window.location.hash !== hash) window.history.replaceState(null, '', hash)
  }, [activeWorkspace, t])

  useEffect(() => {
    const onHashChange = () => {
      const workspace = workspaceFromHash()
      if (workspace) {
        setActiveWorkspace(workspace)
      } else if (window.location.hash && window.location.hash !== `#/${activeWorkspace}`) {
        window.history.replaceState(null, '', `#/${activeWorkspace}`)
      }
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [activeWorkspace])

  const handleNavigate = (workspace: WorkspaceId) => {
    setActiveWorkspace(workspace)
    if (window.location.hash !== `#/${workspace}`) window.location.hash = `/${workspace}`
    window.requestAnimationFrame(() => {
      if (window.scrollY > 0) window.scrollTo(0, 0)
      document.getElementById('main-content')?.focus({ preventScroll: true })
    })
  }

  return (
    <div className="min-h-dvh bg-background text-foreground" data-ui-runtime="react">
      <a
        href="#main-content"
        onClick={(event) => {
          event.preventDefault()
          const main = document.getElementById('main-content')
          main?.focus({ preventScroll: true })
          main?.scrollIntoView({ block: 'start' })
        }}
        className="sr-only z-[100] rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2 focus:ring-offset-background"
      >
        {t('app.skipToContent')}
      </a>

      <AppHeader
        activeWorkspace={activeWorkspace}
        onNavigate={handleNavigate}
        onOpenPreferences={() => setPreferencesOpen(true)}
        onOpenAbout={() => setAboutOpen(true)}
      />

      <div className="mx-auto flex w-full max-w-[1600px]">
        <MainNav activeWorkspace={activeWorkspace} onNavigate={handleNavigate} />
        <main
          id="main-content"
          tabIndex={-1}
          className="min-w-0 flex-1 scroll-mt-[4.5rem] px-4 py-6 focus-visible:outline-none sm:px-6 lg:px-8 lg:py-8"
        >
          <Suspense
            fallback={
              <LoadingState
                title={t('workspace.loading')}
                description={t('app.subtitle')}
                className="min-h-64"
              />
            }
          >
            <WorkspaceContent
              workspace={activeWorkspace}
              onOpenPreferences={() => setPreferencesOpen(true)}
              onOpenAbout={() => setAboutOpen(true)}
              onNavigate={handleNavigate}
            />
          </Suspense>
        </main>
      </div>

      <footer className="border-t border-border bg-background">
        <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-2 px-4 py-4 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center gap-2">
            <StatusIndicator label={t('header.status.local')} tone="success" />
            <span aria-hidden="true">·</span>
            <span>{t('footer.localFirst')}</span>
            <span aria-hidden="true">·</span>
            <span>{t('footer.reactWorkspace')}</span>
            <span aria-hidden="true">·</span>
            <span className="text-identifier">{t('app.version')}</span>
          </div>
          <p className="max-w-2xl leading-5">{t('footer.note')}</p>
        </div>
      </footer>

      <PreferencesDialog open={preferencesOpen} onOpenChange={setPreferencesOpen} />
      <AboutDialog open={aboutOpen} onOpenChange={setAboutOpen} />
    </div>
  )
}
