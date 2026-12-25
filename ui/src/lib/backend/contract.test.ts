import { describe, expect, it } from 'vitest'

import {
  ContractValidationError,
  DESKTOP_CONTRACT_VERSION,
  MAX_OPERATION_TIMEOUT_MS,
  MAX_REQUEST_BYTES,
  NOT_CONNECTED_ERROR,
  OPERATION_IDS,
  OPERATION_SPECS,
  cancelledError,
  createOperationRequest,
  createRequestId,
  errorCategoryForHttpStatus,
  isOperationId,
  operationFailure,
  unsupportedOperationError,
  validateOperationRequest,
  validateOperationResponse,
} from '@/lib/backend/contract'

describe('desktop operation contract', () => {
  it('has an explicit spec for every closed operation id and no generic invoke', () => {
    for (const id of OPERATION_IDS) {
      expect(OPERATION_SPECS[id].id).toBe(id)
      expect(OPERATION_SPECS[id].timeoutMs).toBeGreaterThan(0)
      expect(OPERATION_SPECS[id].maxTimeoutMs).toBeGreaterThanOrEqual(
        OPERATION_SPECS[id].timeoutMs,
      )
      expect(OPERATION_SPECS[id].maxTimeoutMs).toBeLessThanOrEqual(MAX_OPERATION_TIMEOUT_MS)
    }
    expect(OPERATION_IDS).not.toContain('invoke')
    expect(OPERATION_IDS).not.toContain('python.call')
    expect(isOperationId('memory.recall')).toBe(true)
    expect(isOperationId('arbitrary.method')).toBe(false)
    expect(() => createOperationRequest('arbitrary.method' as never, {})).toThrow(
      /not supported/i,
    )
  })

  it('accepts a bounded request and keeps the correlation identifier', () => {
    const request = createOperationRequest(
      'health.check',
      {},
      { requestId: 'req-12345678', timeoutMs: 1_500 },
    )

    expect(request).toEqual({
      contract_version: DESKTOP_CONTRACT_VERSION,
      operation: 'health.check',
      request_id: 'req-12345678',
      timeout_ms: 1_500,
      payload: {},
    })
    expect(validateOperationRequest(request)).toEqual(request)
    expect(createRequestId()).toMatch(/^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$/)
  })

  it('rejects an unknown version, operation, correlation id, and timeout', () => {
    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('health.check', {}),
        contract_version: '2.0',
      }),
    ).toThrow(ContractValidationError)

    const unknown = {
      contract_version: DESKTOP_CONTRACT_VERSION,
      operation: 'arbitrary.method',
      request_id: 'req-12345678',
      timeout_ms: 1_500,
      payload: {},
    }
    expect(() => validateOperationRequest(unknown)).toThrow(ContractValidationError)

    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('health.check', {}),
        request_id: 'bad id',
      }),
    ).toThrow(ContractValidationError)

    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('health.check', {}),
        timeout_ms: 3_001,
      }),
    ).toThrow(ContractValidationError)
  })

  it('rejects credentials and implicit owner/actor selection in a payload', () => {
    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('memory.recall', {}),
        payload: { query: 'porosity', token: 'secret' },
      }),
    ).toThrow(/credential or token/i)

    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('memory.recall', {}),
        payload: { query: 'porosity', owner: 'natasha' },
      }),
    ).toThrow(/owner or actor/i)

    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('memory.recall', {}),
        payload: { query: 'porosity', context: { actor: 'jarvis' } },
      }),
    ).toThrow(/owner or actor/i)
  })

  it('rejects an oversized payload before any transport exists', () => {
    expect(() =>
      validateOperationRequest({
        ...createOperationRequest('memory.remember', {}),
        payload: { content: 'x'.repeat(MAX_REQUEST_BYTES + 1) },
      }),
    ).toThrow(/exceeds/i)
  })

  it('validates success and failure responses without inventing a result', () => {
    const request = createOperationRequest(
      'health.check',
      {},
      { requestId: 'req-abcdefgh' },
    )
    const success = {
      contract_version: DESKTOP_CONTRACT_VERSION,
      operation: request.operation,
      request_id: request.request_id,
      ok: true,
      result: { status: 'ok' },
    } as const

    expect(validateOperationResponse(success, {
      operation: request.operation,
      requestId: request.request_id,
    })).toEqual(success)

    const failure = operationFailure(
      'memory.recall',
      'req-abcdefgh',
      NOT_CONNECTED_ERROR,
    )
    expect(failure.ok).toBe(false)
    expect(validateOperationResponse(failure, {
      operation: 'memory.recall',
      requestId: 'req-abcdefgh',
    })).toEqual(failure)
    expect(() =>
      validateOperationResponse({
        contract_version: DESKTOP_CONTRACT_VERSION,
        operation: 'health.check',
        request_id: 'req-abcdefgh',
        ok: true,
        result: null,
      }, { operation: 'memory.recall' }),
    ).toThrow(/does not match/i)
  })

  it('distinguishes unavailable, unauthorized, invalid, and failed without leaking a secret', () => {
    expect(errorCategoryForHttpStatus(503)).toBe('unavailable')
    expect(errorCategoryForHttpStatus(401)).toBe('unauthorized')
    expect(errorCategoryForHttpStatus(403)).toBe('unauthorized')
    expect(errorCategoryForHttpStatus(422)).toBe('invalid')
    expect(errorCategoryForHttpStatus(500)).toBe('failed')

    expect(NOT_CONNECTED_ERROR).toMatchObject({
      category: 'unavailable',
      code: 'NOT_CONNECTED',
      retryable: false,
    })
    expect(cancelledError()).toMatchObject({ category: 'failed', code: 'CANCELLED' })
    expect(unsupportedOperationError()).toMatchObject({
      category: 'invalid',
      code: 'UNSUPPORTED_OPERATION',
    })
    expect(JSON.stringify(NOT_CONNECTED_ERROR)).not.toMatch(/bearer|token=|api[_-]?key/i)
  })
})
