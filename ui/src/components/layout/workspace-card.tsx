import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { Badge, type BadgeProps } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { cn } from '@/lib/utils'

export interface WorkspaceCardProps {
  icon: LucideIcon
  title: string
  description?: string
  badge?: string
  badgeVariant?: BadgeProps['variant']
  children?: ReactNode
  footer?: ReactNode
  className?: string
}

export function WorkspaceCard({
  icon: Icon,
  title,
  description,
  badge,
  badgeVariant = 'outline',
  children,
  footer,
  className,
}: WorkspaceCardProps) {
  return (
    <Card data-slot="workspace-card" className={cn('flex h-full min-w-0 flex-col bg-card/85', className)}>
      <CardHeader className="gap-3">
        <div className="flex items-start justify-between gap-3">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-primary/15 bg-primary/10 text-primary">
            <Icon className="size-4" aria-hidden="true" />
          </span>
          {badge ? (
            <Badge variant={badgeVariant} className="mt-0.5 shrink-0">
              {badge}
            </Badge>
          ) : null}
        </div>
        <div className="space-y-1.5">
          <CardTitle>{title}</CardTitle>
          {description ? <CardDescription>{description}</CardDescription> : null}
        </div>
      </CardHeader>
      {children ? <CardContent className="flex-1">{children}</CardContent> : null}
      {footer ? <CardFooter className="border-t pt-4">{footer}</CardFooter> : null}
    </Card>
  )
}
