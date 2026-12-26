import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import type { DesktopCallResult, DesktopCallState } from '@/lib/backend/desktop-call'
import type { OperationError } from '@/lib/backend/contract'

export type DesktopResourceStatus = 'idle' | 'loading' | DesktopCallState

export interface DesktopResource<T> {
  readonly status: DesktopResourceStatus
  readonly data: T | null
  readonly error: OperationError | null
  readonly requestId: string | null
  readonly checkedAt: string | null
  readonly lastSuccessAt: string | null
  readonly lastFailureAt: string | null
  readonly refresh: () => Promise<DesktopCallResult<T> | null>
}

export type DesktopLoader<T> = (options: {
  readonly signal?: AbortSignal
}) => Promise<DesktopCallResult<T>>

export interface UseDesktopResourceOptions {
  readonly auto?: boolean
}

const EMPTY_ERROR = (message: string): OperationError => ({
  category: 'failed',
  code: 'FAILED',
  message,
  retryable: true,
})

/**
 * One shared loading lifecycle for the read-only desktop operations.
 *
 * It aborts the previous request, ignores a late response that belongs to an
 * older request, keeps the last successful data while a manual refresh runs,
 * and reports idle/loading/success/unavailable/unauthorized/invalid/failed
 * without inventing a result.
 */
export function useDesktopResource<T>(
  load: DesktopLoader<T>,
  options: UseDesktopResourceOptions = {},
): DesktopResource<T> {
  const [status, setStatus] = useState<DesktopResourceStatus>('idle')
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<OperationError | null>(null)
  const [requestId, setRequestId] = useState<string | null>(null)
  const [checkedAt, setCheckedAt] = useState<string | null>(null)
  const [lastSuccessAt, setLastSuccessAt] = useState<string | null>(null)
  const [lastFailureAt, setLastFailureAt] = useState<string | null>(null)
  const sequence = useRef(0)
  const inFlight = useRef<AbortController | null>(null)

  const refresh = useCallback(async () => {
    const requestSequence = ++sequence.current
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller
    setStatus('loading')
    setError(null)

    let next: DesktopCallResult<T>
    try {
      next = await load({ signal: controller.signal })
    } catch {
      next = {
        state: 'failed',
        result: null,
        error: EMPTY_ERROR(
          'The desktop resource failed before it could report a result.',
        ),
        requestId: null,
        checkedAt: new Date().toISOString(),
      }
    }
    if (requestSequence !== sequence.current) return next

    setStatus(next.state)
    setError(next.error)
    setRequestId(next.requestId)
    setCheckedAt(next.checkedAt)
    if (next.state === 'success') {
      setData(next.result)
      setLastSuccessAt(next.checkedAt)
    } else {
      setData(null)
      setLastFailureAt(next.checkedAt)
    }
    return next
  }, [load])

  useEffect(() => {
    if (options.auto === false) return undefined
    let cancelled = false
    queueMicrotask(() => {
      if (!cancelled) void refresh()
    })
    return () => {
      cancelled = true
      sequence.current += 1
      inFlight.current?.abort()
    }
  }, [options.auto, refresh])

  return useMemo(
    () => ({
      status,
      data,
      error,
      requestId,
      checkedAt,
      lastSuccessAt,
      lastFailureAt,
      refresh,
    }),
    [checkedAt, data, error, lastFailureAt, lastSuccessAt, refresh, requestId, status],
  )
}
