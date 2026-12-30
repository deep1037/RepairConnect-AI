import { useEffect, useState } from 'react'
import { Calendar as CalIcon, Check, RefreshCw, X } from 'lucide-react'
import { api } from '../lib/api'
import { ErrorBanner, LoadingState, PageHeader, StatusBadge } from '../components/UI'

export function CalendarPage() {
  const [calendar, setCalendar] = useState<any>(null)
  const [selectedVisit, setSelectedVisit] = useState<any>(null)
  const [newSlot, setNewSlot] = useState('10:00')
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await api.get('/visits/calendar')
      setCalendar(res)
    } catch (e: any) {
      setError(e.message || 'Failed to load appointment calendar')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const act = async (path: string, body?: any) => {
    setFeedback('')
    try {
      const res = await api.post(path, body)
      setFeedback(res.reason || res.message || `Updated (${res.status || 'ok'})`)
      setSelectedVisit(null)
      await load()
    } catch (e: any) {
      setFeedback(`Conflict/Error: ${e.message}`)
    }
  }

  if (loading && !calendar) return <LoadingState label="Loading technician schedule matrix..." />
  if (error && !calendar) return <ErrorBanner message={error} onRetry={load} />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Appointment Calendar"
        subtitle={`Schedule for ${calendar?.date || 'tomorrow'} · Enforced by PostgreSQL partial unique index uq_active_technician_slot`}
        actions={
          <button onClick={load} className="rc-btn-secondary">
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        }
      />

      {feedback && (
        <div className="rounded-lg border border-teal-200 dark:border-teal-800 bg-teal-50 dark:bg-teal-950/30 px-4 py-2.5 text-xs text-teal-900 dark:text-teal-200">
          {feedback}
        </div>
      )}

      <div className="rc-card overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-[var(--surface-subtle)] text-xs text-[var(--ink-faint)] uppercase">
            <tr>
              <th className="px-4 py-3 text-left w-52">Technician</th>
              {(calendar?.time_slots || []).map(([s, e]: string[]) => (
                <th key={s} className="px-3 py-3 text-left font-mono">
                  {s}–{e}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {(calendar?.technicians || []).map((tech: any) => (
              <tr key={tech.technician_id}>
                <td className="px-4 py-3 align-top">
                  <div className="font-semibold text-[var(--ink)]">{tech.name}</div>
                  <div className="text-[11px] font-mono text-[var(--ink-faint)]">{tech.tech_code} · ★ {tech.rating}</div>
                  <div className="flex flex-wrap gap-1 mt-1.5">
                    {(tech.skills || []).slice(0, 3).map((sk: string) => (
                      <span key={sk} className="text-[10px] px-1.5 py-0.5 rounded bg-[var(--surface-subtle)] text-[var(--ink-muted)]">
                        {sk.replace(/_/g, ' ')}
                      </span>
                    ))}
                  </div>
                </td>
                {tech.slots.map((slot: any) => (
                  <td key={slot.slot_start} className="px-2 py-2 align-top">
                    {slot.visit ? (
                      <button
                        onClick={() => {
                          setSelectedVisit(slot.visit)
                          setNewSlot(slot.visit.slot_start)
                        }}
                        className="w-full text-left rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] hover:border-teal-600 p-2.5 transition"
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-mono text-[10px] font-semibold">{slot.visit.visit_code}</span>
                          <StatusBadge status={slot.visit.status} />
                        </div>
                        <div className="text-xs font-medium mt-1 truncate">{slot.visit.customer_name}</div>
                        <div className="text-[10px] text-[var(--ink-faint)] capitalize truncate">
                          {slot.visit.appliance_type.replace(/_/g, ' ')} · {slot.visit.customer_zone}
                        </div>
                      </button>
                    ) : (
                      <div className="h-[74px] rounded-lg border border-dashed border-[var(--border)] flex items-center justify-center text-[10px] text-[var(--ink-faint)]">
                        Open
                      </div>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Selected Visit Action Drawer */}
      {selectedVisit && (
        <div className="rc-card p-5 space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-base font-bold flex items-center gap-2">
                <CalIcon className="w-4 h-4 text-teal-600" />
                {selectedVisit.visit_code} — {selectedVisit.customer_name}
              </h3>
              <p className="text-xs text-[var(--ink-faint)] mt-0.5">
                {selectedVisit.appliance_problem} · {selectedVisit.address_landmark} ({selectedVisit.customer_zone})
              </p>
            </div>
            <button onClick={() => setSelectedVisit(null)} className="rc-btn-secondary p-1.5">
              <X className="w-4 h-4" />
            </button>
          </div>
          <p className="text-xs text-[var(--ink-muted)] bg-[var(--surface-subtle)] rounded-lg p-2.5 border border-[var(--border)]">
            <strong>Decision reason:</strong> {selectedVisit.decision_reason}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={() => act(`/visits/${selectedVisit.id}/confirm`)} className="rc-btn-primary">
              <Check className="w-4 h-4" /> Confirm
            </button>
            <select value={newSlot} onChange={(e) => setNewSlot(e.target.value)} className="rc-input w-auto">
              {['08:00', '10:00', '12:00', '14:00', '16:00', '18:00'].map((s) => (
                <option key={s} value={s}>{s} slot</option>
              ))}
            </select>
            <button onClick={() => act(`/visits/${selectedVisit.id}/reschedule`, { new_slot_start: newSlot })} className="rc-btn-secondary">
              Reschedule Safely
            </button>
            <button
              onClick={() => act(`/visits/${selectedVisit.id}/cancel`, { reason: 'Cancelled via calendar', auto_promote_waitlist: true })}
              className="rc-btn-danger"
            >
              Cancel &amp; Promote Waitlist
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
