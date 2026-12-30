import React from 'react'

export function StatusBadge({ status }: { status: string }) {
  const s = (status || 'unknown').toLowerCase()
  const styles: Record<string, string> = {
    confirmed: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20',
    healthy: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20',
    ok: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20',
    promoted: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20',
    resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20',
    success: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20',

    rescheduled: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-500/10 dark:text-sky-300 dark:border-sky-500/20',
    in_progress: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-500/10 dark:text-sky-300 dark:border-sky-500/20',

    pending_confirmation: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20',
    pending: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20',
    waiting: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20',
    open: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20',
    medium: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20',
    high: 'bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-500/10 dark:text-orange-300 dark:border-orange-500/20',

    escalated_human: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/20',
    escalated: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/20',
    emergency: 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-500/20 dark:text-rose-200 dark:border-rose-500/30',
    critical: 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-500/20 dark:text-rose-200 dark:border-rose-500/30',
    cancelled: 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-700/40 dark:text-slate-300 dark:border-slate-600',
    dnd_suppressed: 'bg-slate-200 text-slate-700 border-slate-300 dark:bg-slate-700 dark:text-slate-200 dark:border-slate-600',
    error: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/20',
    unhealthy: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/20',
  }
  const cls =
    styles[s] ||
    'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700'

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md border text-[11px] font-semibold tracking-tight whitespace-nowrap ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  )
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string
  subtitle: string
  actions?: React.ReactNode
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6">
      <div>
        <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[var(--ink)]">{title}</h1>
        <p className="text-sm text-[var(--ink-faint)] mt-0.5">{subtitle}</p>
      </div>
      {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
    </div>
  )
}

export function LoadingState({ label = 'Loading data...' }: { label?: string }) {
  return (
    <div className="rc-card p-10 flex items-center justify-center gap-3 text-sm text-[var(--ink-faint)]">
      <div className="h-4 w-4 rounded-full border-2 border-teal-600 border-t-transparent animate-spin" />
      <span>{label}</span>
    </div>
  )
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-xl border border-rose-200 dark:border-rose-500/30 bg-rose-50 dark:bg-rose-500/10 p-4 flex items-center justify-between gap-3 text-sm text-rose-700 dark:text-rose-200">
      <span>{message}</span>
      {onRetry && (
        <button onClick={onRetry} className="rc-btn-secondary text-xs py-1 px-2.5">
          Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="rc-card p-10 text-center">
      <p className="text-sm font-semibold text-[var(--ink)]">{title}</p>
      <p className="text-xs text-[var(--ink-faint)] mt-1">{description}</p>
    </div>
  )
}

export function VoiceWaveform({ mode }: { mode: 'idle' | 'listening' | 'processing' | 'speaking' }) {
  const bars = 24
  const colorMap = {
    idle: 'bg-slate-300 dark:bg-slate-600',
    listening: 'bg-emerald-500',
    processing: 'bg-amber-500',
    speaking: 'bg-teal-600 dark:bg-teal-400',
  }
  return (
    <div className="flex items-center justify-center gap-1 h-12 px-4 rounded-lg bg-[var(--surface-subtle)] border border-[var(--border)]">
      {Array.from({ length: bars }).map((_, i) => {
        const active = mode !== 'idle'
        const h = active ? `${25 + ((i * 37) % 65)}%` : '22%'
        return (
          <span
            key={i}
            className={`w-1 rounded-full transition-all duration-300 ${colorMap[mode]} ${active ? 'animate-pulse' : ''}`}
            style={{
              height: h,
              animationDelay: `${(i % 8) * 90}ms`,
              animationDuration: mode === 'processing' ? '0.6s' : '0.95s',
            }}
          />
        )
      })}
    </div>
  )
}
