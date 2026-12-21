import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { Button } from '@/components/ui/button'
import { IconButton } from '@/components/ui/icon-button'
import { TooltipProvider } from '@/components/ui/tooltip'

describe('Button primitives', () => {
  it('renders an accessible button and forwards clicks', async () => {
    const onClick = vi.fn()
    render(<Button onClick={onClick}>Save changes</Button>)
    const button = screen.getByRole('button', { name: 'Save changes' })
    button.click()
    expect(onClick).toHaveBeenCalledTimes(1)
    expect(button).toHaveClass('bg-primary')
  })

  it('requires an accessible name for an icon button', () => {
    render(
      <TooltipProvider>
        <IconButton label="Open settings" tooltip="Settings">
          <span aria-hidden="true">*</span>
        </IconButton>
      </TooltipProvider>,
    )
    expect(screen.getByRole('button', { name: 'Open settings' })).toBeInTheDocument()
  })
})
