import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { BackendHealthPanel } from '@/components/backend-health'
import type { HealthCheckResult } from '@/lib/backend/health'
import { BackendHealthProvider } from '@/lib/backend/health-provider'
import { I18nProvider } from '@/lib/i18n/i18n-provider'

function connected(): HealthCheckResult {
  return {
    state: 'connected',
    result: {
      status: 'ok',
      service: 'fayd-al-ruh-local-api',
      contract_version: '1.0',
    },
    error: null,
    requestId: 'req-test-panel-1',
    checkedAt: '2026-12-25T10:30:00.000Z',
  }
}

afterEach(() => {
  window.localStorage.clear()
})

describe('BackendHealthPanel', () => {
  it('starts unchecked and paints the real connected result only after the check', async () => {
    const user = userEvent.setup()
    const check = vi.fn(async () => connected())
    render(
      <I18nProvider>
        <BackendHealthProvider check={check} autoCheck={false}>
          <BackendHealthPanel />
        </BackendHealthProvider>
      </I18nProvider>,
    )

    expect(screen.getByRole('heading', { name: 'Python health' })).toBeInTheDocument()
    expect(screen.getAllByText('Not checked').length).toBeGreaterThan(0)
    expect(screen.queryByText('fayd-al-ruh-local-api')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Check again/ }))
    await waitFor(() =>
      expect(screen.getAllByText('Python health: connected').length).toBeGreaterThan(0),
    )
    expect(screen.getByText('fayd-al-ruh-local-api')).toBeInTheDocument()
    expect(screen.getByText('DesktopOperationResponse.v1.0')).toBeInTheDocument()
    expect(
      screen.getByText(/Connected means only this health endpoint answered/),
    ).toBeInTheDocument()
  })

  it('renders the Arabic labels and retains the health-only caveat', () => {
    window.localStorage.setItem('fayd.ui.locale', 'ar')
    render(
      <I18nProvider>
        <BackendHealthProvider check={async () => connected()} autoCheck={false}>
          <BackendHealthPanel />
        </BackendHealthProvider>
      </I18nProvider>,
    )

    expect(screen.getByRole('heading', { name: 'صحة Python' })).toBeInTheDocument()
    expect(screen.getAllByText('لم يُفحص بعد').length).toBeGreaterThan(0)
    expect(
      screen.getByText(/الاتصال يعني أن نقطة الصحة هذه وحدها استجابت/),
    ).toBeInTheDocument()
  })

  it('shows a stable failure reason without a fabricated result', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <BackendHealthProvider
          autoCheck={false}
          check={async () => ({
            state: 'failed',
            result: null,
            error: {
              category: 'failed',
              code: 'TIMEOUT',
              message: 'The Python health check timed out.',
              retryable: true,
            },
            requestId: 'req-timeout-1',
            checkedAt: '2026-12-25T10:30:00.000Z',
          })}
        >
          <BackendHealthPanel />
        </BackendHealthProvider>
      </I18nProvider>,
    )
    await user.click(screen.getByRole('button', { name: /Check again/ }))
    await waitFor(() =>
      expect(screen.getAllByText('Python health: check failed').length).toBeGreaterThan(0),
    )
    expect(screen.getByText(/did not answer within the request timeout/)).toBeInTheDocument()
    expect(screen.queryByText('fayd-al-ruh-local-api')).not.toBeInTheDocument()
  })
})
