import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { CharactersWorkspace } from '@/features/characters/characters-workspace'
import { MemoryWorkspace } from '@/features/knowledge/memory-workspace'
import { LearningWorkspace } from '@/features/learning/learning-workspace'
import { StudiosWorkspace } from '@/features/studios/studios-workspace'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import { installBackendFixture } from '@/test/backend-fixture'

describe('workspace functional workflows', () => {
  beforeEach(() => {
    installBackendFixture()
  })

  it('searches the shared corpus and names the owner-memory boundary', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <MemoryWorkspace />
      </I18nProvider>,
    )

    await user.type(
      screen.getByRole('textbox', { name: 'Shared knowledge search' }),
      'porosity',
    )
    await user.click(screen.getByRole('button', { name: 'Search' }))

    expect(await screen.findByText('Porosity')).toBeInTheDocument()
    expect(
      screen.getByText(/Porosity is the fraction of a rock volume occupied by pores/),
    ).toBeInTheDocument()
    expect(screen.getByText(/Owner-scoped memory, character exchanges/)).toBeInTheDocument()
  })

  it('browses the authored curriculum and selects a course', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <LearningWorkspace />
      </I18nProvider>,
    )

    expect(await screen.findByText('3 courses')).toBeInTheDocument()
    expect(screen.getByText('17 concepts')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Mathematics/ }))

    expect(screen.getByText('7')).toBeInTheDocument()
    expect(screen.getByText('5')).toBeInTheDocument()
    expect(screen.getByText(/Foundations · authored course/)).toBeInTheDocument()
  })

  it('selects a public character and reports the D-07 boundary', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <CharactersWorkspace />
      </I18nProvider>,
    )

    await user.click((await screen.findAllByRole('button', { name: 'Select' }))[0])

    expect(
      screen.getByText(/Configuration, memory, and exchanges stay unavailable until D-07/),
    ).toBeInTheDocument()
    expect(screen.getByText('D-07 required')).toBeInTheDocument()
  })

  it('selects a studio and reports its honest launch boundary', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <StudiosWorkspace />
      </I18nProvider>,
    )

    await user.click((await screen.findAllByRole('button', { name: 'Details' }))[0])

    expect(
      screen.getByText(/React has no generic launcher or IPC command/),
    ).toBeInTheDocument()
    expect(screen.getByText(/This studio is available in the Python application/)).toBeInTheDocument()
  })
})
