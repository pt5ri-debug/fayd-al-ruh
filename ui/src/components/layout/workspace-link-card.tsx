import { ArrowRight, type LucideIcon } from 'lucide-react'

import { cn } from '@/lib/utils'

export interface WorkspaceLinkCardProps {
  icon: LucideIcon
  title: string
  description: string
  openLabel: string
  href: string
  onClick: () => void
  className?: string
}

export function WorkspaceLinkCard({
  icon: Icon,
  title,
  description,
  openLabel,
  href,
  onClick,
  className,
}: WorkspaceLinkCardProps) {
  return (
    <a
      href={href}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
        event.preventDefault()
        onClick()
      }}
      data-slot="workspace-link-card"
      className={cn(
        'group flex h-full flex-col gap-4 rounded-xl border bg-card p-5 text-start shadow-sm transition-colors hover:border-primary/30 hover:bg-accent/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
        className,
      )}
    >
      <div className="flex w-full items-start justify-between gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg border border-primary/15 bg-primary/10 text-primary">
          <Icon className="size-5" aria-hidden="true" />
        </span>
        <ArrowRight
          className="mt-1 size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 rtl:rotate-180 rtl:group-hover:-translate-x-0.5"
          aria-hidden="true"
        />
      </div>
      <div className="min-w-0 space-y-1.5">
        <h3 className="break-words text-base font-semibold tracking-tight">{title}</h3>
        <p className="text-sm leading-6 text-muted-foreground">{description}</p>
      </div>
      <span className="mt-auto text-xs font-semibold text-primary">{openLabel}</span>
    </a>
  )
}
