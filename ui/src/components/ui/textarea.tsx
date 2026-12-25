import { forwardRef, type ReactNode, type TextareaHTMLAttributes } from 'react'

import { FieldMessage } from '@/components/ui/field-message'
import { mergeDescribedBy, useFieldFeedback } from '@/components/ui/field-feedback'
import { cn } from '@/lib/utils'

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  hint?: ReactNode
  error?: ReactNode
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  (
    {
      className,
      hint,
      error,
      id,
      'aria-describedby': ariaDescribedBy,
      'aria-invalid': ariaInvalid,
      ...props
    },
    ref,
  ) => {
    const feedback = useFieldFeedback(id, hint, error)
    const describedBy = mergeDescribedBy(ariaDescribedBy, feedback.hintId, feedback.errorId)
    const invalid = feedback.hasError ? true : ariaInvalid
    const control = (
      <textarea
        ref={ref}
        id={id}
        aria-describedby={describedBy}
        aria-invalid={invalid}
        className={cn(
          'flex min-h-24 w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm transition-colors placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50',
          className,
        )}
        {...props}
      />
    )

    if (!feedback.hintId && !feedback.errorId) return control

    return (
      <div className="grid gap-1.5">
        {control}
        <FieldMessage
          hint={hint}
          error={error}
          hintId={feedback.hintId}
          errorId={feedback.errorId}
        />
      </div>
    )
  },
)
Textarea.displayName = 'Textarea'
