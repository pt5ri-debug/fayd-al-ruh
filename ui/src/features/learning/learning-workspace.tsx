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

import { PageHeader, SectionHeading } from '@/components/layout/page-header'
import { WorkspaceCard } from '@/components/layout/workspace-card'
import { Badge } from '@/components/ui/badge'
import { UnavailableState } from '@/components/ui/states'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { TranslationKey } from '@/lib/i18n/translations'

const LEARNING_CAPABILITIES: readonly {
  key: string
  icon: LucideIcon
  title: TranslationKey
  description: TranslationKey
  badge: TranslationKey
}[] = [
  {
    key: 'curriculum',
    icon: LibraryBig,
    title: 'learning.curriculum.title',
    description: 'learning.curriculum.description',
    badge: 'learning.curriculum.badge',
  },
  {
    key: 'evaluation',
    icon: ClipboardCheck,
    title: 'learning.evaluation.title',
    description: 'learning.evaluation.description',
    badge: 'learning.evaluation.badge',
  },
  {
    key: 'training',
    icon: GraduationCap,
    title: 'learning.training.title',
    description: 'learning.training.description',
    badge: 'learning.training.badge',
  },
  {
    key: 'continuous',
    icon: Repeat2,
    title: 'learning.continuous.title',
    description: 'learning.continuous.description',
    badge: 'learning.continuous.badge',
  },
  {
    key: 'study',
    icon: Sparkles,
    title: 'learning.study.title',
    description: 'learning.study.description',
    badge: 'learning.study.badge',
  },
  {
    key: 'consolidation',
    icon: BrainCircuit,
    title: 'learning.consolidation.title',
    description: 'learning.consolidation.description',
    badge: 'learning.consolidation.badge',
  },
]

const LOOP_STEPS: readonly { key: string; title: TranslationKey; description: TranslationKey }[] = [
  { key: 'capture', title: 'learning.loop.capture.title', description: 'learning.loop.capture.description' },
  { key: 'review', title: 'learning.loop.review.title', description: 'learning.loop.review.description' },
  { key: 'measure', title: 'learning.loop.measure.title', description: 'learning.loop.measure.description' },
  { key: 'consolidate', title: 'learning.loop.consolidate.title', description: 'learning.loop.consolidate.description' },
]

const UNAVAILABLE_DETAILS: readonly TranslationKey[] = [
  'learning.unavailable.noTraining',
  'learning.unavailable.noResults',
  'learning.unavailable.noModel',
]

export function LearningWorkspace() {
  const { t } = useI18n()

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={t('learning.eyebrow')}
        title={t('learning.title')}
        description={t('learning.description')}
        actions={<Badge variant="warning">{t('learning.notConnectedBadge')}</Badge>}
      />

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
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {LEARNING_CAPABILITIES.map((capability) => (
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
