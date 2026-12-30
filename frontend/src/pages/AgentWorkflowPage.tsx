import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { ErrorBanner, LoadingState, PageHeader, StatusBadge } from '../components/UI'

const NODE_POS: Record<string, { x: number; y: number }> = {
  customer_calling_agent: { x: 20, y: 120 },
  intent_classification_agent: { x: 230, y: 120 },
  bilingual_extraction_agent: { x: 440, y: 120 },
  rag_knowledge_agent: { x: 650, y: 24 },
  risk_assessment_agent: { x: 650, y: 196 },
  technician_scheduling_agent: { x: 870, y: 100 },
  human_escalation_agent: { x: 870, y: 240 },
  conversation_summary_agent: { x: 1090, y: 168 },
}

export function AgentWorkflowPage() {
  const [topology, setTopology] = useState<any>(null)
  const [transcripts, setTranscripts] = useState<any[]>([])
  const [selected, setSelected] = useState<any>(null)
  const [error, setError] = useState('')

  const load = () => {
    setError('')
    Promise.all([api.get('/calls/topology'), api.get('/calls/transcripts?limit=15')])
      .then(([topo, tr]) => {
        setTopology(topo)
        const items = tr.items || []
        setTranscripts(items)
        if (items.length > 0) setSelected(items[0])
      })
      .catch((e: any) => setError(e.message || 'Failed to load workflow topology'))
  }

  useEffect(() => {
    load()
  }, [])

  if (error) return <ErrorBanner message={error} onRetry={load} />
  if (!topology) return <LoadingState label="Loading LangGraph StateGraph topology..." />

  const activeNames = new Set((selected?.trace_steps || []).map((s: any) => s.agent_name))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interactive Agent Workflow Monitor"
        subtitle="Real LangGraph 8-node StateGraph topology with live execution trace replay from MongoDB"
      />

      {/* Interactive SVG Graph */}
      <div className="rc-card p-4 overflow-x-auto">
        <svg viewBox="0 0 1290 365" className="w-full min-w-[920px] h-auto">
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#64748b" />
            </marker>
            <marker id="arrow-active" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#0d9488" />
            </marker>
          </defs>

          {(topology.edges || []).map((e: any, idx: number) => {
            const p1 = NODE_POS[e.from]
            const p2 = NODE_POS[e.to]
            if (!p1 || !p2) return null
            const active = activeNames.has(e.from) && activeNames.has(e.to) && !(e.from === 'customer_calling_agent' && e.to === 'conversation_summary_agent')
            if (e.from === 'customer_calling_agent' && e.to === 'conversation_summary_agent') {
              const d = `M ${p1.x + 88} ${p1.y + 64} L ${p1.x + 88} 342 L ${p2.x + 88} 342 L ${p2.x + 88} ${p2.y + 64}`
              return (
                <g key={idx}>
                  <path d={d} fill="none" stroke="#94a3b8" strokeWidth={1.3} strokeDasharray="4 4" markerEnd="url(#arrow)" />
                  <text x="645" y="335" textAnchor="middle" fontSize="9.5" fill="var(--ink-faint)">
                    DND blocked bypass (skips AI &amp; scheduling)
                  </text>
                </g>
              )
            }
            return (
              <line
                key={idx}
                x1={p1.x + 176}
                y1={p1.y + 32}
                x2={p2.x}
                y2={p2.y + 32}
                stroke={active ? '#0d9488' : '#94a3b8'}
                strokeWidth={active ? 2.6 : 1.4}
                strokeDasharray={active ? undefined : '4 4'}
                markerEnd={active ? 'url(#arrow-active)' : 'url(#arrow)'}
              />
            )
          })}

          {(topology.nodes || []).map((n: any) => {
            const pos = NODE_POS[n.id] || { x: 0, y: 0 }
            const isActive = activeNames.has(n.id)
            return (
              <g key={n.id} transform={`translate(${pos.x}, ${pos.y})`}>
                <rect
                  width="176"
                  height="64"
                  rx="10"
                  fill={isActive ? 'rgba(13, 148, 136, 0.14)' : 'var(--surface)'}
                  stroke={isActive ? '#0d9488' : 'var(--border)'}
                  strokeWidth={isActive ? 2 : 1.2}
                />
                <text x="12" y="25" fontSize="11" fontWeight="700" fill="var(--ink)">
                  {n.label.slice(0, 22)}
                </text>
                <text x="12" y="44" fontSize="9.2" fill="var(--ink-faint)">
                  {n.role.slice(0, 25)}
                </text>
              </g>
            )
          })}
        </svg>
      </div>

      {/* Trace Selector & Replay */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="rc-card p-4 space-y-2 max-h-96 overflow-y-auto">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--ink-faint)] mb-2">
            Recent Executions
          </h2>
          {transcripts.length === 0 ? (
            <p className="text-xs text-[var(--ink-faint)]">Run calls in the Call Simulator or Evaluation Lab to inspect live traces.</p>
          ) : (
            transcripts.map((t) => (
              <button
                key={t.call_session_id}
                onClick={() => setSelected(t)}
                className={`w-full text-left p-2.5 rounded-lg border text-xs transition ${
                  selected?.call_session_id === t.call_session_id
                    ? 'border-teal-600 bg-teal-50/70 dark:bg-teal-950/40'
                    : 'border-[var(--border)] hover:bg-[var(--surface-subtle)]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold truncate">{t.call_session_id}</span>
                  <StatusBadge status={t.intent || 'unknown'} />
                </div>
                <div className="text-[11px] text-[var(--ink-faint)] mt-1 truncate">{t.one_line_reason}</div>
              </button>
            ))
          )}
        </div>

        <div className="rc-card p-4 lg:col-span-2 space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--ink-faint)]">
            Execution Trace Steps {selected ? `· ${selected.call_session_id}` : ''}
          </h2>
          {(selected?.trace_steps || []).length === 0 ? (
            <p className="text-xs text-[var(--ink-faint)]">Select a call trace on the left to highlight its exact LangGraph path.</p>
          ) : (
            selected.trace_steps.map((s: any) => (
              <div key={s.step_index} className="rounded-lg border border-[var(--border)] p-3 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-teal-700 dark:text-teal-400">
                    Step {s.step_index}: {s.agent_name}
                  </span>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={s.status} />
                    <span className="font-mono text-[10px] text-[var(--ink-faint)]">{s.latency_ms} ms</span>
                  </div>
                </div>
                <p className="text-[var(--ink-muted)]">{s.decision_reason}</p>
                <div className="text-[10px] font-mono text-[var(--ink-faint)]">
                  in: {s.input_summary} → out: {s.output_summary}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
