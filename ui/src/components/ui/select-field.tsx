import { forwardRef, type SelectHTMLAttributes } from 'react'

import { cn } from '@/lib/utils'

/**
 * A native `<select>` with the shared field treatment.
 *
 * Radix `Select` is used where a custom popover is wanted; a toolbar sort
 * control stays native for simple keyboard and test behaviour, but it must not
 * grow its own border and focus ring. This is the one implementation of the
 * native field look.
 */
export const SelectField = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      data-slot="select-field"
      className={cn(
        'h-10 rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  ),
)
SelectField.displayName = 'SelectField'
