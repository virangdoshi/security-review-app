'use client'

import { FormEvent, useCallback, useEffect, useState } from 'react'
import { apiJson } from '@/lib/apiClient'

type AdminUser = {
  id: string
  email: string
  name: string
  role: string
  is_superuser: boolean
  is_active: boolean
  created_at?: string | null
  last_login?: string | null
}

type AuditRow = {
  id: string
  action: string
  actor_user_id?: string | null
  resource_id?: string | null
  created_at?: string | null
}

export default function AdminUsersSettings() {
  const [users, setUsers] = useState<AdminUser[]>([])
  const [audit, setAudit] = useState<AuditRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [togglingId, setTogglingId] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [isSuperuser, setIsSuperuser] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [userData, auditData] = await Promise.all([
        apiJson<AdminUser[]>('/api/users'),
        apiJson<AuditRow[]>('/api/users/audit?limit=25').catch(() => []),
      ])
      setUsers(Array.isArray(userData) ? userData : [])
      setAudit(Array.isArray(auditData) ? auditData : [])
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load users')
      setUsers([])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const onCreate = async (e: FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      await apiJson('/api/users', {
        method: 'POST',
        body: JSON.stringify({
          email: email.trim(),
          password,
          name: name.trim() || undefined,
          is_superuser: isSuperuser,
        }),
      })
      setEmail('')
      setPassword('')
      setName('')
      setIsSuperuser(false)
      setSuccess('User created')
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Create failed')
    } finally {
      setSaving(false)
    }
  }

  const setActive = async (u: AdminUser, is_active: boolean) => {
    setTogglingId(u.id)
    setError(null)
    setSuccess(null)
    try {
      await apiJson(`/api/users/${u.id}/active`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active }),
      })
      setSuccess(is_active ? `Activated ${u.email}` : `Deactivated ${u.email}`)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed')
    } finally {
      setTogglingId(null)
    }
  }

  return (
    <div className="p-5 space-y-5">
      <div>
        <h2 className="text-sm font-semibold text-fg">Users</h2>
        <p className="mt-0.5 text-xs text-fg-muted">
          Create and activate accounts for your team (superuser only).
        </p>
      </div>

      <form onSubmit={onCreate} className="space-y-3 rounded border border-border p-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs text-fg-muted mb-1">Email</label>
            <input
              className="input w-full"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs text-fg-muted mb-1">Name</label>
            <input
              className="input w-full"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div>
            <label className="block text-xs text-fg-muted mb-1">Password (≥12 chars)</label>
            <input
              className="input w-full"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={12}
              required
            />
          </div>
          <div className="flex items-end">
            <label className="flex items-center gap-2 text-sm text-fg">
              <input
                type="checkbox"
                checked={isSuperuser}
                onChange={(e) => setIsSuperuser(e.target.checked)}
              />
              Make superuser
            </label>
          </div>
        </div>
        {error && <p className="text-sm text-red-500">{error}</p>}
        {success && <p className="text-sm text-green-600">{success}</p>}
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? 'Creating…' : 'Create user'}
        </button>
      </form>

      <div>
        <h3 className="text-xs font-semibold text-fg-muted uppercase tracking-wide mb-2">
          Existing users
        </h3>
        {loading ? (
          <p className="text-sm text-fg-muted">Loading…</p>
        ) : users.length === 0 ? (
          <p className="text-sm text-fg-muted">No users found.</p>
        ) : (
          <ul className="divide-y divide-border rounded border border-border">
            {users.map((u) => (
              <li key={u.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                <div className="min-w-0">
                  <div className="font-medium text-fg truncate">{u.email}</div>
                  <div className="text-xs text-fg-muted">
                    {u.name}
                    {' · '}
                    {u.is_superuser ? 'superuser' : u.role}
                    {!u.is_active ? ' · inactive' : ''}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary text-xs shrink-0"
                  disabled={togglingId === u.id}
                  onClick={() => void setActive(u, !u.is_active)}
                >
                  {togglingId === u.id
                    ? '…'
                    : u.is_active
                      ? 'Deactivate'
                      : 'Activate'}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3 className="text-xs font-semibold text-fg-muted uppercase tracking-wide mb-2">
          Recent activity
        </h3>
        {audit.length === 0 ? (
          <p className="text-sm text-fg-muted">No audit events yet.</p>
        ) : (
          <ul className="divide-y divide-border rounded border border-border max-h-56 overflow-auto">
            {audit.map((a) => (
              <li key={a.id} className="px-3 py-2 text-xs text-fg-muted">
                <span className="text-fg font-medium">{a.action}</span>
                {a.resource_id ? ` · ${a.resource_id.slice(0, 8)}…` : ''}
                {a.created_at
                  ? ` · ${new Date(a.created_at).toLocaleString()}`
                  : ''}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
