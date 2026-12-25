import { useEffect, useState } from 'react'

import { workspaceById, type WorkspaceId } from '@/app/workspaces'
import { AboutDialog } from '@/components/about-dialog'
import { AppHeader } from '@/components/app-header'
import { MainNav } from '@/components/main-nav'
import { PreferencesDialog } from '@/components/preferences-dialog'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { CharactersWorkspace } from '@/features/characters/characters-workspace'
import { ConversationWorkspace } from '@/features/conversation/conversation-workspace'
import { HomeWorkspace } from '@/features/home/home-workspace'
import { MemoryWorkspace } from '@/features/knowledge/memory-workspace'
import { LearningWorkspace } from '@/features/learning/learning-workspace'
import { SettingsWorkspace } from '@/features/settings/settings-workspace'
import { StudiosWorkspace } from '@/features/studios/studios-workspace'
import { useI18n } from '@/lib/i18n/i18n-provider'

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
      return <CharactersWorkspace />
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
  const [activeWorkspace, setActiveWorkspace] = useState<WorkspaceId>('home')

  useEffect(() => {
    const workspace = workspaceById(activeWorkspace)
    document.title = `${t(workspace.labelKey)} · ${t('app.name')}`
  }, [activeWorkspace, t])

  const handleNavigate = (workspace: WorkspaceId) => {
    setActiveWorkspace(workspace)
    window.requestAnimationFrame(() => {
      if (window.scrollY > 0) window.scrollTo(0, 0)
      document.getElementById('main-content')?.focus({ preventScroll: true })
    })
  }

  return (
    <div className="min-h-dvh bg-background text-foreground">
      <a
        href="#main-content"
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
          className="min-w-0 flex-1 px-4 py-6 focus-visible:outline-none sm:px-6 lg:px-8 lg:py-8"
        >
          <WorkspaceContent
            workspace={activeWorkspace}
            onOpenPreferences={() => setPreferencesOpen(true)}
            onOpenAbout={() => setAboutOpen(true)}
            onNavigate={handleNavigate}
          />
        </main>
      </div>

      <footer className="border-t border-border bg-background">
        <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-2 px-4 py-4 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center gap-2">
            <StatusIndicator label={t('header.status.local')} tone="success" />
            <span aria-hidden="true">·</span>
            <span>{t('footer.localFirst')}</span>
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
