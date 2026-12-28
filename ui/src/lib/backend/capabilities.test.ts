import { describe, expect, it } from 'vitest'

import { WORKSPACES } from '@/app/workspaces'
import {
  CAPABILITIES,
  CAPABILITY_CLASSIFICATIONS,
  capabilitiesForWorkspace,
  capabilityById,
  capabilityWorkspaces,
  classificationCounts,
  highestClassification,
} from '@/lib/backend/capabilities'
import { OPERATION_IDS, OPERATION_SPECS } from '@/lib/backend/contract'

describe('workspace capability map', () => {
  it('covers all seven workspaces and every capability has a stable id', () => {
    const workspaceIds = new Set(WORKSPACES.map((workspace) => workspace.id))
    expect(new Set(capabilityWorkspaces())).toEqual(workspaceIds)
    expect(new Set(CAPABILITIES.map((item) => item.workspace))).toEqual(workspaceIds)

    for (const workspace of capabilityWorkspaces()) {
      expect(capabilitiesForWorkspace(workspace).length).toBeGreaterThan(0)
    }
    expect(new Set(CAPABILITIES.map((item) => item.id)).size).toBe(CAPABILITIES.length)
  })

  it('uses only explicit operation ids that have a real contract specification', () => {
    for (const capability of CAPABILITIES) {
      if (capability.operation === null) continue
      expect(OPERATION_IDS).toContain(capability.operation)
      expect(OPERATION_SPECS[capability.operation].id).toBe(capability.operation)
    }
    expect(CAPABILITIES.some((item) => item.operation === ('invoke' as never))).toBe(false)
  })

  it('classifies the measured backend honestly', () => {
    expect(capabilityById('home.health')).toMatchObject({
      operation: 'health.check',
      classification: 'SAFE_TO_INTEGRATE',
      requiresActor: false,
      ownerScoped: false,
      approvalGate: 'none',
      live: true,
    })
    expect(CAPABILITIES.filter((item) => item.live === true)).toHaveLength(13)
    expect(capabilityById('home.readiness')).toMatchObject({
      operation: 'health.ready',
      classification: 'SAFE_TO_INTEGRATE',
      requiresActor: false,
      ownerScoped: false,
      approvalGate: 'none',
      live: true,
    })
    expect(capabilityById('settings.app-info')).toMatchObject({
      operation: 'app.info',
      classification: 'SAFE_TO_INTEGRATE',
      live: true,
    })
    expect(capabilityById('settings.runtime-features')).toMatchObject({
      operation: 'app.features',
      classification: 'SAFE_TO_INTEGRATE',
      live: true,
    })
    expect(capabilityById('characters.identities')).toMatchObject({
      operation: 'characters.list',
      classification: 'CONTRACT_READY_APPROVAL_REQUIRED',
      requiresActor: true,
      ownerScoped: false,
    })
    expect(capabilityById('memory.recall')).toMatchObject({
      operation: 'memory.recall',
      classification: 'BLOCKED_BY_D07',
      ownerScoped: true,
      approvalGate: 'D-07',
    })
    expect(capabilityById('conversation.ask')).toMatchObject({
      operation: null,
      classification: 'NOT_IMPLEMENTED',
    })
    expect(capabilityById('studios.romance')).toMatchObject({
      operation: null,
      classification: 'BLOCKED_BY_D07',
    })
  })

  it('never marks an owner-scoped capability safe without a gate', () => {
    for (const capability of CAPABILITIES) {
      if (capability.classification === 'SAFE_TO_INTEGRATE') {
        expect(capability.requiresActor).toBe(false)
        expect(capability.ownerScoped).toBe(false)
        expect(capability.approvalGate).toBe('none')
      }
      if (capability.classification === 'BLOCKED_BY_D07') {
        expect(capability.approvalGate).toBe('D-07')
      }
      if (capability.classification === 'NOT_IMPLEMENTED') {
        expect(capability.operation).toBeNull()
      }
    }
  })

  it('counts and ranks classifications deterministically', () => {
    const counts = classificationCounts()
    expect(Object.keys(counts)).toEqual([...CAPABILITY_CLASSIFICATIONS])
    expect(counts.SAFE_TO_INTEGRATE).toBe(13)
    expect(counts.CONTRACT_READY_APPROVAL_REQUIRED).toBeGreaterThan(0)
    expect(counts.BLOCKED_BY_D07).toBeGreaterThan(0)
    expect(counts.NOT_IMPLEMENTED).toBeGreaterThan(0)
    expect(Object.values(counts).reduce((total, value) => total + value, 0)).toBe(
      CAPABILITIES.length,
    )

    expect(highestClassification([])).toBeNull()
    expect(highestClassification(capabilitiesForWorkspace('home'))).toBe('SAFE_TO_INTEGRATE')
    expect(highestClassification(capabilityById('home.health') ? [capabilityById('home.health')!] : [])).toBe(
      'SAFE_TO_INTEGRATE',
    )
  })
})
