import { Gauge, Info, Settings2, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

import { AppInfoPanel, RuntimeFeaturesPanel } from '@/components/app-runtime'
import { BackendHealthPanel } from '@/components/backend-health'
import { CapabilityStatusPanel } from '@/components/capability-status'
import { PreferencesForm } from '@/components/preferences-form'
import { RuntimeDiagnosticsCard } from '@/components/runtime-diagnostics'
import { RuntimeModeCard } from '@/components/runtime-mode'
import { WITHHELD_OPERATIONS } from '@/lib/runtime/approved'
import { WorkspacePage } from '@/components/layout/workspace-page'
import { WorkspaceSection } from '@/components/layout/workspace-section'
import { ReadModelBadge, ReadModelCard, ReadModelRows } from '@/components/workspace-read-model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsTrigger } from '@/components/ui/tabs'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { APP_STACK, APP_VERSION } from '@/app/config'
import { CAPABILITIES } from '@/lib/backend/capabilities'
import { useDesktopResource } from '@/lib/backend/use-desktop-resource'
import {
  loadSettingsStatus,
  type LocalApiState,
} from '@/lib/backend/workspace-read-models'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, type TranslationKey } from '@/lib/i18n/translations'

const BOUNDARIES: readonly TranslationKey[] = [
  'settings.boundaries.navigation',
  'settings.boundaries.noDatabase',
  'settings.boundaries.noToken',
  'settings.boundaries.natasha',
]

const LOCAL_API_STATE_KEYS: Readonly<Record<LocalApiState, TranslationKey>> = {
  disabled: 'readmodel.localApi.disabled',
  stopped: 'readmodel.localApi.stopped',
  running: 'readmodel.localApi.running',
  starting: 'readmodel.localApi.starting',
  stopping: 'readmodel.localApi.stopping',
  unavailable: 'readmodel.localApi.unavailable',
  failed: 'readmodel.localApi.failed',
}

function SettingsStatusPanel() {
  const { t } = useI18n()
  const resource = useDesktopResource(loadSettingsStatus)
  const data = resource.data
  return (
    <ReadModelCard
      title={t('settings.runtime.title')}
      description={t('settings.runtime.description')}
      status={resource.status}
      checkedAt={resource.checkedAt}
      lastSuccessAt={resource.lastSuccessAt}
      error={resource.error}
      hasData={data !== null}
      onRefresh={() => void resource.refresh()}
    >
      {data ? (
        <div className="space-y-4">
          <ReadModelRows
            rows={[
              {
                label: t('settings.runtime.localApi'),
                value: t(LOCAL_API_STATE_KEYS[data.local_api.state]),
              },
              {
                label: t('settings.runtime.localApiEnabled'),
                value: data.local_api.enabled ? t('readmodel.yes') : t('readmodel.no'),
              },
              {
                label: t('settings.runtime.localApiEndpoint'),
                value:
                  data.local_api.config_valid && data.local_api.host
                    ? `${data.local_api.host}:${data.local_api.port}`
                    : t('readmodel.notAvailable'),
                mono: true,
              },
              {
                label: t('settings.runtime.token'),
                value: data.local_api.token_valid
                  ? t('readmodel.token.valid')
                  : data.local_api.token_provisioned
                    ? t('readmodel.token.invalid')
                    : t('readmodel.token.missing'),
              },
              {
                label: t('settings.runtime.features'),
                value: formatMessage(t('app.features.summary'), {
                  available: data.features.available,
                  total: data.features.total,
                }),
              },
            ]}
          />
          <div>
            <p className="mb-2 text-sm font-medium">{t('settings.runtime.data')}</p>
            <div className="flex flex-wrap gap-2">
              <ReadModelBadge
                label={`${t('settings.runtime.dataRoot')}: ${t(data.data.data_root_present ? 'readmodel.present' : 'readmodel.absent')}`}
                tone={data.data.data_root_present ? 'success' : 'warning'}
              />
              <ReadModelBadge
                label={`${t('settings.runtime.memoryStore')}: ${t(data.data.memory_store_present ? 'readmodel.present' : 'readmodel.absent')}`}
                tone={data.data.memory_store_present ? 'success' : 'outline'}
              />
              <ReadModelBadge
                label={`${t('settings.runtime.learningStore')}: ${t(data.data.learning_store_present ? 'readmodel.present' : 'readmodel.absent')}`}
                tone={data.data.learning_store_present ? 'success' : 'outline'}
              />
              <ReadModelBadge
                label={`${t('settings.runtime.knowledgeBase')}: ${t(data.data.knowledge_base_present ? 'readmodel.present' : 'readmodel.absent')}`}
                tone={data.data.knowledge_base_present ? 'success' : 'outline'}
              />
            </div>
          </div>
        </div>
      ) : null}
    </ReadModelCard>
  )
}

export interface SettingsWorkspaceProps {
  onOpenAbout: () => void
}

type SettingsTab = 'preferences' | 'runtime' | 'capabilities' | 'about'

export function SettingsWorkspace({ onOpenAbout }: SettingsWorkspaceProps) {
  const { t } = useI18n()
  const [tab, setTab] = useState<SettingsTab>('preferences')

  return (
    <WorkspacePage
      id="settings"
      eyebrow={t('settings.eyebrow')}
      title={t('settings.title')}
      description={t('settings.description')}
      actions={
        <Button type="button" variant="outline" onClick={onOpenAbout}>
          <Info aria-hidden="true" />
          {t('settings.aboutAction')}
        </Button>
      }
    >
      <Tabs
        label={t('settings.tabs.label')}
        value={tab}
        onValueChange={(value) => setTab(value as SettingsTab)}
        list={
          <>
            <TabsTrigger value="preferences" icon={<Settings2 className="size-4" aria-hidden="true" />}>
              {t('settings.tab.preferences')}
            </TabsTrigger>
            <TabsTrigger value="runtime" icon={<Gauge className="size-4" aria-hidden="true" />}>
              {t('settings.tab.runtime')}
            </TabsTrigger>
            <TabsTrigger value="capabilities" icon={<ShieldCheck className="size-4" aria-hidden="true" />}>
              {t('settings.tab.capabilities')}
            </TabsTrigger>
            <TabsTrigger value="about" icon={<Info className="size-4" aria-hidden="true" />}>
              {t('settings.tab.about')}
            </TabsTrigger>
          </>
        }
      >
        <TabsContent value="preferences">
          <WorkspaceSection title={t('section.preferences')}>
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(18rem,0.9fr)]">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Settings2 className="size-4 text-primary" aria-hidden="true" />
                  <CardTitle>{t('settings.interface.title')}</CardTitle>
                </div>
                <CardDescription>{t('settings.interface.description')}</CardDescription>
              </CardHeader>
              <CardContent>
                <PreferencesForm />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                  <CardTitle>{t('settings.boundaries.title')}</CardTitle>
                </div>
                <CardDescription>{t('settings.boundaries.description')}</CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2.5 text-sm leading-6 text-muted-foreground">
                  {BOUNDARIES.map((key) => (
                    <li key={key} className="flex gap-2">
                      <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" aria-hidden="true" />
                      <span>{t(key)}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          </div>
          </WorkspaceSection>
        </TabsContent>

        <TabsContent value="runtime">
          <WorkspaceSection title={t('section.runtime')}>
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(18rem,0.9fr)]">
            <div className="space-y-6">
              <RuntimeModeCard />
              <BackendHealthPanel />
              <SettingsStatusPanel />
              <RuntimeDiagnosticsCard />
            </div>
            <div className="space-y-6">
              <AppInfoPanel />
              <RuntimeFeaturesPanel />
            </div>
          </div>
          </WorkspaceSection>
        </TabsContent>

        <TabsContent value="capabilities">
          <WorkspaceSection
            title={t('capability.map.title')}
            description={t('capability.map.description')}
          >
            <CapabilityStatusPanel capabilities={CAPABILITIES} />
            <p className="text-xs leading-5 text-muted-foreground">{t('capability.map.note')}</p>
            <Card>
              <CardHeader>
                <CardTitle>{t('runtime.withheld.title')}</CardTitle>
                <CardDescription>{t('runtime.withheld.description')}</CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="grid gap-2 text-sm md:grid-cols-2">
                  {WITHHELD_OPERATIONS.map((entry) => (
                    <li
                      key={entry.operation}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-muted/20 p-3"
                    >
                      <code className="font-mono text-xs text-identifier">{entry.operation}</code>
                      <Badge variant="outline">{t(entry.reasonKey)}</Badge>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          </WorkspaceSection>
        </TabsContent>

        <TabsContent value="about">
          <WorkspaceSection title={t('section.about')}>
          <Card>
            <CardHeader>
              <CardTitle>{t('settings.frontend.title')}</CardTitle>
              <CardDescription>{t('settings.frontend.description')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex items-center justify-between gap-4 border-b pb-2">
                <span className="text-muted-foreground">{t('settings.frontend.version')}</span>
                <span className="font-mono text-identifier">{APP_VERSION}</span>
              </div>
              <div className="flex items-start justify-between gap-4">
                <span className="text-muted-foreground">{t('about.stack')}</span>
                <span className="min-w-0 break-words text-end">{APP_STACK}</span>
              </div>
            </CardContent>
          </Card>
          </WorkspaceSection>
        </TabsContent>
      </Tabs>

      <WorkspaceSection
        title={t('section.boundaries')}
        description={t('settings.boundaries.description')}
      >
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <ReadModelBadge label={t('settings.boundaries.title')} tone="outline" />
            </div>
            <CardDescription>{t('footer.note')}</CardDescription>
          </CardHeader>
        </Card>
      </WorkspaceSection>
    </WorkspacePage>
  )
}
