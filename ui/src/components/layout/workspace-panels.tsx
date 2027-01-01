import { ShieldCheck, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export type PanelTone = 'neutral' | 'primary' | 'warning' | 'success' | 'info'

const PANEL_TONES: Readonly<Record<PanelTone, string>> = {
  neutral: 'border-border/70 bg-surface-1/60',
  primary: 'border-primary/20 bg-primary/5',
  warning: 'border-warning/40 bg-warning/5',
  success: 'border-success/30 bg-success/5',
  info: 'border-info/25 bg-info/5',
}

const ICON_TONES: Readonly<Record<PanelTone, string>> = {
  neutral: 'text-muted-foreground',
  primary: 'text-primary',
  warning: 'text-warning',
  success: 'text-success',
  info: 'text-info',
}

export interface InsetPanelProps {
  children: ReactNode
  tone?: PanelTone
  icon?: LucideIcon
  title?: string
  className?: string
}

/**
 * A muted inset surface inside a card or a section.
 *
 * Every workspace used to reproduce this box by hand (`rounded-lg border
 * bg-muted/20 p-3` and variations), which is how five different paddings and
 * three borders reached the same screen. This is the one implementation.
 */
export function InsetPanel({
  children,
  tone = 'neutral',
  icon: Icon,
  title,
  className,
}: InsetPanelProps) {
  const hasHeader = Boolean(Icon || title)
  return (
    <div
      data-slot="inset-panel"
      className={cn('rounded-xl border p-4 text-sm leading-6', PANEL_TONES[tone], className)}
    >
      {hasHeader ? (
        <div className="flex items-start gap-3">
          {Icon ? (
            <Icon className={cn('mt-0.5 size-4 shrink-0', ICON_TONES[tone])} aria-hidden="true" />
          ) : null}
          {title ? <p className="font-medium">{title}</p> : null}
        </div>
      ) : null}
      <div className={cn(hasHeader && 'mt-2')}>{children}</div>
    </div>
  )
}

export interface CardGridProps {
  children: ReactNode
  columns?: 2 | 3 | 4
  className?: string
}

const CARD_COLUMNS: Readonly<Record<2 | 3 | 4, string>> = {
  2: 'grid gap-4 md:grid-cols-2',
  3: 'grid gap-4 md:grid-cols-2 xl:grid-cols-3',
  4: 'grid gap-4 sm:grid-cols-2 xl:grid-cols-4',
}

/** The one responsive grid for workspace cards and tiles. */
export function CardGrid({ children, columns = 3, className }: CardGridProps) {
  return (
    <div data-slot="card-grid" className={cn(CARD_COLUMNS[columns], className)}>
      {children}
    </div>
  )
}

export interface StatGridProps {
  children: ReactNode
  columns?: 2 | 3 | 4
  className?: string
}

const STAT_COLUMNS: Readonly<Record<2 | 3 | 4, string>> = {
  2: 'grid gap-4 sm:grid-cols-2',
  3: 'grid gap-4 md:grid-cols-3',
  4: 'grid gap-4 sm:grid-cols-2 xl:grid-cols-4',
}

export function StatGrid({ children, columns = 4, className }: StatGridProps) {
  return (
    <div data-slot="stat-grid" className={cn(STAT_COLUMNS[columns], className)}>
      {children}
    </div>
  )
}

export interface StatTileProps {
  label: string
  value: ReactNode
  hint?: ReactNode
  mono?: boolean
  className?: string
}

/** One measured figure: a label, the value, and an honest hint beneath it. */
export function StatTile({ label, value, hint, mono = true, className }: StatTileProps) {
  return (
    <div
      data-slot="stat-tile"
      className={cn('rounded-xl border border-border/70 bg-surface-1/60 p-4 text-sm', className)}
    >
      <p className="text-muted-foreground">{label}</p>
      <p className={cn('mt-1 text-lg', mono ? 'fayd-kpi-value font-mono' : 'font-semibold')}>
        {value}
      </p>
      {hint ? <p className="text-xs leading-5 text-muted-foreground">{hint}</p> : null}
    </div>
  )
}

export interface BoundaryListProps {
  items: readonly string[]
  icon?: LucideIcon
  columns?: 'one' | 'two'
  className?: string
}

/**
 * A policy or isolation list.
 *
 * The same border/background/icon treatment is used whether the list states a
 * navigation boundary, a memory-isolation rule, or a character boundary.
 */
export function BoundaryList({
  items,
  icon: Icon = ShieldCheck,
  columns = 'two',
  className,
}: BoundaryListProps) {
  return (
    <ul
      data-slot="boundary-list"
      className={cn('grid gap-3', columns === 'two' && 'md:grid-cols-2', className)}
    >
      {items.map((item) => (
        <li
          key={item}
          className="flex gap-2 rounded-xl border border-border/70 bg-surface-1/60 p-3 text-sm leading-6"
        >
          <Icon className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
          <span className="text-muted-foreground">{item}</span>
        </li>
      ))}
    </ul>
  )
}

export interface NumberedStep {
  key: string
  title: string
  description: string
}

export interface NumberedStepsProps {
  steps: readonly NumberedStep[]
  className?: string
}

/** An ordered loop (capture → review → measure → consolidate) as one list. */
export function NumberedSteps({ steps, className }: NumberedStepsProps) {
  return (
    <ol
      data-slot="numbered-steps"
      className={cn('grid gap-4 md:grid-cols-2 xl:grid-cols-4', className)}
    >
      {steps.map((step, index) => (
        <li
          key={step.key}
          className="rounded-xl border border-border/70 bg-surface-1/60 p-5"
        >
          <div className="flex items-center gap-3">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full border border-primary/20 bg-primary/10 font-mono text-xs font-semibold text-primary">
              {String(index + 1).padStart(2, '0')}
            </span>
            <h3 className="text-sm font-semibold">{step.title}</h3>
          </div>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">{step.description}</p>
        </li>
      ))}
    </ol>
  )
}

export interface SelectableTileProps {
  title: string
  subtitle?: string
  meta?: string
  selected: boolean
  onSelect: () => void
  className?: string
}

/** A selectable card used by the curriculum and any future catalog list. */
export function SelectableTile({
  title,
  subtitle,
  meta,
  selected,
  onSelect,
  className,
}: SelectableTileProps) {
  return (
    <button
      type="button"
      data-slot="selectable-tile"
      aria-pressed={selected}
      onClick={onSelect}
      className={cn(
        'rounded-xl border p-4 text-start transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
        selected
          ? 'border-primary/50 bg-primary/10'
          : 'border-border bg-card hover:bg-accent/50',
        className,
      )}
    >
      <span className="block text-sm font-medium">{title}</span>
      {subtitle ? (
        <span className="mt-1 block text-xs text-muted-foreground">{subtitle}</span>
      ) : null}
      {meta ? (
        <span className="mt-2 block font-mono text-xs text-muted-foreground">{meta}</span>
      ) : null}
    </button>
  )
}
