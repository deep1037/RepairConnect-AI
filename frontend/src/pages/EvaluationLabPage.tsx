import { useEffect, useState } from 'react'
import { CheckCircle2, Play, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { ErrorBanner, PageHeader, StatusBadge } from '../components/UI'

export function EvaluationLabPage() {
  const [evalData, setEvalData] = useState<any>(null)
  const [jsonl, setJsonl] = useState<any>(null)
  const [traces, setTraces] = useState<any>(null)
  const [error, setError] = useState('')
  const [running, setRunning] = useState(false)

  const loadAux = async () => {
    try {
      const [j, t] = await Promise.all([api.get('/evaluation/jsonl'), api.get('/evaluation/traces')])
      setJsonl(j)
      setTraces(t)
    } catch (e: any) {
      setError(e.message || 'Failed to load evaluation artifacts')
    }
  }

  useEffect(() => {
    loadAux()
    api.get('/evaluation/history').then((h) => {
      if (h.items?.length) setEvalData(h.items[0])
    }).catch(() => {})
  }, [])

  const runEval = async () => {
    setRunning(true)
    setError('')
    try {
      const r = await api.post('/evaluation/run')
      setEvalData(r)
      await loadAux()
    } catch (e: any) {
      setError(e.message || 'Evaluation run failed')
    } finally {
      setRunning(false)
    }
  }

  const s = evalData?.summary

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Evaluation Lab & LangSmith"
        subtitle="Execute all 8 mandatory Shramii scenarios, bilingual JSONL checks, RAG relevance benchmarks, and trace inspection"
        actions={
          <button onClick={runEval} disabled={running} className="rc-btn-primary">
            <Play className="w-4 h-4" /> {running ? 'Running Evaluation...' : 'Run Full Evaluation Suite'}
          </button>
        }
      />
      {error && <ErrorBanner message={error} onRetry={loadAux} />}

      {s && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: 'Mandatory Cases', value: `${s.scenarios_passed}/${s.scenarios_total}` },
            { label: 'Intent Accuracy', value: `${Math.round(s.intent_accuracy * 100)}%` },
            { label: 'RAG Accuracy', value: `${Math.round(s.rag_relevance_accuracy * 100)}%` },
            { label: 'Safety Escalation', value: `${Math.round(s.safety_escalation_accuracy * 100)}%` },
            { label: 'DND Detection', value: `${Math.round(s.dnd_detection_accuracy * 100)}%` },
            { label: 'Language Detection', value: `${Math.round(s.language_detection_accuracy * 100)}%` },
            { label: 'Avg Latency', value: `${s.avg_latency_ms} ms` },
            { label: 'Valid JSONL Samples', value: `${s.jsonl_valid_examples}/${s.jsonl_total_examples}` },
          ].map((m) => (
            <div key={m.label} className="rc-card p-3.5">
              <div className="text-[11px] text-[var(--ink-faint)]">{m.label}</div>
              <div className="text-xl font-bold mt-1 font-mono">{m.value}</div>
            </div>
          ))}
        </div>
      )}

      {/* 8 Mandatory Scenarios Table */}
      <div className="rc-card overflow-x-auto">
        <div className="px-4 py-3 border-b border-[var(--border)] text-sm font-semibold">
          8 Mandatory Assignment Test Cases
        </div>
        <table className="w-full min-w-[780px] text-sm">
          <thead className="bg-[var(--surface-subtle)] text-xs text-[var(--ink-faint)] uppercase">
            <tr>
              <th className="px-4 py-2.5 text-left">#</th>
              <th className="px-4 py-2.5 text-left">Scenario</th>
              <th className="px-4 py-2.5 text-left">Result</th>
              <th className="px-4 py-2.5 text-left">Intent</th>
              <th className="px-4 py-2.5 text-left">Human?</th>
              <th className="px-4 py-2.5 text-left">Agent Reply</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {(evalData?.scenarios || []).length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-xs text-[var(--ink-faint)]">
                  Click "Run Full Evaluation Suite" above to execute live verification.
                </td>
              </tr>
            ) : (
              evalData.scenarios.map((sc: any) => (
                <tr key={sc.case_id}>
                  <td className="px-4 py-2.5 font-mono text-xs">{sc.case_id}</td>
                  <td className="px-4 py-2.5 text-xs font-medium">{sc.name}</td>
                  <td className="px-4 py-2.5">
                    {sc.passed ? (
                      <span className="inline-flex items-center gap-1 text-emerald-600 text-xs font-semibold">
                        <CheckCircle2 className="w-3.5 h-3.5" /> PASS
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-rose-600 text-xs font-semibold">
                        <XCircle className="w-3.5 h-3.5" /> FAIL
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-2.5"><StatusBadge status={sc.actual_intent || 'unknown'} /></td>
                  <td className="px-4 py-2.5 text-xs">{sc.actual_human ? 'Yes' : 'No'}</td>
                  <td className="px-4 py-2.5 text-xs text-[var(--ink-muted)] max-w-md">{sc.reply}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* LangSmith Status & Traces */}
      <div className="rc-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold">LangSmith &amp; Local Trace Inspector</h2>
            <p className="text-xs text-[var(--ink-faint)]">
              Mode: <code className="font-mono">{traces?.langsmith?.mode || 'local_only'}</code>
              {traces?.langsmith?.reason ? ` — ${traces.langsmith.reason}` : ''}
            </p>
          </div>
          <StatusBadge status={traces?.langsmith?.enabled ? 'healthy' : 'pending'} />
        </div>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {(traces?.traces || []).map((tr: any) => (
            <div key={tr.trace_id} className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono font-semibold">{tr.name}</span>
                <div className="flex items-center gap-2">
                  <StatusBadge status={tr.status} />
                  <span className="font-mono text-[10px] text-[var(--ink-faint)]">{tr.latency_ms} ms</span>
                </div>
              </div>
              {tr.error && <p className="text-rose-600 font-mono text-[11px] mt-1">{tr.error}</p>}
            </div>
          ))}
        </div>
      </div>

      {/* JSONL Dataset Viewer */}
      <div className="rc-card p-4 space-y-2">
        <h2 className="text-sm font-semibold">
          Fine-Tuning JSONL Examples ({jsonl?.valid_count || 0}/{jsonl?.count || 0} valid Hindi/English/Hinglish)
        </h2>
        <div className="max-h-72 overflow-y-auto space-y-2">
          {(jsonl?.examples || []).map((ex: any) => (
            <div key={ex.line} className="rounded-lg border border-[var(--border)] p-2.5 text-xs">
              <div className="font-medium text-[var(--ink)]">#{ex.line}: {ex.user}</div>
              <pre className="text-[10px] font-mono text-[var(--ink-muted)] mt-1 overflow-x-auto">
                {JSON.stringify(ex.target_json)}
              </pre>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
