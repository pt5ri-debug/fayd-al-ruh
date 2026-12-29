import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { RuntimeModeCard } from '@/components/runtime-mode'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import { resetRuntimeBridge } from '@/lib/runtime'
import { APPROVED_OPERATIONS } from '@/lib/runtime/approved'

function renderCard() {
  return render(
    <I18nProvider>
      <RuntimeModeCard />
    </I18nProvider>,
  )
}

afterEach(() => {
  resetRuntimeBridge()
  vi.unstubAllGlobals()
})

describe('RuntimeModeCard', () => {
  it('names the browser runtime and every approved operation', () => {
    resetRuntimeBridge()
    renderCard()
    expect(screen.getByText('Runtime mode')).toBeInTheDocument()
    expect(screen.getByText('Web browser')).toBeInTheDocument()
    expect(screen.getByText('Bridge authorized')).toBeInTheDocument()
    expect(
      screen.getByText(`${APPROVED_OPERATIONS.length} of ${APPROVED_OPERATIONS.length}`),
    ).toBeInTheDocument()
    expect(screen.getByText(/no demo or placeholder values/i)).toBeInTheDocument()
  })

  it('says plainly that the desktop shell has no bridge', () => {
    vi.stubGlobal('__TAURI_INTERNALS__', {})
    resetRuntimeBridge()
    renderCard()
    expect(screen.getByText('Desktop shell (Tauri)')).toBeInTheDocument()
    expect(screen.getByText('No bridge in this mode')).toBeInTheDocument()
    expect(screen.getByText(`0 of ${APPROVED_OPERATIONS.length}`)).toBeInTheDocument()
    expect(screen.getByText(/no authorized Python bridge yet/i)).toBeInTheDocument()
  })

  it('never claims the interface is the authority', () => {
    resetRuntimeBridge()
    renderCard()
    expect(screen.getByText(/the Python service remains the authority/i)).toBeInTheDocument()
  })

  it('renders the same facts in Arabic when that is the saved language', () => {
    window.localStorage.setItem('fayd.ui.locale', 'ar')
    resetRuntimeBridge()
    renderCard()
    expect(screen.getByText('نمط التشغيل')).toBeInTheDocument()
    expect(screen.getByText('متصفح ويب')).toBeInTheDocument()
    expect(screen.getByText('الجسر مُصرَّح به')).toBeInTheDocument()
    window.localStorage.clear()
  })

  it('has an Arabic translation for every runtime key it renders', async () => {
    const { translations } = await import('@/lib/i18n/translations')
    const runtimeKeys = Object.keys(translations.en).filter((key) => key.startsWith('runtime.'))
    expect(runtimeKeys.length).toBeGreaterThan(10)
    for (const key of runtimeKeys) {
      const arabic = translations.ar[key as keyof typeof translations.ar]
      expect(arabic, key).toBeTruthy()
      expect(arabic, key).not.toBe(translations.en[key as keyof typeof translations.en])
    }
  })
})
