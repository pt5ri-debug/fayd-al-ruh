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
import { useState } from 'react'

import { FilterBar } from '@/components/layout/filter-bar'
import { PageHeader } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { UnavailableState } from '@/components/ui/states'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

type CastScope = 'shareable' | 'private' | 'project'
type CastFilter = 'all' | CastScope

const CHARACTERS: readonly {
  key: string
  icon: LucideIcon
  name: TranslationKey
  role: TranslationKey
  description: TranslationKey
  badge: TranslationKey
  badgeVariant: 'default' | 'secondary' | 'outline' | 'warning'
  scope: CastScope
}[] = [
  {
    key: 'jarvis',
    icon: ShieldCheck,
    name: 'character.jarvis.name',
    role: 'character.jarvis.role',
    description: 'character.jarvis.description',
    badge: 'character.jarvis.badge',
    badgeVariant: 'secondary',
    scope: 'shareable',
  },
  {
    key: 'ultron',
    icon: Bot,
    name: 'character.ultron.name',
    role: 'character.ultron.role',
    description: 'character.ultron.description',
    badge: 'character.ultron.badge',
    badgeVariant: 'outline',
    scope: 'shareable',
  },
  {
    key: 'vision',
    icon: BrainCircuit,
    name: 'character.vision.name',
    role: 'character.vision.role',
    description: 'character.vision.description',
    badge: 'character.vision.badge',
    badgeVariant: 'outline',
    scope: 'shareable',
  },
  {
    key: 'banner',
    icon: Presentation,
    name: 'character.banner.name',
    role: 'character.banner.role',
    description: 'character.banner.description',
    badge: 'character.banner.badge',
    badgeVariant: 'outline',
    scope: 'shareable',
  },
  {
    key: 'natasha',
    icon: Sparkles,
    name: 'character.natasha.name',
    role: 'character.natasha.role',
    description: 'character.natasha.description',
    badge: 'character.natasha.badge',
    badgeVariant: 'warning',
    scope: 'private',
  },
  {
    key: 'hakeem',
    icon: GraduationCap,
    name: 'character.hakeem.name',
    role: 'character.hakeem.role',
    description: 'character.hakeem.description',
    badge: 'character.hakeem.badge',
    badgeVariant: 'outline',
    scope: 'shareable',
  },
  {
    key: 'cloud',
    icon: Cloud,
    name: 'character.cloud.name',
    role: 'character.cloud.role',
    description: 'character.cloud.description',
    badge: 'character.cloud.badge',
    badgeVariant: 'outline',
    scope: 'shareable',
  },
  {
    key: 'project',
    icon: Sparkles,
    name: 'character.project.name',
    role: 'character.project.role',
    description: 'character.project.description',
    badge: 'character.project.badge',
    badgeVariant: 'secondary',
    scope: 'project',
  },
]

const ISOLATION_RULES: readonly TranslationKey[] = [
  'characters.isolation.own',
  'characters.isolation.cross',
  'characters.isolation.main',
  'characters.isolation.natasha',
]

function countScope(scope: CastScope): number {
  return CHARACTERS.filter((character) => character.scope === scope).length
}

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'characters.unavailable.noConfigApi',
  'characters.unavailable.noLiveMemory',
  'characters.unavailable.noModel',
]

export function CharactersWorkspace() {
  const { t } = useI18n()
  const [filter, setFilter] = useState<CastFilter>('all')
  const visibleCharacters = CHARACTERS.filter(
    (character) => filter === 'all' || character.scope === filter,
  )

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('characters.eyebrow')}
        title={t('characters.title')}
        description={t('characters.description')}
        actions={<Badge variant="info">{t('characters.sevenBadge')}</Badge>}
      />

      <UnavailableState
        title={t('characters.unavailable.title')}
        description={t('characters.unavailable.description')}
        details={UNAVAILABLE_DETAILS.map((key) => t(key))}
      />

      <FilterBar
        label={t('characters.filter.label')}
        value={filter}
        onValueChange={setFilter}
        summary={t('filter.showing', { count: visibleCharacters.length, total: CHARACTERS.length })}
        options={[
          { value: 'all', label: t('filter.all'), count: CHARACTERS.length },
          { value: 'shareable', label: t('characters.filter.shareable'), count: countScope('shareable') },
          { value: 'private', label: t('characters.filter.private'), count: countScope('private') },
          { value: 'project', label: t('characters.filter.project'), count: countScope('project') },
        ]}
      />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {visibleCharacters.map((character) => (
          <WorkspaceCard
            key={character.key}
            icon={character.icon}
            title={t(character.name)}
            description={t(character.role)}
            badge={t(character.badge)}
            badgeVariant={character.badgeVariant}
            footer={
              <p className="text-xs leading-5 text-muted-foreground">
                {t(character.description)}
              </p>
            }
          />
        ))}
      </div>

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
