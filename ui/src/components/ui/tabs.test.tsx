import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Tabs, TabsContent, TabsTrigger } from '@/components/ui/tabs'

const VALUES = ['preferences', 'runtime', 'capabilities'] as const

function Harness({
  value = 'preferences',
  onValueChange = vi.fn(),
}: {
  value?: string
  onValueChange?: (value: string) => void
}) {
  return (
    <Tabs label="Settings sections" value={value} onValueChange={onValueChange} list={
      <>
        <TabsTrigger value="preferences">Preferences</TabsTrigger>
        <TabsTrigger value="runtime">Runtime</TabsTrigger>
        <TabsTrigger value="capabilities">Capabilities</TabsTrigger>
      </>
    }>
      <TabsContent value="preferences">Preferences panel</TabsContent>
      <TabsContent value="runtime">Runtime panel</TabsContent>
      <TabsContent value="capabilities">Capabilities panel</TabsContent>
    </Tabs>
  )
}

describe('Tabs', () => {
  it('renders a labelled tablist with one selected tab', () => {
    render(<Harness />)

    const list = screen.getByRole('tablist', { name: 'Settings sections' })
    expect(list).toBeInTheDocument()
    expect(screen.getAllByRole('tab')).toHaveLength(3)
    expect(screen.getByRole('tab', { name: 'Preferences' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Runtime' })).toHaveAttribute('aria-selected', 'false')
  })

  it('shows only the selected panel', () => {
    render(<Harness />)

    expect(screen.getByRole('tabpanel')).toHaveTextContent('Preferences panel')
    expect(screen.queryByText('Runtime panel')).not.toBeInTheDocument()
  })

  it('asks the caller for a new value when a tab is clicked', async () => {
    const user = userEvent.setup()
    const onValueChange = vi.fn()
    render(<Harness onValueChange={onValueChange} />)

    await user.click(screen.getByRole('tab', { name: 'Runtime' }))

    expect(onValueChange).toHaveBeenCalledWith('runtime')
  })

  it('keeps one tab in the tab order', () => {
    render(<Harness />)

    expect(screen.getByRole('tab', { name: 'Preferences' })).toHaveAttribute('tabindex', '0')
    expect(screen.getByRole('tab', { name: 'Runtime' })).toHaveAttribute('tabindex', '-1')
  })

  it('moves and activates with the arrow keys, and jumps with Home and End', async () => {
    const user = userEvent.setup()
    const onValueChange = vi.fn()
    const { rerender } = render(<Harness onValueChange={onValueChange} />)

    screen.getByRole('tab', { name: 'Preferences' }).focus()

    await user.keyboard('{ArrowRight}')
    expect(onValueChange).toHaveBeenLastCalledWith('runtime')

    rerender(<Harness value="runtime" onValueChange={onValueChange} />)
    await user.keyboard('{End}')
    expect(onValueChange).toHaveBeenLastCalledWith('capabilities')

    rerender(<Harness value="capabilities" onValueChange={onValueChange} />)
    await user.keyboard('{Home}')
    expect(onValueChange).toHaveBeenLastCalledWith('preferences')

    rerender(<Harness value="preferences" onValueChange={onValueChange} />)
    await user.keyboard('{ArrowLeft}')
    expect(onValueChange).toHaveBeenLastCalledWith('capabilities')
  })

  it('wraps the arrow keys around the ends', async () => {
    const user = userEvent.setup()
    const onValueChange = vi.fn()
    render(<Harness value="capabilities" onValueChange={onValueChange} />)

    screen.getByRole('tab', { name: 'Capabilities' }).focus()
    await user.keyboard('{ArrowRight}')

    expect(onValueChange).toHaveBeenLastCalledWith(VALUES[0])
  })

  it('links each tab to its own panel', () => {
    render(<Harness />)

    const tab = screen.getByRole('tab', { name: 'Preferences' })
    const panel = screen.getByRole('tabpanel')
    expect(tab).toHaveAttribute('aria-controls', panel.id)
    expect(panel).toHaveAttribute('aria-labelledby', tab.id)
  })
})
