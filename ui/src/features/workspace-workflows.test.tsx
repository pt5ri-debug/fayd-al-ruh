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

  it('runs a real learning activity through the interactive endpoints', async () => {
    const user = userEvent.setup()
    installBackendFixture()
    const calls: string[] = []
    const envelope = (operation: string, result: unknown, requestId = 'req-learning') => ({
      ok: true,
      status: 200,
      json: async () => ({
        contract_version: '1.0',
        operation,
        request_id: requestId,
        ok: true,
        result,
      }),
    }) as Response
    const session = {
      character: 'jarvis',
      characters: [],
      history: [],
    }
    const catalog = {
      programs: [
        { key: 'Foundations', title: 'Foundations', title_ar: 'الأساسيات', course_count: 1, lesson_count: 1 },
      ],
      courses: [
        {
          key: 'math',
          title: 'Mathematics',
          title_ar: 'الرياضيات',
          category: 'Foundations',
          category_ar: 'الأساسيات',
          concept_count: 7,
          relation_count: 5,
          lesson_count: 1,
          exercise_count: 1,
        },
      ],
      summary: { programs: 1, courses: 1, lessons: 1, exercises: 1 },
    }
    const exercise = {
      id: 'math:1',
      prompt: 'What is calculus used in?',
      prompt_ar: 'أي مفهوم يرتبط بالتفاضل والتكامل؟',
      options: [
        { id: 'a', label: 'differential equations' },
        { id: 'b', label: 'calculus' },
      ],
      relation_type: 'used_in',
      citation: 'Curriculum: Mathematics',
    }
    const lesson = {
      course: { key: 'math', title: 'Mathematics', title_ar: 'الرياضيات', category: 'Foundations', category_ar: 'الأساسيات' },
      objectives: [{ label: 'calculus', label_ar: 'التفاضل والتكامل' }],
      sections: [
        {
          key: 'relations',
          title: 'Relations the course teaches',
          lines: [{ text: 'calculus is used in differential equations.', text_ar: 'التفاضل والتكامل يُستخدم في المعادلات التفاضلية.' }],
        },
      ],
      references: [],
      exercises: [exercise],
    }
    const started = {
      session_id: 'LS-test',
      course_key: 'math',
      course_title: 'Mathematics',
      status: 'active',
      score: 0,
      answered: 0,
      total: 1,
      percent: 0,
      created_at: '2026-01-01T00:00:00+00:00',
      updated_at: '2026-01-01T00:00:00+00:00',
      exercise,
      feedback: null,
    }
    const completed = {
      ...started,
      status: 'completed',
      score: 1,
      answered: 1,
      percent: 100,
      exercise: null,
      feedback: {
        correct: true,
        selected: 'differential equations',
        expected: 'differential equations',
        explanation: 'Mathematics: calculus is used in differential equations.',
        explanation_ar: 'الرياضيات: التفاضل والتكامل يُستخدم في المعادلات التفاضلية.',
        citation: 'Curriculum: Mathematics',
      },
      completed: true,
    }
    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), 'http://127.0.0.1').pathname
      calls.push(path)
      const body = init?.body ? (JSON.parse(String(init.body)) as { request_id?: string }) : {}
      if (path === '/api/chat/get_session') {
        return { ok: false, status: 401, json: async () => ({ ok: false }) } as Response
      }
      if (path === '/api/chat/new_session') return envelope('chat.new_session', session, body.request_id)
      if (path === '/api/learning/catalog') return envelope('learning.catalog', catalog, body.request_id)
      if (path === '/api/learning/lesson') return envelope('learning.lesson', lesson, body.request_id)
      if (path === '/api/learning/start') return envelope('learning.start', started, body.request_id)
      if (path === '/api/learning/answer') return envelope('learning.answer', completed, body.request_id)
      if (path === '/api/learning/progress') {
        return envelope(
          'learning.progress',
          { sessions: [], summary: { sessions: 0, completed: 0, average_percent: 0 } },
          body.request_id,
        )
      }
      return { ok: false, status: 404, json: async () => ({ ok: false }) } as Response
    }) as typeof fetch

    render(
      <I18nProvider>
        <LearningWorkspace />
      </I18nProvider>,
    )

    expect(await screen.findByText('A real lesson and a measured activity')).toBeInTheDocument()
    expect(await screen.findByText('1 courses')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Open the lesson' }))
    expect(await screen.findByText('calculus is used in differential equations.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Start the activity' }))
    expect(await screen.findByText('What is calculus used in?')).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: 'differential equations' }))
    await user.click(screen.getByRole('button', { name: 'Submit the answer' }))

    expect(await screen.findByText('Correct')).toBeInTheDocument()
    expect(screen.getByText('Activity completed')).toBeInTheDocument()
    expect(calls).toContain('/api/learning/catalog')
    expect(calls).toContain('/api/learning/lesson')
    expect(calls).toContain('/api/learning/start')
    expect(calls).toContain('/api/learning/answer')
  })

  it('selects a public character and reads its real memory and learning', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <CharactersWorkspace />
      </I18nProvider>,
    )

    await user.click((await screen.findAllByRole('button', { name: 'Select' }))[0])

    expect(await screen.findByText(/Now answering as/)).toBeInTheDocument()
    expect(await screen.findByText('The user works with core samples.')).toBeInTheDocument()
    expect(await screen.findByText('Porosity measures void space.')).toBeInTheDocument()
    expect(screen.getByText('What this character remembers')).toBeInTheDocument()

    await user.type(
      screen.getByPlaceholderText('For example: the user works with core samples.'),
      'The field is in the North Sea.',
    )
    await user.click(screen.getByRole('button', { name: 'Remember this fact' }))
    expect(await screen.findByText('The field is in the North Sea.')).toBeInTheDocument()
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
