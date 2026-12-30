import { useEffect, useState } from 'react'
import { ArrowUpRight, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import { LoadingState, PageHeader, StatusBadge } from '../components/UI'

export function WaitlistPage() {
  const [items, setItems] = useState<any[]>([])
  const [slot, setSlot] = useState('08:00')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.get('/waitlist')
      setItems(r.items || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const tryPromote = async () => {
    setMessage('')
    const r = await api.post(`/waitlist/auto-promote?slot_start=${slot}`)
    setMessage(r.promoted ? `Promoted ${r.result.customer_name} (${r.result.waitlist_code}) -> ${r.result.promoted_visit_code}` : r.message)
    load()
  }

  if (loading && !items.length) return <LoadingState />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Smart Waitlist"
        subtitle="Priority + skill + zone ranked queue automatically promoted whenever a scheduled slot is cancelled"
        actions={
          <div className="flex items-center gap-2">
            <select value={slot} onChange={(e) => setSlot(e.target.value)} className="rc-input w-auto text-xs">
              {['08:00', '10:00', '12:00', '14:00', '16:00', '18:00'].map((s) => (
                <option key={s} value={s}>{s} slot</option>
              ))}
            </select>
            <button onClick={tryPromote} className="rc-btn-primary">
              <ArrowUpRight className="w-4 h-4" /> Try Auto-Promote
            </button>
            <button onClick={load} className="rc-btn-secondary">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        }
      />

      {message && (
        <div className="rounded-lg border border-teal-200 dark:border-teal-800 bg-teal-50 dark:bg-teal-950/30 px-4 py-2.5 text-xs text-teal-900 dark:text-teal-200">
          {message}
        </div>
      )}

      <div className="rc-card overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-[var(--surface-subtle)] text-xs text-[var(--ink-faint)] uppercase">
            <tr>
              <th className="px-4 py-2.5 text-left">Code</th>
              <th className="px-4 py-2.5 text-left">Customer</th>
              <th className="px-4 py-2.5 text-left">Appliance</th>
              <th className="px-4 py-2.5 text-left">Zone</th>
              <th className="px-4 py-2.5 text-left">Preferred Slot</th>
              <th className="px-4 py-2.5 text-left">Priority</th>
              <th className="px-4 py-2.5 text-left">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {items.map((w) => (
              <tr key={w.id}>
                <td className="px-4 py-3 font-mono text-xs">{w.waitlist_code}</td>
                <td className="px-4 py-3 font-medium">{w.customer_name}</td>
                <td className="px-4 py-3 text-xs capitalize">
                  <div>{w.appliance_type.replace(/_/g, ' ')} ({w.appliance_brand})</div>
                  <div className="text-[11px] text-[var(--ink-faint)]">{w.appliance_problem}</div>
                </td>
                <td className="px-4 py-3 text-xs">{w.zone}</td>
                <td className="px-4 py-3 font-mono text-xs">{w.preferred_slot_start}–{w.preferred_slot_end}</td>
                <td className="px-4 py-3"><StatusBadge status={w.priority} /></td>
                <td className="px-4 py-3"><StatusBadge status={w.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
