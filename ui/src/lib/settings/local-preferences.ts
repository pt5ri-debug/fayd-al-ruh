const PREFIX = 'fayd.ui.'

export const LOCALE_PREFERENCE = 'locale'
export const THEME_PREFERENCE = 'theme'
export const WORKSPACE_PREFERENCE = 'workspace'

export function readPreference(key: string, fallback: string): string {
  try {
    return window.localStorage.getItem(`${PREFIX}${key}`) ?? fallback
  } catch {
    return fallback
  }
}

export function writePreference(key: string, value: string): void {
  try {
    window.localStorage.setItem(`${PREFIX}${key}`, value)
  } catch {
    // A UI preference is not worth failing a screen for. The Python settings
    // bridge is not connected yet, so this is the only persistence available.
  }
}
