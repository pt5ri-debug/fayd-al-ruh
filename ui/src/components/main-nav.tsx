import { Menu } from 'lucide-react'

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
}

function DesktopNav({ activeWorkspace, onNavigate }: MainNavProps) {
  const { t } = useI18n()

  return (
    <aside className="hidden w-72 shrink-0 border-e border-sidebar-border bg-sidebar text-sidebar-foreground lg:block">
      <div className="flex min-h-[calc(100dvh-4.5rem)] flex-col gap-5 p-4">
        <nav aria-label={t('a11y.mainNavigation')} className="space-y-6">
          {WORKSPACE_GROUPS.map((group) => (
            <div key={group.key} className="space-y-1.5">
              <p className="px-2.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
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
                      aria-current={active ? 'page' : undefined}
                      onClick={() => onNavigate(item.id)}
                      className={cn(
                        'group flex w-full items-center gap-3 rounded-lg border px-2.5 py-2 text-start text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-sidebar',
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
                      <span className="min-w-0 flex-1 truncate">{t(item.labelKey)}</span>
                      {active ? <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" /> : null}
                    </button>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="mt-auto space-y-2.5 rounded-xl border border-sidebar-border bg-background/45 p-3">
          <StatusIndicator label={t('header.status.backendDisconnected')} tone="warning" />
          <p className="text-xs leading-5 text-muted-foreground">{t('nav.notAuthorization')}</p>
        </div>
      </div>
    </aside>
  )
}

export function MobileNav({ activeWorkspace, onNavigate }: MainNavProps) {
  const { t } = useI18n()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <IconButton label={t('nav.mobile')} className="lg:hidden">
          <Menu aria-hidden="true" />
        </IconButton>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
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
