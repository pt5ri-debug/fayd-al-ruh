import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { PreferencesDialog } from '@/components/preferences-dialog'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import { ThemeProvider } from '@/lib/theme/theme-provider'

describe('Preferences dialog', () => {
  it('changes language and theme through accessible selects', async () => {
    const user = userEvent.setup({ pointerEventsCheck: 0 })
    render(
      <ThemeProvider>
        <I18nProvider>
          <PreferencesDialog open onOpenChange={() => {}} />
        </I18nProvider>
      </ThemeProvider>,
    )

    expect(screen.getByRole('dialog', { name: 'Preferences' })).toBeInTheDocument()

    await user.click(screen.getByRole('combobox', { name: 'Appearance' }))
    await user.click(screen.getByRole('option', { name: 'Dark' }))
    await waitFor(() => expect(document.documentElement).toHaveClass('dark'))

    await user.click(screen.getByRole('combobox', { name: 'Language' }))
    await user.click(screen.getByRole('option', { name: 'العربية' }))
    await waitFor(() => expect(document.documentElement.dir).toBe('rtl'))
  })
})
