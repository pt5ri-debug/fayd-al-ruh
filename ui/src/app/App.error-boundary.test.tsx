import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { App } from '@/app/App'

vi.mock('@/features/home/home-workspace', () => ({
  HomeWorkspace: () => {
    throw new Error('private-token-should-not-render')
  },
}))

describe('App error boundary integration', () => {
  it('shows the controlled fallback instead of a blank application shell', () => {
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})

    render(<App />)

    expect(screen.getByRole('alert')).toHaveTextContent(
      'The interface hit an unexpected problem',
    )
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
    expect(screen.queryByText('private-token-should-not-render')).not.toBeInTheDocument()

    consoleError.mockRestore()
  })
})
