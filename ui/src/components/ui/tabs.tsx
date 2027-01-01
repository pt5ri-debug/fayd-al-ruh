import { createContext, useContext, useId, useMemo, type KeyboardEvent, type ReactNode } from 'react'

import { cn } from '@/lib/utils'

interface TabsContextValue {
  value: string
  baseId: string
  onValueChange: (value: string) => void
}

const TabsContext = createContext<TabsContextValue | null>(null)

function useTabs(component: string): TabsContextValue {
  const context = useContext(TabsContext)
  if (!context) throw new Error(`<${component}> must be rendered inside <Tabs>.`)
  return context
}

function tabElements(trigger: HTMLElement): HTMLElement[] {
  const list = trigger.closest('[role="tablist"]')
  if (!list) return []
  return Array.from(list.querySelectorAll<HTMLElement>('[role="tab"]'))
}

export interface TabsProps {
  value: string
  onValueChange: (value: string) => void
  /** The `<TabsTrigger>` elements, in order. */
  list: ReactNode
  children: ReactNode
  className?: string
  /** Accessible name of the tab list. */
  label: string
}

/**
 * A small, accessible tab set.
 *
 * Roles and keyboard behaviour follow the WAI-ARIA tabs pattern: one tab is in
 * the tab order, the arrow keys move and activate, Home/End jump to the ends.
 * The order is read from the rendered tab list itself, so a tab that appears
 * later needs no registration. It is local UI state only — a tab never triggers
 * a backend call by itself.
 */
export function Tabs({ value, onValueChange, list, children, className, label }: TabsProps) {
  const baseId = useId()
  const context = useMemo<TabsContextValue>(
    () => ({ value, baseId, onValueChange }),
    [baseId, onValueChange, value],
  )

  return (
    <TabsContext.Provider value={context}>
      <div className={cn('space-y-6', className)} data-tabs={baseId} data-slot="tabs">
        <div
          role="tablist"
          aria-label={label}
          className="flex flex-wrap gap-1 rounded-xl border bg-surface-1/70 p-1"
        >
          {list}
        </div>
        {children}
      </div>
    </TabsContext.Provider>
  )
}

export interface TabsTriggerProps {
  value: string
  children: ReactNode
  icon?: ReactNode
}

export function TabsTrigger({ value, children, icon }: TabsTriggerProps) {
  const tabs = useTabs('TabsTrigger')
  const selected = tabs.value === value

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    const tabsInOrder = tabElements(event.currentTarget)
    const index = tabsInOrder.indexOf(event.currentTarget)
    if (index === -1 || tabsInOrder.length === 0) return

    let nextIndex: number | null = null
    if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabsInOrder.length
    else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabsInOrder.length) % tabsInOrder.length
    else if (event.key === 'Home') nextIndex = 0
    else if (event.key === 'End') nextIndex = tabsInOrder.length - 1
    if (nextIndex === null) return

    event.preventDefault()
    const next = tabsInOrder[nextIndex]
    next.focus()
    const nextValue = next.dataset.tabValue
    if (nextValue && nextValue !== tabs.value) tabs.onValueChange(nextValue)
  }

  return (
    <button
      type="button"
      role="tab"
      data-slot="tab-trigger"
      id={`${tabs.baseId}-tab-${value}`}
      data-tab-value={value}
      aria-selected={selected}
      aria-controls={`${tabs.baseId}-panel-${value}`}
      tabIndex={selected ? 0 : -1}
      onClick={() => tabs.onValueChange(value)}
      onKeyDown={handleKeyDown}
      className={cn(
        'inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        selected
          ? 'bg-primary text-primary-foreground shadow-sm'
          : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
      )}
    >
      {icon}
      {children}
    </button>
  )
}

export interface TabsContentProps {
  value: string
  children: ReactNode
  className?: string
}

export function TabsContent({ value, children, className }: TabsContentProps) {
  const tabs = useTabs('TabsContent')
  if (tabs.value !== value) return null
  return (
    <div
      role="tabpanel"
      data-slot="tab-panel"
      id={`${tabs.baseId}-panel-${value}`}
      aria-labelledby={`${tabs.baseId}-tab-${value}`}
      tabIndex={0}
      className={cn('focus-visible:outline-none', className)}
    >
      {children}
    </div>
  )
}
