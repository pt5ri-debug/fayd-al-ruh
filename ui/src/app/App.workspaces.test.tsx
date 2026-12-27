import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { App } from '@/app/App'
import { installBackendFixture } from '@/test/backend-fixture'

describe('workspace navigation', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  it('moves between the implemented workspaces and exposes the active page', async () => {
    const user = userEvent.setup()
    render(<App />)

    const conversation = screen.getByRole('button', { name: 'Conversation' })
    await user.click(conversation)

    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'A focused workspace for every answering character',
      }),
    ).toBeInTheDocument()
    expect(conversation).toHaveAttribute('aria-current', 'page')

    await user.click(screen.getByRole('button', { name: 'Memory and knowledge' }))
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Memory and knowledge, clearly separated' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Memory and knowledge' })).toHaveAttribute(
      'aria-current',
      'page',
    )

    await user.click(screen.getByRole('button', { name: 'Learning' }))
    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'A learning system that measures before it promotes',
      }),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Characters' }))
    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'Independent characters with explicit boundaries',
      }),
    ).toBeInTheDocument()
    expect(await screen.findByText('Private memory')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Studios' }))
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Studios for real project work' }),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Settings' }))
    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'Interface settings and application boundaries',
      }),
    ).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Language' })).toBeInTheDocument()
  })

  it('keeps navigation labels and page headings correct in Arabic RTL', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'العربية' }))
    await user.click(screen.getByRole('button', { name: 'المحادثة' }))

    expect(document.documentElement.dir).toBe('rtl')
    expect(
      await screen.findByRole('heading', { level: 1, name: 'مساحة مركّزة لكل شخصية مجيبة' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'الذاكرة والمعرفة' })).toBeInTheDocument()
  })
})
