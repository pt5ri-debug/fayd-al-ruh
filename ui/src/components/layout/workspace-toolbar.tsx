import { ArrowDownAZ, ArrowUpAZ, Search, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { SortDirection } from '@/lib/collection'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage } from '@/lib/i18n/translations'
import { cn } from '@/lib/utils'

export interface SortOption<T extends string> {
  value: T
  label: string
}

export interface WorkspaceToolbarProps<T extends string> {
  /** Accessible name of the search field. */
  searchLabel: string
  searchPlaceholder: string
  query: string
  onQueryChange: (query: string) => void
  /** Accessible name of the sort selector. */
  sortLabel: string
  sortValue: T
  sortOptions: readonly SortOption<T>[]
  onSortChange: (value: T) => void
  direction: SortDirection
  onDirectionChange: (direction: SortDirection) => void
  count: number
  total: number
  className?: string
}

/**
 * The one search + sort bar a workspace list uses.
 *
 * It filters and orders rows the workspace already holds — no backend call — and
 * always states how many of the total rows are shown, so a narrowed list is
 * never mistaken for a shorter source.
 */
export function WorkspaceToolbar<T extends string>({
  searchLabel,
  searchPlaceholder,
  query,
  onQueryChange,
  sortLabel,
  sortValue,
  sortOptions,
  onSortChange,
  direction,
  onDirectionChange,
  count,
  total,
  className,
}: WorkspaceToolbarProps<T>) {
  const { t } = useI18n()
  const id = `workspace-search-${sortLabel.replace(/\s+/g, '-').toLowerCase()}`
  const hasQuery = query.trim().length > 0

  return (
    <div
      className={cn(
        'flex flex-col gap-3 rounded-xl border bg-surface-1/70 p-3 lg:flex-row lg:items-end lg:justify-between',
        className,
      )}
    >
      <div className="grid min-w-0 flex-1 gap-1.5" role="search">
        <label htmlFor={id} className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
          {searchLabel}
        </label>
        <div className="relative">
          <Search
            className="pointer-events-none absolute inset-y-0 start-3 my-auto size-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            id={id}
            type="search"
            value={query}
            placeholder={searchPlaceholder}
            onChange={(event) => onQueryChange(event.target.value)}
            className="ps-9 pe-9"
          />
          {hasQuery ? (
            <button
              type="button"
              aria-label={t('toolbar.clear')}
              onClick={() => onQueryChange('')}
              className="absolute inset-y-0 end-2 my-auto grid size-6 place-items-center rounded-sm text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          ) : null}
        </div>
      </div>

      <div className="flex flex-wrap items-end gap-2">
        <div className="grid gap-1.5">
          <label
            htmlFor={`${id}-sort`}
            className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground"
          >
            {sortLabel}
          </label>
          <select
            id={`${id}-sort`}
            value={sortValue}
            onChange={(event) => onSortChange(event.target.value as T)}
            className="h-10 rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          >
            {sortOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-10"
          aria-pressed={direction === 'desc'}
          aria-label={
            direction === 'asc' ? t('toolbar.direction.ascending') : t('toolbar.direction.descending')
          }
          onClick={() => onDirectionChange(direction === 'asc' ? 'desc' : 'asc')}
        >
          {direction === 'asc' ? (
            <ArrowDownAZ className="size-4" aria-hidden="true" />
          ) : (
            <ArrowUpAZ className="size-4" aria-hidden="true" />
          )}
          <span className="ms-2 hidden sm:inline">
            {direction === 'asc' ? t('toolbar.direction.ascending') : t('toolbar.direction.descending')}
          </span>
        </Button>

        <p aria-live="polite" className="ms-auto self-center text-xs tabular-nums text-muted-foreground">
          {formatMessage(t('filter.showing'), { count, total })}
        </p>
      </div>
    </div>
  )
}
