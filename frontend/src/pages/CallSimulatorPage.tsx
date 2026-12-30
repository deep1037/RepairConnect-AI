import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Bot,
  Mic,
  MicOff,
  PhoneCall,
  Send,
  Volume2,
  VolumeX,
} from 'lucide-react'
import { api } from '../lib/api'
import { PageHeader, StatusBadge, VoiceWaveform } from '../components/UI'

const MANDATORY_PRESETS = [
  { label: 'Case 1: Press 7', dtmf: '7', prev: null, msg: '', dryRun: true },
  { label: 'Case 2: No Answer', dtmf: 'no_answer', prev: null, msg: '', dryRun: true },
  { label: 'Case 3: Press 1 → Cancel', dtmf: null, prev: '1', msg: 'Actually, I will not be home', dryRun: true },
  { label: 'Case 4: After Lunch Maybe', dtmf: null, prev: null, msg: 'Come sometime after lunch, maybe', dryRun: true },
  { label: 'Case 5: Slot Already Full', dtmf: '3', prev: '3', msg: 'Shift my AC repair to 10:00 AM', dryRun: true },
  { label: 'Case 6: Burning Smell!', dtmf: null, prev: null, msg: 'There is a burning smell coming from the microwave and smoke!', dryRun: true },
  { label: 'Case 7: Unknown Price', dtmf: null, prev: null, msg: 'How much will the repair cost?', dryRun: true },
  { label: 'Case 8: Do Not Call', dtmf: null, prev: null, msg: 'Do not call me again', dryRun: true },
  { label: 'Hindi Sample', dtmf: null, prev: null, msg: 'मेरी वॉशिंग मशीन से बहुत आवाज़ आ रही है। शिव मंदिर के पास। सुबह 10 बजे आइए।', dryRun: true },
  { label: 'Hinglish Sample', dtmf: null, prev: null, msg: 'Fridge thanda nahi kar raha hai, HDFC ATM ke opposite. Dopahar 2 baje slot chalega.', dryRun: true },
]

export function CallSimulatorPage() {
  const [visits, setVisits] = useState<any[]>([])
  const [selectedVisitId, setSelectedVisitId] = useState<string>('')
  const [dryRun, setDryRun] = useState(true)
  const [lang, setLang] = useState<'en-IN' | 'hi-IN'>('en-IN')
  const [ttsEnabled, setTtsEnabled] = useState(true)
  const [input, setInput] = useState('')
  const [prevDtmf, setPrevDtmf] = useState<string | null>(null)
  const [retryCount, setRetryCount] = useState(0)
  const [sessionId, setSessionId] = useState(() => `call-${Math.random().toString(36).slice(2, 10)}`)
  const [voiceMode, setVoiceMode] = useState<'idle' | 'listening' | 'processing' | 'speaking'>('idle')
  const [messages, setMessages] = useState<any[]>([
    {
      role: 'agent',
      content: 'Press 1 to confirm tomorrow\'s visit, 2 to cancel, 3 to reschedule.',
      timestamp: new Date().toISOString(),
    },
  ])
  const [lastResponse, setLastResponse] = useState<any>(null)
  const [sttError, setSttError] = useState('')
  const recognitionRef = useRef<any>(null)

  useEffect(() => {
    api.get('/visits').then((r) => setVisits(r.items || [])).catch(() => {})
  }, [])

  const speak = (text: string, detectedLang?: string) => {
    if (!ttsEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) return
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = detectedLang === 'hi' ? 'hi-IN' : lang
    utter.rate = 1.0
    utter.onstart = () => setVoiceMode('speaking')
    utter.onend = () => setVoiceMode('idle')
    utter.onerror = () => setVoiceMode('idle')
    window.speechSynthesis.speak(utter)
  }

  const sendTurn = async (opts: {
    dtmf?: string | null
    previousDtmf?: string | null
    text?: string
    overrideDryRun?: boolean
  }) => {
    const text = opts.text ?? input.trim()
    const dtmf = opts.dtmf ?? null
    if (!text && !dtmf) return

    setVoiceMode('processing')
    const userLabel = text || `[DTMF: ${dtmf}]`
    setMessages((prev) => [...prev, { role: 'customer', content: userLabel, timestamp: new Date().toISOString() }])
    setInput('')

    try {
      const res = await api.post('/calls/simulate', {
        visit_id: selectedVisitId ? Number(selectedVisitId) : null,
        call_session_id: sessionId,
        dtmf_key: dtmf,
        previous_dtmf: opts.previousDtmf !== undefined ? opts.previousDtmf : prevDtmf,
        user_message: text,
        conversation_history: messages.slice(-6).map((m) => ({ role: m.role, content: m.content })),
        retry_count: retryCount,
        dry_run: opts.overrideDryRun !== undefined ? opts.overrideDryRun : dryRun,
      })

      if (dtmf === '1' || dtmf === '3') setPrevDtmf(dtmf)
      if (res.intent === 'wrong_key') setRetryCount((c) => c + 1)
      setLastResponse(res)
      setMessages((prev) => [
        ...prev,
        {
          role: 'agent',
          content: res.final_reply,
          meta: res,
          timestamp: new Date().toISOString(),
        },
      ])
      speak(res.final_reply, res.detected_language)
      if (!ttsEnabled) setVoiceMode('idle')
    } catch (e: any) {
      setVoiceMode('idle')
      setMessages((prev) => [
        ...prev,
        { role: 'agent', content: `Error: ${e.message}`, timestamp: new Date().toISOString() },
      ])
    }
  }

  const toggleListening = () => {
    setSttError('')
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    if (!SR) {
      setSttError('Browser Speech-to-Text not supported here; use the text input or DTMF keypad below.')
      return
    }
    if (voiceMode === 'listening' && recognitionRef.current) {
      recognitionRef.current.stop()
      setVoiceMode('idle')
      return
    }
    const rec = new SR()
    rec.lang = lang
    rec.interimResults = false
    rec.onstart = () => setVoiceMode('listening')
    rec.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript || ''
      if (transcript) {
        sendTurn({ text: transcript })
      }
    }
    rec.onerror = (ev: any) => {
      setSttError(`Mic error: ${ev.error || 'unavailable'}. Use text fallback anytime.`)
      setVoiceMode('idle')
    }
    rec.onend = () => {
      setVoiceMode((m) => (m === 'listening' ? 'idle' : m))
    }
    recognitionRef.current = rec
    rec.start()
  }

  const resetCall = () => {
    setSessionId(`call-${Math.random().toString(36).slice(2, 10)}`)
    setPrevDtmf(null)
    setRetryCount(0)
    setLastResponse(null)
    setMessages([
      {
        role: 'agent',
        content: 'Press 1 to confirm tomorrow\'s visit, 2 to cancel, 3 to reschedule.',
        timestamp: new Date().toISOString(),
      },
    ])
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Live Voice AI Call Simulator"
        subtitle="Bilingual (English · Hindi · Hinglish) STT/TTS simulator backed by the real 8-agent LangGraph workflow"
        actions={
          <div className="flex items-center gap-2 flex-nowrap shrink-0">
            <select
              aria-label="Voice language"
              value={lang}
              onChange={(e) => setLang(e.target.value as 'en-IN' | 'hi-IN')}
              className="rc-input w-auto text-xs py-1.5"
            >
              <option value="en-IN">EN / Hinglish</option>
              <option value="hi-IN">Hindi (hi-IN)</option>
            </select>
            <button onClick={() => setTtsEnabled((v) => !v)} className="rc-btn-secondary text-xs py-1.5 whitespace-nowrap">
              {ttsEnabled ? <Volume2 className="w-3.5 h-3.5 text-teal-600" /> : <VolumeX className="w-3.5 h-3.5" />}
              {ttsEnabled ? 'TTS On' : 'Muted'}
            </button>
            <button onClick={resetCall} className="rc-btn-secondary text-xs py-1.5 whitespace-nowrap">
              <PhoneCall className="w-3.5 h-3.5" /> New Call
            </button>
          </div>
        }
      />

      {/* Quick Preset Strip for all 8 Shramii scenarios */}
      <div className="rc-card p-3">
        <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--ink-faint)] mb-2">
          One-Click Scenario Presets (Shramii Mandatory Test Cases + Bilingual)
        </div>
        <div className="flex flex-wrap gap-1.5">
          {MANDATORY_PRESETS.map((p) => (
            <button
              key={p.label}
              onClick={() => sendTurn({ dtmf: p.dtmf, previousDtmf: p.prev, text: p.msg, overrideDryRun: p.dryRun })}
              className="px-2.5 py-1.5 rounded-lg text-xs font-medium border border-[var(--border)] bg-[var(--surface-subtle)] hover:border-teal-500 hover:text-teal-700 dark:hover:text-teal-300 transition"
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Left: Phone & Live Transcript */}
        <div className="xl:col-span-7 flex flex-col gap-4">
          <div className="rc-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <select
                  aria-label="Select visit"
                  value={selectedVisitId}
                  onChange={(e) => setSelectedVisitId(e.target.value)}
                  className="rc-input w-auto text-xs"
                >
                  <option value="">Simulated Guest Call (No DB Mutation)</option>
                  {visits.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.visit_code} · {v.customer_name} ({v.slot_start})
                    </option>
                  ))}
                </select>
                <label className="inline-flex items-center gap-1.5 text-xs text-[var(--ink-muted)] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={dryRun}
                    onChange={(e) => setDryRun(e.target.checked)}
                    className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                  Dry-run (preserve live schedule)
                </label>
              </div>
              <span className="text-[11px] font-mono text-[var(--ink-faint)]">Session: {sessionId}</span>
            </div>

            <VoiceWaveform mode={voiceMode} />
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium capitalize text-[var(--ink-muted)]">
                Status:{' '}
                <strong className={voiceMode === 'listening' ? 'text-emerald-600' : voiceMode === 'processing' ? 'text-amber-600' : voiceMode === 'speaking' ? 'text-teal-600' : ''}>
                  {voiceMode}
                </strong>
              </span>
              {sttError && <span className="text-rose-600 text-[11px]">{sttError}</span>}
            </div>
          </div>

          {/* Chat Transcript */}
          <div className="rc-card flex flex-col h-[420px]">
            <div className="px-4 py-3 border-b border-[var(--border)] text-xs font-semibold text-[var(--ink-faint)] uppercase">
              Live Conversation Transcript
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {messages.map((m, i) => (
                <div key={i} className={`flex gap-2.5 ${m.role === 'customer' ? 'justify-end' : 'justify-start'}`}>
                  {m.role === 'agent' && (
                    <div className="w-7 h-7 rounded-lg bg-teal-700 text-white flex items-center justify-center shrink-0">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[82%] rounded-xl px-3.5 py-2.5 text-sm ${
                      m.role === 'customer'
                        ? 'bg-teal-700 text-white'
                        : 'bg-[var(--surface-subtle)] text-[var(--ink)] border border-[var(--border)]'
                    }`}
                  >
                    <p className="leading-relaxed">{m.content}</p>
                    {m.meta && (
                      <div className="flex flex-wrap items-center gap-1.5 mt-2 pt-2 border-t border-[var(--border)]/60">
                        <StatusBadge status={m.meta.intent || 'unknown'} />
                        <span className="text-[10px] font-mono text-[var(--ink-faint)]">
                          {m.meta.detected_language} · {m.meta.total_latency_ms}ms
                        </span>
                        {m.meta.requires_human && <StatusBadge status="escalated" />}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {/* Input + DTMF */}
            <div className="p-3 border-t border-[var(--border)] space-y-2.5">
              <div className="flex flex-wrap gap-1.5">
                {[
                  { k: '1', l: '1 · Confirm' },
                  { k: '2', l: '2 · Cancel' },
                  { k: '3', l: '3 · Reschedule' },
                  { k: '7', l: '7 · Wrong Key' },
                  { k: 'no_answer', l: 'No Answer' },
                ].map((btn) => (
                  <button
                    key={btn.k}
                    onClick={() => sendTurn({ dtmf: btn.k })}
                    className="px-2.5 py-1 rounded-md border border-[var(--border)] text-xs font-mono hover:bg-teal-50 dark:hover:bg-teal-950/50 hover:border-teal-500 transition"
                  >
                    {btn.l}
                  </button>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  sendTurn({})
                }}
                className="flex gap-2"
              >
                <button
                  type="button"
                  onClick={toggleListening}
                  className={`p-2.5 rounded-lg border transition ${
                    voiceMode === 'listening'
                      ? 'bg-emerald-600 text-white border-emerald-600'
                      : 'border-[var(--border)] hover:bg-[var(--surface-subtle)]'
                  }`}
                  title="Toggle Speech-to-Text microphone"
                >
                  {voiceMode === 'listening' ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                </button>
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Type in English, Hindi, or Hinglish..."
                  className="rc-input flex-1"
                />
                <button type="submit" disabled={voiceMode === 'processing'} className="rc-btn-primary px-4">
                  <Send className="w-4 h-4" /> Send
                </button>
              </form>
            </div>
          </div>
        </div>

        {/* Right: Structured Extraction, RAG & Execution Trace */}
        <div className="xl:col-span-5 space-y-4">
          {lastResponse?.safety_hazard && (
            <div className="rounded-xl border border-rose-300 bg-rose-50 dark:bg-rose-950/40 p-3.5 flex items-start gap-2.5 text-sm text-rose-800 dark:text-rose-200">
              <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
              <div>
                <strong>CRITICAL SAFETY ESCALATION ({lastResponse.human_ticket_code})</strong>
                <p className="text-xs mt-0.5">Standard scheduling bypassed. Human safety team notified immediately.</p>
              </div>
            </div>
          )}

          <div className="rc-card p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--ink-faint)] mb-2">
              Extracted Structured JSON
            </h3>
            <pre className="text-[11px] font-mono bg-[var(--surface-subtle)] border border-[var(--border)] rounded-lg p-3 overflow-x-auto max-h-56 text-[var(--ink)]">
              {JSON.stringify(lastResponse?.extracted_json || { status: 'Send a message or click a preset above' }, null, 2)}
            </pre>
          </div>

          {lastResponse?.rag_result && (
            <div className="rc-card p-4 space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--ink-faint)]">RAG Retrieval</h3>
                <StatusBadge status={lastResponse.rag_result.supported ? 'ok' : 'escalated'} />
              </div>
              <p className="text-xs text-[var(--ink-muted)]">
                Confidence: <strong>{lastResponse.rag_result.confidence}</strong> · Unknown Price:{' '}
                <strong>{String(lastResponse.rag_result.unknown_price)}</strong>
              </p>
              {lastResponse.rag_result.citations?.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {lastResponse.rag_result.citations.map((c: string) => (
                    <span key={c} className="text-[10px] font-mono px-2 py-0.5 rounded bg-teal-50 dark:bg-teal-950/50 text-teal-700 dark:text-teal-300 border border-teal-200 dark:border-teal-800">
                      {c}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="rc-card p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--ink-faint)] mb-2">
              LangGraph Execution Trace ({lastResponse?.trace_steps?.length || 0} nodes)
            </h3>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {(lastResponse?.trace_steps || []).length === 0 ? (
                <p className="text-xs text-[var(--ink-faint)]">Trace steps appear here after each simulated call turn.</p>
              ) : (
                lastResponse.trace_steps.map((s: any) => (
                  <div key={s.step_index} className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-[var(--ink)]">
                        {s.step_index}. {s.agent_name}
                      </span>
                      <span className="font-mono text-[10px] text-[var(--ink-faint)]">{s.latency_ms} ms</span>
                    </div>
                    <p className="text-[11px] text-[var(--ink-muted)] mt-1">{s.decision_reason}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
