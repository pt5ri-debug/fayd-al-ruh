import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { App } from '@/app/App'

/**
 * The product model is one owner on one machine. These assertions fail if a
 * login, registration, user-switching, or credential-entry surface ever
 * reappears, so "no user management" is pinned by a test and not only by
 * documentation.
 */
describe('single-owner workspace', () => {
  it('opens directly on Home without any sign-in surface', () => {
    const { container } = render(<App />)

    expect(
      screen.getByRole('heading', { level: 1, name: /A clear starting point/ }),
    ).toBeInTheDocument()

    expect(screen.queryByRole('textbox')).toBeNull()
    expect(container.querySelector('input[type="password"]')).toBeNull()

    const forbidden = /sign in|sign up|log in|logout|register|username|user name|access code|api token|invite/i
    expect(screen.queryByRole('button', { name: forbidden })).toBeNull()
    expect(screen.queryByRole('link', { name: forbidden })).toBeNull()
    expect(screen.queryByRole('heading', { name: forbidden })).toBeNull()
  })

  it('carries an application menu, not a user profile', async () => {
    const user = userEvent.setup()
    render(<App />)

    const menuButton = screen.getByRole('button', { name: 'Open application menu' })
    expect(menuButton).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /profile/i })).toBeNull()

    await user.click(menuButton)

    const menu = await screen.findByRole('menu')
    expect(within(menu).getByText('Application')).toBeInTheDocument()
    expect(within(menu).getByText('Single owner · this machine')).toBeInTheDocument()
    expect(within(menu).getByRole('menuitem', { name: 'Preferences' })).toBeInTheDocument()
    expect(within(menu).getByRole('menuitem', { name: 'About this build' })).toBeInTheDocument()
    expect(within(menu).queryByText(/account|profile|sign out/i)).toBeNull()
  })

  it('groups the AI characters under Characters rather than People', () => {
    render(<App />)

    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    // The group heading and the workspace item both read "Characters".
    expect(within(nav).getAllByText('Characters').length).toBeGreaterThanOrEqual(2)
    expect(within(nav).queryByText('People')).toBeNull()
  })
})
