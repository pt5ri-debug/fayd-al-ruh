import type { TranslationKey } from '@/lib/i18n/translations'

export type BackendState = 'not-connected' | 'connected' | 'unavailable'

export interface BackendStatus {
  state: BackendState
  labelKey: TranslationKey
  descriptionKey: TranslationKey
  blockerKeys: readonly TranslationKey[]
  nextStepKey: TranslationKey
}

/**
 * The only backend status the foundation may report today.
 *
 * The Python local API exists, but the desktop bridge does not. Keeping this
 * value explicit prevents a screen from inventing a connected state or a fake
 * operational count.
 */
export const UI_BACKEND_STATUS: BackendStatus = {
  state: 'not-connected',
  labelKey: 'backend.state.notConnected',
  descriptionKey: 'home.status.backend.description',
  blockerKeys: [
    'backend.reason.noIpc',
    'backend.reason.noCors',
    'backend.reason.tokenBoundary',
    'backend.reason.noApprovedAuth',
  ],
  nextStepKey: 'backend.dialog.nextStep',
}

export function backendStatus(): BackendStatus {
  return UI_BACKEND_STATUS
}

export function isTauriRuntime(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window
}
