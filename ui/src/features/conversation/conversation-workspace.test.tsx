import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ConversationWorkspace } from '@/features/conversation/conversation-workspace'
import { I18nProvider } from '@/lib/i18n/i18n-provider'

const CHARACTERS = [
  {
    key: 'jarvis',
    name: 'Jarvis',
    role: 'Grounded sources and web',
    mouth: 'sources',
    private: false,
    available: true,
    reason: '',
  },
  {
    key: 'fayd_al_ruh',
    name: 'Fayd Al-Ruh Model',
    role: 'The project’s own trained model; no citations',
    mouth: 'model',
    private: false,
    available: true,
    reason: '',
  },
  {
    key: 'natasha',
    name: 'Natasha',
    role: 'Companion',
    mouth: 'natasha',
    private: true,
    available: false,
    reason: 'Private memory owner: not available in the shared workspace.',
  },
]

const MESSAGES = [
  { id: 'm1', role: 'user', text: 'What is porosity?', citations: [], created_at: '2026-01-01T00:00:00Z' },
  {
    id: 'm2',
    role: 'assistant',
    text: 'Porosity is the fraction of pore space in a rock.',
    citations: ['reservoir'],
    created_at: '2026-01-01T00:00:01Z',
  },
]

const SESSION = { character: 'jarvis', characters: CHARACTERS, history: [] }
const REPLY = {
  ...SESSION,
  character: 'jarvis',
  history: MESSAGES,
  conversation_id: 'conv-1',
  answer_model: 'Jarvis · internal sources',
  provenance: 'Jarvis · internal sources',
  citations: ['reservoir'],
  used_web: false,
  learned: false,
  context_note: '',
}

const CONVERSATION_STATUS = {
  services: [
    { key: 'grounded_answers', state: 'available', owner_scoped: false, blocked_by: '' },
    { key: 'local_model_answers', state: 'available', owner_scoped: false, blocked_by: '' },
    { key: 'cloud_answers', state: 'approval_required', owner_scoped: false, blocked_by: '' },
    { key: 'message_submission', state: 'available', owner_scoped: true, blocked_by: '' },
    { key: 'conversation_history', state: 'available', owner_scoped: true, blocked_by: '' },
  ],
  boundaries: { token_in_react: false, history_exposed: true, owner_selected: false },
}

type Call = { path: string; body: Record<string, unknown> }

function response(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  }
}

function envelope(operation: string, requestId: string, result: unknown) {
  return { contract_version: '1.0', operation, request_id: requestId, ok: true, result }
}

function failure(status: number, operation: string, requestId: string) {
  return {
    contract_version: '1.0',
    operation,
    request_id: requestId,
    ok: false,
    error: {
      category: status >= 500 ? 'unavailable' : 'invalid',
      code: status >= 500 ? 'UNAVAILABLE' : 'INVALID_REQUEST',
      message: status >= 500 ? 'The Python conversation engine is unavailable.' : 'The request was invalid.',
      retryable: status >= 500,
    },
  }
}

function installFetch(options: { sendFails?: boolean; selectCharacter?: string } = {}) {
  const calls: Call[] = []
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input)
    const body = JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>
    calls.push({ path, body })
    const requestId = String(body.request_id ?? '')
    const operation = String(body.operation ?? '')
    if (path.endsWith('/api/conversation/status')) {
      return response(envelope(operation, requestId, CONVERSATION_STATUS))
    }
    if (path.endsWith('/api/chat/get_session')) {
      return response(failure(401, operation, requestId), 401)
    }
    if (path.endsWith('/api/chat/new_session')) {
      return response(envelope(operation, requestId, SESSION))
    }
    if (path.endsWith('/api/characters/select')) {
      const character = options.selectCharacter ?? 'jarvis'
      return response(
        envelope(operation, requestId, {
          ...SESSION,
          character,
          characters: CHARACTERS,
        }),
      )
    }
    if (path.endsWith('/api/chat/send_message')) {
      if (options.sendFails) return response(failure(503, operation, requestId), 503)
      return response(envelope(operation, requestId, REPLY))
    }
    return response({}, 404)
  })
  vi.stubGlobal('fetch', fetcher)
  return calls
}

function renderWorkspace() {
  return render(
    <I18nProvider>
      <ConversationWorkspace />
    </I18nProvider>,
  )
}

beforeEach(() => {
  window.localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Conversation workspace live runtime', () => {
  it('sends a typed message to Python and shows the real answer with its citations', async () => {
    const user = userEvent.setup()
    const calls = installFetch()
    renderWorkspace()

    expect(await screen.findByText('Live · Python')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: /Jarvis/ })).toBeInTheDocument()

    await user.type(screen.getByLabelText('Message draft'), 'What is porosity?')
    await user.click(screen.getByRole('button', { name: 'Send message' }))

    expect(await screen.findByText('Porosity is the fraction of pore space in a rock.')).toBeInTheDocument()
    expect(screen.getByText('reservoir')).toBeInTheDocument()
    const send = calls.find((call) => call.path.endsWith('/api/chat/send_message'))
    expect(send?.body.payload).toEqual({ message: 'What is porosity?', character: 'jarvis' })
  })

  it('selects a character and shows who answers next', async () => {
    const user = userEvent.setup()
    installFetch({ selectCharacter: 'fayd_al_ruh' })
    renderWorkspace()

    await screen.findByText('Live · Python')
    await user.click(screen.getByRole('button', { name: /Fayd Al-Ruh Model/ }))

    expect(await screen.findByText('Answering as Fayd Al-Ruh Model')).toBeInTheDocument()
    expect(screen.getByText('Now answering as Fayd Al-Ruh Model.')).toBeInTheDocument()
  })

  it('keeps a private character visible but unavailable', async () => {
    installFetch()
    renderWorkspace()
    await screen.findByText('Live · Python')
    const privateButton = screen.getByRole('button', { name: /Natasha/ })
    expect(privateButton).toBeDisabled()
    expect(screen.getByText('Private')).toBeInTheDocument()
  })

  it('reports a Python outage and restores the draft instead of inventing an answer', async () => {
    const user = userEvent.setup()
    installFetch({ sendFails: true })
    renderWorkspace()

    await screen.findByText('Live · Python')
    await user.type(screen.getByLabelText('Message draft'), 'What is porosity?')
    await user.click(screen.getByRole('button', { name: 'Send message' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('The Python conversation engine is unavailable.')
    expect(screen.getByLabelText('Message draft')).toHaveValue('What is porosity?')
    expect(screen.queryByText('Porosity is the fraction of pore space in a rock.')).not.toBeInTheDocument()
  })

  it('renders the same live surface in Arabic and RTL', async () => {
    window.localStorage.setItem('fayd.ui.locale', 'ar')
    installFetch()
    renderWorkspace()

    expect(await screen.findByText('مباشر · Python')).toBeInTheDocument()
    expect(screen.getByText('نموذج فيض الروح')).toBeInTheDocument()
    expect(document.documentElement.dir).toBe('rtl')
  })
})
