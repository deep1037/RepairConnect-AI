import { useEffect, useState } from 'react'
import { CheckCircle2, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import { EmptyState, LoadingState, PageHeader, StatusBadge } from '../components/UI'

export function HumanReviewPage() {
  const [items, setItems] = useState<any[]>([])
  const [filter, setFilter] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.get(`/reviews${filter ? `?status=${filter}` : ''}`)
      setItems(r.items || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [filter])

  const updateStatus = async (id: number, status: string) => {
    await api.patch(`/reviews/${id}`, {
      status,
      assigned_to: 'ops@repairconnect.local',
      resolution_note: status === 'resolved' ? 'Verified and handled by human specialist.' : 'Picked up for review.',
    })
    load()
  }

  if (loading && !items.length) return <LoadingState />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Human Review Queue"
        subtitle="Escalated safety hazards, unknown price inquiries, unclear details, slot conflicts, and unanswered calls"
        actions={
          <>
            <select value={filter} onChange={(e) => setFilter(e.target.value)} className="rc-input w-auto text-xs">
              <option value="">All Statuses</option>
              <option value="open">Open</option>
              <option value="in_progress">In Progress</option>
              <option value="resolved">Resolved</option>
            </select>
            <button onClick={load} className="rc-btn-secondary">
              <RefreshCw className="w-4 h-4" /> Refresh
            </button>
          </>
        }
      />

      {items.length === 0 ? (
        <EmptyState title="Queue is clear" description="Trigger an escalation in the Voice Simulator or Evaluation Lab to populate human review tickets." />
      ) : (
        <div className="space-y-3">
          {items.map((r) => (
            <div key={r.id} className="rc-card p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-[var(--ink)]">{r.ticket_code}</span>
                  <StatusBadge status={r.severity} />
                  <StatusBadge status={r.status} />
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-[var(--surface-subtle)] text-[var(--ink-muted)]">
                    {r.reason_code}
                  </span>
                </div>
                <p className="text-sm font-medium text-[var(--ink)]">{r.summary}</p>
                <p className="text-xs text-[var(--ink-faint)]"><strong>Recommended action:</strong> {r.recommended_action}</p>
              </div>
              {r.status !== 'resolved' && (
                <div className="flex items-center gap-2 shrink-0">
                  {r.status === 'open' && (
                    <button onClick={() => updateStatus(r.id, 'in_progress')} className="rc-btn-secondary text-xs">
                      Claim
                    </button>
                  )}
                  <button onClick={() => updateStatus(r.id, 'resolved')} className="rc-btn-primary text-xs">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
