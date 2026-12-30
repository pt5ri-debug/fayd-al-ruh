import { describe, expect, it } from 'vitest'

import { OPERATION_IDS, OPERATION_SPECS, type OperationId } from '@/lib/backend/contract'
import {
  APPROVED_OPERATIONS,
  contractAllowsExposure,
  isApprovedOperation,
  OWNER_EXCLUDED_OPERATIONS,
  WITHHELD_OPERATIONS,
} from '@/lib/runtime/approved'

function contractExposable(): OperationId[] {
  return OPERATION_IDS.filter((operation) => contractAllowsExposure(operation))
}

describe('approved operation set', () => {
  it('is exactly what the versioned contract allows to be exposed', () => {
    expect([...APPROVED_OPERATIONS].sort()).toEqual(contractExposable().sort())
  })

  it('contains twelve read-only operations', () => {
    expect(APPROVED_OPERATIONS).toHaveLength(12)
    for (const operation of APPROVED_OPERATIONS) {
      const spec = OPERATION_SPECS[operation]
      expect(spec.readOnly).toBe(true)
      expect(spec.requiresAuthentication).toBe(false)
      expect(spec.ownerPolicy).toBe('none')
      expect(spec.path.startsWith('/api/')).toBe(true)
    }
  })

  it('excludes every owner-scoped, audited, identity, and Local API operation', () => {
    const withheld = [
      'memory.recall',
      'memory.remember',
      'memory.read',
      'memory.correct',
      'memory.archive',
      'memory.promote',
      'audit.list',
      'characters.list',
      'localApi.status',
      'localApi.start',
      'localApi.stop',
      'localApi.token.provision',
      'localApi.token.rotate',
    ] as const
    for (const operation of withheld) {
      expect(APPROVED_OPERATIONS as readonly string[]).not.toContain(operation)
    }
  })

  it('excludes the operation the owner decision D-C withdrew', () => {
    expect(APPROVED_OPERATIONS as readonly string[]).not.toContain('knowledge.search')
    expect(isApprovedOperation('knowledge.search')).toBe(false)
    expect(contractAllowsExposure('knowledge.search')).toBe(false)
    expect(OWNER_EXCLUDED_OPERATIONS as readonly string[]).toContain('knowledge.search')
    const entry = WITHHELD_OPERATIONS.find((item) => item.operation === 'knowledge.search')
    expect(entry?.reasonKey).toBe('runtime.withheld.ownerDecision')
  })

  it('names every withheld operation with a reason, and keeps that list disjoint', () => {
    const withheld = WITHHELD_OPERATIONS.map((entry) => entry.operation)
    expect(new Set(withheld).size).toBe(withheld.length)
    for (const operation of withheld) {
      expect(APPROVED_OPERATIONS as readonly string[]).not.toContain(operation)
    }
    expect(WITHHELD_OPERATIONS.length).toBe(OPERATION_IDS.length - APPROVED_OPERATIONS.length)
  })

  it('has no wildcard or generic invoke entry', () => {
    const values = [...APPROVED_OPERATIONS, ...WITHHELD_OPERATIONS.map((entry) => entry.operation)]
    expect(values as readonly string[]).not.toContain('*')
    expect(values as readonly string[]).not.toContain('invoke')
    expect(values as readonly string[]).not.toContain('ipc')
  })

  it('recognises only the approved ids', () => {
    expect(isApprovedOperation('app.info')).toBe(true)
    expect(isApprovedOperation('memory.recall')).toBe(false)
    expect(isApprovedOperation('localApi.start')).toBe(false)
    expect(isApprovedOperation('anything.else')).toBe(false)
    expect(isApprovedOperation(undefined)).toBe(false)
  })
})
