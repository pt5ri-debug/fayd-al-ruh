import { Info, Settings2, UserRound } from 'lucide-react'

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

export interface ProfileMenuProps {
  onOpenPreferences: () => void
  onOpenAbout: () => void
}

export function ProfileMenu({ onOpenPreferences, onOpenAbout }: ProfileMenuProps) {
  const { t } = useI18n()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="rounded-full border bg-background/60"
          aria-label={t('profile.menu')}
        >
          <span className="flex size-8 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
            <UserRound className="size-4" aria-hidden="true" />
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel>{t('profile.title')}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={onOpenPreferences}>
          <Settings2 className="size-4" aria-hidden="true" />
          {t('profile.preferences')}
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={onOpenAbout}>
          <Info className="size-4" aria-hidden="true" />
          {t('profile.about')}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
