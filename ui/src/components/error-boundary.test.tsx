import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { ErrorBoundary } from '@/components/error-boundary'
import { I18nProvider } from '@/lib/i18n/i18n-provider'

function renderWithI18n(ui: ReactNode) {
  return render(<I18nProvider>{ui}</I18nProvider>)
}

function silenceReactErrorLog() {
  return vi.spyOn(console, 'error').mockImplementation(() => {})
}

describe('ErrorBoundary', () => {
  it('renders a normal child without showing the fallback', () => {
    renderWithI18n(
      <ErrorBoundary>
        <p>Workspace content</p>
      </ErrorBoundary>,
    )

    expect(screen.getByText('Workspace content')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('catches a descendant rendering failure and shows a controlled fallback', () => {
    const consoleError = silenceReactErrorLog()

    function BrokenChild(): never {
      throw new Error('internal failure')
    }

    renderWithI18n(
      <ErrorBoundary>
        <div>
          <BrokenChild />
        </div>
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toHaveTextContent(
      'The interface hit an unexpected problem',
    )
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
    expect(screen.queryByText('internal failure')).not.toBeInTheDocument()

    consoleError.mockRestore()
  })

  it('resets the boundary and renders the child again', async () => {
    const consoleError = silenceReactErrorLog()
    const user = userEvent.setup()
    let shouldThrow = true

    function RecoverableChild() {
      if (shouldThrow) throw new Error('recoverable failure')
      return <p>Recovered content</p>
    }

    renderWithI18n(
      <ErrorBoundary>
        <RecoverableChild />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toBeInTheDocument()

    shouldThrow = false
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(screen.getByText('Recovered content')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()

    consoleError.mockRestore()
  })

  it('never renders raw exception details to the user', () => {
    const consoleError = silenceReactErrorLog()

    function LeakyChild(): never {
      throw new Error('secret-token-abc123 at C:\\private\\workspace\\file.tsx')
    }

    renderWithI18n(
      <ErrorBoundary>
        <LeakyChild />
      </ErrorBoundary>,
    )

    const alert = screen.getByRole('alert')
    expect(alert).not.toHaveTextContent('secret-token-abc123')
    expect(alert).not.toHaveTextContent('C:\\private\\workspace\\file.tsx')

    const boundaryLogs = consoleError.mock.calls
      .map((args) => args.map(String).join(' '))
      .filter((message) => message.includes('[fayd-ui]'))
    expect(boundaryLogs).toHaveLength(1)
    expect(boundaryLogs[0]).toContain('Rendering error caught')
    expect(boundaryLogs[0]).not.toContain('secret-token-abc123')

    consoleError.mockRestore()
  })

  it('uses the Arabic fallback when Arabic is the active locale', () => {
    const consoleError = silenceReactErrorLog()
    window.localStorage.setItem('fayd.ui.locale', 'ar')

    function BrokenChild(): never {
      throw new Error('arabic fallback failure')
    }

    renderWithI18n(
      <ErrorBoundary>
        <BrokenChild />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('حدثت مشكلة غير متوقعة في الواجهة')
    expect(screen.getByRole('button', { name: 'المحاولة مرة أخرى' })).toBeInTheDocument()
    expect(document.documentElement.dir).toBe('rtl')

    consoleError.mockRestore()
  })
})
