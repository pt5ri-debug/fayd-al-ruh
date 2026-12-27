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
import { useState } from 'react'

import { FilterBar } from '@/components/layout/filter-bar'
import { PageHeader } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { ReadModelBadge, ReadModelCard } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { UnavailableState } from '@/components/ui/states'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import { loadStudioStatus, type StudioState } from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

type StudioCategory = 'develop' | 'create' | 'knowledge' | 'operate'
type StudioFilter = 'all' | StudioCategory

const STUDIOS: readonly {
  key: string
  icon: LucideIcon
  title: TranslationKey
  description: TranslationKey
  badge: TranslationKey
  category: StudioCategory
}[] = [
  { key: 'code', icon: Code2, title: 'studios.code.title', description: 'studios.code.description', badge: 'studios.code.badge', category: 'develop' },
  { key: 'presentation', icon: Presentation, title: 'studios.presentation.title', description: 'studios.presentation.description', badge: 'studios.presentation.badge', category: 'create' },
  { key: 'docs', icon: BookOpen, title: 'studios.docs.title', description: 'studios.docs.description', badge: 'studios.docs.badge', category: 'create' },
  { key: 'knowledge', icon: Database, title: 'studios.knowledge.title', description: 'studios.knowledge.description', badge: 'studios.knowledge.badge', category: 'knowledge' },
  { key: 'training', icon: GraduationCap, title: 'studios.training.title', description: 'studios.training.description', badge: 'studios.training.badge', category: 'knowledge' },
  { key: 'scene', icon: Clapperboard, title: 'studios.scene.title', description: 'studios.scene.description', badge: 'studios.scene.badge', category: 'create' },
  { key: 'romance', icon: HeartHandshake, title: 'studios.romance.title', description: 'studios.romance.description', badge: 'studios.romance.badge', category: 'operate' },
  { key: 'workplace', icon: BriefcaseBusiness, title: 'studios.workplace.title', description: 'studios.workplace.description', badge: 'studios.workplace.badge', category: 'operate' },
]

const STUDIO_STATE_KEYS: Readonly<Record<StudioState, TranslationKey>> = {
  available: 'readmodel.studio.available',
  missing_packages: 'readmodel.studio.missingPackages',
  needs_system: 'readmodel.studio.needsSystem',
  unavailable: 'readmodel.studio.unavailable',
  gated: 'readmodel.studio.gated',
  empty: 'readmodel.studio.empty',
}

const STUDIO_STATE_TONES: Readonly<Record<StudioState, 'success' | 'warning' | 'outline'>> = {
  available: 'success',
  missing_packages: 'warning',
  needs_system: 'warning',
  unavailable: 'outline',
  gated: 'outline',
  empty: 'outline',
}

function countCategory(category: StudioCategory): number {
  return STUDIOS.filter((studio) => studio.category === category).length
}

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'studios.unavailable.noIpc',
  'studios.unavailable.noFiles',
  'studios.unavailable.noModel',
]

export function StudiosWorkspace() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadStudioStatus)
  const states = new Map(resource.data?.studios.map((studio) => [studio.key, studio.state]) ?? [])
  const [filter, setFilter] = useState<StudioFilter>('all')
  const visibleStudios = STUDIOS.filter((studio) => filter === 'all' || studio.category === filter)

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('studios.eyebrow')}
        title={t('studios.title')}
        description={t('studios.description')}
        actions={<Badge variant="info">{t('studios.pythonWorkflowsBadge')}</Badge>}
      />

      <ReadModelCard
        title={t('studios.readmodel.title')}
        description={t('studios.readmodel.description')}
        status={resource.status}
        checkedAt={resource.checkedAt}
        lastSuccessAt={resource.lastSuccessAt}
        error={resource.error}
        hasData={resource.data !== null}
        onRefresh={() => void resource.refresh()}
      >
        {resource.data ? (
          <div className="space-y-2">
            <p className="text-sm text-muted-foreground">
              {formatMessage(t('studios.readmodel.summary'), {
                available: resource.data.studios.filter((studio) => studio.state === 'available').length,
                total: resource.data.studios.length,
                gated: resource.data.studios.filter((studio) => studio.state === 'gated').length,
              })}
            </p>
            <div className="flex flex-wrap gap-2">
              {(['available', 'missing_packages', 'needs_system', 'unavailable', 'gated'] as const).map((state) => (
                <ReadModelBadge
                  key={state}
                  label={`${t(STUDIO_STATE_KEYS[state])}: ${resource.data!.studios.filter((studio) => studio.state === state).length}`}
                  tone={STUDIO_STATE_TONES[state]}
                />
              ))}
            </div>
          </div>
        ) : null}
      </ReadModelCard>

      <UnavailableState
        title={t('studios.unavailable.title')}
        description={t('studios.unavailable.description')}
        details={UNAVAILABLE_DETAILS.map((key) => t(key))}
      />

      <FilterBar
        label={t('studios.filter.label')}
        value={filter}
        onValueChange={setFilter}
        summary={t('filter.showing', { count: visibleStudios.length, total: STUDIOS.length })}
        options={[
          { value: 'all', label: t('filter.all'), count: STUDIOS.length },
          { value: 'develop', label: t('studios.filter.develop'), count: countCategory('develop') },
          { value: 'create', label: t('studios.filter.create'), count: countCategory('create') },
          { value: 'knowledge', label: t('studios.filter.knowledge'), count: countCategory('knowledge') },
          { value: 'operate', label: t('studios.filter.operate'), count: countCategory('operate') },
        ]}
      />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {visibleStudios.map((studio) => (
          <WorkspaceCard
            key={studio.key}
            icon={studio.icon}
            title={t(studio.title)}
            description={t(studio.description)}
            badge={t(studio.badge)}
            badgeVariant="outline"
            footer={
              states.get(studio.key) ? (
                <ReadModelBadge
                  label={t(STUDIO_STATE_KEYS[states.get(studio.key)!])}
                  tone={STUDIO_STATE_TONES[states.get(studio.key)!]}
                />
              ) : (
                <span className="text-xs text-muted-foreground">{t('readmodel.notRead')}</span>
              )
            }
          />
        ))}
      </div>
    </div>
  )
}
