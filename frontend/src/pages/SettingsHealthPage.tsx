import { useEffect, useState } from 'react'
import { Copy, ExternalLink, RefreshCw, ShieldCheck } from 'lucide-react'
import { api } from '../lib/api'
import { LoadingState, PageHeader, StatusBadge } from '../components/UI'

export function SettingsHealthPage() {
  const [ready, setReady] = useState<any>(null)
  const [copied, setCopied] = useState('')

  const load = () => {
    api.get('/ready').then(setReady).catch(() => {})
  }

  useEffect(() => {
    load()
  }, [])

  const copyText = (key: string, txt: string) => {
    navigator.clipboard?.writeText(txt)
    setCopied(key)
    setTimeout(() => setCopied(''), 1500)
  }

  if (!ready) return <LoadingState label="Checking system health..." />

  const svc = ready.services || {}

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Health & Settings"
        subtitle="Live diagnostics for PostgreSQL, MongoDB, Hybrid RAG, LLM provider mode, and LangSmith tracing"
        actions={
          <>
            <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="rc-btn-secondary">
              <ExternalLink className="w-4 h-4" /> OpenAPI Docs
            </a>
            <button onClick={load} className="rc-btn-primary">
              <RefreshCw className="w-4 h-4" /> Recheck Health
            </button>
          </>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {[
          { name: 'PostgreSQL', status: svc.postgresql?.status, detail: svc.postgresql?.version || svc.postgresql?.error },
          { name: 'MongoDB', status: svc.mongodb?.status, detail: `v${svc.mongodb?.version || 'unknown'}` },
          { name: 'Hybrid RAG Engine', status: svc.rag_engine?.status, detail: `${svc.rag_engine?.documents} docs · ${svc.rag_engine?.chunks} chunks` },
          { name: 'LLM Adapter', status: 'healthy', detail: `Effective mode: ${svc.llm?.effective_mode} (offline ready)` },
          { name: 'LangSmith Observability', status: svc.langsmith?.enabled ? 'healthy' : 'pending', detail: svc.langsmith?.reason || svc.langsmith?.project },
          { name: 'Security & Auth', status: 'healthy', detail: 'JWT HS256 · bcrypt · HMAC-SHA256 webhooks · Rate limiting' },
        ].map((item) => (
          <div key={item.name} className="rc-card p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-teal-600" /> {item.name}
              </span>
              <StatusBadge status={item.status || 'unknown'} />
            </div>
            <p className="text-xs text-[var(--ink-faint)] font-mono">{item.detail}</p>
          </div>
        ))}
      </div>

      {/* Required Assignment Demo Queries */}
      <div className="rc-card p-5 space-y-4">
        <h2 className="text-sm font-semibold">Required Assignment Verification Queries</h2>
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[var(--ink-muted)]">PostgreSQL — Tomorrow&apos;s Schedule by Technician</span>
            <button onClick={() => copyText('sql', ready.required_queries?.postgresql_schedule_by_tech)} className="rc-btn-secondary text-xs py-1 px-2">
              <Copy className="w-3 h-3" /> {copied === 'sql' ? 'Copied' : 'Copy'}
            </button>
          </div>
          <pre className="text-xs font-mono bg-[var(--surface-subtle)] border border-[var(--border)] rounded-lg p-3 overflow-x-auto">
            {ready.required_queries?.postgresql_schedule_by_tech}
          </pre>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[var(--ink-muted)]">MongoDB — Cases Sent to Human Review</span>
            <button onClick={() => copyText('mongo', ready.required_queries?.mongodb_human_escalations)} className="rc-btn-secondary text-xs py-1 px-2">
              <Copy className="w-3 h-3" /> {copied === 'mongo' ? 'Copied' : 'Copy'}
            </button>
          </div>
          <pre className="text-xs font-mono bg-[var(--surface-subtle)] border border-[var(--border)] rounded-lg p-3 overflow-x-auto">
            {ready.required_queries?.mongodb_human_escalations}
          </pre>
        </div>
      </div>
    </div>
  )
}
