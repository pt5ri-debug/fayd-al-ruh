import { Inbox, LoaderCircle, PlugZap, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface StateProps {
  title: string
  description?: string
  action?: ReactNode
  className?: string
}

export function LoadingState({ title, description, action, className }: StateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn('flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed bg-muted/30 p-8 text-center', className)}
    >
      <LoaderCircle className="size-6 animate-spin text-primary" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-medium">{title}</p>
        {description ? <p className="text-sm text-muted-foreground">{description}</p> : null}
      </div>
      {action}
    </div>
  )
}

export function EmptyState({ title, description, action, className }: StateProps) {
  return (
    <div className={cn('flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed bg-muted/30 p-8 text-center', className)}>
      <Inbox className="size-6 text-muted-foreground" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-medium">{title}</p>
        {description ? <p className="text-sm text-muted-foreground">{description}</p> : null}
      </div>
      {action}
    </div>
  )
}

export function ErrorState({ title, description, action, className }: StateProps) {
  return (
    <div role="alert" className={cn('flex flex-col items-center justify-center gap-3 rounded-xl border border-destructive/30 bg-destructive/5 p-8 text-center', className)}>
      <TriangleAlert className="size-6 text-destructive" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-medium">{title}</p>
        {description ? <p className="text-sm text-muted-foreground">{description}</p> : null}
      </div>
      {action}
    </div>
  )
}

export interface UnavailableStateProps extends StateProps {
  details?: readonly string[]
  detailsClassName?: string
}

export function UnavailableState({ title, description, details, detailsClassName, action, className }: UnavailableStateProps) {
  return (
    <div
      role="status"
      className={cn('flex flex-col gap-3 rounded-xl border border-dashed border-warning/40 bg-warning/5 p-5', className)}
    >
      <div className="flex items-start gap-3">
        <PlugZap className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-medium">{title}</p>
          {description ? <p className="text-sm leading-6 text-muted-foreground">{description}</p> : null}
        </div>
      </div>
      {details?.length ? (
        <ul className={cn('ms-8 list-disc space-y-1 text-sm text-muted-foreground', detailsClassName)}>
          {details.map((detail) => (
            <li key={detail}>{detail}</li>
          ))}
        </ul>
      ) : null}
      {action ? <div className="ms-8">{action}</div> : null}
    </div>
  )
}
