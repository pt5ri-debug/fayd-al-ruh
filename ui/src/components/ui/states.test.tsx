import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Button } from '@/components/ui/button'
import {
  EmptyState,
  ErrorState,
  LoadingState,
  UnavailableState,
} from '@/components/ui/states'

describe('UI state components', () => {
  it('LoadingState exposes a polite status region and its action', async () => {
    const user = userEvent.setup()
    const onAction = vi.fn()

    render(
      <LoadingState
        title="Loading the workspace"
        description="Preparing the local view."
        action={<Button onClick={onAction}>Retry loading</Button>}
      />,
    )

    const status = screen.getByRole('status')
    expect(status).toHaveAttribute('aria-live', 'polite')
    expect(within(status).getByText('Loading the workspace')).toBeInTheDocument()
    expect(within(status).getByText('Preparing the local view.')).toBeInTheDocument()

    await user.click(within(status).getByRole('button', { name: 'Retry loading' }))
    expect(onAction).toHaveBeenCalledTimes(1)
  })

  it('EmptyState renders meaningful empty content and its action', async () => {
    const user = userEvent.setup()
    const onAction = vi.fn()

    render(
      <EmptyState
        title="No saved sessions"
        description="Sessions will appear here after you create one."
        action={<Button onClick={onAction}>Create a session</Button>}
      />,
    )

    expect(screen.getByText('No saved sessions')).toBeInTheDocument()
    expect(screen.getByText('Sessions will appear here after you create one.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Create a session' }))
    expect(onAction).toHaveBeenCalledTimes(1)
  })

  it('ErrorState exposes an alert and its action', async () => {
    const user = userEvent.setup()
    const onAction = vi.fn()

    render(
      <ErrorState
        title="Could not load the view"
        description="The operation failed. Try again."
        action={<Button onClick={onAction}>Try again</Button>}
      />,
    )

    const alert = screen.getByRole('alert')
    expect(within(alert).getByText('Could not load the view')).toBeInTheDocument()
    expect(within(alert).getByText('The operation failed. Try again.')).toBeInTheDocument()

    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    expect(onAction).toHaveBeenCalledTimes(1)
  })

  it('UnavailableState exposes a status region, details, and its action', async () => {
    const user = userEvent.setup()
    const onAction = vi.fn()

    render(
      <UnavailableState
        title="Python backend is unavailable"
        description="The desktop bridge is not connected."
        details={['No approved IPC contract.', 'No desktop authentication.']}
        action={<Button onClick={onAction}>View blockers</Button>}
      />,
    )

    const status = screen.getByRole('status')
    expect(within(status).getByText('Python backend is unavailable')).toBeInTheDocument()
    expect(within(status).getByText('The desktop bridge is not connected.')).toBeInTheDocument()
    expect(within(status).getByRole('list')).toBeInTheDocument()
    expect(within(status).getByText('No approved IPC contract.')).toBeInTheDocument()
    expect(within(status).getByText('No desktop authentication.')).toBeInTheDocument()

    await user.click(within(status).getByRole('button', { name: 'View blockers' }))
    expect(onAction).toHaveBeenCalledTimes(1)
  })
})
