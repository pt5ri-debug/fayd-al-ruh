import {
  BrainCircuit,
  GraduationCap,
  LayoutDashboard,
  MessagesSquare,
  PanelsTopLeft,
  Settings2,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'

import type { TranslationKey } from '@/lib/i18n/translations'

export type WorkspaceId =
  | 'home'
  | 'conversation'
  | 'memory'
  | 'learning'
  | 'characters'
  | 'studios'
  | 'settings'

export interface WorkspaceDefinition {
  id: WorkspaceId
  labelKey: TranslationKey
  descriptionKey: TranslationKey
  icon: LucideIcon
}

export interface WorkspaceGroup {
  key: string
  labelKey: TranslationKey
  items: readonly WorkspaceDefinition[]
}

export const WORKSPACE_GROUPS: readonly WorkspaceGroup[] = [
  {
    key: 'workspace',
    labelKey: 'nav.group.workspace',
    items: [
      {
        id: 'home',
        labelKey: 'nav.home',
        descriptionKey: 'nav.home.description',
        icon: LayoutDashboard,
      },
      {
        id: 'conversation',
        labelKey: 'nav.conversation',
        descriptionKey: 'nav.conversation.description',
        icon: MessagesSquare,
      },
    ],
  },
  {
    key: 'knowledge',
    labelKey: 'nav.group.knowledge',
    items: [
      {
        id: 'memory',
        labelKey: 'nav.memory',
        descriptionKey: 'nav.memory.description',
        icon: BrainCircuit,
      },
      {
        id: 'learning',
        labelKey: 'nav.learning',
        descriptionKey: 'nav.learning.description',
        icon: GraduationCap,
      },
    ],
  },
  {
    key: 'characters',
    labelKey: 'nav.group.characters',
    items: [
      {
        id: 'characters',
        labelKey: 'nav.characters',
        descriptionKey: 'nav.characters.description',
        icon: UsersRound,
      },
    ],
  },
  {
    key: 'system',
    labelKey: 'nav.group.system',
    items: [
      {
        id: 'studios',
        labelKey: 'nav.studios',
        descriptionKey: 'nav.studios.description',
        icon: PanelsTopLeft,
      },
      {
        id: 'settings',
        labelKey: 'nav.settings',
        descriptionKey: 'nav.settings.description',
        icon: Settings2,
      },
    ],
  },
]

export const WORKSPACES: readonly WorkspaceDefinition[] = WORKSPACE_GROUPS.flatMap(
  (group) => group.items,
)

export function workspaceById(id: WorkspaceId): WorkspaceDefinition {
  return WORKSPACES.find((workspace) => workspace.id === id) ?? WORKSPACES[0]
}
