import { useEffect, useState } from 'react'
import { BookOpen, Plus, Search, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { ErrorBanner, PageHeader, StatusBadge } from '../components/UI'

export function KnowledgeBasePage() {
  const [docs, setDocs] = useState<any[]>([])
  const [chunks, setChunks] = useState(0)
  const [query, setQuery] = useState('What is the standard doorstep inspection fee?')
  const [searchResult, setSearchResult] = useState<any>(null)
  const [error, setError] = useState('')
  const [showIngest, setShowIngest] = useState(false)
  const [newDoc, setNewDoc] = useState({ doc_id: '', title: '', category: 'faq', content: '' })

  const loadDocs = async () => {
    setError('')
    try {
      const r = await api.get('/knowledge/documents')
      setDocs(r.documents || [])
      setChunks(r.total_chunks || 0)
    } catch (e: any) {
      setError(e.message || 'Failed to load knowledge documents')
    }
  }

  useEffect(() => {
    loadDocs()
  }, [])

  const runSearch = async (e?: React.FormEvent) => {
    e?.preventDefault()
    if (!query.trim()) return
    setError('')
    try {
      const r = await api.post('/knowledge/search', { query, top_k: 4 })
      setSearchResult(r)
    } catch (e: any) {
      setError(e.message || 'RAG search failed')
    }
  }

  const ingest = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      await api.post('/knowledge/documents', newDoc)
      setNewDoc({ doc_id: '', title: '', category: 'faq', content: '' })
      setShowIngest(false)
      loadDocs()
    } catch (e: any) {
      setError(e.message || 'Failed to ingest document')
    }
  }

  const remove = async (docId: string) => {
    await api.del(`/knowledge/documents/${docId}`)
    loadDocs()
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="RAG Knowledge Base"
        subtitle={`Hybrid BM25 lexical + TF-IDF semantic search (RRF fusion) · ${docs.length} documents, ${chunks} chunks indexed`}
        actions={
          <button onClick={() => setShowIngest((v) => !v)} className="rc-btn-primary">
            <Plus className="w-4 h-4" /> Ingest Document
          </button>
        }
      />
      {error && <ErrorBanner message={error} onRetry={loadDocs} />}

      {showIngest && (
        <form onSubmit={ingest} className="rc-card p-4 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input required value={newDoc.doc_id} onChange={(e) => setNewDoc({ ...newDoc, doc_id: e.target.value })} placeholder="doc-id (e.g. promo-policy)" className="rc-input" />
            <input required value={newDoc.title} onChange={(e) => setNewDoc({ ...newDoc, title: e.target.value })} placeholder="Document title" className="rc-input" />
            <select value={newDoc.category} onChange={(e) => setNewDoc({ ...newDoc, category: e.target.value })} className="rc-input">
              <option value="faq">FAQ</option>
              <option value="pricing">Pricing</option>
              <option value="safety">Safety</option>
              <option value="general">General</option>
            </select>
          </div>
          <textarea
            required
            rows={4}
            value={newDoc.content}
            onChange={(e) => setNewDoc({ ...newDoc, content: e.target.value })}
            placeholder="## Section Heading&#10;Enter markdown content..."
            className="rc-input font-mono text-xs"
          />
          <button type="submit" className="rc-btn-primary">Index into Hybrid RAG</button>
        </form>
      )}

      {/* Search Tester */}
      <div className="rc-card p-5 space-y-4">
        <form onSubmit={runSearch} className="flex flex-col sm:flex-row gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a repair cost, warranty, or safety question..."
            className="rc-input flex-1"
          />
          <button type="submit" className="rc-btn-primary">
            <Search className="w-4 h-4" /> Retrieve
          </button>
        </form>
        <div className="flex flex-wrap gap-1.5 text-xs">
          {[
            'What is the standard doorstep inspection fee?',
            'How much will the repair cost?',
            'What warranty do I get on repairs?',
            'Exact price for AC compressor replacement?',
            'What should I do if there is a burning smell?',
          ].map((q) => (
            <button
              key={q}
              onClick={() => {
                setQuery(q)
                api.post('/knowledge/search', { query: q, top_k: 4 }).then(setSearchResult)
              }}
              className="px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] hover:border-teal-500 transition"
            >
              {q}
            </button>
          ))}
        </div>

        {searchResult && (
          <div className="space-y-3 pt-2 border-t border-[var(--border)]">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={searchResult.supported ? 'ok' : 'escalated'} />
              <span className="text-xs font-mono">confidence: {searchResult.confidence}</span>
              <span className="text-xs font-mono">unknown_price: {String(searchResult.unknown_price)}</span>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-3 text-sm">
              {searchResult.answer_draft}
            </div>
            <div className="space-y-2">
              {(searchResult.results || []).map((r: any) => (
                <div key={r.chunk_id} className="rounded-lg border border-[var(--border)] p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-teal-700 dark:text-teal-400">
                      {r.source}#{r.section}
                    </span>
                    <span className="font-mono text-[10px] text-[var(--ink-faint)]">
                      BM25: {r.lexical_score} · Sem: {r.semantic_score} · RRF: {r.rrf_score} · Conf: {r.confidence}
                    </span>
                  </div>
                  <p className="text-[var(--ink-muted)] line-clamp-3">{r.snippet}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Document Registry */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {docs.map((d) => (
          <div key={d.doc_id} className="rc-card p-4 space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-teal-600 shrink-0" />
                <span className="font-semibold text-sm">{d.title}</span>
              </div>
              {d.is_custom && (
                <button onClick={() => remove(d.doc_id)} className="text-rose-600 hover:bg-rose-50 p-1 rounded">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
            <div className="flex items-center gap-2 text-[11px] font-mono text-[var(--ink-faint)]">
              <StatusBadge status={d.category} />
              <span>{d.chunk_count} chunks</span>
              <span>{d.char_count} chars</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
