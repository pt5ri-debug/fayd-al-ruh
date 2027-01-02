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
import { useEffect, useMemo, useState } from 'react'

import type { WorkspaceId } from '@/app/workspaces'

import { FilterBar } from '@/components/layout/filter-bar'
import { WorkspaceToolbar } from '@/components/layout/workspace-toolbar'
import { WorkspacePage } from '@/components/layout/workspace-page'
import { BoundaryList, CardGrid, InsetPanel } from '@/components/layout/workspace-panels'
import { WorkspaceSection } from '@/components/layout/workspace-section'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { ReadModelBadge, ReadModelCard } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { EmptyState } from '@/components/ui/states'
import { filterByQuery, sortItems, type SortDirection } from '@/lib/collection'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import {
  loadCharacterCatalog,
  type CharacterCatalogEntry,
  type CharacterScope,
} from '@/lib/backend/workspace-read-models'
import {
  loadCharacterDetail,
  loadCharactersRuntime,
  MAX_FACT_CHARS,
  rememberCharacterFact,
  selectChatCharacter,
  startNewChat,
  type CharacterDetail,
  type CharactersRuntimeSnapshot,
  type CharacterRuntimeRow,
} from '@/lib/backend/interactive-chat'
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

type RuntimeNotice = { readonly tone: 'info' | 'error'; readonly text: string }

function errorText(result: { readonly error: { readonly message: string } | null }): string {
  return result.error === null ? '' : result.error.message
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
  const [runtime, setRuntime] = useState<CharactersRuntimeSnapshot | null>(null)
  const [detail, setDetail] = useState<CharacterDetail | null>(null)
  const [notice, setNotice] = useState<RuntimeNotice | null>(null)
  const [busy, setBusy] = useState(false)
  const [fact, setFact] = useState('')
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
  const runtimeByMouth = useMemo(
    () => new Map((runtime?.characters ?? []).map((character) => [character.mouth, character])),
    [runtime],
  )
  const selectedRuntime: CharacterRuntimeRow | null = selected
    ? runtimeByMouth.get(selected.key) ?? null
    : null
  const selectedOwner = selectedRuntime && !selectedRuntime.private ? selectedRuntime.key : ''

  const refreshRuntime = async (): Promise<CharactersRuntimeSnapshot | null> => {
    const result = await loadCharactersRuntime()
    if (result.state === 'success' && result.result !== null) {
      setRuntime(result.result)
      return result.result
    }
    setNotice({ tone: 'info', text: errorText(result) || t('characters.runtime.unavailable') })
    return null
  }

  useEffect(() => {
    let cancelled = false
    void loadCharactersRuntime().then((result) => {
      if (cancelled) return
      if (result.state === 'success' && result.result !== null) {
        setRuntime(result.result)
        return
      }
      setNotice({ tone: 'info', text: errorText(result) || t('characters.runtime.unavailable') })
    })
    return () => {
      cancelled = true
    }
    // The runtime is loaded once per mounted workspace; `t` only changes the
    // fallback notice text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!selectedOwner) return
    let cancelled = false
    void loadCharacterDetail(selectedOwner).then((result) => {
      if (cancelled) return
      if (result.state === 'success' && result.result !== null) {
        setDetail(result.result)
        return
      }
      setDetail(null)
      setNotice({ tone: 'error', text: errorText(result) || t('characters.runtime.detailError') })
    })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedOwner])

  const selectRuntime = async (row: CharacterRuntimeRow): Promise<boolean> => {
    if (row.private) {
      setNotice({ tone: 'info', text: row.reason || t('characters.selection.private') })
      return false
    }
    setBusy(true)
    const result = await selectChatCharacter(row.key)
    setBusy(false)
    if (result.state === 'success' && result.result !== null) {
      await refreshRuntime()
      setNotice({
        tone: 'info',
        text: t('characters.runtime.selectedNotice', { name: row.name }),
      })
      return true
    }
    setNotice({ tone: 'error', text: errorText(result) || t('characters.runtime.selectError') })
    return false
  }

  const choose = async (character: CharacterCatalogEntry) => {
    if (busy) return
    setSelectedKey(character.key)
    setNotice(null)
    const row = runtimeByMouth.get(character.key)
    if (!row) {
      setNotice({ tone: 'info', text: t('characters.runtime.unavailable') })
      return
    }
    await selectRuntime(row)
  }

  const openConversation = async () => {
    if (!selectedRuntime) {
      onNavigate('conversation')
      return
    }
    if (!selectedRuntime.active && !(await selectRuntime(selectedRuntime))) return
    onNavigate('conversation')
  }

  const startConversation = async () => {
    if (!selectedRuntime) {
      onNavigate('conversation')
      return
    }
    if (!selectedRuntime.active && !(await selectRuntime(selectedRuntime))) return
    setBusy(true)
    const result = await startNewChat()
    setBusy(false)
    if (result.state === 'success' && result.result !== null) {
      await refreshRuntime()
      setNotice({
        tone: 'info',
        text: t('characters.runtime.newConversation', { name: selectedRuntime.name }),
      })
      onNavigate('conversation')
      return
    }
    setNotice({ tone: 'error', text: errorText(result) || t('characters.runtime.startError') })
  }

  const remember = async () => {
    if (!selectedRuntime || selectedRuntime.private || busy || fact.trim().length === 0) return
    setBusy(true)
    const result = await rememberCharacterFact(selectedRuntime.key, fact)
    setBusy(false)
    if (result.state === 'success' && result.result !== null) {
      setDetail(result.result)
      setFact('')
      await refreshRuntime()
      setNotice({ tone: 'info', text: t('characters.remember.saved') })
      return
    }
    setNotice({ tone: 'error', text: errorText(result) || t('characters.remember.error') })
  }

  const activeRuntime = runtime?.characters.find((character) => character.active) ?? null

  return (
    <WorkspacePage
      id="characters"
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
    >
      <WorkspaceSection
        title={t('section.runtime')}
        description={t('characters.runtime.description')}
      >
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>{t('characters.runtime.title')}</CardTitle>
              {activeRuntime ? (
                <Badge variant="success">
                  {t('characters.runtime.answeringAs', { name: activeRuntime.name })}
                </Badge>
              ) : null}
            </div>
            <CardDescription>{t('characters.runtime.activeConversation')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {notice ? (
              <div
                role={notice.tone === 'error' ? 'alert' : 'status'}
                className={
                  notice.tone === 'error'
                    ? 'rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive'
                    : 'rounded-md border bg-muted/30 p-3 text-sm text-muted-foreground'
                }
              >
                {notice.text}
              </div>
            ) : null}
            <p className="text-sm text-muted-foreground">
              {runtime?.conversation.id
                ? t('characters.runtime.messages', {
                    count: runtime.conversation.messages,
                  })
                : t('characters.runtime.noConversation')}
            </p>
          </CardContent>
        </Card>
      </WorkspaceSection>

      <WorkspaceSection title={t('section.catalog')}>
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

            <CardGrid columns={4}>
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
                        {runtimeByMouth.get(character.key) ? (
                          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                            <Badge
                              variant={
                                runtimeByMouth.get(character.key)?.private
                                  ? 'warning'
                                  : runtimeByMouth.get(character.key)?.ready
                                    ? 'success'
                                    : 'outline'
                              }
                            >
                              {runtimeByMouth.get(character.key)?.private
                                ? t('characters.runtime.private')
                                : runtimeByMouth.get(character.key)?.ready
                                  ? t('characters.runtime.ready')
                                  : t('characters.runtime.notReady')}
                            </Badge>
                            <span>
                              {t('characters.memory.facts', {
                                count: runtimeByMouth.get(character.key)?.facts ?? 0,
                              })}
                            </span>
                            <span>
                              {t('characters.learning.total', {
                                count: runtimeByMouth.get(character.key)?.records ?? 0,
                              })}
                            </span>
                          </div>
                        ) : null}
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <Badge variant={character.scope === 'private' ? 'warning' : 'outline'}>
                            {t(SCOPE_LABEL_KEYS[character.scope])}
                          </Badge>
                          <Button
                            type="button"
                            size="sm"
                            variant={selected?.key === character.key ? 'default' : 'outline'}
                            aria-pressed={selected?.key === character.key}
                            onClick={() => void choose(character)}
                            disabled={busy}
                          >
                            {selected?.key === character.key
                              ? t('characters.selection.selected')
                              : busy
                                ? t('characters.runtime.selecting')
                                : t('characters.selection.select')}
                          </Button>
                        </div>
                      </div>
                    }
                  />
                )
              })}
            </CardGrid>

            {selected ? (
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle>{selected.name}</CardTitle>
                    <div className="flex flex-wrap items-center gap-2">
                      {selectedRuntime?.active ? (
                        <Badge variant="success">{t('characters.runtime.active')}</Badge>
                      ) : null}
                      <ReadModelBadge
                        label={t(SCOPE_LABEL_KEYS[selected.scope])}
                        tone={selected.scope === 'private' ? 'warning' : 'secondary'}
                      />
                    </div>
                  </div>
                  <p className="text-sm leading-6 text-muted-foreground">{selected.role}</p>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm leading-6 text-muted-foreground">
                    {t(CHARACTER_META[selected.key]?.description ?? 'characters.selection.description')}
                  </p>
                  {selectedRuntime ? (
                    <div className="space-y-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={selectedRuntime.private ? 'warning' : selectedRuntime.ready ? 'success' : 'outline'}>
                          {selectedRuntime.private
                            ? t('characters.runtime.private')
                            : selectedRuntime.ready
                              ? t('characters.runtime.ready')
                              : t('characters.runtime.notReady')}
                        </Badge>
                        {selectedRuntime.model ? (
                          <span className="text-sm text-muted-foreground">{selectedRuntime.model}</span>
                        ) : null}
                      </div>
                      <p className="text-sm leading-6 text-muted-foreground">
                        {selectedRuntime.readiness_detail}
                      </p>
                      {selectedRuntime.readiness_hint ? (
                        <p className="text-xs leading-5 text-muted-foreground">
                          {selectedRuntime.readiness_hint}
                        </p>
                      ) : null}
                      <div className="grid gap-2 sm:grid-cols-3">
                        <div className="rounded-lg border p-3">
                          <p className="text-xs text-muted-foreground">{t('characters.memory.facts', { count: selectedRuntime.facts })}</p>
                        </div>
                        <div className="rounded-lg border p-3">
                          <p className="text-xs text-muted-foreground">{t('characters.memory.exchanges', { count: selectedRuntime.exchanges })}</p>
                        </div>
                        <div className="rounded-lg border p-3">
                          <p className="text-xs text-muted-foreground">{t('characters.learning.total', { count: selectedRuntime.records })}</p>
                        </div>
                      </div>
                      {detail?.config ? (
                        <InsetPanel>
                          <dl className="grid gap-2 sm:grid-cols-2">
                            <div>
                              <dt className="text-xs text-muted-foreground">{t('characters.config.model')}</dt>
                              <dd className="text-sm">{detail.config.model.key || detail.config.model.model || t('characters.config.default')}</dd>
                            </div>
                            <div>
                              <dt className="text-xs text-muted-foreground">{t('characters.config.voice')}</dt>
                              <dd className="text-sm">{detail.config.voice.voice || t('characters.config.default')}</dd>
                            </div>
                            <div>
                              <dt className="text-xs text-muted-foreground">{t('characters.config.language')}</dt>
                              <dd className="text-sm">{detail.config.personality.preferred_language}</dd>
                            </div>
                            <div>
                              <dt className="text-xs text-muted-foreground">{t('characters.config.learning')}</dt>
                              <dd className="text-sm">
                                {detail.config.learning.enabled ? t('characters.config.on') : t('characters.config.off')}
                              </dd>
                            </div>
                          </dl>
                        </InsetPanel>
                      ) : null}
                      {selectedRuntime.private ? (
                        <InsetPanel tone="warning">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge variant="warning">{t('characters.runtime.private')}</Badge>
                            <span className="text-sm text-muted-foreground">{t('characters.selection.private')}</span>
                          </div>
                        </InsetPanel>
                      ) : null}
                      {!selectedRuntime.private && detail ? (
                        <div className="grid gap-4 lg:grid-cols-2">
                          <Card>
                            <CardHeader>
                              <CardTitle>{t('characters.memory.title')}</CardTitle>
                              <CardDescription>{t('characters.memory.description')}</CardDescription>
                            </CardHeader>
                            <CardContent className="space-y-3">
                              {detail.memory.allowed ? (
                                detail.memory.entries.length > 0 ? (
                                  <ul className="space-y-2">
                                    {detail.memory.entries.slice(0, 8).map((entry) => (
                                      <li key={`${entry.store}:${entry.record_id}:${entry.text}`} className="flex flex-wrap items-start gap-2 text-sm">
                                        <Badge variant="outline">{entry.kind}</Badge>
                                        <span>{entry.text}</span>
                                      </li>
                                    ))}
                                  </ul>
                                ) : (
                                  <p className="text-sm text-muted-foreground">{t('characters.memory.empty')}</p>
                                )
                              ) : (
                                <p className="text-sm text-muted-foreground">{detail.memory.reason || t('characters.memory.denied')}</p>
                              )}
                            </CardContent>
                          </Card>
                          <Card>
                            <CardHeader>
                              <CardTitle>{t('characters.learning.title')}</CardTitle>
                              <CardDescription>{t('characters.learning.description')}</CardDescription>
                            </CardHeader>
                            <CardContent className="space-y-3">
                              {detail.learning.allowed ? (
                                detail.learning.records.length > 0 ? (
                                  <ul className="space-y-2">
                                    {detail.learning.records.slice(0, 8).map((record) => (
                                      <li key={record.record_id} className="flex flex-wrap items-start gap-2 text-sm">
                                        <Badge variant="outline">{record.status}</Badge>
                                        <span>{record.text}</span>
                                      </li>
                                    ))}
                                  </ul>
                                ) : (
                                  <p className="text-sm text-muted-foreground">{t('characters.learning.empty')}</p>
                                )
                              ) : (
                                <p className="text-sm text-muted-foreground">{detail.learning.reason || t('characters.learning.denied')}</p>
                              )}
                            </CardContent>
                          </Card>
                        </div>
                      ) : null}
                      {!selectedRuntime.private ? (
                        <div className="rounded-xl border p-4">
                          <p className="text-sm font-medium">{t('characters.remember.title')}</p>
                          <p className="mt-1 text-xs text-muted-foreground">{t('characters.remember.description')}</p>
                          <div className="mt-3 flex flex-wrap items-end gap-2">
                            <label className="min-w-0 flex-1 text-sm" htmlFor="character-fact">
                              <span className="sr-only">{t('characters.remember.title')}</span>
                              <Input
                                id="character-fact"
                                value={fact}
                                onChange={(event) => setFact(event.target.value)}
                                placeholder={t('characters.remember.placeholder')}
                                maxLength={MAX_FACT_CHARS}
                                disabled={busy}
                              />
                            </label>
                            <Button type="button" onClick={() => void remember()} disabled={busy || fact.trim().length === 0}>
                              {busy ? t('characters.remember.saving') : t('characters.remember.button')}
                            </Button>
                          </div>
                        </div>
                      ) : null}
                      <div className="flex flex-wrap gap-2">
                        <Button type="button" variant="outline" onClick={() => void openConversation()} disabled={busy}>
                          {t('characters.runtime.openConversation')}
                        </Button>
                        <Button type="button" onClick={() => void startConversation()} disabled={busy}>
                          {t('characters.runtime.startConversation')}
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <InsetPanel tone="warning">
                      <p className="text-sm text-muted-foreground">{t('characters.runtime.unavailable')}</p>
                    </InsetPanel>
                  )}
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
      </WorkspaceSection>

      <WorkspaceSection
        title={t('characters.isolation.title')}
        description={t('characters.isolation.description')}
        action={<UserRoundCog className="size-4 text-primary" aria-hidden="true" />}
      >
        <BoundaryList items={ISOLATION_RULES.map((key) => t(key))} icon={ShieldCheck} />
      </WorkspaceSection>
    </WorkspacePage>
  )
}
