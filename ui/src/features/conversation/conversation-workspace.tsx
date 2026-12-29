import {
  Bot,
  BrainCircuit,
  Cloud,
  GraduationCap,
  MessagesSquare,
  Presentation,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from 'lucide-react'
import { useMemo, useState } from 'react'

import { WorkspaceToolbar } from '@/components/layout/workspace-toolbar'
import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { ReadModelBadge, ReadModelCard } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { EmptyState, UnavailableState } from '@/components/ui/states'
import { filterByQuery, sortItems, type SortDirection } from '@/lib/collection'
import { Textarea } from '@/components/ui/textarea'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import {
  loadConversationStatus,
  type ConversationState,
} from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

type CharacterKind = 'grounded' | 'local' | 'companion' | 'remote'
type CharacterFilter = 'all' | CharacterKind

const ANSWERING_MODES: readonly {
  key: string
  icon: LucideIcon
  name: TranslationKey
  role: TranslationKey
  kind: CharacterKind
}[] = [
  { key: 'jarvis', icon: ShieldCheck, name: 'character.jarvis.name', role: 'character.jarvis.role', kind: 'grounded' },
  { key: 'ultron', icon: Bot, name: 'character.ultron.name', role: 'character.ultron.role', kind: 'local' },
  { key: 'vision', icon: BrainCircuit, name: 'character.vision.name', role: 'character.vision.role', kind: 'local' },
  { key: 'banner', icon: Presentation, name: 'character.banner.name', role: 'character.banner.role', kind: 'local' },
  { key: 'natasha', icon: Sparkles, name: 'character.natasha.name', role: 'character.natasha.role', kind: 'companion' },
  { key: 'hakeem', icon: GraduationCap, name: 'character.hakeem.name', role: 'character.hakeem.role', kind: 'local' },
  { key: 'cloud', icon: Cloud, name: 'character.cloud.name', role: 'character.cloud.role', kind: 'remote' },
]

const BOUNDARIES: readonly TranslationKey[] = [
  'conversation.boundaries.noFake',
  'conversation.boundaries.noToken',
  'conversation.boundaries.noStore',
]

type ModeSort = 'name' | 'kind'

const KIND_LABEL_KEYS: Readonly<Record<CharacterKind, TranslationKey>> = {
  grounded: 'conversation.filter.grounded',
  local: 'conversation.filter.local',
  companion: 'conversation.filter.companion',
  remote: 'conversation.filter.remote',
}

const CONVERSATION_STATE_KEYS: Readonly<Record<ConversationState, TranslationKey>> = {
  available: 'readmodel.conversation.available',
  runtime_missing: 'readmodel.conversation.runtimeMissing',
  no_model: 'readmodel.conversation.noModel',
  unavailable: 'readmodel.conversation.unavailable',
  approval_required: 'readmodel.conversation.approvalRequired',
  blocked: 'readmodel.conversation.blocked',
}

const CONVERSATION_SERVICE_KEYS: Readonly<Record<string, TranslationKey>> = {
  grounded_answers: 'conversation.readmodel.service.grounded',
  local_model_answers: 'conversation.readmodel.service.local',
  cloud_answers: 'conversation.readmodel.service.cloud',
  message_submission: 'conversation.readmodel.service.submission',
  conversation_history: 'conversation.readmodel.service.history',
}

function conversationTone(state: ConversationState): 'success' | 'warning' | 'outline' | 'destructive' {
  if (state === 'available') return 'success'
  if (state === 'approval_required' || state === 'blocked') return 'warning'
  if (state === 'unavailable') return 'destructive'
  return 'outline'
}

function ConversationStatusPanel() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadConversationStatus)
  const data = resource.data
  return (
    <ReadModelCard
      title={t('conversation.readmodel.title')}
      description={t('conversation.readmodel.description')}
      status={resource.status}
      checkedAt={resource.checkedAt}
      lastSuccessAt={resource.lastSuccessAt}
      error={resource.error}
      hasData={data !== null}
      onRefresh={() => void resource.refresh()}
    >
      {data ? (
        <ul className="grid gap-2 md:grid-cols-2 xl:grid-cols-5">
          {data.services.map((service) => (
            <li key={service.key} className="rounded-lg border bg-muted/20 p-3">
              <p className="text-sm font-medium">
                {t(CONVERSATION_SERVICE_KEYS[service.key] ?? 'conversation.readmodel.service.grounded')}
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <ReadModelBadge
                  label={t(CONVERSATION_STATE_KEYS[service.state])}
                  tone={conversationTone(service.state)}
                />
                {service.blocked_by === 'D-07' ? (
                  <Badge variant="outline">{t('readmodel.blocked.d07')}</Badge>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </ReadModelCard>
  )
}

function countKind(kind: CharacterKind): number {
  return ANSWERING_MODES.filter((mode) => mode.kind === kind).length
}

export function ConversationWorkspace() {
  const { t, locale } = useI18n()
  const [filter, setFilter] = useState<CharacterFilter>('all')
  const [query, setQuery] = useState('')
  const [sortKey, setSortKey] = useState<ModeSort>('name')
  const [direction, setDirection] = useState<SortDirection>('asc')
  const scopedModes = ANSWERING_MODES.filter((mode) => filter === 'all' || mode.kind === filter)
  const visibleModes = useMemo(() => {
    const matched = filterByQuery(scopedModes, query, (mode) => [t(mode.name), t(mode.role), mode.key])
    return sortItems(
      matched,
      (mode) => (sortKey === 'kind' ? t(KIND_LABEL_KEYS[mode.kind]) : t(mode.name)),
      direction,
      locale,
    )
  }, [direction, locale, query, scopedModes, sortKey, t])

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('conversation.eyebrow')}
        title={t('conversation.title')}
        description={t('conversation.description')}
        actions={<Badge variant="warning">{t('conversation.notConnectedBadge')}</Badge>}
      />

      <ConversationStatusPanel />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.8fr)]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <MessagesSquare className="size-4 text-primary" aria-hidden="true" />
              <CardTitle>{t('conversation.canvas.title')}</CardTitle>
            </div>
            <CardDescription>{t('conversation.canvas.description')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <UnavailableState
              title={t('conversation.unavailable.title')}
              description={t('conversation.unavailable.description')}
              details={[t('conversation.unavailable.reasonOwner'), t('conversation.unavailable.reasonHealthOnly')]}
            />

            <div className="flex min-h-44 flex-col justify-center rounded-xl border border-dashed bg-muted/25 p-6 text-center">
              <p className="text-sm font-medium">{t('conversation.canvas.emptyTitle')}</p>
              <p className="mx-auto mt-1 max-w-md text-sm leading-6 text-muted-foreground">
                {t('conversation.canvas.emptyDescription')}
              </p>
            </div>

            <label htmlFor="conversation-draft" className="text-sm font-medium">
              {t('conversation.composer.label')}
            </label>
            <Textarea
              id="conversation-draft"
              disabled
              placeholder={t('conversation.composer.placeholder')}
              hint={t('conversation.composer.hint')}
              className="min-h-28"
            />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs leading-5 text-muted-foreground">
                {t('conversation.composer.disabledNote')}
              </p>
              <Button type="button" disabled>
                {t('conversation.composer.send')}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t('conversation.modes.title')}</CardTitle>
            <CardDescription>{t('conversation.modes.description')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <SegmentedControl
              label={t('conversation.filter.label')}
              value={filter}
              onValueChange={setFilter}
              options={[
                { value: 'all', label: t('filter.all'), count: ANSWERING_MODES.length },
                { value: 'grounded', label: t('conversation.filter.grounded'), count: countKind('grounded') },
                { value: 'local', label: t('conversation.filter.local'), count: countKind('local') },
                { value: 'companion', label: t('conversation.filter.companion'), count: countKind('companion') },
                { value: 'remote', label: t('conversation.filter.remote'), count: countKind('remote') },
              ]}
            />
            <WorkspaceToolbar
              searchLabel={t('conversation.search.label')}
              searchPlaceholder={t('conversation.search.placeholder')}
              query={query}
              onQueryChange={setQuery}
              sortLabel={t('conversation.sort.label')}
              sortValue={sortKey}
              sortOptions={[
                { value: 'name', label: t('sort.name') },
                { value: 'kind', label: t('sort.kind') },
              ]}
              onSortChange={setSortKey}
              direction={direction}
              onDirectionChange={setDirection}
              count={visibleModes.length}
              total={ANSWERING_MODES.length}
            />

            {visibleModes.length === 0 ? (
              <EmptyState
                title={t('toolbar.noResults', { query: query.trim() })}
                description={t('toolbar.noResultsDescription')}
              />
            ) : null}

            <ul className="space-y-3">
              {visibleModes.map((mode) => {
                const Icon = mode.icon
                return (
                  <li key={mode.key} className="flex items-start gap-3 border-b pb-3 last:border-0 last:pb-0">
                    <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
                      <Icon className="size-4" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <p className="text-sm font-medium">{t(mode.name)}</p>
                      <p className="text-xs leading-5 text-muted-foreground">{t(mode.role)}</p>
                    </div>
                  </li>
                )
              })}
            </ul>
          </CardContent>
        </Card>
      </div>

      <section className="space-y-4" aria-label={t('conversation.boundaries.title')}>
        <SectionHeading
          title={t('conversation.boundaries.title')}
          description={t('conversation.boundaries.description')}
        />
        <div className="grid gap-4 md:grid-cols-3">
          {BOUNDARIES.map((key) => (
            <div key={key} className="rounded-xl border bg-card p-4 text-sm leading-6 text-muted-foreground">
              {t(key)}
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
