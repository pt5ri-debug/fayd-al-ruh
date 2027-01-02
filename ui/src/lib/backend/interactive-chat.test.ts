import { describe, expect, it, vi } from 'vitest'

import {
  CHARACTERS_SELECT_PATH,
  CHAT_NEW_SESSION_PATH,
  CHAT_SEND_MESSAGE_PATH,
  KNOWLEDGE_ASK_PATH,
  askKnowledge,
  getChatSession,
  selectChatCharacter,
  sendChatMessage,
  startNewChat,
} from '@/lib/backend/interactive-chat'

const CHARACTER = {
  key: 'jarvis',
  name: 'Jarvis',
  role: 'Grounded sources and web',
  mouth: 'sources',
  private: false,
  available: true,
  reason: '',
}

const PRIVATE = {
  key: 'natasha',
  name: 'Natasha',
  role: 'Companion',
  mouth: 'natasha',
  private: true,
  available: false,
  reason: 'Private memory owner: not available in the shared workspace.',
}

const SESSION = {
  character: 'jarvis',
  characters: [CHARACTER, PRIVATE],
  history: [
    { id: 'm1', role: 'user', text: 'What is porosity?', citations: [], created_at: '2026-01-01T00:00:00Z' },
    {
      id: 'm2',
      role: 'assistant',
      text: 'Porosity is the fraction of pore space.',
      citations: ['reservoir'],
      created_at: '2026-01-01T00:00:01Z',
    },
  ],
}

const REPLY = {
  ...SESSION,
  conversation_id: 'conv-1',
  answer_model: 'Fayd Al-Ruh (trained in-project model): fayd-local-llm:fayd-llm.',
  provenance: 'Jarvis · internal sources',
  citations: ['reservoir'],
  used_web: false,
  learned: false,
  context_note: '2 turns in context',
}

function envelope(operation: string, requestId: string, result: unknown) {
  return {
    contract_version: '1.0',
    operation,
    request_id: requestId,
    ok: true,
    result,
  }
}

function failure(status: number, operation: string, requestId: string) {
  return {
    contract_version: '1.0',
    operation,
    request_id: requestId,
    ok: false,
    error: {
      category: status === 401 ? 'unauthorized' : 'invalid',
      code: status === 401 ? 'SESSION_REQUIRED' : 'INVALID_REQUEST',
      message: 'No session.',
      retryable: false,
    },
  }
}

function fakeFetch(body: unknown, status = 200) {
  return vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
    const request = JSON.parse(String(init?.body ?? '{}')) as { request_id?: string }
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => ({ ...(body as Record<string, unknown>), request_id: request.request_id }),
    }
  })
}

describe('interactive conversation transport', () => {
  it('opens a session with the exact envelope and sends no token or owner', async () => {
    const fetcher = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => envelope('chat.new_session', 'req-from-test', SESSION),
    }))
    // createRequestId is random; accept whatever the transport generated.
    const original = globalThis.crypto?.randomUUID
    Object.defineProperty(globalThis.crypto, 'randomUUID', {
      configurable: true,
      value: () => 'req-from-test',
    })
    try {
      const result = await startNewChat({ fetcher: fetcher as unknown as typeof fetch })
      expect(result.state).toBe('success')
      expect(result.result?.character).toBe('jarvis')
      expect(result.result?.characters).toHaveLength(2)
      expect(fetcher).toHaveBeenCalledTimes(1)
      const [path, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit]
      expect(path).toBe(CHAT_NEW_SESSION_PATH)
      expect(init.method).toBe('POST')
      expect(init.credentials).toBe('same-origin')
      expect(init.headers).not.toHaveProperty('Authorization')
      const body = JSON.parse(String(init.body)) as Record<string, unknown>
      expect(body).toEqual({
        contract_version: '1.0',
        operation: 'chat.new_session',
        request_id: 'req-from-test',
        timeout_ms: 60_000,
        payload: {},
      })
      expect(String(init.body)).not.toMatch(/token|owner|bearer/i)
    } finally {
      if (original) {
        Object.defineProperty(globalThis.crypto, 'randomUUID', {
          configurable: true,
          value: original,
        })
      }
    }
  })

  it('maps a missing session to unauthorized', async () => {
    const fetcher = fakeFetch(failure(401, 'chat.get_session', 'req-from-test'), 401)
    const result = await getChatSession({ fetcher: fetcher as unknown as typeof fetch })
    expect(result.state).toBe('unauthorized')
    expect(result.error?.code).toBe('SESSION_REQUIRED')
  })

  it('sends a message to the Python engine and keeps the conversation history', async () => {
    const fetcher = fakeFetch(envelope('chat.send_message', 'req-from-test', REPLY))
    const result = await sendChatMessage('What is porosity?', 'jarvis', { fetcher: fetcher as unknown as typeof fetch })
    expect(result.state).toBe('success')
    expect(result.result?.history).toHaveLength(2)
    expect(result.result?.citations).toEqual(['reservoir'])
    const [path, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit]
    expect(path).toBe(CHAT_SEND_MESSAGE_PATH)
    expect(JSON.parse(String(init.body)).payload).toEqual({
      message: 'What is porosity?',
      character: 'jarvis',
    })
  })

  it('refuses an empty or over-long message before any request', async () => {
    const fetcher = vi.fn()
    const empty = await sendChatMessage('   ', 'jarvis', { fetcher: fetcher as unknown as typeof fetch })
    expect(empty.state).toBe('invalid')
    expect(empty.error?.code).toBe('EMPTY_MESSAGE')
    const long = await sendChatMessage('x'.repeat(4_001), 'jarvis', { fetcher: fetcher as unknown as typeof fetch })
    expect(long.state).toBe('invalid')
    expect(long.error?.code).toBe('MESSAGE_TOO_LONG')
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('selects a character by key and refuses a private one from the server', async () => {
    const fetcher = fakeFetch(envelope('characters.select', 'req-from-test', SESSION))
    const result = await selectChatCharacter('jarvis', { fetcher: fetcher as unknown as typeof fetch })
    expect(result.state).toBe('success')
    const [path, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit]
    expect(path).toBe(CHARACTERS_SELECT_PATH)
    expect(JSON.parse(String(init.body)).payload).toEqual({ character: 'jarvis' })

    const refused = await selectChatCharacter(
      'natasha',
      { fetcher: fakeFetch(failure(403, 'characters.select', 'req-from-test'), 403) as unknown as typeof fetch },
    )
    expect(refused.state).toBe('invalid')
  })

  it('reports an outage honestly instead of inventing an answer', async () => {
    const fetcher = vi.fn(async () => {
      throw new TypeError('Failed to fetch')
    }) as unknown as typeof fetch
    const result = await sendChatMessage('What is porosity?', 'jarvis', { fetcher: fetcher as unknown as typeof fetch })
    expect(result.state).toBe('unavailable')
    expect(result.result).toBeNull()
    expect(result.error?.code).toBe('NOT_CONNECTED')
  })

  it('asks a knowledge question on its own fixed route and parses the answer', async () => {
    const knowledge = {
      ...REPLY,
      answer_text: 'Porosity is the fraction of void space in a rock.',
      relation_facts: ['porosity —increases→ permeability'],
      relation_conflicts: [],
      inferred: [],
      connections: [],
      causal_paths: [],
      confidence: 0.82,
      confidence_note: 'Evidence term 0.70, graph support 0.12.',
      reasoning_trace: 'Retrieved evidence: 1 passage.',
    }
    const fetcher = fakeFetch(envelope('knowledge.ask', 'req-from-test', knowledge))
    const result = await askKnowledge('What is porosity?', {
      fetcher: fetcher as unknown as typeof fetch,
    })
    expect(result.state).toBe('success')
    expect(result.result?.answer_text).toContain('fraction of void space')
    expect(result.result?.relation_facts).toEqual(['porosity —increases→ permeability'])
    expect(result.result?.confidence).toBe(0.82)
    const [path, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit]
    expect(path).toBe(KNOWLEDGE_ASK_PATH)
    expect(JSON.parse(String(init.body)).payload).toEqual({ question: 'What is porosity?' })
  })

  it('refuses an empty knowledge question before any request', async () => {
    const fetcher = vi.fn()
    const result = await askKnowledge('   ', { fetcher: fetcher as unknown as typeof fetch })
    expect(result.state).toBe('invalid')
    expect(result.error?.code).toBe('EMPTY_QUESTION')
    expect(fetcher).not.toHaveBeenCalled()
  })

  it('rejects a response that does not match the documented shape', async () => {
    const fetcher = fakeFetch({
      ...envelope('chat.send_message', 'req-from-test', REPLY),
      result: { ...REPLY, history: [{ role: 'system', text: 'no' }] },
    })
    const result = await sendChatMessage('What is porosity?', 'jarvis', { fetcher: fetcher as unknown as typeof fetch })
    expect(result.state).toBe('invalid')
    expect(result.result).toBeNull()
    expect(result.error?.code).toBe('INVALID_RESPONSE')
  })
})
