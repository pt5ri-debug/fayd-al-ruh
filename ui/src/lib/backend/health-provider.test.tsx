import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { HealthCheckResult } from '@/lib/backend/health'
import {
  BackendHealthProvider,
  useBackendHealth,
} from '@/lib/backend/health-provider'

function connected(requestId = 'req-test-connected'): HealthCheckResult {
  return {
    state: 'connected',
    result: {
      status: 'ok',
      service: 'fayd-al-ruh-local-api',
      contract_version: '1.0',
    },
    error: null,
    requestId,
    checkedAt: '2026-12-25T00:00:00.000Z',
  }
}

function unavailable(requestId = 'req-test-unavailable'): HealthCheckResult {
  return {
    state: 'unavailable',
    result: null,
    error: {
      category: 'unavailable',
      code: 'UNAVAILABLE',
      message: 'The local Python service is not reachable.',
      retryable: true,
    },
    requestId,
    checkedAt: '2026-12-25T00:00:01.000Z',
  }
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((accept) => {
    resolve = accept
  })
  return { promise, resolve }
}

function Probe() {
  const { refresh, snapshot } = useBackendHealth()
  return (
    <div>
      <span data-testid="health-status">{snapshot.status}</span>
      <span data-testid="health-request">{snapshot.requestId ?? 'none'}</span>
      <span data-testid="health-last-success">{snapshot.lastSuccessAt ?? 'never'}</span>
      <span data-testid="health-last-failure">{snapshot.lastFailureAt ?? 'never'}</span>
      <button type="button" onClick={() => void refresh()}>
        refresh
      </button>
    </div>
  )
}

describe('BackendHealthProvider', () => {
  it('checks once on mount and publishes the connected snapshot', async () => {
    const check = vi.fn(async () => connected())
    render(
      <BackendHealthProvider check={check}>
        <Probe />
      </BackendHealthProvider>,
    )
    await waitFor(() => expect(screen.getByTestId('health-status')).toHaveTextContent('connected'))
    expect(check).toHaveBeenCalledTimes(1)
    expect(screen.getByTestId('health-request')).toHaveTextContent('req-test-connected')
    expect(screen.getByTestId('health-last-success')).toHaveTextContent(
      '2026-12-25T00:00:00.000Z',
    )
    expect(screen.getByTestId('health-last-failure')).toHaveTextContent('never')
  })

  it('retains the last success when a later check fails', async () => {
    const user = userEvent.setup()
    let call = 0
    const check = vi.fn(async () => {
      call += 1
      return call === 1 ? connected() : unavailable()
    })
    render(
      <BackendHealthProvider check={check} autoCheck={false}>
        <Probe />
      </BackendHealthProvider>,
    )

    await user.click(screen.getByRole('button', { name: 'refresh' }))
    await waitFor(() => expect(screen.getByTestId('health-status')).toHaveTextContent('connected'))
    await user.click(screen.getByRole('button', { name: 'refresh' }))
    await waitFor(() =>
      expect(screen.getByTestId('health-status')).toHaveTextContent('unavailable'),
    )
    expect(screen.getByTestId('health-last-success')).toHaveTextContent(
      '2026-12-25T00:00:00.000Z',
    )
    expect(screen.getByTestId('health-last-failure')).toHaveTextContent(
      '2026-12-25T00:00:01.000Z',
    )
  })

  it('does not check until asked when autoCheck is off', async () => {
    const user = userEvent.setup()
    const check = vi.fn(async () => connected())
    render(
      <BackendHealthProvider check={check} autoCheck={false}>
        <Probe />
      </BackendHealthProvider>,
    )
    expect(screen.getByTestId('health-status')).toHaveTextContent('idle')
    expect(check).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'refresh' }))
    await waitFor(() => expect(screen.getByTestId('health-status')).toHaveTextContent('connected'))
    expect(check).toHaveBeenCalledTimes(1)
  })

  it('publishes an honest failure when the adapter throws', async () => {
    const user = userEvent.setup()
    const check = vi.fn(async () => {
      throw new Error('adapter bug')
    })
    render(
      <BackendHealthProvider check={check} autoCheck={false}>
        <Probe />
      </BackendHealthProvider>,
    )

    await user.click(screen.getByRole('button', { name: 'refresh' }))
    await waitFor(() => expect(screen.getByTestId('health-status')).toHaveTextContent('failed'))
    expect(screen.getByTestId('health-request')).toHaveTextContent('none')
  })

  it('keeps the newest check when an older response arrives late', async () => {
    const user = userEvent.setup()
    const first = deferred<HealthCheckResult>()
    const second = deferred<HealthCheckResult>()
    let calls = 0
    const check = vi.fn(async () => {
      calls += 1
      return calls === 1 ? first.promise : second.promise
    })
    render(
      <BackendHealthProvider check={check} autoCheck={false}>
        <Probe />
      </BackendHealthProvider>,
    )

    await user.click(screen.getByRole('button', { name: 'refresh' }))
    await user.click(screen.getByRole('button', { name: 'refresh' }))
    expect(screen.getByTestId('health-status')).toHaveTextContent('checking')

    second.resolve(connected('req-newest'))
    await waitFor(() => expect(screen.getByTestId('health-status')).toHaveTextContent('connected'))
    first.resolve(unavailable('req-older'))
    await Promise.resolve()
    expect(screen.getByTestId('health-status')).toHaveTextContent('connected')
    expect(screen.getByTestId('health-request')).toHaveTextContent('req-newest')
  })
})
