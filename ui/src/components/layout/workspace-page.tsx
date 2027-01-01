import type { ReactNode } from 'react'

import { PageHeader } from '@/components/layout/page-header'
import { cn } from '@/lib/utils'

export interface WorkspacePageProps {
  /** The stable workspace id used by the shell, the hash route, and DOM tests. */
  id: string
  eyebrow?: string
  title: string
  description?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
}

/**
 * The one page scaffold every workspace uses.
 *
 * It owns the workspace root marker, the page header, and the vertical rhythm,
 * so a workspace cannot drift to a different root spacing or lose its
 * `data-workspace` hook when a new section is added.
 */
export function WorkspacePage({
  id,
  eyebrow,
  title,
  description,
  actions,
  children,
  className,
}: WorkspacePageProps) {
  return (
    <div
      id={id}
      data-workspace={id}
      data-slot="workspace-page"
      className={cn('space-y-8', className)}
    >
      <PageHeader
        eyebrow={eyebrow}
        title={title}
        description={description}
        actions={actions}
      />
      {children}
    </div>
  )
}
