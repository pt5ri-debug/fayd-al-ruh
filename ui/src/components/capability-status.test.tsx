import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { CapabilityOverview, CapabilityStatusPanel } from '@/components/capability-status'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import {
  capabilitiesForWorkspace,
  classificationCounts,
} from '@/lib/backend/capabilities'

describe('capability status presentation', () => {
  it('shows the measured classification, operation, and gate without claiming a connection', () => {
    render(
      <I18nProvider>
        <CapabilityStatusPanel capabilities={capabilitiesForWorkspace('memory')} />
      </I18nProvider>,
    )

    const list = screen.getByRole('list', { name: 'Backend capability readiness' })
    expect(within(list).getByText('memory.recall')).toBeInTheDocument()
    expect(within(list).getByText('memory.remember')).toBeInTheDocument()
    expect(within(list).getAllByText('Blocked by D-07').length).toBeGreaterThan(0)
    expect(within(list).getAllByText('D-07 acceptance required').length).toBeGreaterThan(0)
    expect(
      within(list).getAllByText(
        'The trusted profile-to-owner mapping is D-07 and remains design-proposed. No owner is selected or inferred here.',
      ).length,
    ).toBeGreaterThan(0)
    expect(within(list).queryByText('Connected')).not.toBeInTheDocument()
    expect(within(list).queryByText('Success')).not.toBeInTheDocument()
  })

  it('renders an unavailable operation without a fake result', () => {
    render(
      <I18nProvider>
        <CapabilityStatusPanel capabilities={capabilitiesForWorkspace('conversation')} />
      </I18nProvider>,
    )

    const list = screen.getByRole('list', { name: 'Backend capability readiness' })
    expect(within(list).getAllByText('No operation exposed')).toHaveLength(2)
    expect(within(list).getAllByText('Not implemented')).toHaveLength(2)
    expect(
      within(list).getAllByText(
        'No versioned backend operation exists yet. The UI does not simulate a result for it.',
      ),
    ).toHaveLength(2)
  })

  it('summarizes every workspace from the same capability map', () => {
    render(
      <I18nProvider>
        <CapabilityOverview />
      </I18nProvider>,
    )

    expect(screen.getByText('Home')).toBeInTheDocument()
    expect(screen.getByText('Conversation')).toBeInTheDocument()
    expect(screen.getByText('Memory and knowledge')).toBeInTheDocument()
    expect(screen.getByText('Learning')).toBeInTheDocument()
    expect(screen.getByText('Characters')).toBeInTheDocument()
    expect(screen.getByText('Studios')).toBeInTheDocument()
    expect(screen.getByText('Settings')).toBeInTheDocument()

    const homeCount = classificationCounts(capabilitiesForWorkspace('home'))
    expect(homeCount.SAFE_TO_INTEGRATE).toBe(2)
  })
})
