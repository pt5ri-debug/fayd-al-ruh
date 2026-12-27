import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { App } from '@/app/App'
import { installBackendFixture } from '@/test/backend-fixture'

describe('workspace filters and deep links', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  it('filters the character cast by its memory policy', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Characters' }))
    await screen.findByRole('heading', { level: 1, name: 'Independent characters with explicit boundaries' })

    await user.click(await screen.findByRole('button', { name: 'Private: 1' }))

    expect(screen.getByText('Natasha')).toBeInTheDocument()
    expect(screen.queryByText('Jarvis')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 1 of 8')).toBeInTheDocument()
  })

  it('filters the studios by the kind of work they support', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Studios' }))
    await screen.findByRole('heading', { level: 1, name: 'Studios for real project work' })

    await user.click(await screen.findByRole('button', { name: 'Develop: 1' }))

    expect(screen.getByText('Code Studio')).toBeInTheDocument()
    expect(screen.queryByText('Presentation Studio')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 1 of 8')).toBeInTheDocument()
  })

  it('filters memory stores by lifetime', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Memory and knowledge' }))
    await screen.findByRole('heading', { level: 1, name: 'Memory and knowledge, clearly separated' })

    await user.click(screen.getByRole('button', { name: 'Runtime: 1' }))

    expect(screen.getAllByText('Working memory').length).toBeGreaterThan(0)
    expect(screen.queryByText('Episodic memory')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 1 of 4')).toBeInTheDocument()
  })

  it('filters learning capabilities by their role in the loop', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Learning' }))
    await screen.findByRole('heading', { level: 1, name: 'A learning system that measures before it promotes' })

    await user.click(screen.getByRole('button', { name: 'Autonomy: 2' }))

    expect(screen.getByText('Autonomous study')).toBeInTheDocument()
    expect(screen.getByText('Consolidation')).toBeInTheDocument()
    expect(screen.queryByText('Curriculum')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 2 of 6')).toBeInTheDocument()
  })

  it('falls back to Home for an unknown workspace hash', async () => {
    window.location.hash = '#/not-a-workspace'
    render(<App />)

    expect(
      await screen.findByRole('heading', { level: 1, name: /A clear starting point/ }),
    ).toBeInTheDocument()
    await waitFor(() => expect(window.location.hash).toBe('#/home'))
  })

  it('opens a workspace from a hash and keeps the URL and saved preference in sync', async () => {
    window.location.hash = '#/studios'
    render(<App />)

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Studios for real project work' }),
    ).toBeInTheDocument()
    expect(window.location.hash).toBe('#/studios')
    expect(window.localStorage.getItem('fayd.ui.workspace')).toBe('studios')
  })

  it('keeps language, preferences, and about reachable from the compact navigation', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Open navigation' }))

    expect(screen.getByRole('menuitem', { name: 'English' })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Preferences' })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'About this build' })).toBeInTheDocument()
  })

  it('focuses the main content from the skip link without changing the route', async () => {
    const user = userEvent.setup()
    render(<App />)

    await screen.findByRole('heading', { level: 1, name: /A clear starting point/ })
    const hashBefore = window.location.hash
    await user.click(screen.getByRole('link', { name: 'Skip to main content' }))

    expect(document.activeElement).toBe(document.getElementById('main-content'))
    expect(window.location.hash).toBe(hashBefore)
  })

  it('updates the URL and saved preference when navigating', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Settings' }))
    await screen.findByRole('heading', {
      level: 1,
      name: 'Interface settings and application boundaries',
    })

    expect(window.location.hash).toBe('#/settings')
    expect(window.localStorage.getItem('fayd.ui.workspace')).toBe('settings')
  })
})
