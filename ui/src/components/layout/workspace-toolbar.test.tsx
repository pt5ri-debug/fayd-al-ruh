import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { WorkspaceToolbar, type SortOption } from '@/components/layout/workspace-toolbar'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import type { SortDirection } from '@/lib/collection'

type SortKey = 'name' | 'category'

const SORT_OPTIONS: readonly SortOption<SortKey>[] = [
  { value: 'name', label: 'Name' },
  { value: 'category', label: 'Category' },
]

interface HarnessProps {
  query?: string
  sortValue?: SortKey
  direction?: SortDirection
  count?: number
  total?: number
  onQueryChange?: (query: string) => void
  onSortChange?: (value: SortKey) => void
  onDirectionChange?: (direction: SortDirection) => void
}

function Harness({
  query = '',
  sortValue = 'name',
  direction = 'asc',
  count = 4,
  total = 8,
  onQueryChange = vi.fn(),
  onSortChange = vi.fn(),
  onDirectionChange = vi.fn(),
}: HarnessProps) {
  return (
    <I18nProvider>
      <WorkspaceToolbar
        searchLabel="Search the list"
        searchPlaceholder="Name or category"
        query={query}
        onQueryChange={onQueryChange}
        sortLabel="Sort the list"
        sortValue={sortValue}
        sortOptions={SORT_OPTIONS}
        onSortChange={onSortChange}
        direction={direction}
        onDirectionChange={onDirectionChange}
        count={count}
        total={total}
      />
    </I18nProvider>
  )
}

describe('WorkspaceToolbar', () => {
  it('reports every keystroke to the caller', async () => {
    const user = userEvent.setup()
    const onQueryChange = vi.fn()
    render(<Harness onQueryChange={onQueryChange} />)

    await user.type(screen.getByLabelText('Search the list'), 'nat')

    expect(onQueryChange).toHaveBeenCalledTimes(3)
    expect(onQueryChange).toHaveBeenLastCalledWith('t')
  })

  it('shows the current query and clears it from its own button', async () => {
    const user = userEvent.setup()
    const onQueryChange = vi.fn()
    render(<Harness query="natasha" onQueryChange={onQueryChange} />)

    expect(screen.getByLabelText('Search the list')).toHaveValue('natasha')

    await user.click(screen.getByRole('button', { name: 'Clear search' }))

    expect(onQueryChange).toHaveBeenCalledWith('')
  })

  it('hides the clear button for an empty query', () => {
    render(<Harness query="   " />)
    expect(screen.queryByRole('button', { name: 'Clear search' })).not.toBeInTheDocument()
  })

  it('changes the sort key', async () => {
    const user = userEvent.setup()
    const onSortChange = vi.fn()
    render(<Harness onSortChange={onSortChange} />)

    await user.selectOptions(screen.getByLabelText('Sort the list'), 'category')

    expect(onSortChange).toHaveBeenCalledWith('category')
  })

  it('toggles the direction and states it to assistive tech', async () => {
    const user = userEvent.setup()
    const onDirectionChange = vi.fn()
    const { rerender } = render(<Harness onDirectionChange={onDirectionChange} />)

    const ascending = screen.getByRole('button', { name: 'Ascending' })
    expect(ascending).toHaveAttribute('aria-pressed', 'false')

    await user.click(ascending)
    expect(onDirectionChange).toHaveBeenCalledWith('desc')

    rerender(<Harness direction="desc" onDirectionChange={onDirectionChange} />)
    const descending = screen.getByRole('button', { name: 'Descending' })
    expect(descending).toHaveAttribute('aria-pressed', 'true')

    await user.click(descending)
    expect(onDirectionChange).toHaveBeenLastCalledWith('asc')
  })

  it('states how many of the total rows are shown', () => {
    render(<Harness count={1} total={8} />)
    expect(screen.getByText('Showing 1 of 8')).toBeInTheDocument()
  })

  it('is labelled, so a screen reader can find the search field', () => {
    render(<Harness />)
    const field = screen.getByRole('searchbox', { name: 'Search the list' })
    expect(field).toHaveAttribute('placeholder', 'Name or category')
  })
})
