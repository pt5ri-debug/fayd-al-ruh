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

import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Textarea } from '@/components/ui/textarea'
import { UnavailableState } from '@/components/ui/states'
import { backendStatus } from '@/lib/backend/status'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

const ANSWERING_MODES: readonly {
  key: string
  icon: LucideIcon
  name: TranslationKey
  role: TranslationKey
}[] = [
  { key: 'jarvis', icon: ShieldCheck, name: 'character.jarvis.name', role: 'character.jarvis.role' },
  { key: 'ultron', icon: Bot, name: 'character.ultron.name', role: 'character.ultron.role' },
  { key: 'vision', icon: BrainCircuit, name: 'character.vision.name', role: 'character.vision.role' },
  { key: 'banner', icon: Presentation, name: 'character.banner.name', role: 'character.banner.role' },
  { key: 'natasha', icon: Sparkles, name: 'character.natasha.name', role: 'character.natasha.role' },
  { key: 'hakeem', icon: GraduationCap, name: 'character.hakeem.name', role: 'character.hakeem.role' },
  { key: 'cloud', icon: Cloud, name: 'character.cloud.name', role: 'character.cloud.role' },
]

const BOUNDARIES: readonly TranslationKey[] = [
  'conversation.boundaries.noFake',
  'conversation.boundaries.noToken',
  'conversation.boundaries.noStore',
]

export function ConversationWorkspace() {
  const { t } = useI18n()
  const status = backendStatus()

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('conversation.eyebrow')}
        title={t('conversation.title')}
        description={t('conversation.description')}
        actions={<Badge variant="warning">{t('conversation.notConnectedBadge')}</Badge>}
      />

      <UnavailableState
        title={t('conversation.unavailable.title')}
        description={t('conversation.unavailable.description')}
        details={status.blockerKeys.slice(0, 3).map((key) => t(key))}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.8fr)]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <MessagesSquare className="size-4 text-primary" aria-hidden="true" />
              <CardTitle>{t('conversation.canvas.title')}</CardTitle>
            </div>
            <CardDescription>{t('conversation.canvas.description')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex min-h-64 flex-col justify-center rounded-xl border border-dashed bg-muted/25 p-6 text-center">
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
          <CardContent>
            <ul className="space-y-3">
              {ANSWERING_MODES.map((mode) => {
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
