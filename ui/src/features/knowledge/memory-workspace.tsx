import {
  BookOpenCheck,
  BrainCircuit,
  Database,
  FileSearch,
  Layers3,
  LockKeyhole,
  Network,
  ScrollText,
  ShieldCheck,
  Workflow,
  type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'

import { FilterBar } from '@/components/layout/filter-bar'
import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { ReadModelBadge, ReadModelCard, ReadModelRows } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { UnavailableState } from '@/components/ui/states'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import { loadMemoryStatus } from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

type MemoryScope = 'durable' | 'runtime'
type MemoryFilter = 'all' | MemoryScope

const MEMORY_STORES: readonly {
  key: string
  icon: LucideIcon
  title: TranslationKey
  description: TranslationKey
  scope: MemoryScope
}[] = [
  { key: 'working', icon: Layers3, title: 'memory.working.title', description: 'memory.working.description', scope: 'runtime' },
  { key: 'episodic', icon: ScrollText, title: 'memory.episodic.title', description: 'memory.episodic.description', scope: 'durable' },
  { key: 'semantic', icon: Network, title: 'memory.semantic.title', description: 'memory.semantic.description', scope: 'durable' },
  { key: 'procedural', icon: Workflow, title: 'memory.procedural.title', description: 'memory.procedural.description', scope: 'durable' },
]

function MemoryStatusPanel() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadMemoryStatus)
  const data = resource.data
  return (
    <ReadModelCard
      title={t('memory.readmodel.title')}
      description={t('memory.readmodel.description')}
      status={resource.status}
      checkedAt={resource.checkedAt}
      lastSuccessAt={resource.lastSuccessAt}
      error={resource.error}
      hasData={data !== null}
      onRefresh={() => void resource.refresh()}
    >
      {data ? (
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-lg border bg-muted/20 p-4">
            <p className="text-sm font-medium">{t('memory.readmodel.storage')}</p>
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
            <p className="text-sm font-medium">{t('memory.readmodel.knowledge')}</p>
            <ReadModelRows
              className="mt-2"
              rows={[
                {
                  label: t('memory.readmodel.knowledgeBase'),
                  value: t(data.knowledge.base_present ? 'readmodel.present' : 'readmodel.absent'),
                },
                {
                  label: t('memory.readmodel.knowledgeIndex'),
                  value: t(data.knowledge.index_present ? 'readmodel.present' : 'readmodel.absent'),
                },
              ]}
            />
          </div>
          <div className="rounded-lg border bg-muted/20 p-4">
            <p className="text-sm font-medium">{t('memory.readmodel.access')}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Badge variant="warning">{t('readmodel.blocked.d07')}</Badge>
              <span className="text-xs text-muted-foreground">
                {t('memory.readmodel.privateExcluded')}
              </span>
            </div>
          </div>
          <div className="md:col-span-3">
            <p className="mb-2 text-sm font-medium">{t('memory.readmodel.categories')}</p>
            <div className="flex flex-wrap gap-2">
              {data.categories.map((category) => (
                <Badge key={category.key} variant={category.durable ? 'secondary' : 'outline'}>
                  {t(`memory.category.${category.key}` as TranslationKey)}
                </Badge>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </ReadModelCard>
  )
}
function KnowledgeSearchClosedNote() {
  const { t } = useI18n()
  return (
    <Card className="border-dashed">
      <CardHeader>
        <div className="flex items-center gap-2">
          <LockKeyhole className="size-4 text-muted-foreground" aria-hidden="true" />
          <CardTitle>{t('memory.knowledgeExcluded.title')}</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-sm leading-6 text-muted-foreground">{t('memory.knowledgeExcluded.body')}</p>
      </CardContent>
    </Card>
  )
}

function countScope(scope: MemoryScope): number {
  return MEMORY_STORES.filter((store) => store.scope === scope).length
}

const ISOLATION_RULES: readonly TranslationKey[] = [
  'memory.isolation.own',
  'memory.isolation.private',
  'memory.isolation.shareable',
  'memory.isolation.evidence',
]

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'memory.unavailable.noReadApi',
  'memory.unavailable.noOwnerMapping',
  'memory.unavailable.natasha',
]

export function MemoryWorkspace() {
  const { t } = useI18n()
  const [filter, setFilter] = useState<MemoryFilter>('all')
  const visibleStores = MEMORY_STORES.filter((store) => filter === 'all' || store.scope === filter)

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('memory.eyebrow')}
        title={t('memory.title')}
        description={t('memory.description')}
        actions={<Badge variant="info">{t('memory.pythonCoreBadge')}</Badge>}
      />

      <MemoryStatusPanel />

      <KnowledgeSearchClosedNote />

      <UnavailableState
        title={t('memory.unavailable.title')}
        description={t('memory.unavailable.description')}
        details={UNAVAILABLE_DETAILS.map((key) => t(key))}
      />

      <section className="space-y-4" aria-label={t('memory.stores.title')}>
        <SectionHeading
          title={t('memory.stores.title')}
          description={t('memory.stores.description')}
        />
        <FilterBar
          label={t('memory.filter.label')}
          value={filter}
          onValueChange={setFilter}
          summary={t('filter.showing', { count: visibleStores.length, total: MEMORY_STORES.length })}
          options={[
            { value: 'all', label: t('filter.all'), count: MEMORY_STORES.length },
            { value: 'durable', label: t('memory.filter.durable'), count: countScope('durable') },
            { value: 'runtime', label: t('memory.filter.runtime'), count: countScope('runtime') },
          ]}
        />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {visibleStores.map((store) => (
            <WorkspaceCard
              key={store.key}
              icon={store.icon}
              title={t(store.title)}
              description={t(store.description)}
              badge={t('memory.storeBadge')}
            />
          ))}
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <WorkspaceCard
          icon={BrainCircuit}
          title={t('memory.graph.title')}
          description={t('memory.graph.description')}
          badge={t('memory.graph.badge')}
          badgeVariant="secondary"
        >
          <ul className="space-y-2.5 text-sm leading-6 text-muted-foreground">
            <li className="flex gap-2">
              <Network className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              {t('memory.graph.relations')}
            </li>
            <li className="flex gap-2">
              <BookOpenCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              {t('memory.graph.evidence')}
            </li>
            <li className="flex gap-2">
              <FileSearch className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              {t('memory.graph.reasoning')}
            </li>
          </ul>
        </WorkspaceCard>

        <WorkspaceCard
          icon={Database}
          title={t('memory.corpus.title')}
          description={t('memory.corpus.description')}
          badge={t('memory.corpus.badge')}
          badgeVariant="secondary"
        >
          <ul className="space-y-2.5 text-sm leading-6 text-muted-foreground">
            <li className="flex gap-2">
              <Database className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              {t('memory.corpus.local')}
            </li>
            <li className="flex gap-2">
              <FileSearch className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              {t('memory.corpus.search')}
            </li>
            <li className="flex gap-2">
              <ScrollText className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              {t('memory.corpus.documents')}
            </li>
          </ul>
        </WorkspaceCard>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('memory.isolation.title')}</CardTitle>
          </div>
          <p className="text-sm leading-6 text-muted-foreground">{t('memory.isolation.description')}</p>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-3 md:grid-cols-2">
            {ISOLATION_RULES.map((key) => (
              <li key={key} className="flex gap-2 rounded-lg border bg-muted/20 p-3 text-sm leading-6">
                <LockKeyhole className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <span className="text-muted-foreground">{t(key)}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  )
}
