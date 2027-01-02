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

  it('keeps raw corpus search closed but offers a grounded knowledge answer', async () => {
    render(
      <I18nProvider>
        <MemoryWorkspace />
      </I18nProvider>,
    )

    // D-C (R7-A0.09) still closes knowledge.search. The workspace instead offers
    // the authenticated grounded answer, which is a cited conversation turn and
    // returns no passage, chunk, path, or private record.
    expect(screen.queryByRole('textbox', { name: 'Shared knowledge search' })).toBeNull()
    expect(screen.getByText('Shared corpus search stays closed')).toBeInTheDocument()
    expect(screen.getByText(/owner decision D-C \(R7-A0\.09\)/)).toBeInTheDocument()
    expect(screen.getByLabelText('Your knowledge question')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ask the knowledge base' })).toBeInTheDocument()
  })

  it('answers a knowledge question with sources and graph relations', async () => {
    const user = userEvent.setup()
    installBackendFixture()
    const baseFetch = globalThis.fetch
    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      if (new URL(String(input), 'http://127.0.0.1').pathname !== '/api/knowledge/ask') {
        return baseFetch(input, init)
      }
      const body = init?.body ? (JSON.parse(String(init.body)) as { request_id?: string }) : {}
      return {
        ok: true,
        status: 200,
        json: async () => ({
          contract_version: '1.0',
          operation: 'knowledge.ask',
          request_id: body.request_id ?? 'req-knowledge',
          ok: true,
          result: {
            character: 'jarvis',
            characters: [],
            history: [],
            conversation_id: 'conv-knowledge',
            answer_model: 'Jarvis · internal sources',
            provenance: 'Jarvis answered from the project corpus.',
            citations: ['Reservoir Engineering — Porosity'],
            used_web: false,
            learned: false,
            context_note: '',
            answer_text: 'Porosity is the fraction of void space in a rock.',
            relation_facts: ['porosity —increases→ permeability'],
            relation_conflicts: [],
            inferred: [],
            connections: [],
            causal_paths: [],
            confidence: 0.82,
            confidence_note: 'Evidence term 0.70, graph support 0.12.',
            reasoning_trace: 'Retrieved evidence: 1 passage.',
          },
        }),
      } as Response
    }) as typeof fetch

    render(
      <I18nProvider>
        <MemoryWorkspace />
      </I18nProvider>,
    )

    await user.type(screen.getByLabelText('Your knowledge question'), 'What is porosity?')
    await user.click(screen.getByRole('button', { name: 'Ask the knowledge base' }))

    expect(await screen.findByText('Porosity is the fraction of void space in a rock.')).toBeInTheDocument()
    expect(screen.getByText('Reservoir Engineering — Porosity')).toBeInTheDocument()
    expect(screen.getByText('porosity —increases→ permeability')).toBeInTheDocument()
    expect(screen.getByText('Confidence 0.82')).toBeInTheDocument()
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
