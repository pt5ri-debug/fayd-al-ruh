import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'

import {
  checkHealth,
  type HealthCheckResult,
  type HealthCheckState,
  type HealthResult,
} from '@/lib/backend/health'
import type { OperationError } from '@/lib/backend/contract'

export type HealthStatus = 'idle' | 'checking' | HealthCheckState

export interface HealthSnapshot {
  readonly status: HealthStatus
  readonly result: HealthResult | null
  readonly error: OperationError | null
  readonly requestId: string | null
  readonly checkedAt: string | null
  readonly lastSuccessAt: string | null
  readonly lastFailureAt: string | null
}

export interface BackendHealthContextValue {
  readonly snapshot: HealthSnapshot
  readonly refresh: () => Promise<HealthCheckResult>
}

const IDLE_SNAPSHOT: HealthSnapshot = {
  status: 'idle',
  result: null,
  error: null,
  requestId: null,
  checkedAt: null,
  lastSuccessAt: null,
  lastFailureAt: null,
}

const IDLE_RESULT: HealthCheckResult = {
  state: 'unavailable',
  result: null,
  error: null,
  requestId: null,
  checkedAt: '',
}

const BackendHealthContext = createContext<BackendHealthContextValue>({
  snapshot: IDLE_SNAPSHOT,
  refresh: async () => IDLE_RESULT,
})

export interface BackendHealthProviderProps {
  children: ReactNode
  /** Test seam; the shipped value is the one real health adapter. */
  check?: typeof checkHealth
  autoCheck?: boolean
}

/**
 * One shared health snapshot for the whole application.
 *
 * It checks once on mount and on an explicit retry. There is deliberately no
 * interval polling: a health check is a user-visible probe, not a heartbeat
 * that hammers the local service. A new check aborts the previous one and its
 * sequence number prevents a late response from overwriting a newer result.
 */
export function BackendHealthProvider({
  children,
  check = checkHealth,
  autoCheck = true,
}: BackendHealthProviderProps) {
  const [snapshot, setSnapshot] = useState<HealthSnapshot>(IDLE_SNAPSHOT)
  const sequence = useRef(0)
  const inFlight = useRef<AbortController | null>(null)

  const refresh = useCallback(async () => {
    const requestSequence = ++sequence.current
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller
    setSnapshot((previous) => ({
      ...previous,
      status: 'checking',
      result: null,
      error: null,
    }))

    let next: HealthCheckResult
    try {
      next = await check({ signal: controller.signal })
    } catch {
      next = {
        state: 'failed',
        result: null,
        error: {
          category: 'failed',
          code: 'FAILED',
          message: 'The health adapter itself failed before it could report a result.',
          retryable: true,
        },
        requestId: null,
        checkedAt: new Date().toISOString(),
      }
    }
    if (requestSequence !== sequence.current) return next
    setSnapshot((previous) => ({
      status: next.state,
      result: next.result,
      error: next.error,
      requestId: next.requestId,
      checkedAt: next.checkedAt,
      lastSuccessAt:
        next.state === 'connected' ? next.checkedAt : previous.lastSuccessAt,
      lastFailureAt:
        next.state === 'connected' ? previous.lastFailureAt : next.checkedAt,
    }))
    return next
  }, [check])

  useEffect(() => {
    if (!autoCheck) return undefined
    let cancelled = false
    // Defer out of the effect body: the check owns an external request and its
    // first state update belongs to that request, not to the render commit.
    queueMicrotask(() => {
      if (!cancelled) void refresh()
    })
    return () => {
      cancelled = true
      sequence.current += 1
      inFlight.current?.abort()
    }
  }, [autoCheck, refresh])

  const value = useMemo<BackendHealthContextValue>(
    () => ({ snapshot, refresh }),
    [refresh, snapshot],
  )

  return (
    <BackendHealthContext.Provider value={value}>
      {children}
    </BackendHealthContext.Provider>
  )
}

export function useBackendHealth(): BackendHealthContextValue {
  return useContext(BackendHealthContext)
}
