import { Filter } from 'lucide-react'

import { SegmentedControl, type SegmentOption } from '@/components/ui/segmented-control'
import { cn } from '@/lib/utils'

export interface FilterBarProps<T extends string> {
  label: string
  value: T
  options: readonly SegmentOption<T>[]
  onValueChange: (value: T) => void
  summary?: string
  className?: string
}

export function FilterBar<T extends string>({
  label,
  value,
  options,
  onValueChange,
  summary,
  className,
}: FilterBarProps<T>) {
  return (
    <div
      data-slot="filter-bar"
      className={cn(
        'flex flex-col gap-3 rounded-xl border bg-surface-1/70 p-3 sm:flex-row sm:items-center sm:justify-between',
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-2">
        <Filter className="size-4 shrink-0 text-primary" aria-hidden="true" />
        <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
          {label}
        </span>
      </div>
      <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 sm:justify-end">
        <SegmentedControl label={label} value={value} options={options} onValueChange={onValueChange} />
        {summary ? (
          <p aria-live="polite" className="text-xs tabular-nums text-muted-foreground">
            {summary}
          </p>
        ) : null}
      </div>
    </div>
  )
}
