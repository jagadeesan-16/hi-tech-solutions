import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Shield, Trash2, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  assignUserRole,
  fetchAdminUsers,
  fetchAuditLogs,
  revokeUserRole,
  type AdminUserSummary,
  type AppRole,
} from './admin-users-api'

type Tab = 'users' | 'audit'

export function AdminUsersPage() {
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('users')
  const [auditOffset, setAuditOffset] = useState(0)
  const auditLimit = 25

  const [actionError, setActionError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)

  const [grantOpen, setGrantOpen] = useState(false)
  const [grantUserId, setGrantUserId] = useState('')
  const [grantRole, setGrantRole] = useState<AppRole>('STAFF')
  const [grantReason, setGrantReason] = useState('')

  const [revokeTarget, setRevokeTarget] = useState<{ user: AdminUserSummary; role: AppRole } | null>(null)
  const [revokeReason, setRevokeReason] = useState('')

  const usersQuery = useQuery({
    queryKey: ['admin-users'],
    queryFn: ({ signal }) => fetchAdminUsers(100, 0, signal),
    retry: false,
  })

  const auditQuery = useQuery({
    queryKey: ['admin-audit-logs', auditOffset],
    queryFn: ({ signal }) => fetchAuditLogs(auditLimit, auditOffset, signal),
    enabled: tab === 'audit',
    retry: false,
  })

  const invalidate = () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: ['admin-users'] }),
      qc.invalidateQueries({ queryKey: ['admin-audit-logs'] }),
    ])

  const grantMut = useMutation({
    mutationFn: () =>
      assignUserRole(grantUserId.trim(), {
        role: grantRole,
        reason: grantReason.trim(),
      }),
    onSuccess: async (user) => {
      setActionError(null)
      setActionSuccess(`Assigned ${grantRole} role to ${user.email}.`)
      setGrantOpen(false)
      setGrantUserId('')
      setGrantReason('')
      await invalidate()
    },
    onError: (err) => {
      setActionSuccess(null)
      setActionError(err instanceof Error ? err.message : 'Failed to assign role.')
    },
  })

  const revokeMut = useMutation({
    mutationFn: () => {
      if (!revokeTarget) throw new Error('No target role selected.')
      return revokeUserRole(revokeTarget.user.id, revokeTarget.role, revokeReason.trim())
    },
    onSuccess: async (user) => {
      setActionError(null)
      setActionSuccess(`Revoked ${revokeTarget?.role ?? ''} role from ${user.email}.`)
      setRevokeTarget(null)
      setRevokeReason('')
      await invalidate()
    },
    onError: (err) => {
      setActionSuccess(null)
      setActionError(err instanceof Error ? err.message : 'Failed to revoke role.')
    },
  })

  const totalAudit = auditQuery.data?.total ?? 0
  const canPrevAudit = auditOffset > 0
  const canNextAudit = auditOffset + auditLimit < totalAudit

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <Link to="/admin" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden="true" />
        Admin Console
      </Link>

      <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">Users &amp; Audit Logs</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage <code className="text-foreground">ADMIN</code> / <code className="text-foreground">STAFF</code> role assignments
            (last active admin is protected) and inspect the immutable security audit trail.
          </p>
        </div>
        {tab === 'users' ? (
          <Button
            onClick={() => {
              setActionError(null)
              setGrantOpen(true)
            }}
          >
            <UserPlus className="size-4" aria-hidden="true" />
            <span>Grant Role</span>
          </Button>
        ) : null}
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        <Button
          variant={tab === 'users' ? 'default' : 'outline'}
          onClick={() => {
            setTab('users')
            setActionError(null)
          }}
        >
          Users &amp; Roles ({usersQuery.data?.total ?? 0})
        </Button>
        <Button
          variant={tab === 'audit' ? 'default' : 'outline'}
          onClick={() => {
            setTab('audit')
            setActionError(null)
          }}
        >
          Audit Logs
        </Button>
      </div>

      {actionError ? (
        <p role="alert" className="mt-4 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {actionError}
        </p>
      ) : null}
      {actionSuccess ? (
        <p role="status" className="mt-4 rounded-md border border-primary/40 bg-accent/30 px-3 py-2 text-sm text-foreground">
          {actionSuccess}
        </p>
      ) : null}

      {tab === 'users' ? (
        <div className="mt-6 space-y-4">
          {usersQuery.isLoading ? (
            <Skeleton className="h-36 w-full" />
          ) : usersQuery.isError ? (
            <Card className="border-destructive/40 bg-destructive/5">
              <CardHeader>
                <CardTitle>Could not load users</CardTitle>
                <CardDescription>
                  {usersQuery.error instanceof Error ? usersQuery.error.message : 'ADMIN role required.'}
                </CardDescription>
              </CardHeader>
            </Card>
          ) : usersQuery.data?.items.length === 0 ? (
            <p className="text-sm text-muted-foreground">No admin or staff profiles found.</p>
          ) : (
            usersQuery.data?.items.map((u) => (
              <Card key={u.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{u.full_name || u.email}</CardTitle>
                      <CardDescription>
                        {u.email} • <code className="text-xs">{u.id}</code>
                      </CardDescription>
                    </div>
                    <Badge variant={u.is_active ? 'default' : 'secondary'}>
                      {u.is_active ? 'Active' : 'Inactive'}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <div className="flex flex-wrap items-center gap-2">
                    {u.roles.length === 0 ? (
                      <Badge variant="outline">No Active Roles</Badge>
                    ) : (
                      u.roles.map((role) => (
                        <div key={role} className="inline-flex items-center gap-1">
                          <Badge variant="outline" className="gap-1">
                            <Shield className="size-3" aria-hidden="true" />
                            <span>{role}</span>
                          </Badge>
                          <Button
                            size="icon"
                            variant="ghost"
                            aria-label={`Revoke ${role} from ${u.email}`}
                            className="size-7 text-muted-foreground hover:text-destructive"
                            onClick={() => {
                              setRevokeTarget({ user: u, role })
                              setRevokeReason('')
                              setActionError(null)
                            }}
                          >
                            <Trash2 className="size-3.5" aria-hidden="true" />
                          </Button>
                        </div>
                      ))
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setGrantUserId(u.id)
                      setGrantRole(u.roles.includes('ADMIN') ? 'STAFF' : 'ADMIN')
                      setGrantReason('')
                      setActionError(null)
                      setGrantOpen(true)
                    }}
                  >
                    Assign Role
                  </Button>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      ) : (
        <div className="mt-6 space-y-4">
          {auditQuery.isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : auditQuery.isError ? (
            <Card className="border-destructive/40 bg-destructive/5">
              <CardHeader>
                <CardTitle>Could not load audit logs</CardTitle>
                <CardDescription>
                  {auditQuery.error instanceof Error ? auditQuery.error.message : 'ADMIN role required.'}
                </CardDescription>
              </CardHeader>
            </Card>
          ) : auditQuery.data?.items.length === 0 ? (
            <p className="text-sm text-muted-foreground">No audit events recorded yet.</p>
          ) : (
            <>
              <div className="overflow-x-auto rounded-lg border border-border">
                <table className="w-full min-w-[680px] text-left text-sm">
                  <thead className="border-b border-border bg-muted/50 text-xs uppercase text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">Time</th>
                      <th className="px-4 py-3 font-medium">Action</th>
                      <th className="px-4 py-3 font-medium">Entity</th>
                      <th className="px-4 py-3 font-medium">Summary</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {auditQuery.data?.items.map((entry) => (
                      <tr key={entry.id} className="align-top hover:bg-muted/20">
                        <td className="whitespace-nowrap px-4 py-3 text-xs text-muted-foreground">
                          {new Date(entry.created_at).toLocaleString('en-IN')}
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant="outline" className="font-mono text-xs">
                            {entry.action}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {entry.entity_type}
                          {entry.entity_id ? ` (${entry.entity_id.slice(0, 8)})` : ''}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          <p>{entry.summary}</p>
                          {entry.metadata_json && Object.keys(entry.metadata_json).length > 0 ? (
                            <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                              {JSON.stringify(entry.metadata_json)}
                            </p>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>
                  Showing {auditOffset + 1}–{Math.min(auditOffset + auditLimit, totalAudit)} of {totalAudit}
                </span>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!canPrevAudit}
                    onClick={() => setAuditOffset((o) => Math.max(0, o - auditLimit))}
                  >
                    Previous
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!canNextAudit}
                    onClick={() => setAuditOffset((o) => o + auditLimit)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* Grant Role dialog */}
      <Dialog open={grantOpen} onOpenChange={setGrantOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Grant ADMIN or STAFF Role</DialogTitle>
            <DialogDescription>
              User must already exist in Supabase Auth / profiles. Action is recorded in audit logs.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              grantMut.mutate()
            }}
          >
            <div className="space-y-1">
              <label htmlFor="grant-uid" className="text-xs font-medium">User UUID</label>
              <Input
                id="grant-uid"
                required
                placeholder="f4321293-..."
                value={grantUserId}
                onChange={(e) => setGrantUserId(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="grant-role" className="text-xs font-medium">Role</label>
              <select
                id="grant-role"
                value={grantRole}
                onChange={(e) => setGrantRole(e.target.value as AppRole)}
                className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
              >
                <option value="STAFF">STAFF</option>
                <option value="ADMIN">ADMIN</option>
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="grant-reason" className="text-xs font-medium">Reason (required for audit log)</label>
              <Input
                id="grant-reason"
                required
                minLength={3}
                maxLength={300}
                placeholder="e.g., Added technician for repair operations"
                value={grantReason}
                onChange={(e) => setGrantReason(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setGrantOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={grantMut.isPending}>Assign Role</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Revoke Role dialog */}
      <Dialog open={Boolean(revokeTarget)} onOpenChange={(o) => !o && setRevokeTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Revoke {revokeTarget?.role} Role</DialogTitle>
            <DialogDescription>
              Remove {revokeTarget?.role} from {revokeTarget?.user.email}. The server blocks removing the last active ADMIN.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              revokeMut.mutate()
            }}
          >
            <div className="space-y-1">
              <label htmlFor="revoke-reason" className="text-xs font-medium">Reason (required for audit log)</label>
              <Input
                id="revoke-reason"
                required
                minLength={3}
                maxLength={300}
                placeholder="e.g., Staff member offboarded"
                value={revokeReason}
                onChange={(e) => setRevokeReason(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setRevokeTarget(null)}>Cancel</Button>
              <Button type="submit" variant="destructive" disabled={revokeMut.isPending}>Revoke Role</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  )
}
