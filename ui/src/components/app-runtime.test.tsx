import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { AppInfoPanel, RuntimeFeaturesPanel } from '@/components/app-runtime'
import type { AppInfoResult } from '@/lib/backend/app-info'
import type { DesktopCallResult } from '@/lib/backend/desktop-call'
import type { AppFeaturesResult } from '@/lib/backend/features'
import { I18nProvider } from '@/lib/i18n/i18n-provider'

const INFO: AppInfoResult = {
  name: 'Fayd Al-Ruh',
  version: '2.3.0',
  packaging: 'source',
  python_version: '3.13',
  default_interface: 'tkinter',
  offline: 'not_enforced',
}

const FEATURES: AppFeaturesResult = {
  features: [
    { key: 'pdf', title: 'PDF support', state: 'available' },
    { key: 'ocr', title: 'OCR support', state: 'missing_packages' },
  ],
}

function success<T>(result: T): DesktopCallResult<T> {
  return {
    state: 'success',
    result,
    error: null,
    requestId: 'req-app-panel-1',
    checkedAt: '2026-12-26T10:30:00.000Z',
  }
}

afterEach(() => {
  window.localStorage.clear()
})

describe('AppInfoPanel', () => {
  it('paints public Python build metadata without a path or owner', async () => {
    render(
      <I18nProvider>
        <AppInfoPanel load={async () => success(INFO)} />
      </I18nProvider>,
    )
    expect(screen.getByRole('heading', { name: 'Python application' })).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getAllByText('Python metadata: connected').length).toBeGreaterThan(0),
    )
    expect(screen.getByText('2.3.0')).toBeInTheDocument()
    expect(screen.getByText('3.13')).toBeInTheDocument()
    expect(screen.getByText('Source checkout')).toBeInTheDocument()
    expect(screen.queryByText(/natasha/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/\/home\//)).not.toBeInTheDocument()
  })

  it('reports absent metadata instead of inventing a version', async () => {
    render(
      <I18nProvider>
        <AppInfoPanel
          load={async () => ({
            state: 'unavailable',
            result: null,
            error: {
              category: 'unavailable',
              code: 'NOT_CONNECTED',
              message: 'The Python desktop route is not reachable.',
              retryable: true,
            },
            requestId: 'req-app-unavailable',
            checkedAt: '2026-12-26T10:30:00.000Z',
          })}
        />
      </I18nProvider>,
    )
    await waitFor(() =>
      expect(screen.getAllByText('Python metadata: unavailable').length).toBeGreaterThan(0),
    )
    expect(screen.getByText('Python build information is unavailable.')).toBeInTheDocument()
    expect(screen.queryByText('2.3.0')).not.toBeInTheDocument()
  })
})

describe('RuntimeFeaturesPanel', () => {
  it('lists the fixed runtime features with an honest count', async () => {
    render(
      <I18nProvider>
        <RuntimeFeaturesPanel load={async () => success(FEATURES)} />
      </I18nProvider>,
    )
    expect(screen.getByRole('heading', { name: 'Runtime features' })).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getAllByText('Runtime features: connected').length).toBeGreaterThan(0),
    )
    expect(screen.getByText('1 of 2 available')).toBeInTheDocument()
    expect(screen.getByText('PDF support')).toBeInTheDocument()
    expect(screen.getByText('Packages missing')).toBeInTheDocument()
    expect(screen.getByText(/does not mean the capability is connected/)).toBeInTheDocument()
  })

  it('renders the Arabic feature labels', async () => {
    window.localStorage.setItem('fayd.ui.locale', 'ar')
    render(
      <I18nProvider>
        <RuntimeFeaturesPanel load={async () => success(FEATURES)} />
      </I18nProvider>,
    )
    expect(screen.getByRole('heading', { name: 'قدرات وقت التشغيل' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('1 من 2 متاحة')).toBeInTheDocument())
    expect(screen.getByText('حزم ناقصة')).toBeInTheDocument()
  })
})
