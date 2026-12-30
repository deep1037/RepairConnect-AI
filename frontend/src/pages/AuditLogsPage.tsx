import { useEffect, useState } from 'react'
import { Database, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import { PageHeader, StatusBadge } from '../components/UI'

export function AuditLogsPage() {
  const [audit, setAudit] = useState<any[]>([])
  const [outbox, setOutbox] = useState<any[]>([])
  const [mongoHuman, setMongoHuman] = useState<any>(null)
  const [tab, setTab] = useState<'mongo' | 'audit' | 'outbox'>('mongo')

  const load = async () => {
    const [a, o, m] = await Promise.all([
      api.get('/audit/logs?limit=40'),
      api.get('/audit/outbox?limit=40'),
      api.get('/audit/mongo-human-cases?limit=20'),
    ])
    setAudit(a.items || [])
    setOutbox(o.items || [])
    setMongoHuman(m)
  }

  useEffect(() => {
    load()
  }, [])

  return (
    <div className="space-y-5">
      <PageHeader
        title="Audit Logs, Outbox & MongoDB"
        subtitle="Inspect immutable PostgreSQL audit trails, reliable outbox events, and live MongoDB human-escalation documents"
        actions={
          <button onClick={load} className="rc-btn-secondary">
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        }
      />

      <div className="flex gap-2">
        {[
          { id: 'mongo', label: `MongoDB Human Cases (${mongoHuman?.transcript_count || 0})` },
          { id: 'audit', label: `PostgreSQL Audit Logs (${audit.length})` },
          { id: 'outbox', label: `Transactional Outbox (${outbox.length})` },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={tab === t.id ? 'rc-btn-primary text-xs' : 'rc-btn-secondary text-xs'}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'mongo' && (
        <div className="space-y-3">
          <div className="rc-card p-3.5 text-xs font-mono flex items-center gap-2 text-teal-700 dark:text-teal-300">
            <Database className="w-4 h-4 shrink-0" />
            <span>{mongoHuman?.query}</span>
          </div>
          {(mongoHuman?.transcripts || []).map((doc: any) => (
            <div key={doc.call_session_id} className="rc-card p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold">{doc.call_session_id} · {doc.visit_code}</span>
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={doc.risk_level || 'medium'} />
                  <StatusBadge status="escalated" />
                </div>
              </div>
              <pre className="text-[10.5px] font-mono bg-[var(--surface-subtle)] border border-[var(--border)] rounded-lg p-3 overflow-x-auto max-h-60">
                {JSON.stringify(doc, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      )}

      {tab === 'audit' && (
        <div className="rc-card overflow-x-auto">
          <table className="w-full min-w-[700px] text-xs">
            <thead className="bg-[var(--surface-subtle)] text-[var(--ink-faint)] uppercase">
              <tr>
                <th className="px-4 py-2.5 text-left">Action</th>
                <th className="px-4 py-2.5 text-left">Actor</th>
                <th className="px-4 py-2.5 text-left">Resource</th>
                <th className="px-4 py-2.5 text-left">Details</th>
                <th className="px-4 py-2.5 text-left">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {audit.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold">{r.action}</td>
                  <td className="px-4 py-2.5">{r.actor_email}</td>
                  <td className="px-4 py-2.5 font-mono">{r.resource_type}:{r.resource_id}</td>
                  <td className="px-4 py-2.5 font-mono text-[10px] max-w-md truncate">{JSON.stringify(r.details)}</td>
                  <td className="px-4 py-2.5 text-[var(--ink-faint)]">{r.created_at?.slice(0, 19).replace('T', ' ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'outbox' && (
        <div className="rc-card overflow-x-auto">
          <table className="w-full min-w-[700px] text-xs">
            <thead className="bg-[var(--surface-subtle)] text-[var(--ink-faint)] uppercase">
              <tr>
                <th className="px-4 py-2.5 text-left">Event Type</th>
                <th className="px-4 py-2.5 text-left">Aggregate</th>
                <th className="px-4 py-2.5 text-left">Status</th>
                <th className="px-4 py-2.5 text-left">Payload</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {outbox.map((e) => (
                <tr key={e.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold">{e.event_type}</td>
                  <td className="px-4 py-2.5 font-mono">{e.aggregate_type}:{e.aggregate_id}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={e.status} /></td>
                  <td className="px-4 py-2.5 font-mono text-[10px] max-w-md truncate">{JSON.stringify(e.payload)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
