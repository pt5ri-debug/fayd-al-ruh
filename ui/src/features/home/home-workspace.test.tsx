import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { HomeWorkspace } from '@/features/home/home-workspace'
import { I18nProvider } from '@/lib/i18n/i18n-provider'

describe('Home workspace', () => {
  it('routes to a workspace from a shortcut card', async () => {
    const user = userEvent.setup()
    const onNavigate = vi.fn()
    render(
      <I18nProvider>
        <HomeWorkspace onOpenPreferences={vi.fn()} onNavigate={onNavigate} />
      </I18nProvider>,
    )

    await user.click(screen.getByRole('link', { name: /Conversation/ }))

    expect(onNavigate).toHaveBeenCalledWith('conversation')
  })

  it('shows the UI status and the exact Python bridge blockers', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <HomeWorkspace onOpenPreferences={vi.fn()} />
      </I18nProvider>,
    )

    expect(screen.getByRole('heading', { level: 1, name: /A clear starting point/ })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Python backend' })).toBeInTheDocument()
    const unavailable = screen.getByRole('status')
    expect(within(unavailable).getByText('Not connected')).toBeInTheDocument()
    expect(
      within(unavailable).getByText('No approved Tauri IPC command contract exists for Python operations.'),
    ).toBeInTheDocument()
    expect(within(unavailable).getAllByRole('listitem')).toHaveLength(4)
    expect(
      screen.getByRole('heading', { name: 'Integration readiness' }),
    ).toBeInTheDocument()
    expect(screen.getAllByText('Safe to integrate').length).toBe(7)

    await user.click(screen.getByRole('button', { name: 'View the exact blockers' }))

    const dialog = screen.getByRole('dialog', { name: 'Python integration status' })
    expect(dialog).toBeInTheDocument()
    expect(within(dialog).getByText('Current blockers')).toBeInTheDocument()
    expect(
      within(dialog).getByText('The bearer token is owner-only file material and must never be exposed to React.'),
    ).toBeInTheDocument()
  })
})
