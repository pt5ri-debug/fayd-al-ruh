import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { App } from '@/app/App'

describe('application shell', () => {
  it('renders the Home-first shell, navigation, and honest backend state', () => {
    const { container } = render(<App />)

    expect(container.querySelector('[data-ui-runtime="react"]')).not.toBeNull()
    expect(screen.getByText('React desktop workspace')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Skip to main content' })).toHaveAttribute(
      'href',
      '#main-content',
    )
    expect(
      screen.getByRole('heading', { level: 1, name: /A clear starting point/ }),
    ).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
    expect(screen.getAllByText('Backend not connected').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Not connected').length).toBeGreaterThan(0)
    expect(screen.getByText('Navigation is not authorization.')).toBeInTheDocument()
  })

  it('switches the whole application to Arabic RTL', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'العربية' }))

    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
    expect(
      screen.getByRole('heading', { level: 1, name: /نقطة بداية واضحة/ }),
    ).toBeInTheDocument()
    expect(window.localStorage.getItem('fayd.ui.locale')).toBe('ar')
    expect(screen.getByText('تم تحديث اللغة')).toBeInTheDocument()
  })
})
