import type { ReactNode } from 'react'

import { SectionHeading } from '@/components/layout/page-header'
import { cn } from '@/lib/utils'

export interface WorkspaceSectionProps {
  title: string
  description?: string
  action?: ReactNode
  children: ReactNode
  className?: string
}

/**
 * The one section scaffold every workspace uses.
 *
 * It pairs an accessible landmark (`section` + `aria-label`) with the shared
 * `SectionHeading`, so space, heading level, and description styling cannot
 * drift between the seven workspaces.
 */
export function WorkspaceSection({
  title,
  description,
  action,
  children,
  className,
}: WorkspaceSectionProps) {
  return (
    <section aria-label={title} data-slot="workspace-section" className={cn('space-y-4', className)}>
      <SectionHeading title={title} description={description} action={action} />
      {children}
    </section>
  )
}
