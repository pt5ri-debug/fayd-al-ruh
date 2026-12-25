import { useId, type ReactNode } from 'react'

export function hasFieldFeedback(value: ReactNode): boolean {
  return value !== undefined && value !== null && value !== false && value !== ''
}

export interface FieldFeedbackIds {
  hintId?: string
  errorId?: string
  hasError: boolean
}

export function useFieldFeedback(
  id: string | undefined,
  hint: ReactNode,
  error: ReactNode,
): FieldFeedbackIds {
  const generated = useId()
  const base = id ?? generated
  return {
    hintId: hasFieldFeedback(hint) ? `${base}-hint` : undefined,
    errorId: hasFieldFeedback(error) ? `${base}-error` : undefined,
    hasError: hasFieldFeedback(error),
  }
}

export function mergeDescribedBy(...values: Array<string | undefined>): string | undefined {
  const ids = values.flatMap((value) => value?.split(/\s+/).filter(Boolean) ?? [])
  return ids.length ? [...new Set(ids)].join(' ') : undefined
}
