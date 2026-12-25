import type { ReactNode } from 'react'

import { hasFieldFeedback } from '@/components/ui/field-feedback'
import { cn } from '@/lib/utils'

export interface FieldMessageProps {
  hint?: ReactNode
  error?: ReactNode
  hintId?: string
  errorId?: string
  className?: string
}

export function FieldMessage({ hint, error, hintId, errorId, className }: FieldMessageProps) {
  if (!hasFieldFeedback(hint) && !hasFieldFeedback(error)) return null

  return (
    <div className={cn('space-y-1', className)}>
      {hasFieldFeedback(hint) ? (
        <p id={hintId} className="text-xs leading-5 text-muted-foreground">
          {hint}
        </p>
      ) : null}
      {hasFieldFeedback(error) ? (
        <p id={errorId} className="text-xs leading-5 text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  )
}
