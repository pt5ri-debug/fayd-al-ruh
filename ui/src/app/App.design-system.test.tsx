import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { App } from '@/app/App'
import { installBackendFixture } from '@/test/backend-fixture'

const WORKSPACES = [
  { nav: 'Conversation', id: 'conversation' },
  { nav: 'Memory and knowledge', id: 'memory' },
  { nav: 'Learning', id: 'learning' },
  { nav: 'Characters', id: 'characters' },
  { nav: 'Studios', id: 'studios' },
  { nav: 'Settings', id: 'settings' },
] as const

describe('design-system integration', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  it('marks the home workspace with the shared design-system root', async () => {
    render(<App />)

    const home = await screen.findByRole('heading', { level: 1 })
    expect(home).toBeInTheDocument()
    expect(document.querySelector('[data-workspace="home"]')).not.toBeNull()
    expect(document.querySelectorAll('[data-slot="workspace-section"]').length).toBeGreaterThan(0)
  })

  it('uses the shared section scaffold on every implemented workspace', async () => {
    const user = userEvent.setup()
    render(<App />)

    for (const workspace of WORKSPACES) {
      await user.click(screen.getByRole('button', { name: workspace.nav }))
      if (workspace.id === 'settings') {
        await user.click(await screen.findByRole('tab', { name: 'Capabilities' }))
      }

      await waitFor(() =>
        expect(
          document.querySelector(`[data-workspace="${workspace.id}"]`),
          `${workspace.id} must expose its design-system root`,
        ).not.toBeNull(),
      )

      const root = document.querySelector(`[data-workspace="${workspace.id}"]`)
      expect(
        root?.querySelectorAll('[data-slot="workspace-section"]').length,
        `${workspace.id} must build its sections from WorkspaceSection`,
      ).toBeGreaterThan(0)
    }
  })

  it('keeps the shared scaffolds in Arabic RTL', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'العربية' }))
    await user.click(screen.getByRole('button', { name: 'الذاكرة والمعرفة' }))

    expect(document.documentElement.dir).toBe('rtl')
    await waitFor(() => expect(document.querySelector('[data-workspace="memory"]')).not.toBeNull())
    const root = document.querySelector('[data-workspace="memory"]')
    expect(root?.querySelectorAll('[data-slot="workspace-section"]').length).toBeGreaterThan(0)
  })
})
