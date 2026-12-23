import { publicEnv } from './env'

export type ApiErrorKind =
  | 'network'
  | 'timeout'
  | 'unauthorized'
  | 'forbidden'
  | 'not_found'
  | 'conflict'
  | 'validation'
  | 'rate_limited'
  | 'server'
  | 'unknown'

export interface ApiErrorEnvelope {
  error?: {
    code?: string
    message?: string
    requestId?: string
  }
}

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status: number | null
  readonly code: string
  readonly requestId: string | null

  constructor(params: {
    kind: ApiErrorKind
    status: number | null
    code: string
    message: string
    requestId?: string | null
  }) {
    super(params.message)
    this.name = 'ApiError'
    this.kind = params.kind
    this.status = params.status
    this.code = params.code
    this.requestId = params.requestId ?? null
  }
}

type AccessTokenProvider = () => Promise<string | null> | string | null

let accessTokenProvider: AccessTokenProvider | null = null

export function setAccessTokenProvider(provider: AccessTokenProvider | null) {
  accessTokenProvider = provider
}

function mapStatusToKind(status: number): ApiErrorKind {
  if (status === 401) return 'unauthorized'
  if (status === 403) return 'forbidden'
  if (status === 404) return 'not_found'
  if (status === 409) return 'conflict'
  if (status === 422) return 'validation'
  if (status === 429) return 'rate_limited'
  if (status >= 500) return 'server'
  return 'unknown'
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
  timeoutMs?: number
  authenticated?: boolean
  baseUrl?: string
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const {
    body,
    timeoutMs = 15_000,
    authenticated = false,
    baseUrl = publicEnv.apiBaseUrl,
    headers: customHeaders,
    ...rest
  } = options

  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const url = `${baseUrl.replace(/\/+$/, '')}${normalizedPath}`

  const headers = new Headers(customHeaders)
  headers.set('Accept', 'application/json')

  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
  if (body !== undefined && !isFormData) {
    headers.set('Content-Type', 'application/json')
  }

  if (authenticated && accessTokenProvider) {
    const token = await accessTokenProvider()
    if (token) {
      headers.set('Authorization', `Bearer ${token}`)
    }
  }

  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(url, {
      ...rest,
      headers,
      body:
        body === undefined
          ? undefined
          : isFormData
            ? body
            : JSON.stringify(body),
      signal: controller.signal,
    })

    if (!response.ok) {
      let envelope: ApiErrorEnvelope | null = null
      try {
        envelope = (await response.json()) as ApiErrorEnvelope
      } catch {
        envelope = null
      }
      throw new ApiError({
        kind: mapStatusToKind(response.status),
        status: response.status,
        code: envelope?.error?.code ?? `HTTP_${response.status}`,
        message:
          envelope?.error?.message ??
          (response.status >= 500
            ? 'The service is temporarily unavailable. Please try again.'
            : 'The request could not be completed.'),
        requestId:
          envelope?.error?.requestId ?? response.headers.get('x-request-id'),
      })
    }

    if (response.status === 204) {
      return undefined as T
    }

    return (await response.json()) as T
  } catch (err) {
    if (err instanceof ApiError) {
      throw err
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError({
        kind: 'timeout',
        status: null,
        code: 'REQUEST_TIMEOUT',
        message: 'The request timed out. Please check your connection and retry.',
      })
    }
    throw new ApiError({
      kind: 'network',
      status: null,
      code: 'NETWORK_ERROR',
      message: 'Unable to reach the server. Please verify your connection.',
    })
  } finally {
    window.clearTimeout(timer)
  }
}

export interface HealthResponse {
  status: 'ok'
}

export function fetchApiHealth(signal?: AbortSignal) {
  return apiRequest<HealthResponse>('/health', { signal, timeoutMs: 4_000 })
}
