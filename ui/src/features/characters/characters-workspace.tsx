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
import { ReadModelCard } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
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

function countScope(rows: readonly CharacterCatalogEntry[], scope: CharacterScope): number {
  return rows.filter((character) => character.scope === scope).length
}

export function CharactersWorkspace() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadCharacterCatalog)
  const rows = resource.data ?? []
  const [filter, setFilter] = useState<CastFilter>('all')
  const visibleCharacters = rows.filter(
    (character) => filter === 'all' || character.scope === filter,
  )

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
              summary={formatMessage(t('filter.showing'), {
                count: visibleCharacters.length,
                total: rows.length,
              })}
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
                      <div className="space-y-2">
                        <p className="text-xs leading-5 text-muted-foreground">
                          {t(meta.description)}
                        </p>
                        <Badge variant={character.scope === 'private' ? 'warning' : 'outline'}>
                          {t(SCOPE_LABEL_KEYS[character.scope])}
                        </Badge>
                      </div>
                    }
                  />
                )
              })}
            </div>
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
