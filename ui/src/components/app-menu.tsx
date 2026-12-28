import { Info, Settings2, SlidersHorizontal } from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useI18n } from '@/lib/i18n/i18n-provider'

export interface AppMenuProps {
  onOpenPreferences: () => void
  onOpenAbout: () => void
}

/**
 * The application menu for the single owner of this installation.
 *
 * It replaces the former profile menu on purpose: there is no account, no
 * username, and no identity to switch, so the control carries no user avatar
 * and no profile wording. Both entries are local UI settings.
 */
export function AppMenu({ onOpenPreferences, onOpenAbout }: AppMenuProps) {
  const { t } = useI18n()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="rounded-full border bg-background/60"
          aria-label={t('menu.open')}
        >
          <span className="flex size-8 items-center justify-center rounded-full bg-primary/10 text-primary">
            <SlidersHorizontal className="size-4" aria-hidden="true" />
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel>
          <span className="block">{t('menu.title')}</span>
          <span className="mt-0.5 block text-xs font-normal text-muted-foreground">
            {t('menu.owner')}
          </span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={onOpenPreferences}>
          <Settings2 className="size-4" aria-hidden="true" />
          {t('menu.preferences')}
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={onOpenAbout}>
          <Info className="size-4" aria-hidden="true" />
          {t('menu.about')}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
