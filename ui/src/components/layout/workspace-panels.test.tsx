import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ShieldCheck } from 'lucide-react'
import { describe, expect, it, vi } from 'vitest'

import {
  BoundaryList,
  CardGrid,
  InsetPanel,
  NumberedSteps,
  SelectableTile,
  StatGrid,
  StatTile,
} from '@/components/layout/workspace-panels'
import { SelectField } from '@/components/ui/select-field'

describe('design-system primitives', () => {
  it('renders the one responsive card grid with its column rule', () => {
    render(
      <CardGrid columns={3}>
        <p>One</p>
        <p>Two</p>
      </CardGrid>,
    )

    const grid = document.querySelector('[data-slot="card-grid"]')
    expect(grid).not.toBeNull()
    expect(grid?.className).toContain('xl:grid-cols-3')
    expect(screen.getByText('One')).toBeInTheDocument()
    expect(screen.getByText('Two')).toBeInTheDocument()
  })

  it('renders a stat grid with labelled figures and an optional hint', () => {
    render(
      <StatGrid columns={2}>
        <StatTile label="Concepts" value={12} hint="Measured on this machine" />
        <StatTile label="Relations" value={34} />
      </StatGrid>,
    )

    const grid = document.querySelector('[data-slot="stat-grid"]')
    expect(grid).not.toBeNull()
    expect(grid?.className).toContain('sm:grid-cols-2')
    expect(screen.getByText('Concepts')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    expect(screen.getByText('Measured on this machine')).toBeInTheDocument()
    expect(screen.getByText('Relations')).toBeInTheDocument()
    expect(screen.getByText('34')).toBeInTheDocument()
  })

  it('renders an inset panel with a tone, an icon, and a title', () => {
    render(
      <InsetPanel tone="warning" icon={ShieldCheck} title="Blocked">
        <p>D-07 remains in force.</p>
      </InsetPanel>,
    )

    const panel = document.querySelector('[data-slot="inset-panel"]')
    expect(panel).not.toBeNull()
    expect(panel?.className).toContain('border-warning/40')
    expect(screen.getByText('Blocked')).toBeInTheDocument()
    expect(screen.getByText('D-07 remains in force.')).toBeInTheDocument()
  })

  it('renders a boundary list as a real list with one entry per rule', () => {
    render(<BoundaryList items={['Own memory only', 'Private owner excluded']} columns="one" />)

    const list = document.querySelector('[data-slot="boundary-list"]')
    expect(list).not.toBeNull()
    expect(list?.tagName).toBe('UL')
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
    expect(screen.getByText('Own memory only')).toBeInTheDocument()
  })

  it('numbers an ordered loop and keeps every step', () => {
    render(
      <NumberedSteps
        steps={[
          { key: 'capture', title: 'Capture', description: 'Record the experience' },
          { key: 'review', title: 'Review', description: 'Check the evidence' },
        ]}
      />,
    )

    const list = document.querySelector('[data-slot="numbered-steps"]')
    expect(list).not.toBeNull()
    expect(list?.tagName).toBe('OL')
    expect(screen.getByText('01')).toBeInTheDocument()
    expect(screen.getByText('02')).toBeInTheDocument()
    expect(screen.getByText('Record the experience')).toBeInTheDocument()
  })

  it('exposes a selectable tile as a pressed toggle', async () => {
    const user = userEvent.setup()
    const onSelect = vi.fn()
    const { rerender } = render(
      <SelectableTile title="Reservoir" subtitle="Petroleum" meta="12 concepts" selected={false} onSelect={onSelect} />,
    )

    const tile = screen.getByRole('button', { name: /Reservoir/ })
    expect(tile).toHaveAttribute('data-slot', 'selectable-tile')
    expect(tile).toHaveAttribute('aria-pressed', 'false')

    await user.click(tile)
    expect(onSelect).toHaveBeenCalledTimes(1)

    rerender(
      <SelectableTile title="Reservoir" subtitle="Petroleum" meta="12 concepts" selected onSelect={onSelect} />,
    )
    expect(screen.getByRole('button', { name: /Reservoir/ })).toHaveAttribute('aria-pressed', 'true')
  })

  it('renders a native select field that keeps its label and options', async () => {
    const user = userEvent.setup()
    const onChange = vi.fn()
    render(
      <>
        <label htmlFor="sort-field">Sort</label>
        <SelectField id="sort-field" defaultValue="name" onChange={onChange}>
          <option value="name">Name</option>
          <option value="category">Category</option>
        </SelectField>
      </>,
    )

    const field = screen.getByRole('combobox', { name: 'Sort' })
    expect(field).toHaveAttribute('data-slot', 'select-field')

    await user.selectOptions(field, 'category')
    expect(field).toHaveValue('category')
    expect(onChange).toHaveBeenCalled()
  })
})
