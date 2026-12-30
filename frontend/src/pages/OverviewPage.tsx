import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  Activity,
  AlertTriangle,
  CalendarCheck2,
  Clock,
  PhoneCall,
  RefreshCw,
  ShieldOff,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../lib/api'
import { ErrorBanner, LoadingState, PageHeader, StatusBadge } from '../components/UI'

const CHART_COLORS = ['#0f766e', '#0284c7', '#d97706', '#dc2626', '#475569', '#059669']

export function OverviewPage({ onNavigate }: { onNavigate: (page: string) => void }) {
  const [data, setData] = useState<any>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    try {
      setError('')
      const res = await api.get('/dashboard/overview')
      setData(res)
    } catch (e: any) {
      setError(e.message || 'Failed to load dashboard overview')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const id = setInterval(load, 15000)
    return () => clearInterval(id)
  }, [])

  if (loading && !data) return <LoadingState label="Computing live metrics from PostgreSQL and MongoDB..." />
  if (error && !data) return <ErrorBanner message={error} onRetry={load} />

  const k = data?.kpis || {}
  const charts = data?.charts || {}

  const kpiCards = [
    { label: 'Active Tomorrow Visits', value: k.active_tomorrow_visits ?? 0, sub: `of ${k.total_visits ?? 0} total`, icon: CalendarCheck2, accent: 'text-teal-700 dark:text-teal-400' },
    { label: 'Processed AI Calls', value: k.total_calls ?? 0, sub: `${k.successful_confirmations ?? 0} confirmed`, icon: PhoneCall, accent: 'text-sky-700 dark:text-sky-400' },
    { label: 'Tech Utilization', value: `${k.technician_utilization_pct ?? 0}%`, sub: 'across 3 technicians', icon: Users, accent: 'text-emerald-700 dark:text-emerald-400' },
    { label: 'Open Human Reviews', value: k.open_human_reviews ?? 0, sub: `${k.human_escalation_rate_pct ?? 0}% call escalation`, icon: AlertTriangle, accent: 'text-rose-600 dark:text-rose-400' },
    { label: 'Waitlist Promoted', value: k.waitlist_promoted ?? 0, sub: `${k.waitlist_waiting ?? 0} still waiting`, icon: Activity, accent: 'text-amber-600 dark:text-amber-400' },
    { label: 'Avg Agent Latency', value: `${k.avg_agent_latency_ms ?? 0} ms`, sub: `${k.task_completion_rate_pct ?? 100}% completion`, icon: Clock, accent: 'text-slate-700 dark:text-slate-300' },
    { label: 'Cancellation Rate', value: `${k.cancellation_rate_pct ?? 0}%`, sub: `${k.rescheduling_rate_pct ?? 0}% rescheduled`, icon: RefreshCw, accent: 'text-slate-700 dark:text-slate-300' },
    { label: 'DND Suppressed', value: k.dnd_customers ?? 0, sub: 'opted out of calls', icon: ShieldOff, accent: 'text-slate-700 dark:text-slate-300' },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Operations Overview"
        subtitle={`Live schedule for ${data?.schedule_date || 'tomorrow'} · Metrics calculated directly from PostgreSQL & MongoDB`}
        actions={
          <>
            <button onClick={load} className="rc-btn-secondary">
              <RefreshCw className="w-4 h-4" /> Refresh
            </button>
            <button onClick={() => onNavigate('simulator')} className="rc-btn-primary">
              <PhoneCall className="w-4 h-4" /> Launch Voice Simulator
            </button>
          </>
        }
      />

      <div className="rounded-lg border border-teal-200 dark:border-teal-800/60 bg-teal-50/70 dark:bg-teal-950/30 px-4 py-2.5 text-xs text-teal-900 dark:text-teal-200">
        <strong>Dataset transparency:</strong> {data?.demo_dataset_note}
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpiCards.map((card, i) => {
          const Icon = card.icon
          return (
            <motion.div
              key={card.label}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.03 }}
              className="rc-card p-4"
            >
              <div className="flex items-start justify-between">
                <span className="text-xs font-medium text-[var(--ink-faint)]">{card.label}</span>
                <Icon className={`w-4 h-4 ${card.accent}`} />
              </div>
              <div className="mt-2 text-2xl font-bold tracking-tight text-[var(--ink)]">{card.value}</div>
              <div className="mt-1 text-xs text-[var(--ink-faint)]">{card.sub}</div>
            </motion.div>
          )
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
        <div className="rc-card p-5 lg:col-span-3">
          <h2 className="text-sm font-semibold text-[var(--ink)] mb-4">Technician Daily Utilization</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.technician_utilization || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: 'var(--ink-faint)' }} />
                <YAxis tick={{ fontSize: 12, fill: 'var(--ink-faint)' }} unit="%" domain={[0, 100]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--surface)',
                    borderColor: 'var(--border)',
                    borderRadius: '8px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="utilization_pct" name="Utilization %" fill="#0f766e" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rc-card p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold text-[var(--ink)] mb-4">Visit Status Breakdown</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.visit_status_breakdown || []}
                  dataKey="count"
                  nameKey="status"
                  innerRadius={52}
                  outerRadius={84}
                  paddingAngle={3}
                >
                  {(charts.visit_status_breakdown || []).map((_: any, i: number) => (
                    <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--surface)',
                    borderColor: 'var(--border)',
                    borderRadius: '8px',
                    fontSize: '12px',
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap gap-2 mt-2">
            {(charts.visit_status_breakdown || []).map((item: any, i: number) => (
              <span key={item.status} className="inline-flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
                <span className="w-2.5 h-2.5 rounded-sm" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
                {item.status.replace(/_/g, ' ')} ({item.count})
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Recent MongoDB Transcripts */}
      <div className="rc-card overflow-hidden">
        <div className="px-5 py-4 border-b border-[var(--border)] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[var(--ink)]">Recent AI Call Transcripts (MongoDB)</h2>
            <p className="text-xs text-[var(--ink-faint)]">Latest LangGraph executions persisted to `call_transcripts`</p>
          </div>
          <button onClick={() => onNavigate('audit')} className="rc-btn-secondary text-xs">
            Inspect MongoDB
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface-subtle)] text-xs text-[var(--ink-faint)] uppercase">
              <tr>
                <th className="px-4 py-2.5 text-left">Session</th>
                <th className="px-4 py-2.5 text-left">Customer</th>
                <th className="px-4 py-2.5 text-left">Intent</th>
                <th className="px-4 py-2.5 text-left">Lang</th>
                <th className="px-4 py-2.5 text-left">Decision Reason</th>
                <th className="px-4 py-2.5 text-left">Human?</th>
                <th className="px-4 py-2.5 text-right">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {(data?.recent_transcripts || []).length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-xs text-[var(--ink-faint)]">
                    No calls yet. Launch the Voice AI Call Simulator or run the Evaluation Lab!
                  </td>
                </tr>
              ) : (
                data.recent_transcripts.map((t: any) => (
                  <tr key={t.call_session_id} className="hover:bg-[var(--surface-subtle)]/50">
                    <td className="px-4 py-2.5 font-mono text-xs">{t.call_session_id}</td>
                    <td className="px-4 py-2.5">{t.customer_name}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={t.intent || 'unknown'} /></td>
                    <td className="px-4 py-2.5 uppercase text-xs font-mono">{t.detected_language}</td>
                    <td className="px-4 py-2.5 text-xs text-[var(--ink-muted)] max-w-xs truncate">{t.one_line_reason}</td>
                    <td className="px-4 py-2.5">
                      {t.routed_to_human ? <StatusBadge status="escalated" /> : <span className="text-xs text-[var(--ink-faint)]">No</span>}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs">{t.total_latency_ms} ms</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
