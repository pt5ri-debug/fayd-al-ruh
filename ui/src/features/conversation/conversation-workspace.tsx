import {
  Bot,
  BrainCircuit,
  Cloud,
  Cpu,
  GraduationCap,
  MessagesSquare,
  Presentation,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'

import { WorkspaceToolbar } from '@/components/layout/workspace-toolbar'
import { WorkspacePage } from '@/components/layout/workspace-page'
import { BoundaryList } from '@/components/layout/workspace-panels'
import { WorkspaceSection } from '@/components/layout/workspace-section'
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
import { EmptyState } from '@/components/ui/states'
import { filterByQuery, sortItems, type SortDirection } from '@/lib/collection'
import { Textarea } from '@/components/ui/textarea'
import {
  getChatSession,
  selectChatCharacter,
  sendChatMessage,
  startNewChat,
  type ChatCharacter,
  type ChatMessage,
  type ChatSession,
  type InteractiveResult,
} from '@/lib/backend/interactive-chat'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import {
  loadConversationStatus,
  type ConversationState,
} from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

type CharacterKind = 'grounded' | 'local' | 'companion' | 'remote'
type CharacterFilter = 'all' | CharacterKind

type ModeMeta = {
  readonly key: string
  readonly icon: LucideIcon
  readonly name: TranslationKey
  readonly role: TranslationKey
  readonly kind: CharacterKind
}

const ANSWERING_MODES: readonly ModeMeta[] = [
  { key: 'jarvis', icon: ShieldCheck, name: 'character.jarvis.name', role: 'character.jarvis.role', kind: 'grounded' },
  { key: 'fayd_al_ruh', icon: Cpu, name: 'character.fayd.name', role: 'character.fayd.role', kind: 'local' },
  { key: 'ultron', icon: Bot, name: 'character.ultron.name', role: 'character.ultron.role', kind: 'local' },
  { key: 'vision', icon: BrainCircuit, name: 'character.vision.name', role: 'character.vision.role', kind: 'local' },
  { key: 'banner', icon: Presentation, name: 'character.banner.name', role: 'character.banner.role', kind: 'local' },
  { key: 'natasha', icon: Sparkles, name: 'character.natasha.name', role: 'character.natasha.role', kind: 'companion' },
  { key: 'hakeem', icon: GraduationCap, name: 'character.hakeem.name', role: 'character.hakeem.role', kind: 'local' },
  { key: 'cloud', icon: Cloud, name: 'character.cloud.name', role: 'character.cloud.role', kind: 'remote' },
]

const MODE_BY_KEY = new Map(ANSWERING_MODES.map((mode) => [mode.key, mode]))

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

function metaFor(character: ChatCharacter): ModeMeta {
  return (
    MODE_BY_KEY.get(character.key) ?? {
      key: character.key,
      icon: Bot,
      name: 'character.jarvis.name',
      role: 'character.jarvis.role',
      kind: 'local',
    }
  )
}

function labelFor(character: ChatCharacter, t: (key: TranslationKey) => string): string {
  const meta = MODE_BY_KEY.get(character.key)
  return meta ? t(meta.name) : character.name
}

function roleFor(character: ChatCharacter, t: (key: TranslationKey) => string): string {
  const meta = MODE_BY_KEY.get(character.key)
  return meta ? t(meta.role) : character.role
}

function kindFor(character: ChatCharacter): CharacterKind {
  return MODE_BY_KEY.get(character.key)?.kind ?? 'local'
}

function errorText(result: InteractiveResult<unknown>): string {
  return result.error === null ? '' : result.error.message
}

export function ConversationWorkspace() {
  const { t, locale } = useI18n()
  const [filter, setFilter] = useState<CharacterFilter>('all')
  const [query, setQuery] = useState('')
  const [sortKey, setSortKey] = useState<ModeSort>('name')
  const [direction, setDirection] = useState<SortDirection>('asc')
  const [characters, setCharacters] = useState<readonly ChatCharacter[]>([])
  const [character, setCharacter] = useState('jarvis')
  const [messages, setMessages] = useState<readonly ChatMessage[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [starting, setStarting] = useState(true)
  const [notice, setNotice] = useState<{ tone: 'error' | 'info'; text: string } | null>(null)
  const booted = useRef(false)
  const transcriptRef = useRef<HTMLDivElement>(null)

  const applySession = (session: ChatSession) => {
    setCharacters(session.characters)
    setCharacter(session.character)
    setMessages(session.history)
  }

  const boot = async () => {
    setStarting(true)
    setNotice(null)
    const existing = await getChatSession()
    const session = existing.state === 'success' ? existing : await startNewChat()
    if (session.state === 'success' && session.result !== null) {
      applySession(session.result)
    } else {
      setNotice({ tone: 'error', text: errorText(session) || t('conversation.live.startError') })
    }
    setStarting(false)
  }

  useEffect(() => {
    if (booted.current) return
    booted.current = true
    void boot()
    // The boot is intentionally once per mounted workspace.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const transcript = transcriptRef.current
    if (transcript) transcript.scrollTop = transcript.scrollHeight
  }, [messages, busy])

  const visibleModes = useMemo(() => {
    const scoped = characters.filter((item) => filter === 'all' || kindFor(item) === filter)
    const matched = filterByQuery(scoped, query, (item) => [labelFor(item, t), roleFor(item, t), item.key])
    return sortItems(
      matched,
      (item) => (sortKey === 'kind' ? t(KIND_LABEL_KEYS[kindFor(item)]) : labelFor(item, t)),
      direction,
      locale,
    )
  }, [characters, direction, filter, locale, query, sortKey, t])

  const selected = characters.find((item) => item.key === character) ?? null

  const send = async () => {
    const text = draft.trim()
    if (!text || busy || starting) return
    const optimistic: ChatMessage = {
      id: `local-${Date.now()}`,
      role: 'user',
      text,
      citations: [],
      created_at: new Date().toISOString(),
    }
    setBusy(true)
    setNotice(null)
    setDraft('')
    setMessages((current) => [...current, optimistic])
    const result = await sendChatMessage(text, character)
    if (result.state === 'success' && result.result !== null) {
      setCharacter(result.result.character)
      setMessages(result.result.history)
      setCharacters(result.result.characters)
      setBusy(false)
      return
    }
    setMessages((current) => current.filter((message) => message.id !== optimistic.id))
    setDraft(text)
    setNotice({ tone: 'error', text: errorText(result) || t('conversation.live.sendError') })
    setBusy(false)
  }

  const choose = async (next: ChatCharacter) => {
    if (busy || starting) return
    if (!next.available) {
      setNotice({ tone: 'info', text: next.reason || t('conversation.live.privateCharacter') })
      return
    }
    if (next.key === character) return
    setBusy(true)
    setNotice(null)
    const result = await selectChatCharacter(next.key)
    if (result.state === 'success' && result.result !== null) {
      applySession(result.result)
      setNotice({ tone: 'info', text: t('conversation.live.characterChanged', { name: labelFor(next, t) }) })
    } else {
      setNotice({ tone: 'error', text: errorText(result) || t('conversation.live.characterError') })
    }
    setBusy(false)
  }

  const newChat = async () => {
    if (busy || starting) return
    setBusy(true)
    setNotice(null)
    const result = await startNewChat()
    if (result.state === 'success' && result.result !== null) {
      applySession(result.result)
      setDraft('')
    } else {
      setNotice({ tone: 'error', text: errorText(result) || t('conversation.live.startError') })
    }
    setBusy(false)
  }

  const badge = starting ? (
    <Badge variant="outline">{t('conversation.live.starting')}</Badge>
  ) : notice?.tone === 'error' ? (
    <Badge variant="destructive">{t('conversation.live.errorBadge')}</Badge>
  ) : (
    <Badge variant="success">{t('conversation.live.connectedBadge')}</Badge>
  )

  return (
    <WorkspacePage
      id="conversation"
      eyebrow={t('conversation.eyebrow')}
      title={t('conversation.title')}
      description={t('conversation.description')}
      actions={badge}
    >
      <WorkspaceSection title={t('section.status')}>
        <ConversationStatusPanel />
      </WorkspaceSection>

      <WorkspaceSection title={t('section.overview')}>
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

              <div
                ref={transcriptRef}
                className="max-h-[28rem] min-h-44 space-y-3 overflow-y-auto rounded-md border bg-muted/10 p-3"
                aria-live="polite"
                aria-label={t('conversation.live.transcriptLabel')}
              >
                {messages.length === 0 && !busy ? (
                  <EmptyState
                    title={t('conversation.canvas.emptyTitle')}
                    description={t('conversation.canvas.emptyDescription')}
                    className="min-h-40 justify-center"
                  />
                ) : null}
                {messages.map((message) => (
                  <div
                    key={message.id}
                    className={
                      message.role === 'user'
                        ? 'ml-auto max-w-[85%] rounded-lg bg-primary/10 p-3'
                        : 'mr-auto max-w-[90%] rounded-lg border bg-background p-3'
                    }
                  >
                    <p className="mb-1 text-xs font-medium text-muted-foreground">
                      {message.role === 'user' ? t('conversation.live.you') : t('conversation.live.assistant')}
                    </p>
                    <p className="whitespace-pre-wrap text-sm leading-6">{message.text}</p>
                    {message.citations.length > 0 ? (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {message.citations.map((citation) => (
                          <Badge key={citation} variant="outline" className="max-w-full truncate">
                            {citation}
                          </Badge>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ))}
                {busy ? (
                  <p className="text-sm text-muted-foreground" role="status">
                    {t('conversation.live.thinking')}
                  </p>
                ) : null}
              </div>

              <form
                className="space-y-3"
                onSubmit={(event) => {
                  event.preventDefault()
                  void send()
                }}
              >
                <label htmlFor="conversation-draft" className="text-sm font-medium">
                  {t('conversation.composer.label')}
                </label>
                <Textarea
                  id="conversation-draft"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  disabled={starting}
                  placeholder={t('conversation.composer.placeholder')}
                  hint={t('conversation.composer.hint')}
                  className="min-h-28"
                  maxLength={4_000}
                />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs leading-5 text-muted-foreground">
                    {selected
                      ? t('conversation.live.answeringAs', { name: labelFor(selected, t) })
                      : t('conversation.live.chooseCharacter')}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button type="button" variant="outline" onClick={() => void newChat()} disabled={busy || starting}>
                      {t('conversation.live.newChat')}
                    </Button>
                    <Button type="submit" disabled={busy || starting || draft.trim().length === 0}>
                      {busy ? t('conversation.live.sending') : t('conversation.composer.send')}
                    </Button>
                  </div>
                </div>
              </form>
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
                  { value: 'all', label: t('filter.all'), count: characters.length },
                  {
                    value: 'grounded',
                    label: t('conversation.filter.grounded'),
                    count: characters.filter((item) => kindFor(item) === 'grounded').length,
                  },
                  {
                    value: 'local',
                    label: t('conversation.filter.local'),
                    count: characters.filter((item) => kindFor(item) === 'local').length,
                  },
                  {
                    value: 'companion',
                    label: t('conversation.filter.companion'),
                    count: characters.filter((item) => kindFor(item) === 'companion').length,
                  },
                  {
                    value: 'remote',
                    label: t('conversation.filter.remote'),
                    count: characters.filter((item) => kindFor(item) === 'remote').length,
                  },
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
                total={characters.length}
              />

              {visibleModes.length === 0 ? (
                <EmptyState
                  title={t('toolbar.noResults', { query: query.trim() })}
                  description={t('toolbar.noResultsDescription')}
                />
              ) : null}

              <ul className="space-y-2">
                {visibleModes.map((item) => {
                  const meta = metaFor(item)
                  const Icon = meta.icon
                  const active = item.key === character
                  return (
                    <li key={item.key}>
                      <button
                        type="button"
                        onClick={() => void choose(item)}
                        disabled={busy || starting || !item.available}
                        aria-pressed={active}
                        className={
                          active
                            ? 'flex w-full items-start gap-3 rounded-md border border-primary/60 bg-primary/10 p-3 text-left'
                            : 'flex w-full items-start gap-3 rounded-md border p-3 text-left transition-colors hover:bg-muted/40 disabled:cursor-not-allowed disabled:opacity-60'
                        }
                      >
                        <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
                          <Icon className="size-4" aria-hidden="true" />
                        </span>
                        <span className="min-w-0">
                          <span className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-medium">{labelFor(item, t)}</span>
                            {active ? <Badge variant="success">{t('conversation.live.active')}</Badge> : null}
                            {!item.available ? <Badge variant="warning">{t('conversation.live.private')}</Badge> : null}
                          </span>
                          <span className="mt-1 block text-xs leading-5 text-muted-foreground">
                            {roleFor(item, t)}
                          </span>
                        </span>
                      </button>
                    </li>
                  )
                })}
              </ul>
            </CardContent>
          </Card>
        </div>
      </WorkspaceSection>

      <WorkspaceSection
        title={t('conversation.boundaries.title')}
        description={t('conversation.boundaries.description')}
      >
        <BoundaryList items={BOUNDARIES.map((key) => t(key))} columns="one" />
      </WorkspaceSection>
    </WorkspacePage>
  )
}
