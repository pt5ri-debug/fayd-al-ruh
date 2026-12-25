import { Component, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/states'
import { useI18n } from '@/lib/i18n/i18n-provider'

interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
}

function safeErrorName(error: unknown): string {
  const name = error instanceof Error ? error.name : 'Error'
  return /^[A-Za-z][A-Za-z0-9_.-]{0,63}$/.test(name) ? name : 'Error'
}

function ErrorFallback({ onReset }: { onReset: () => void }) {
  const { t } = useI18n()

  return (
    <div className="flex min-h-dvh items-center justify-center bg-background p-4 text-foreground">
      <ErrorState
        className="w-full max-w-xl"
        title={t('errorBoundary.title')}
        description={t('errorBoundary.description')}
        action={
          <Button type="button" autoFocus onClick={onReset}>
            {t('errorBoundary.retry')}
          </Button>
        }
      />
    </div>
  )
}

/**
 * Catches rendering errors in descendant components. Event-handler and async
 * failures are outside React's error-boundary contract and are not claimed here.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true }
  }

  componentDidCatch(error: Error) {
    // Never log the exception message or stack: either can contain user data,
    // paths, or credentials. Only a sanitized error class is reported.
    console.error(`[fayd-ui] Rendering error caught (${safeErrorName(error)}).`)
  }

  private reset = () => {
    this.setState({ hasError: false })
  }

  render() {
    if (this.state.hasError) {
      return <ErrorFallback onReset={this.reset} />
    }

    return this.props.children
  }
}
