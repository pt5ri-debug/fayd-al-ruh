import { Sparkles } from 'lucide-react'

import type { WorkspaceId } from '@/app/workspaces'
import { LanguageSwitcher } from '@/components/language-switcher'
import { MobileNav } from '@/components/main-nav'
import { ProfileMenu } from '@/components/profile-menu'
import { ThemeToggle } from '@/components/theme-toggle'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { useI18n } from '@/lib/i18n/i18n-provider'

export interface AppHeaderProps {
  activeWorkspace: WorkspaceId
  onNavigate: (workspace: WorkspaceId) => void
  onOpenPreferences: () => void
  onOpenAbout: () => void
}

export function AppHeader({
  activeWorkspace,
  onNavigate,
  onOpenPreferences,
  onOpenAbout,
}: AppHeaderProps) {
  const { t } = useI18n()

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur">
      <div className="mx-auto flex h-[4.5rem] w-full max-w-[1600px] items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={() => onNavigate('home')}
          className="flex min-w-0 items-center gap-3 rounded-lg text-start focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          aria-label={t('app.name')}
        >
          <span
            className="relative flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm"
            aria-hidden="true"
          >
            <Sparkles className="size-4" />
            <span className="absolute -end-1 -top-1 size-2.5 rounded-full bg-gold ring-2 ring-background" />
          </span>
          <span className="min-w-0">
            <span className="block truncate text-sm font-semibold leading-tight">{t('app.name')}</span>
            <span className="hidden truncate text-xs text-muted-foreground sm:block">{t('app.subtitle')}</span>
          </span>
        </button>

        <div className="ms-auto flex items-center gap-2">
          <StatusIndicator
            label={t('header.status.backendDisconnected')}
            tone="warning"
            className="me-1 hidden lg:inline-flex"
          />
          <div className="hidden sm:block">
            <LanguageSwitcher />
          </div>
          <ThemeToggle />
          <div className="hidden sm:block">
            <ProfileMenu onOpenPreferences={onOpenPreferences} onOpenAbout={onOpenAbout} />
          </div>
          <MobileNav
            activeWorkspace={activeWorkspace}
            onNavigate={onNavigate}
            onOpenPreferences={onOpenPreferences}
            onOpenAbout={onOpenAbout}
          />
        </div>
      </div>
    </header>
  )
}
