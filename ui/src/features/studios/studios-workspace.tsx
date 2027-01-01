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
import { useMemo, useState } from 'react'

import { FilterBar } from '@/components/layout/filter-bar'
import { WorkspaceToolbar } from '@/components/layout/workspace-toolbar'
import { WorkspacePage } from '@/components/layout/workspace-page'
import { CardGrid, InsetPanel } from '@/components/layout/workspace-panels'
import { WorkspaceSection } from '@/components/layout/workspace-section'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { ReadModelBadge, ReadModelCard } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState, UnavailableState } from '@/components/ui/states'
import { filterByQuery, sortItems, type SortDirection } from '@/lib/collection'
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

type StudioSort = 'name' | 'category'

function countCategory(category: StudioCategory): number {
  return STUDIOS.filter((studio) => studio.category === category).length
}

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'studios.unavailable.noIpc',
  'studios.unavailable.noFiles',
  'studios.unavailable.noModel',
]

export function StudiosWorkspace() {
  const { t, locale } = useI18n()
  const resource = useDesktopResource(loadStudioStatus)
  const states = new Map(resource.data?.studios.map((studio) => [studio.key, studio.state]) ?? [])
  const [filter, setFilter] = useState<StudioFilter>('all')
  const [query, setQuery] = useState('')
  const [sortKey, setSortKey] = useState<StudioSort>('name')
  const [direction, setDirection] = useState<SortDirection>('asc')
  const [selectedKey, setSelectedKey] = useState('')
  const scopedStudios = STUDIOS.filter((studio) => filter === 'all' || studio.category === filter)
  const visibleStudios = useMemo(() => {
    const matched = filterByQuery(scopedStudios, query, (studio) => [
      t(studio.title),
      t(studio.description),
      studio.key,
      studio.category,
    ])
    return sortItems(
      matched,
      (studio) => (sortKey === 'category' ? studio.category : t(studio.title)),
      direction,
      locale,
    )
  }, [direction, locale, query, scopedStudios, sortKey, t])
  const selectedStudio = STUDIOS.find((studio) => studio.key === selectedKey) ?? null
  const selectedState = selectedStudio ? states.get(selectedStudio.key) : undefined

  return (
    <WorkspacePage
      id="studios"
      eyebrow={t('studios.eyebrow')}
      title={t('studios.title')}
      description={t('studios.description')}
      actions={<Badge variant="info">{t('studios.pythonWorkflowsBadge')}</Badge>}
    >
      <WorkspaceSection title={t('section.status')}>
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
      </WorkspaceSection>

      <WorkspaceSection title={t('section.availability')}>
        <UnavailableState
          title={t('studios.unavailable.title')}
          description={t('studios.unavailable.description')}
          details={UNAVAILABLE_DETAILS.map((key) => t(key))}
        />
      </WorkspaceSection>

      <WorkspaceSection
        title={t('studios.list.title')}
        description={t('studios.list.description')}
      >
        <FilterBar
          label={t('studios.filter.label')}
          value={filter}
          onValueChange={setFilter}
          options={[
            { value: 'all', label: t('filter.all'), count: STUDIOS.length },
            { value: 'develop', label: t('studios.filter.develop'), count: countCategory('develop') },
            { value: 'create', label: t('studios.filter.create'), count: countCategory('create') },
            { value: 'knowledge', label: t('studios.filter.knowledge'), count: countCategory('knowledge') },
            { value: 'operate', label: t('studios.filter.operate'), count: countCategory('operate') },
          ]}
        />

        <WorkspaceToolbar
          searchLabel={t('studios.search.label')}
          searchPlaceholder={t('studios.search.placeholder')}
          query={query}
          onQueryChange={setQuery}
          sortLabel={t('studios.sort.label')}
          sortValue={sortKey}
          sortOptions={[
            { value: 'name', label: t('sort.name') },
            { value: 'category', label: t('sort.category') },
          ]}
          onSortChange={setSortKey}
          direction={direction}
          onDirectionChange={setDirection}
          count={visibleStudios.length}
          total={STUDIOS.length}
        />

        {visibleStudios.length === 0 ? (
          <EmptyState
            title={formatMessage(t('toolbar.noResults'), { query: query.trim() })}
            description={t('toolbar.noResultsDescription')}
          />
        ) : null}

        <CardGrid columns={4}>
          {visibleStudios.map((studio) => (
            <WorkspaceCard
              key={studio.key}
              icon={studio.icon}
              title={t(studio.title)}
              description={t(studio.description)}
              badge={t(studio.badge)}
              badgeVariant="outline"
              footer={
                <div className="flex w-full flex-wrap items-center justify-between gap-2">
                  {states.get(studio.key) ? (
                    <ReadModelBadge
                      label={t(STUDIO_STATE_KEYS[states.get(studio.key)!])}
                      tone={STUDIO_STATE_TONES[states.get(studio.key)!]}
                    />
                  ) : (
                    <span className="text-xs text-muted-foreground">{t('readmodel.notRead')}</span>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    variant={selectedStudio?.key === studio.key ? 'default' : 'outline'}
                    aria-pressed={selectedStudio?.key === studio.key}
                    onClick={() => setSelectedKey(studio.key)}
                  >
                    {selectedStudio?.key === studio.key
                      ? t('studios.selection.selected')
                      : t('studios.selection.select')}
                  </Button>
                </div>
              }
            />
          ))}
        </CardGrid>
      </WorkspaceSection>

      {selectedStudio ? (
        <WorkspaceSection title={t('section.details')}>
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>{t(selectedStudio.title)}</CardTitle>
              {selectedState ? (
                <ReadModelBadge
                  label={t(STUDIO_STATE_KEYS[selectedState])}
                  tone={STUDIO_STATE_TONES[selectedState]}
                />
              ) : null}
            </div>
            <CardDescription>{t(selectedStudio.description)}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm leading-6 text-muted-foreground">
              {t(selectedState === 'available'
                ? 'studios.selection.availableNote'
                : 'studios.selection.unavailableNote')}
            </p>
            <InsetPanel tone="primary">
              <p className="text-muted-foreground">{t('studios.selection.launchBoundary')}</p>
            </InsetPanel>
          </CardContent>
        </Card>
        </WorkspaceSection>
      ) : (
        <WorkspaceSection title={t('section.details')}>
          <EmptyState
            title={t('studios.selection.emptyTitle')}
            description={t('studios.selection.emptyDescription')}
          />
        </WorkspaceSection>
      )}
    </WorkspacePage>
  )
}
