import {
  Boxes,
  GraduationCap,
  Home,
  LibraryBig,
  Menu,
  Settings2,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { IconButton } from '@/components/ui/icon-button'
import { Separator } from '@/components/ui/separator'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

interface PlannedItem {
  key: string
  labelKey: TranslationKey
  icon: LucideIcon
}

const PLANNED_ITEMS: readonly PlannedItem[] = [
  { key: 'knowledge', labelKey: 'nav.knowledge', icon: LibraryBig },
  { key: 'learning', labelKey: 'nav.learning', icon: GraduationCap },
  { key: 'companions', labelKey: 'nav.companions', icon: UsersRound },
  { key: 'models', labelKey: 'nav.models', icon: Boxes },
]

export interface MainNavProps {
  onOpenPreferences: () => void
}

function DesktopNav({ onOpenPreferences }: MainNavProps) {
  const { t } = useI18n()

  return (
    <aside className="hidden w-64 shrink-0 border-e border-sidebar-border bg-sidebar text-sidebar-foreground lg:block">
      <div className="flex min-h-[calc(100dvh-4.5rem)] flex-col gap-4 p-4">
        <nav aria-label={t('a11y.mainNavigation')} className="space-y-6">
          <div className="space-y-1">
            <p className="px-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
              {t('nav.primary')}
            </p>
            <a
              href="#home"
              aria-current="page"
              className="flex items-center gap-3 rounded-lg bg-accent px-3 py-2 text-sm font-medium text-accent-foreground"
            >
              <Home className="size-4" aria-hidden="true" />
              {t('nav.home')}
            </a>
          </div>

          <div className="space-y-1">
            <p className="px-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
              {t('nav.planned')}
            </p>
            {PLANNED_ITEMS.map((item) => {
              const Icon = item.icon
              return (
                <div
                  key={item.key}
                  aria-disabled="true"
                  className="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground opacity-70"
                >
                  <Icon className="size-4" aria-hidden="true" />
                  <span className="min-w-0 flex-1 truncate">{t(item.labelKey)}</span>
                  <Badge variant="outline" className="text-[10px]">
                    {t('nav.soon')}
                  </Badge>
                </div>
              )
            })}
          </div>

          <Separator />

          <button
            type="button"
            onClick={onOpenPreferences}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-start text-sm font-medium transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Settings2 className="size-4" aria-hidden="true" />
            {t('nav.preferences')}
          </button>
        </nav>

        <div className="mt-auto rounded-xl border border-sidebar-border bg-background/40 p-3">
          <p className="text-xs leading-5 text-muted-foreground">{t('nav.notAuthorization')}</p>
        </div>
      </div>
    </aside>
  )
}

export function MobileNav({ onOpenPreferences }: MainNavProps) {
  const { t } = useI18n()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <IconButton label={t('nav.mobile')} className="lg:hidden">
          <Menu aria-hidden="true" />
        </IconButton>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>{t('nav.primary')}</DropdownMenuLabel>
        <DropdownMenuItem asChild>
          <a href="#home" className="flex items-center gap-2">
            <Home className="size-4" aria-hidden="true" />
            {t('nav.home')}
          </a>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuLabel>{t('nav.planned')}</DropdownMenuLabel>
        {PLANNED_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <DropdownMenuItem key={item.key} disabled>
              <Icon className="size-4" aria-hidden="true" />
              <span className="min-w-0 flex-1 truncate">{t(item.labelKey)}</span>
              <Badge variant="outline" className="text-[10px]">
                {t('nav.soon')}
              </Badge>
            </DropdownMenuItem>
          )
        })}
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={onOpenPreferences}>
          <Settings2 className="size-4" aria-hidden="true" />
          {t('nav.preferences')}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function MainNav({ onOpenPreferences }: MainNavProps) {
  return <DesktopNav onOpenPreferences={onOpenPreferences} />
}
