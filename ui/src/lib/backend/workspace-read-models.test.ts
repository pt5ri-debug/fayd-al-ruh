import { describe, expect, it } from 'vitest'

import {
  loadCharacterCatalog,
  loadHomeStatus,
} from '@/lib/backend/workspace-read-models'
import {
  backendFixtureResult,
  installBackendFixture,
} from '@/test/backend-fixture'

function fetcherFor(operation: string, result: unknown): typeof fetch {
  return (async () => ({
    ok: true,
    status: 200,
    json: async () => ({
      contract_version: '1.0',
      operation,
      request_id: 'req-test-0001',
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
})
