import { useEffect, useState } from 'react'
import { ShieldCheck, ShieldOff } from 'lucide-react'
import { api } from '../lib/api'
import { LoadingState, PageHeader, StatusBadge } from '../components/UI'

export function CustomersPage() {
  const [customers, setCustomers] = useState<any[]>([])
  const [dndOnly, setDndOnly] = useState(false)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.get(`/customers${dndOnly ? '?dnd_only=true' : ''}`)
      setCustomers(r.items || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [dndOnly])

  const toggleDnd = async (c: any) => {
    await api.patch(`/customers/${c.id}/dnd`, {
      dnd_enabled: !c.dnd_enabled,
      reason: !c.dnd_enabled ? 'DND enabled from dashboard' : 'DND cleared by operator',
    })
    load()
  }

  if (loading && !customers.length) return <LoadingState />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customer Management & DND"
        subtitle="Fictional customer directory with language preferences and strict Do-Not-Disturb opt-out enforcement"
        actions={
          <label className="inline-flex items-center gap-2 text-xs font-medium rc-card px-3 py-2 cursor-pointer">
            <input type="checkbox" checked={dndOnly} onChange={(e) => setDndOnly(e.target.checked)} className="rounded text-teal-600" />
            Show DND only
          </label>
        }
      />

      <div className="rc-card overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-[var(--surface-subtle)] text-xs text-[var(--ink-faint)] uppercase">
            <tr>
              <th className="px-4 py-2.5 text-left">Code</th>
              <th className="px-4 py-2.5 text-left">Name</th>
              <th className="px-4 py-2.5 text-left">Phone</th>
              <th className="px-4 py-2.5 text-left">Lang</th>
              <th className="px-4 py-2.5 text-left">Zone &amp; Landmark</th>
              <th className="px-4 py-2.5 text-left">DND Status</th>
              <th className="px-4 py-2.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {customers.map((c) => (
              <tr key={c.id} className="hover:bg-[var(--surface-subtle)]/40">
                <td className="px-4 py-3 font-mono text-xs">{c.customer_code}</td>
                <td className="px-4 py-3 font-medium">{c.name}</td>
                <td className="px-4 py-3 font-mono text-xs">{c.phone}</td>
                <td className="px-4 py-3 uppercase text-xs font-mono">{c.preferred_language}</td>
                <td className="px-4 py-3 text-xs text-[var(--ink-muted)]">
                  <div>{c.zone}</div>
                  <div className="text-[11px] text-[var(--ink-faint)]">{c.landmark}</div>
                </td>
                <td className="px-4 py-3">
                  {c.dnd_enabled ? <StatusBadge status="dnd_suppressed" /> : <StatusBadge status="ok" />}
                </td>
                <td className="px-4 py-3 text-right">
                  <button onClick={() => toggleDnd(c)} className="rc-btn-secondary text-xs py-1 px-2.5">
                    {c.dnd_enabled ? <><ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> Clear DND</> : <><ShieldOff className="w-3.5 h-3.5 text-rose-600" /> Enable DND</>}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
