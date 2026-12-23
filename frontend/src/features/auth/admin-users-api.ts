import { apiRequest } from '@/lib/api-client'

export type AppRole = 'ADMIN' | 'STAFF'

export interface AdminUserSummary {
  id: string
  email: string
  full_name: string | null
  roles: AppRole[]
  is_active: boolean
  created_at: string
}

export interface PaginatedAdminUsers {
  items: AdminUserSummary[]
  total: number
  limit: number
  offset: number
}

export interface AuditLogItem {
  id: string
  actor_id: string | null
  action: string
  entity_type: string
  entity_id: string | null
  summary: string
  metadata_json: Record<string, unknown> | null
  request_id: string | null
  created_at: string
}

export interface PaginatedAuditLogs {
  items: AuditLogItem[]
  total: number
  limit: number
  offset: number
}

export function fetchAdminUsers(limit = 50, offset = 0, signal?: AbortSignal) {
  return apiRequest<PaginatedAdminUsers>(`/admin/users?limit=${limit}&offset=${offset}`, {
    authenticated: true,
    signal,
  })
}

export function assignUserRole(userId: string, body: { role: AppRole; reason: string }) {
  return apiRequest<AdminUserSummary>(`/admin/users/${encodeURIComponent(userId)}/roles`, {
    method: 'POST',
    authenticated: true,
    body,
  })
}

export function revokeUserRole(userId: string, role: AppRole, reason: string) {
  const qs = new URLSearchParams({ reason })
  return apiRequest<AdminUserSummary>(
    `/admin/users/${encodeURIComponent(userId)}/roles/${encodeURIComponent(role)}?${qs.toString()}`,
    { method: 'DELETE', authenticated: true }
  )
}

export function fetchAuditLogs(limit = 50, offset = 0, signal?: AbortSignal) {
  return apiRequest<PaginatedAuditLogs>(`/admin/audit-logs?limit=${limit}&offset=${offset}`, {
    authenticated: true,
    signal,
  })
}
