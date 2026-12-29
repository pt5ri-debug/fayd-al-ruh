import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { App } from '@/app/App'
import { installBackendFixture } from '@/test/backend-fixture'

/** True when `first` appears before `second` in the document. */
function appearsBefore(first: string, second: string): boolean {
  const a = screen.getByText(first)
  const b = screen.getByText(second)
  return Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)
}

async function openCharacters() {
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Characters' }))
  await waitFor(() =>
    expect(
      screen.getByRole('heading', {
        level: 1,
        name: 'Independent characters with explicit boundaries',
      }),
    ).toBeInTheDocument(),
  )
  const search = await screen.findByRole('searchbox', { name: 'Search the cast' })
  return { user, search }
}

describe('interactive workspaces', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  it('searches the character cast and restores it when the search is cleared', async () => {
    const { user, search } = await openCharacters()

    await user.type(search, 'natasha')

    await waitFor(() => expect(screen.getByText('Natasha')).toBeInTheDocument())
    expect(screen.queryByText('Jarvis')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 1 of 8')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Clear search' }))

    await waitFor(() => expect(screen.getByText('Jarvis')).toBeInTheDocument())
    expect(search).toHaveValue('')
    expect(screen.getByText('Showing 8 of 8')).toBeInTheDocument()
  })

  it('reports an honest empty state when nothing matches', async () => {
    const { user, search } = await openCharacters()

    await user.type(search, 'zzzz')

    await waitFor(() => expect(screen.getByText(/No item matches/)).toBeInTheDocument())
    expect(screen.getByText(/Clear the search to see every item again/)).toBeInTheDocument()
    expect(screen.getByText('Showing 0 of 8')).toBeInTheDocument()
    expect(screen.queryByText('Natasha')).not.toBeInTheDocument()
  })

  it('keeps the cast filter and the search together', async () => {
    const { user, search } = await openCharacters()

    await user.click(await screen.findByRole('button', { name: 'Private: 1' }))
    await user.type(search, 'jarvis')

    await waitFor(() => expect(screen.getByText(/No item matches/)).toBeInTheDocument())
    expect(screen.getByText('Showing 0 of 8')).toBeInTheDocument()
    expect(screen.queryByText('Natasha')).not.toBeInTheDocument()
  })

  it('sorts the cast by name and reverses the order', async () => {
    const { user } = await openCharacters()

    await waitFor(() => expect(screen.getByText('Banner')).toBeInTheDocument())
    expect(appearsBefore('Banner', 'Vision')).toBe(true)

    await user.click(screen.getByRole('button', { name: 'Ascending' }))

    await waitFor(() => expect(appearsBefore('Vision', 'Banner')).toBe(true))
    expect(screen.getByRole('button', { name: 'Descending' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('searches the studios and keeps the permission boundary visible', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Studios' }))
    await screen.findByRole('heading', { level: 1, name: 'Studios for real project work' })

    await user.type(await screen.findByRole('searchbox', { name: 'Search the studios' }), 'code')

    await waitFor(() => expect(screen.getByText('Code Studio')).toBeInTheDocument())
    expect(screen.queryByText('Presentation Studio')).not.toBeInTheDocument()

    expect(screen.getByText('Studio actions are not connected')).toBeInTheDocument()
  })

  it('searches the curriculum down to an honest empty state', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Learning' }))
    await screen.findByRole('heading', {
      level: 1,
      name: 'A learning system that measures before it promotes',
    })

    const search = await screen.findByRole('searchbox', { name: 'Search the curriculum' })
    expect(screen.queryByText('No courses in this category')).not.toBeInTheDocument()

    await user.type(search, 'zzzz')

    await waitFor(() => expect(screen.getByText('No courses in this category')).toBeInTheDocument())

    await user.click(screen.getByRole('button', { name: 'Clear search' }))
    await waitFor(() =>
      expect(screen.queryByText('No courses in this category')).not.toBeInTheDocument(),
    )
  })

  it('switches the settings tabs and shows the runtime diagnostics in its own tab', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Settings' }))
    await screen.findByRole('tablist', { name: 'Settings sections' })

    const tablist = screen.getByRole('tablist', { name: 'Settings sections' })
    expect(within(tablist).getByRole('tab', { name: 'Preferences' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(await screen.findByRole('heading', { name: 'Language and appearance' })).toBeInTheDocument()

    await user.click(within(tablist).getByRole('tab', { name: 'Runtime' }))

    expect(await screen.findByRole('heading', { name: 'Runtime diagnostics' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Runtime' })).toHaveAttribute('aria-selected', 'true')
    expect(
      screen.queryByRole('heading', { name: 'Language and appearance' }),
    ).not.toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Capabilities' }))
    await waitFor(() =>
      expect(screen.queryByRole('heading', { name: 'Runtime diagnostics' })).not.toBeInTheDocument(),
    )
  })
})
