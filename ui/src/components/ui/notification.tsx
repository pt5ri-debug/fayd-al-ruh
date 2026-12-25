import { CheckCircle2, Info, TriangleAlert, X } from 'lucide-react'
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

import { useI18n } from '@/lib/i18n/i18n-provider'
import { cn } from '@/lib/utils'

export type NotificationTone = 'info' | 'success' | 'warning' | 'error'

export interface NotificationInput {
  title: string
  description?: string
  tone?: NotificationTone
}

interface NotificationItem extends NotificationInput {
  id: number
}

interface NotificationsContextValue {
  notify: (notification: NotificationInput) => number
}

const NotificationsContext = createContext<NotificationsContextValue | null>(null)

const toneClasses: Record<NotificationTone, string> = {
  info: 'border-info/30 bg-info/5 text-foreground',
  success: 'border-success/30 bg-success/5 text-foreground',
  warning: 'border-warning/30 bg-warning/5 text-foreground',
  error: 'border-destructive/30 bg-destructive/5 text-foreground',
}

function NotificationIcon({ tone }: { tone: NotificationTone }) {
  if (tone === 'success') return <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
  if (tone === 'warning') return <TriangleAlert className="size-5 text-warning" aria-hidden="true" />
  if (tone === 'error') return <TriangleAlert className="size-5 text-destructive" aria-hidden="true" />
  return <Info className="size-5 text-info" aria-hidden="true" />
}

function NotificationCard({
  item,
  onDismiss,
}: {
  item: NotificationItem
  onDismiss: (id: number) => void
}) {
  const { t } = useI18n()

  useEffect(() => {
    const timer = window.setTimeout(() => onDismiss(item.id), 5000)
    return () => window.clearTimeout(timer)
  }, [item.id, onDismiss])

  const tone = item.tone ?? 'info'

  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={cn('fayd-notification flex w-full max-w-sm items-start gap-3 rounded-xl border p-4 shadow-lg backdrop-blur', toneClasses[tone])}
    >
      <NotificationIcon tone={tone} />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="text-sm font-medium">{item.title}</p>
        {item.description ? <p className="text-sm leading-5 text-muted-foreground">{item.description}</p> : null}
      </div>
      <button
        type="button"
        className="rounded-sm p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-label={t('common.dismiss')}
        onClick={() => onDismiss(item.id)}
      >
        <X className="size-4" aria-hidden="true" />
      </button>
    </div>
  )
}

export function NotificationsProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n()
  const [items, setItems] = useState<NotificationItem[]>([])
  const nextId = useRef(1)

  const dismiss = useCallback((id: number) => {
    setItems((current) => current.filter((item) => item.id !== id))
  }, [])

  const notify = useCallback((notification: NotificationInput) => {
    const id = nextId.current
    nextId.current += 1
    setItems((current) => [...current.slice(-3), { ...notification, id }])
    return id
  }, [])

  const value = useMemo<NotificationsContextValue>(() => ({ notify }), [notify])

  return (
    <NotificationsContext.Provider value={value}>
      {children}
      <div
        className="pointer-events-none fixed bottom-4 end-4 z-[60] flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2"
        aria-label={t('a11y.notifications')}
        aria-live="polite"
      >
        {items.map((item) => (
          <div key={item.id} className="pointer-events-auto">
            <NotificationCard item={item} onDismiss={dismiss} />
          </div>
        ))}
      </div>
    </NotificationsContext.Provider>
  )
}

export function useNotifications(): NotificationsContextValue {
  const context = useContext(NotificationsContext)
  if (context === null) {
    throw new Error('useNotifications must be used inside NotificationsProvider')
  }
  return context
}
