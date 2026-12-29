import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { RuntimeDiagnosticsCard } from '@/components/runtime-diagnostics'
import { NotificationsProvider } from '@/components/ui/notification'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import { installBackendFixture } from '@/test/backend-fixture'

function stubClipboard(writeText: (text: string) => Promise<void>) {
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: { writeText },
  })
}

function renderCard() {
  return render(
    <I18nProvider>
      <NotificationsProvider>
        <RuntimeDiagnosticsCard />
      </NotificationsProvider>
    </I18nProvider>,
  )
}

describe('RuntimeDiagnosticsCard', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    // The setup file cannot delete a property it never defined; remove ours.
    delete (navigator as unknown as { clipboard?: unknown }).clipboard
  })

  it('shows the version, packaging, and feature count it read from the backend', async () => {
    renderCard()

    await waitFor(() => expect(screen.getByText('2.3.0')).toBeInTheDocument())
    expect(screen.getByText('source')).toBeInTheDocument()
    expect(screen.getByText('Report ready')).toBeInTheDocument()
    expect(screen.getByText('Runtime diagnostics')).toBeInTheDocument()
  })

  it('copies a report that carries no token, credential, owner, or Local API state', async () => {
    const user = userEvent.setup()
    const writeText = vi.fn().mockResolvedValue(undefined)
    // user-event installs its own clipboard stub, so ours must come after it.
    stubClipboard(writeText)
    renderCard()

    const copy = await screen.findByRole('button', { name: 'Copy diagnostics' })
    await waitFor(() => expect(copy).toBeEnabled())

    await user.click(copy)

    expect(writeText).toHaveBeenCalledTimes(1)
    const report = writeText.mock.calls[0][0] as string

    expect(report).toContain('Fayd Al-Ruh desktop diagnostics')
    expect(report).toContain('Version: 2.3.0')
    expect(report).toContain('Features:')

    // The report names no secret-bearing field and no endpoint of the Local API.
    expect(report).not.toMatch(/^\s*(token|owner|bearer|authorization|local[ _]?api)\s*[:=]/im)
    expect(report).not.toMatch(/\b(?:bearer|authorization)\b/i)
    expect(report).not.toContain('127.0.0.1')
    expect(report).not.toContain('8765')

    expect(await screen.findByText('Diagnostics copied')).toBeInTheDocument()
  })

  it('reports a real failure instead of claiming a copy that did not happen', async () => {
    const user = userEvent.setup()
    const writeText = vi.fn().mockRejectedValue(new Error('denied'))
    stubClipboard(writeText)
    renderCard()

    const copy = await screen.findByRole('button', { name: 'Copy diagnostics' })
    await waitFor(() => expect(copy).toBeEnabled())

    await user.click(copy)

    expect(writeText).toHaveBeenCalledTimes(1)
    expect(await screen.findByText('Could not copy')).toBeInTheDocument()
    expect(screen.queryByText('Diagnostics copied')).not.toBeInTheDocument()
  })

  it('stays disabled with an honest status while the backend has not answered', async () => {
    Object.defineProperty(globalThis, 'fetch', {
      configurable: true,
      writable: true,
      value: (async () => Promise.reject(new Error('unavailable'))) as typeof fetch,
    })
    renderCard()

    await waitFor(() => expect(screen.getByText('Waiting for the backend')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Copy diagnostics' })).toBeDisabled()
  })
})
