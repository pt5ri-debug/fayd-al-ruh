import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { I18nProvider, useI18n } from '@/lib/i18n/i18n-provider'

function Probe() {
  const { direction, locale, setLocale, t } = useI18n()
  return (
    <div>
      <p>{`${locale}:${direction}`}</p>
      <p>{t('home.title')}</p>
      <button type="button" onClick={() => setLocale('ar')}>
        Arabic
      </button>
      <button type="button" onClick={() => setLocale('en')}>
        English
      </button>
    </div>
  )
}

describe('I18nProvider', () => {
  it('switches document language and direction and persists the choice', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    )

    expect(screen.getByText('en:ltr')).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
    expect(document.documentElement.dir).toBe('ltr')

    await user.click(screen.getByRole('button', { name: 'Arabic' }))

    expect(screen.getByText('ar:rtl')).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
    expect(window.localStorage.getItem('fayd.ui.locale')).toBe('ar')
    expect(screen.getByText('نقطة بداية واضحة لمساحة سطح المكتب الجديدة')).toBeInTheDocument()
  })
})
