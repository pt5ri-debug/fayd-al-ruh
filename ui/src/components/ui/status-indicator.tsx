import { cn } from '@/lib/utils'

export type StatusTone = 'neutral' | 'success' | 'warning' | 'danger' | 'info'

const toneClasses: Record<StatusTone, string> = {
  neutral: 'bg-muted-foreground',
  success: 'bg-success',
  warning: 'bg-warning',
  danger: 'bg-destructive',
  info: 'bg-info',
}

export interface StatusIndicatorProps {
  label: string
  tone?: StatusTone
  pulse?: boolean
  className?: string
}

export function StatusIndicator({ label, tone = 'neutral', pulse = false, className }: StatusIndicatorProps) {
  return (
    <span data-slot="status-indicator" className={cn('inline-flex items-center gap-2 text-xs font-medium text-muted-foreground', className)}>
      <span className="relative flex size-2.5" aria-hidden="true">
        {pulse ? (
          <span className={cn('absolute inline-flex size-full animate-ping rounded-full opacity-40', toneClasses[tone])} />
        ) : null}
        <span className={cn('relative inline-flex size-2.5 rounded-full', toneClasses[tone])} />
      </span>
      <span>{label}</span>
    </span>
  )
}
