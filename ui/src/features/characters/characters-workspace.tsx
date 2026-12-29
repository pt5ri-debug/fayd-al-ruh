import {
  Bot,
  BrainCircuit,
  Cloud,
  GraduationCap,
  Presentation,
  ShieldCheck,
  Sparkles,
  UserRoundCog,
  type LucideIcon,
} from 'lucide-react'
import { useMemo, useState } from 'react'

import type { WorkspaceId } from '@/app/workspaces'

import { FilterBar } from '@/components/layout/filter-bar'
import { WorkspaceToolbar } from '@/components/layout/workspace-toolbar'
import { PageHeader } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { ReadModelBadge, ReadModelCard } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState } from '@/components/ui/states'
import { filterByQuery, sortItems, type SortDirection } from '@/lib/collection'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import {
  loadCharacterCatalog,
  type CharacterCatalogEntry,
  type CharacterScope,
} from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

type CastFilter = 'all' | CharacterScope

interface CharacterMeta {
  readonly icon: LucideIcon
  readonly description: TranslationKey
  readonly badge: TranslationKey
  readonly badgeVariant: 'default' | 'secondary' | 'outline' | 'warning'
}

const CHARACTER_META: Readonly<Record<string, CharacterMeta>> = {
  sources: {
    icon: ShieldCheck,
    description: 'character.jarvis.description',
    badge: 'character.jarvis.badge',
    badgeVariant: 'secondary',
  },
  ultron: {
    icon: Bot,
    description: 'character.ultron.description',
    badge: 'character.ultron.badge',
    badgeVariant: 'outline',
  },
  vision: {
    icon: BrainCircuit,
    description: 'character.vision.description',
    badge: 'character.vision.badge',
    badgeVariant: 'outline',
  },
  banner: {
    icon: Presentation,
    description: 'character.banner.description',
    badge: 'character.banner.badge',
    badgeVariant: 'outline',
  },
  natasha: {
    icon: Sparkles,
    description: 'character.natasha.description',
    badge: 'character.natasha.badge',
    badgeVariant: 'warning',
  },
  hakeem: {
    icon: GraduationCap,
    description: 'character.hakeem.description',
    badge: 'character.hakeem.badge',
    badgeVariant: 'outline',
  },
  cloud: {
    icon: Cloud,
    description: 'character.cloud.description',
    badge: 'character.cloud.badge',
    badgeVariant: 'outline',
  },
  model: {
    icon: Sparkles,
    description: 'character.project.description',
    badge: 'character.project.badge',
    badgeVariant: 'secondary',
  },
}

const ISOLATION_RULES: readonly TranslationKey[] = [
  'characters.isolation.own',
  'characters.isolation.cross',
  'characters.isolation.main',
  'characters.isolation.natasha',
]

const SCOPE_LABEL_KEYS: Readonly<Record<CharacterScope, TranslationKey>> = {
  shareable: 'characters.filter.shareable',
  private: 'characters.filter.private',
  project: 'characters.filter.project',
}

type CastSort = 'name' | 'scope'

function countScope(rows: readonly CharacterCatalogEntry[], scope: CharacterScope): number {
  return rows.filter((character) => character.scope === scope).length
}

export interface CharactersWorkspaceProps {
  onNavigate?: (workspace: WorkspaceId) => void
}

export function CharactersWorkspace({ onNavigate = () => {} }: CharactersWorkspaceProps) {
  const { t, locale } = useI18n()
  const resource = useDesktopResource(loadCharacterCatalog)
  const rows = resource.data ?? []
  const [filter, setFilter] = useState<CastFilter>('all')
  const [query, setQuery] = useState('')
  const [sortKey, setSortKey] = useState<CastSort>('name')
  const [direction, setDirection] = useState<SortDirection>('asc')
  const [selectedKey, setSelectedKey] = useState('')
  const scoped = rows.filter((character) => filter === 'all' || character.scope === filter)
  const visibleCharacters = useMemo(() => {
    const matched = filterByQuery(scoped, query, (character) => [
      character.name,
      character.role,
      character.key,
      t(SCOPE_LABEL_KEYS[character.scope]),
    ])
    return sortItems(
      matched,
      (character) => (sortKey === 'scope' ? t(SCOPE_LABEL_KEYS[character.scope]) : character.name),
      direction,
      locale,
    )
  }, [direction, locale, query, scoped, sortKey, t])
  const selected = rows.find((character) => character.key === selectedKey) ?? null

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('characters.eyebrow')}
        title={t('characters.title')}
        description={t('characters.description')}
        actions={
          <Badge variant="info">
            {resource.data
              ? formatMessage(t('characters.catalog.count'), { count: rows.length })
              : t('characters.catalog.loadingBadge')}
          </Badge>
        }
      />

      <ReadModelCard
        title={t('characters.catalog.title')}
        description={t('characters.catalog.description')}
        status={resource.status}
        checkedAt={resource.checkedAt}
        lastSuccessAt={resource.lastSuccessAt}
        error={resource.error}
        hasData={resource.data !== null}
        empty={resource.data !== null && rows.length === 0}
        emptyTitle={t('characters.catalog.empty')}
        emptyDescription={t('characters.catalog.emptyDescription')}
        onRefresh={() => void resource.refresh()}
      >
        {resource.data ? (
          <div className="space-y-5">
            <FilterBar
              label={t('characters.filter.label')}
              value={filter}
              onValueChange={setFilter}
              options={[
                { value: 'all', label: t('filter.all'), count: rows.length },
                {
                  value: 'shareable',
                  label: t('characters.filter.shareable'),
                  count: countScope(rows, 'shareable'),
                },
                {
                  value: 'private',
                  label: t('characters.filter.private'),
                  count: countScope(rows, 'private'),
                },
                {
                  value: 'project',
                  label: t('characters.filter.project'),
                  count: countScope(rows, 'project'),
                },
              ]}
            />

            <WorkspaceToolbar
              searchLabel={t('characters.search.label')}
              searchPlaceholder={t('characters.search.placeholder')}
              query={query}
              onQueryChange={setQuery}
              sortLabel={t('characters.sort.label')}
              sortValue={sortKey}
              sortOptions={[
                { value: 'name', label: t('sort.name') },
                { value: 'scope', label: t('sort.scope') },
              ]}
              onSortChange={setSortKey}
              direction={direction}
              onDirectionChange={setDirection}
              count={visibleCharacters.length}
              total={rows.length}
            />

            {visibleCharacters.length === 0 ? (
              <EmptyState
                title={formatMessage(t('toolbar.noResults'), { query: query.trim() })}
                description={t('toolbar.noResultsDescription')}
              />
            ) : null}

            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              {visibleCharacters.map((character) => {
                const meta = CHARACTER_META[character.key]
                if (!meta) return null
                const Icon = meta.icon
                return (
                  <WorkspaceCard
                    key={character.key}
                    icon={Icon}
                    title={character.name}
                    description={character.role}
                    badge={t(meta.badge)}
                    badgeVariant={meta.badgeVariant}
                    footer={
                      <div className="space-y-3">
                        <p className="text-xs leading-5 text-muted-foreground">
                          {t(meta.description)}
                        </p>
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <Badge variant={character.scope === 'private' ? 'warning' : 'outline'}>
                            {t(SCOPE_LABEL_KEYS[character.scope])}
                          </Badge>
                          <Button
                            type="button"
                            size="sm"
                            variant={selected?.key === character.key ? 'default' : 'outline'}
                            aria-pressed={selected?.key === character.key}
                            onClick={() => setSelectedKey(character.key)}
                          >
                            {selected?.key === character.key
                              ? t('characters.selection.selected')
                              : t('characters.selection.select')}
                          </Button>
                        </div>
                      </div>
                    }
                  />
                )
              })}
            </div>

            {selected ? (
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle>{selected.name}</CardTitle>
                    <ReadModelBadge
                      label={t(SCOPE_LABEL_KEYS[selected.scope])}
                      tone={selected.scope === 'private' ? 'warning' : 'secondary'}
                    />
                  </div>
                  <p className="text-sm leading-6 text-muted-foreground">{selected.role}</p>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm leading-6 text-muted-foreground">
                    {t(CHARACTER_META[selected.key]?.description ?? 'characters.selection.description')}
                  </p>
                  <div className="rounded-xl border border-warning/40 bg-warning/5 p-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="warning">{t('readmodel.blocked.d07')}</Badge>
                      <span className="text-sm text-muted-foreground">
                        {t('characters.selection.blocked')}
                      </span>
                    </div>
                    {selected.scope === 'private' ? (
                      <p className="mt-2 text-sm text-muted-foreground">
                        {t('characters.selection.private')}
                      </p>
                    ) : null}
                  </div>
                  <Button type="button" variant="outline" onClick={() => onNavigate('conversation')}>
                    {t('characters.selection.openConversation')}
                  </Button>
                </CardContent>
              </Card>
            ) : (
              <EmptyState
                title={t('characters.selection.emptyTitle')}
                description={t('characters.selection.emptyDescription')}
              />
            )}
          </div>
        ) : null}
      </ReadModelCard>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <UserRoundCog className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>{t('characters.isolation.title')}</CardTitle>
          </div>
          <p className="text-sm leading-6 text-muted-foreground">{t('characters.isolation.description')}</p>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-3 md:grid-cols-2">
            {ISOLATION_RULES.map((key) => (
              <li key={key} className="flex gap-2 rounded-lg border bg-muted/20 p-3 text-sm leading-6">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <span className="text-muted-foreground">{t(key)}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  )
}
