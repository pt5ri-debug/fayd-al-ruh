import { Check, Info, Languages, Menu, Settings2 } from 'lucide-react'

import { WORKSPACE_GROUPS, type WorkspaceId } from '@/app/workspaces'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { IconButton } from '@/components/ui/icon-button'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { cn } from '@/lib/utils'

export interface MainNavProps {
  activeWorkspace: WorkspaceId
  onNavigate: (workspace: WorkspaceId) => void
  onOpenPreferences?: () => void
  onOpenAbout?: () => void
}

function DesktopNav({ activeWorkspace, onNavigate }: MainNavProps) {
  const { t } = useI18n()

  return (
    <aside className="fayd-scrollbar sticky top-[4.5rem] hidden h-[calc(100dvh-4.5rem)] w-20 shrink-0 self-start overflow-y-auto border-e border-sidebar-border bg-sidebar text-sidebar-foreground lg:block xl:w-72 2xl:w-80">
      <div className="flex min-h-full flex-col gap-4 p-3 xl:gap-5 xl:p-4">
        <nav aria-label={t('a11y.mainNavigation')} className="space-y-3 xl:space-y-6">
          {WORKSPACE_GROUPS.map((group) => (
            <div key={group.key} className="space-y-1.5">
              <p className="hidden px-2.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground xl:block">
                {t(group.labelKey)}
              </p>
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon
                  const active = item.id === activeWorkspace
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-label={t(item.labelKey)}
                      aria-current={active ? 'page' : undefined}
                      title={t(item.labelKey)}
                      onClick={() => onNavigate(item.id)}
                      className={cn(
                        'group flex w-full items-center justify-center gap-3 rounded-lg border px-2 py-2 text-start text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-sidebar xl:justify-start xl:px-2.5',
                        active
                          ? 'border-primary/15 bg-primary/10 font-medium text-foreground shadow-sm'
                          : 'border-transparent text-muted-foreground hover:bg-accent hover:text-accent-foreground',
                      )}
                    >
                      <span
                        className={cn(
                          'flex size-8 shrink-0 items-center justify-center rounded-md transition-colors',
                          active
                            ? 'bg-primary/10 text-primary'
                            : 'bg-muted/60 text-muted-foreground group-hover:bg-background/70 group-hover:text-foreground',
                        )}
                      >
                        <Icon className="size-4" aria-hidden="true" />
                      </span>
                      <span className="hidden min-w-0 flex-1 truncate xl:block">{t(item.labelKey)}</span>
                      {active ? (
                        <span className="hidden size-1.5 shrink-0 rounded-full bg-primary xl:block" aria-hidden="true" />
                      ) : null}
                    </button>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="mt-auto rounded-xl border border-sidebar-border bg-background/45 p-2 xl:space-y-2.5 xl:p-3">
          <div className="flex items-center justify-center gap-2 xl:justify-start">
            <span className="size-2.5 shrink-0 rounded-full bg-warning" aria-hidden="true" />
            <span className="hidden text-xs font-medium text-muted-foreground xl:inline">
              {t('header.status.backendDisconnected')}
            </span>
          </div>
          <p className="hidden text-xs leading-5 text-muted-foreground xl:block">{t('nav.notAuthorization')}</p>
        </div>
      </div>
    </aside>
  )
}

export function MobileNav({
  activeWorkspace,
  onNavigate,
  onOpenPreferences,
  onOpenAbout,
}: MainNavProps) {
  const { locale, setLocale, t } = useI18n()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <IconButton label={t('nav.mobile')} className="lg:hidden">
          <Menu aria-hidden="true" />
        </IconButton>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="max-h-[calc(100dvh-6rem)] w-72 max-w-[calc(100vw-2rem)] overflow-y-auto fayd-scrollbar"
      >
        {WORKSPACE_GROUPS.map((group, index) => (
          <div key={group.key}>
            {index > 0 ? <DropdownMenuSeparator /> : null}
            <DropdownMenuLabel>{t(group.labelKey)}</DropdownMenuLabel>
            {group.items.map((item) => {
              const Icon = item.icon
              const active = item.id === activeWorkspace
              return (
                <DropdownMenuItem
                  key={item.id}
                  aria-current={active ? 'page' : undefined}
                  onSelect={() => onNavigate(item.id)}
                  className={cn('gap-2', active && 'bg-accent font-medium text-accent-foreground')}
                >
                  <Icon className="size-4" aria-hidden="true" />
                  <span className="min-w-0 flex-1 truncate">{t(item.labelKey)}</span>
                  {active ? <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" /> : null}
                </DropdownMenuItem>
              )
            })}
          </div>
        ))}
        <div className="sm:hidden">
          <DropdownMenuSeparator />
          <DropdownMenuLabel className="flex items-center gap-2">
            <Languages className="size-3.5" aria-hidden="true" />
            {t('language.switch')}
          </DropdownMenuLabel>
          <DropdownMenuItem onSelect={() => setLocale('en')}>
            <span className="min-w-0 flex-1">{t('language.english')}</span>
            {locale === 'en' ? <Check className="size-4" aria-hidden="true" /> : null}
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => setLocale('ar')}>
            <span className="min-w-0 flex-1">{t('language.arabic')}</span>
            {locale === 'ar' ? <Check className="size-4" aria-hidden="true" /> : null}
          </DropdownMenuItem>
        </div>
        {onOpenPreferences || onOpenAbout ? (
          <div className="sm:hidden">
            <DropdownMenuSeparator />
            {onOpenPreferences ? (
              <DropdownMenuItem onSelect={onOpenPreferences}>
                <Settings2 className="size-4" aria-hidden="true" />
                {t('profile.preferences')}
              </DropdownMenuItem>
            ) : null}
            {onOpenAbout ? (
              <DropdownMenuItem onSelect={onOpenAbout}>
                <Info className="size-4" aria-hidden="true" />
                {t('profile.about')}
              </DropdownMenuItem>
            ) : null}
          </div>
        ) : null}
        <DropdownMenuSeparator />
        <div className="px-2 py-1.5">
          <StatusIndicator label={t('header.status.backendDisconnected')} tone="warning" />
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function MainNav({ activeWorkspace, onNavigate }: MainNavProps) {
  return <DesktopNav activeWorkspace={activeWorkspace} onNavigate={onNavigate} />
}
