import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { BackendReadinessPanel } from '@/components/backend-readiness'
import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import type { ReadinessResult } from '@/lib/backend/readiness'
import { I18nProvider } from '@/lib/i18n/i18n-provider'

function ready(): DesktopCallResult<ReadinessResult> {
  return {
    state: 'success',
    result: {
      status: 'ready',
      service: 'fayd-al-ruh-local-api',
      contract_version: '1.0',
    },
    error: null,
    requestId: 'req-ready-panel-1',
    checkedAt: '2026-12-26T10:30:00.000Z',
  }
}

afterEach(() => {
  window.localStorage.clear()
})

describe('BackendReadinessPanel', () => {
  it('paints a real ready result and re-requests on demand', async () => {
    const user = userEvent.setup()
    const load = vi.fn(async () => ready())
    render(
      <I18nProvider>
        <BackendReadinessPanel load={load} />
      </I18nProvider>,
    )

    expect(screen.getByRole('heading', { name: 'Service readiness' })).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getAllByText('Python service: ready').length).toBeGreaterThan(0),
    )
    expect(
      screen.getByText(/answered that its memory session is ready/),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Readiness is service-level only/),
    ).toBeInTheDocument()
    expect(load).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: /Check readiness again/ }))
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2))
  })

  it('shows a stable timeout reason without a fabricated readiness result', async () => {
    const load = vi.fn(
      async (): Promise<DesktopCallResult<ReadinessResult>> => ({
        state: 'failed',
        result: null,
        error: {
          category: 'failed',
          code: 'TIMEOUT',
          message: 'The readiness probe timed out.',
          retryable: true,
        },
        requestId: 'req-timeout-2',
        checkedAt: '2026-12-26T10:30:00.000Z',
      }),
    )
    render(
      <I18nProvider>
        <BackendReadinessPanel load={load} />
      </I18nProvider>,
    )
    await waitFor(() =>
      expect(screen.getAllByText('Python service: check failed').length).toBeGreaterThan(0),
    )
    expect(screen.getByText(/did not answer within the request timeout/)).toBeInTheDocument()
    expect(screen.getByText('The readiness probe timed out.')).toBeInTheDocument()
    expect(screen.getByText('Last successful check')).toBeInTheDocument()
    expect(screen.getByText('Last failed check')).toBeInTheDocument()
    expect(screen.queryByText('fayd-al-ruh-local-api')).not.toBeInTheDocument()
  })

  it('renders the Arabic readiness labels', async () => {
    window.localStorage.setItem('fayd.ui.locale', 'ar')
    render(
      <I18nProvider>
        <BackendReadinessPanel load={async () => ready()} />
      </I18nProvider>,
    )
    expect(screen.getByRole('heading', { name: 'جاهزية الخدمة' })).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getAllByText('خدمة Python: جاهزة').length).toBeGreaterThan(0),
    )
    expect(screen.getByText(/الجاهزية على مستوى الخدمة فقط/)).toBeInTheDocument()
  })
})
