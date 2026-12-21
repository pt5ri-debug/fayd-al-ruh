import { forwardRef, type ReactNode } from 'react'

import { Button, type ButtonProps } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

export interface IconButtonProps extends Omit<ButtonProps, 'children' | 'size'> {
  label: string
  tooltip?: string
  children: ReactNode
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(
  ({ label, tooltip, children, variant = 'ghost', ...props }, ref) => {
    const button = (
      <Button ref={ref} size="icon" variant={variant} aria-label={label} {...props}>
        {children}
      </Button>
    )

    if (!tooltip) return button

    return (
      <Tooltip>
        <TooltipTrigger asChild>{button}</TooltipTrigger>
        <TooltipContent>{tooltip}</TooltipContent>
      </Tooltip>
    )
  },
)
IconButton.displayName = 'IconButton'
