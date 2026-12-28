import { describe, expect, it, vi } from 'vitest'

import {
  loadCharacterCatalog,
  loadHomeStatus,
  loadKnowledgeSearch,
  loadLearningCurriculum,
} from '@/lib/backend/workspace-read-models'
import {
  backendFixtureResult,
  installBackendFixture,
} from '@/test/backend-fixture'

function requestIdFrom(init?: RequestInit): string {
  return init?.body ? (JSON.parse(String(init.body)).request_id as string) : 'req-test-0001'
}

function fetcherFor(operation: string, result: unknown): typeof fetch {
  return (async (_url: RequestInfo | URL, init?: RequestInit) => ({
    ok: true,
    status: 200,
    json: async () => ({
      contract_version: '1.0',
      operation,
      request_id: requestIdFrom(init),
      ok: true,
      result,
    }),
  }) as Response) as typeof fetch
}

describe('workspace read-model contracts', () => {
  it('reads the safe home model from the fixed route', async () => {
    installBackendFixture()
    const read = await loadHomeStatus()
    expect(read.state).toBe('success')
    expect(read.result?.local_api.token_provisioned).toBe(false)
    expect(read.result?.local_api.token_valid).toBe(false)
    expect(read.result?.summaries.characters.total).toBe(8)
  })

  it('rejects a home model that adds a token field', async () => {
    const home = backendFixtureResult('home.status') as {
      local_api: Record<string, unknown>
    }
    home.local_api.token = 'must-never-reach-react'
    const read = await loadHomeStatus({ fetcher: fetcherFor('home.status', home) })
    expect(read.state).toBe('invalid')
    expect(read.result).toBeNull()
  })

  it('rejects a character catalog entry with an extra private field', async () => {
    const rows = backendFixtureResult('characters.catalog') as Record<string, unknown>[]
    rows[0].memory = 'private record'
    const read = await loadCharacterCatalog({ fetcher: fetcherFor('characters.catalog', rows) })
    expect(read.state).toBe('invalid')
    expect(read.result).toBeNull()
  })

  it('sends a bounded search payload and parses the shared hits', async () => {
    let body: { payload?: unknown } = {}
    const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      expect(String(url)).toBe('/api/knowledge/search')
      body = JSON.parse(String(init?.body)) as { payload?: unknown }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          contract_version: '1.0',
          operation: 'knowledge.search',
          request_id: requestIdFrom(init),
          ok: true,
          result: backendFixtureResult('knowledge.search'),
        }),
      } as Response
    })
    const read = await loadKnowledgeSearch('porosity', 3, { fetcher: fetcher as typeof fetch })
    expect(body.payload).toEqual({ query: 'porosity', limit: 3 })
    expect(read.state).toBe('success')
    expect(read.result?.results[0].title).toBe('Porosity')
  })

  it('rejects a search hit that carries a URL or token', async () => {
    const result = backendFixtureResult('knowledge.search') as {
      results: Record<string, unknown>[]
    }
    result.results[0].url = 'https://example.invalid/private'
    const read = await loadKnowledgeSearch('porosity', 3, {
      fetcher: fetcherFor('knowledge.search', result),
    })
    expect(read.state).toBe('invalid')
    expect(read.result).toBeNull()
  })

  it('reads the authored curriculum counts and rejects a dishonest summary', async () => {
    const read = await loadLearningCurriculum({
      fetcher: fetcherFor('learning.curriculum', backendFixtureResult('learning.curriculum')),
    })
    expect(read.state).toBe('success')
    expect(read.result?.summary).toEqual({ courses: 3, concepts: 17, relations: 13 })

    const bad = backendFixtureResult('learning.curriculum') as {
      summary: { concepts: number }
    }
    bad.summary.concepts = 99
    const invalid = await loadLearningCurriculum({
      fetcher: fetcherFor('learning.curriculum', bad),
    })
    expect(invalid.state).toBe('invalid')
    expect(invalid.result).toBeNull()
  })
})
