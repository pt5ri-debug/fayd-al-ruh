import {
  BrainCircuit,
  ClipboardCheck,
  GraduationCap,
  LibraryBig,
  Repeat2,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from 'lucide-react'
import { useMemo, useState } from 'react'

import { FilterBar } from '@/components/layout/filter-bar'
import { WorkspaceToolbar } from '@/components/layout/workspace-toolbar'
import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { ReadModelBadge, ReadModelCard, ReadModelRows } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState, UnavailableState } from '@/components/ui/states'
import { filterByQuery, sortItems, type SortDirection } from '@/lib/collection'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import {
  loadLearningCurriculum,
  loadLearningStatus,
  type FeatureState,
} from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

type LearningCategory = 'foundations' | 'training' | 'autonomy'
type LearningFilter = 'all' | LearningCategory

const LEARNING_CAPABILITIES: readonly {
  key: string
  icon: LucideIcon
  title: TranslationKey
  description: TranslationKey
  badge: TranslationKey
  category: LearningCategory
}[] = [
  {
    key: 'curriculum',
    icon: LibraryBig,
    title: 'learning.curriculum.title',
    description: 'learning.curriculum.description',
    badge: 'learning.curriculum.badge',
    category: 'foundations',
  },
  {
    key: 'evaluation',
    icon: ClipboardCheck,
    title: 'learning.evaluation.title',
    description: 'learning.evaluation.description',
    badge: 'learning.evaluation.badge',
    category: 'foundations',
  },
  {
    key: 'training',
    icon: GraduationCap,
    title: 'learning.training.title',
    description: 'learning.training.description',
    badge: 'learning.training.badge',
    category: 'training',
  },
  {
    key: 'continuous',
    icon: Repeat2,
    title: 'learning.continuous.title',
    description: 'learning.continuous.description',
    badge: 'learning.continuous.badge',
    category: 'training',
  },
  {
    key: 'study',
    icon: Sparkles,
    title: 'learning.study.title',
    description: 'learning.study.description',
    badge: 'learning.study.badge',
    category: 'autonomy',
  },
  {
    key: 'consolidation',
    icon: BrainCircuit,
    title: 'learning.consolidation.title',
    description: 'learning.consolidation.description',
    badge: 'learning.consolidation.badge',
    category: 'autonomy',
  },
]

const LOOP_STEPS: readonly { key: string; title: TranslationKey; description: TranslationKey }[] = [
  { key: 'capture', title: 'learning.loop.capture.title', description: 'learning.loop.capture.description' },
  { key: 'review', title: 'learning.loop.review.title', description: 'learning.loop.review.description' },
  { key: 'measure', title: 'learning.loop.measure.title', description: 'learning.loop.measure.description' },
  { key: 'consolidate', title: 'learning.loop.consolidate.title', description: 'learning.loop.consolidate.description' },
]

const FEATURE_STATE_KEYS: Readonly<Record<FeatureState, TranslationKey>> = {
  available: 'app.features.state.available',
  missing_packages: 'app.features.state.missing_packages',
  needs_system: 'app.features.state.needs_system',
  unavailable: 'readmodel.state.unavailable',
}

const FEATURE_STATE_TONES: Readonly<Record<FeatureState, 'success' | 'warning' | 'outline'>> = {
  available: 'success',
  missing_packages: 'warning',
  needs_system: 'outline',
  unavailable: 'outline',
}

function LearningStatusPanel() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadLearningStatus)
  const data = resource.data
  return (
    <ReadModelCard
      title={t('learning.readmodel.title')}
      description={t('learning.readmodel.description')}
      status={resource.status}
      checkedAt={resource.checkedAt}
      lastSuccessAt={resource.lastSuccessAt}
      error={resource.error}
      hasData={data !== null}
      onRefresh={() => void resource.refresh()}
    >
      {data ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-lg border bg-muted/20 p-4">
            <p className="text-sm font-medium">{t('learning.readmodel.storage')}</p>
            <div className="mt-2 flex items-center gap-2">
              <ReadModelBadge
                label={t(data.storage.present ? 'readmodel.present' : 'readmodel.absent')}
                tone={data.storage.present ? 'success' : 'outline'}
              />
              <span className="font-mono text-xs text-muted-foreground">
                schema {data.storage.schema_version}
              </span>
            </div>
          </div>
          <div className="rounded-lg border bg-muted/20 p-4">
            <p className="text-sm font-medium">{t('learning.readmodel.training')}</p>
            <div className="mt-2">
              <ReadModelBadge
                label={t(FEATURE_STATE_KEYS[data.training.state])}
                tone={FEATURE_STATE_TONES[data.training.state]}
              />
            </div>
          </div>
          <div className="rounded-lg border bg-muted/20 p-4">
            <p className="text-sm font-medium">{t('learning.readmodel.privacy')}</p>
            <ReadModelRows
              className="mt-2"
              rows={[
                {
                  label: t('learning.readmodel.shareable'),
                  value: String(data.privacy.shareable_owners),
                  mono: true,
                },
                {
                  label: t('learning.readmodel.private'),
                  value: String(data.privacy.private_owners),
                  mono: true,
                },
                {
                  label: t('learning.readmodel.aggregate'),
                  value: data.aggregate.available ? t('readmodel.available') : t('readmodel.absent'),
                },
              ]}
            />
          </div>
          <div className="rounded-lg border bg-muted/20 p-4">
            <p className="text-sm font-medium">{t('learning.readmodel.access')}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Badge variant="warning">{t('readmodel.blocked.d07')}</Badge>
              <span className="text-xs text-muted-foreground">
                {formatMessage(t('learning.readmodel.privateExcluded'), {
                  count: data.privacy.private_owners,
                })}
              </span>
            </div>
          </div>
          <div className="md:col-span-2 xl:col-span-4">
            <p className="mb-2 text-sm font-medium">{t('learning.readmodel.kinds')}</p>
            <div className="flex flex-wrap gap-2">
              {data.kinds.map((kind) => (
                <Badge key={kind.key} variant="secondary">
                  {t(`learning.kind.${kind.key}` as TranslationKey)}
                </Badge>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </ReadModelCard>
  )
}
function CurriculumBrowser() {
  const { t, locale } = useI18n()
  const resource = useDesktopResource(loadLearningCurriculum)
  const [category, setCategory] = useState('all')
  const [query, setQuery] = useState('')
  const [sortKey, setSortKey] = useState<CourseSort>('name')
  const [direction, setDirection] = useState<SortDirection>('asc')
  const [selectedKey, setSelectedKey] = useState('')
  const data = resource.data
  const categoryLabels = data?.categories.map((item) => item.label) ?? []
  const activeCategory = category === 'all' || categoryLabels.includes(category) ? category : 'all'
  const courses = useMemo(() => {
    const scoped = data?.courses.filter(
      (course) => activeCategory === 'all' || course.category === activeCategory,
    ) ?? []
    const matched = filterByQuery(scoped, query, (course) => [
      course.label,
      course.category,
      course.key,
    ])
    return sortItems(
      matched,
      (course) => (sortKey === 'category' ? course.category : course.label),
      direction,
      locale,
    )
  }, [activeCategory, data, direction, locale, query, sortKey])
  const selected = courses.find((course) => course.key === selectedKey) ?? courses[0] ?? null

  return (
    <ReadModelCard
      title={t('learning.curriculum.browserTitle')}
      description={t('learning.curriculum.browserDescription')}
      status={resource.status}
      checkedAt={resource.checkedAt}
      lastSuccessAt={resource.lastSuccessAt}
      error={resource.error}
      hasData={data !== null}
      empty={data !== null && data.courses.length === 0}
      emptyTitle={t('learning.curriculum.empty')}
      emptyDescription={t('learning.curriculum.emptyDescription')}
      onRefresh={() => void resource.refresh()}
    >
      {data ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <ReadModelBadge
              label={formatMessage(t('learning.curriculum.courseCount'), {
                count: data.summary.courses,
              })}
              tone="secondary"
            />
            <ReadModelBadge
              label={formatMessage(t('learning.curriculum.conceptCount'), {
                count: data.summary.concepts,
              })}
              tone="outline"
            />
            <ReadModelBadge
              label={formatMessage(t('learning.curriculum.relationCount'), {
                count: data.summary.relations,
              })}
              tone="outline"
            />
          </div>

          <FilterBar
            label={t('learning.curriculum.filter')}
            value={activeCategory}
            onValueChange={setCategory}
            summary={formatMessage(t('learning.curriculum.showing'), {
              count: courses.length,
              total: data.courses.length,
            })}
            options={[
              { value: 'all', label: t('filter.all'), count: data.courses.length },
              ...data.categories.map((item) => ({
                value: item.label,
                label: item.label,
                count: item.courses,
              })),
            ]}
          />

          <WorkspaceToolbar
            searchLabel={t('learning.curriculum.search')}
            searchPlaceholder={t('learning.curriculum.searchPlaceholder')}
            query={query}
            onQueryChange={setQuery}
            sortLabel={t('learning.curriculum.sort')}
            sortValue={sortKey}
            sortOptions={[
              { value: 'name', label: t('sort.name') },
              { value: 'category', label: t('sort.category') },
            ]}
            onSortChange={setSortKey}
            direction={direction}
            onDirectionChange={setDirection}
            count={courses.length}
            total={data.courses.length}
          />

          <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
            {courses.map((course) => {
              const active = selected?.key === course.key
              return (
                <button
                  key={course.key}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSelectedKey(course.key)}
                  className={`rounded-xl border p-4 text-start transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                    active ? 'border-primary/50 bg-primary/10' : 'bg-card hover:bg-accent/50'
                  }`}
                >
                  <span className="block text-sm font-medium">{course.label}</span>
                  <span className="mt-1 block text-xs text-muted-foreground">{course.category}</span>
                  <span className="mt-2 block font-mono text-xs text-muted-foreground">
                    {formatMessage(t('learning.curriculum.courseMetrics'), {
                      concepts: course.concepts,
                      relations: course.relations,
                    })}
                  </span>
                </button>
              )
            })}
          </div>

          {selected ? (
            <Card>
              <CardHeader>
                <CardTitle>{selected.label}</CardTitle>
                <CardDescription>
                  {formatMessage(t('learning.curriculum.selectedDescription'), {
                    category: selected.category,
                  })}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg border bg-muted/20 p-3">
                  <p className="text-sm text-muted-foreground">{t('learning.curriculum.concepts')}</p>
                  <p className="mt-1 font-mono text-lg">{selected.concepts}</p>
                </div>
                <div className="rounded-lg border bg-muted/20 p-3">
                  <p className="text-sm text-muted-foreground">{t('learning.curriculum.relations')}</p>
                  <p className="mt-1 font-mono text-lg">{selected.relations}</p>
                </div>
              </CardContent>
            </Card>
          ) : (
            <EmptyState
              title={t('learning.curriculum.noCourses')}
              description={t('learning.curriculum.noCoursesDescription')}
            />
          )}
        </div>
      ) : null}
    </ReadModelCard>
  )
}

type CourseSort = 'name' | 'category'

function countCategory(category: LearningCategory): number {
  return LEARNING_CAPABILITIES.filter((capability) => capability.category === category).length
}

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'learning.unavailable.noTraining',
  'learning.unavailable.noResults',
  'learning.unavailable.noModel',
]

export function LearningWorkspace() {
  const { t } = useI18n()
  const [filter, setFilter] = useState<LearningFilter>('all')
  const visibleCapabilities = LEARNING_CAPABILITIES.filter(
    (capability) => filter === 'all' || capability.category === filter,
  )

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('learning.eyebrow')}
        title={t('learning.title')}
        description={t('learning.description')}
        actions={<Badge variant="warning">{t('learning.notConnectedBadge')}</Badge>}
      />

      <LearningStatusPanel />
      <CurriculumBrowser />
      <UnavailableState
        title={t('learning.unavailable.title')}
        description={t('learning.unavailable.description')}
        details={UNAVAILABLE_DETAILS.map((key) => t(key))}
      />

      <section className="space-y-4" aria-label={t('learning.capabilities.title')}>
        <SectionHeading
          title={t('learning.capabilities.title')}
          description={t('learning.capabilities.description')}
        />
        <FilterBar
          label={t('learning.filter.label')}
          value={filter}
          onValueChange={setFilter}
          summary={t('filter.showing', {
            count: visibleCapabilities.length,
            total: LEARNING_CAPABILITIES.length,
          })}
          options={[
            { value: 'all', label: t('filter.all'), count: LEARNING_CAPABILITIES.length },
            { value: 'foundations', label: t('learning.filter.foundations'), count: countCategory('foundations') },
            { value: 'training', label: t('learning.filter.training'), count: countCategory('training') },
            { value: 'autonomy', label: t('learning.filter.autonomy'), count: countCategory('autonomy') },
          ]}
        />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {visibleCapabilities.map((capability) => (
            <WorkspaceCard
              key={capability.key}
              icon={capability.icon}
              title={t(capability.title)}
              description={t(capability.description)}
              badge={t(capability.badge)}
              badgeVariant="outline"
            />
          ))}
        </div>
      </section>

      <section className="space-y-4" aria-label={t('learning.loop.title')}>
        <SectionHeading title={t('learning.loop.title')} description={t('learning.loop.description')} />
        <ol className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {LOOP_STEPS.map((step, index) => (
            <li key={step.key} className="rounded-xl border bg-card p-5">
              <div className="flex items-center gap-3">
                <span className="flex size-8 items-center justify-center rounded-full border border-primary/20 bg-primary/10 font-mono text-xs font-semibold text-primary">
                  {String(index + 1).padStart(2, '0')}
                </span>
                <h3 className="text-sm font-semibold">{t(step.title)}</h3>
              </div>
              <p className="mt-3 text-sm leading-6 text-muted-foreground">{t(step.description)}</p>
            </li>
          ))}
        </ol>
      </section>

      <div className="flex items-start gap-3 rounded-xl border border-primary/15 bg-primary/5 p-4 text-sm leading-6">
        <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
        <p className="text-muted-foreground">{t('learning.boundary')}</p>
      </div>
    </div>
  )
}
