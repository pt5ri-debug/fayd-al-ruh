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
 * The honest backend status: the fixed read-only routes are connected; every
 * owner-scoped operation is still gated.
 */
export const UI_BACKEND_STATUS: BackendStatus = {
  state: 'connected',
  labelKey: 'backend.state.connected',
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
