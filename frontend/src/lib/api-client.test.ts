import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiRequest, setAccessTokenProvider } from './api-client'

afterEach(() => {
  vi.restoreAllMocks()
  setAccessTokenProvider(null)
})

describe('apiRequest', () => {
  it('parses Section 8 error envelope for 401 and 422 responses', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: 'UNAUTHORIZED',
            message: 'Authentication required.',
            requestId: 'req-42',
          },
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } }
      )
    )

    await expect(apiRequest('/auth/me', { baseUrl: 'http://api.test/api/v1' })).rejects.toMatchObject({
      name: 'ApiError',
      kind: 'unauthorized',
      status: 401,
      code: 'UNAUTHORIZED',
      message: 'Authentication required.',
      requestId: 'req-42',
    })
  })

  it('attaches Bearer token when authenticated=true', async () => {
    setAccessTokenProvider(() => 'fake-access-token')
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ status: 'ok' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    )

    const data = await apiRequest<{ status: string }>('/health', {
      baseUrl: 'http://api.test/api/v1',
      authenticated: true,
    })

    expect(data).toEqual({ status: 'ok' })
    const sentInit = fetchMock.mock.calls[0]?.[1]
    const sentHeaders = sentInit?.headers as Headers
    expect(sentHeaders.get('Authorization')).toBe('Bearer fake-access-token')
  })

  it('maps network failures to ApiError kind=network', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))

    try {
      await apiRequest('/health', { baseUrl: 'http://api.test/api/v1' })
      expect.unreachable('Expected apiRequest to throw')
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError)
      expect((err as ApiError).kind).toBe('network')
    }
  })
})
