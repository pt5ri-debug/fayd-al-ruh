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

const ARABIC_WORKSPACES = [
  { nav: 'المحادثة', id: 'conversation' },
  { nav: 'الذاكرة والمعرفة', id: 'memory' },
  { nav: 'التعلّم', id: 'learning' },
  { nav: 'الشخصيات', id: 'characters' },
  { nav: 'الاستوديوهات', id: 'studios' },
  { nav: 'الإعدادات', id: 'settings' },
] as const

describe('design-system integration', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  it('marks the home workspace with the shared page scaffold', async () => {
    render(<App />)

    const home = await screen.findByRole('heading', { level: 1 })
    expect(home).toBeInTheDocument()
    const root = document.querySelector('[data-workspace="home"]')
    expect(root).not.toBeNull()
    expect(root).toHaveAttribute('data-slot', 'workspace-page')
    expect(root?.querySelector('[data-slot="page-header"]')).not.toBeNull()
    expect(root?.querySelectorAll('[data-slot="workspace-section"]').length).toBeGreaterThan(0)
    expect(root?.querySelector('[data-slot="card"]')).not.toBeNull()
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
      expect(root, `${workspace.id} must expose its workspace root`).toHaveAttribute(
        'data-slot',
        'workspace-page',
      )
      expect(
        root?.querySelector('[data-slot="page-header"]'),
        `${workspace.id} must use the shared PageHeader`,
      ).not.toBeNull()
      expect(
        root?.querySelectorAll('[data-slot="workspace-section"]').length,
        `${workspace.id} must build its sections from WorkspaceSection`,
      ).toBeGreaterThan(0)
      expect(
        root?.querySelector(
          '[data-slot="card"], [data-slot="read-model-card"], [data-slot="workspace-card"]',
        ),
        `${workspace.id} must build its surfaces from the shared Card`,
      ).not.toBeNull()
    }
  })

  it('keeps the shared scaffolds on all seven workspaces in Arabic RTL', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'العربية' }))
    expect(document.documentElement.dir).toBe('rtl')
    expect(document.querySelector('[data-workspace="home"]')).toHaveAttribute(
      'data-slot',
      'workspace-page',
    )

    for (const workspace of ARABIC_WORKSPACES) {
      await user.click(screen.getByRole('button', { name: workspace.nav }))
      await waitFor(() =>
        expect(document.querySelector(`[data-workspace="${workspace.id}"]`)).not.toBeNull(),
      )
      const root = document.querySelector(`[data-workspace="${workspace.id}"]`)
      expect(root).toHaveAttribute('data-slot', 'workspace-page')
      expect(root?.querySelector('[data-slot="page-header"]')).not.toBeNull()
      expect(root?.querySelectorAll('[data-slot="workspace-section"]').length).toBeGreaterThan(0)
    }
  })
})
