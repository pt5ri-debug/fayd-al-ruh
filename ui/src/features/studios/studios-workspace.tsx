import {
  BookOpen,
  BriefcaseBusiness,
  Clapperboard,
  Code2,
  Database,
  GraduationCap,
  HeartHandshake,
  Presentation,
  type LucideIcon,
} from 'lucide-react'

import { PageHeader } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { Badge } from '@/components/ui/badge'
import { UnavailableState } from '@/components/ui/states'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

const STUDIOS: readonly {
  key: string
  icon: LucideIcon
  title: TranslationKey
  description: TranslationKey
  badge: TranslationKey
}[] = [
  { key: 'code', icon: Code2, title: 'studios.code.title', description: 'studios.code.description', badge: 'studios.code.badge' },
  { key: 'presentation', icon: Presentation, title: 'studios.presentation.title', description: 'studios.presentation.description', badge: 'studios.presentation.badge' },
  { key: 'docs', icon: BookOpen, title: 'studios.docs.title', description: 'studios.docs.description', badge: 'studios.docs.badge' },
  { key: 'knowledge', icon: Database, title: 'studios.knowledge.title', description: 'studios.knowledge.description', badge: 'studios.knowledge.badge' },
  { key: 'training', icon: GraduationCap, title: 'studios.training.title', description: 'studios.training.description', badge: 'studios.training.badge' },
  { key: 'scene', icon: Clapperboard, title: 'studios.scene.title', description: 'studios.scene.description', badge: 'studios.scene.badge' },
  { key: 'romance', icon: HeartHandshake, title: 'studios.romance.title', description: 'studios.romance.description', badge: 'studios.romance.badge' },
  { key: 'workplace', icon: BriefcaseBusiness, title: 'studios.workplace.title', description: 'studios.workplace.description', badge: 'studios.workplace.badge' },
]

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'studios.unavailable.noIpc',
  'studios.unavailable.noFiles',
  'studios.unavailable.noModel',
]

export function StudiosWorkspace() {
  const { t } = useI18n()

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('studios.eyebrow')}
        title={t('studios.title')}
        description={t('studios.description')}
        actions={<Badge variant="info">{t('studios.pythonWorkflowsBadge')}</Badge>}
      />

      <UnavailableState
        title={t('studios.unavailable.title')}
        description={t('studios.unavailable.description')}
        details={UNAVAILABLE_DETAILS.map((key) => t(key))}
      />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {STUDIOS.map((studio) => (
          <WorkspaceCard
            key={studio.key}
            icon={studio.icon}
            title={t(studio.title)}
            description={t(studio.description)}
            badge={t(studio.badge)}
            badgeVariant="outline"
          />
        ))}
      </div>
    </div>
  )
}
