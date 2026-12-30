import { useEffect, useState } from 'react'
import { MapPin, Phone, Plus, Star, Wrench } from 'lucide-react'
import { api } from '../lib/api'
import { LoadingState, PageHeader, StatusBadge } from '../components/UI'

export function TechniciansPage() {
  const [techs, setTechs] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ tech_code: 'TECH-04', name: '', phone: '+91-98765-', skills: 'ac, refrigerator', zones: 'Indiranagar, Koramangala' })

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.get('/technicians')
      setTechs(r.items || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    await api.post('/technicians', {
      tech_code: form.tech_code,
      name: form.name,
      phone: form.phone,
      skills: form.skills.split(',').map((s) => s.trim()).filter(Boolean),
      zones: form.zones.split(',').map((s) => s.trim()).filter(Boolean),
    })
    setShowForm(false)
    setForm({ tech_code: `TECH-0${techs.length + 2}`, name: '', phone: '+91-98765-', skills: 'ac, refrigerator', zones: 'Indiranagar' })
    load()
  }

  if (loading && !techs.length) return <LoadingState />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Technician Management"
        subtitle="Skill matrix, zone coverage, ratings, and daily capacity balancing"
        actions={
          <button onClick={() => setShowForm((v) => !v)} className="rc-btn-primary">
            <Plus className="w-4 h-4" /> Add Technician
          </button>
        }
      />

      {showForm && (
        <form onSubmit={submit} className="rc-card p-4 grid grid-cols-1 md:grid-cols-3 gap-3">
          <input required value={form.tech_code} onChange={(e) => setForm({ ...form, tech_code: e.target.value })} placeholder="Code (TECH-04)" className="rc-input" />
          <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Full name" className="rc-input" />
          <input required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="Phone" className="rc-input" />
          <input required value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} placeholder="Skills (comma separated)" className="rc-input" />
          <input required value={form.zones} onChange={(e) => setForm({ ...form, zones: e.target.value })} placeholder="Zones (comma separated)" className="rc-input" />
          <button type="submit" className="rc-btn-primary">Save Technician</button>
        </form>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {techs.map((t) => (
          <div key={t.id} className="rc-card p-5 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <span className="font-mono text-[11px] font-semibold text-teal-700 dark:text-teal-400">{t.tech_code}</span>
                <h3 className="text-base font-bold text-[var(--ink)]">{t.name}</h3>
                <p className="text-xs text-[var(--ink-faint)] flex items-center gap-1 mt-0.5">
                  <Phone className="w-3 h-3" /> {t.phone}
                </p>
              </div>
              <div className="flex items-center gap-1 text-xs font-semibold text-amber-600">
                <Star className="w-3.5 h-3.5 fill-amber-400" /> {t.rating}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="text-[var(--ink-muted)]">Tomorrow Load ({t.assigned_tomorrow}/{t.max_daily_visits})</span>
                <span className="font-mono font-semibold">{t.utilization_pct}%</span>
              </div>
              <div className="h-2 rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                <div className="h-full bg-teal-600 rounded-full transition-all" style={{ width: `${Math.min(100, t.utilization_pct)}%` }} />
              </div>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex items-center gap-1.5 text-[var(--ink-faint)]"><Wrench className="w-3.5 h-3.5" /> Skills</div>
              <div className="flex flex-wrap gap-1">
                {(t.skills || []).map((s: string) => (
                  <span key={s} className="px-2 py-0.5 rounded bg-teal-50 dark:bg-teal-950/40 text-teal-700 dark:text-teal-300 border border-teal-200 dark:border-teal-800 capitalize text-[11px]">
                    {s.replace(/_/g, ' ')}
                  </span>
                ))}
              </div>
              <div className="flex items-center gap-1.5 text-[var(--ink-faint)] pt-1"><MapPin className="w-3.5 h-3.5" /> Zones</div>
              <div className="flex flex-wrap gap-1">
                {(t.zones || []).map((z: string) => (
                  <span key={z} className="px-2 py-0.5 rounded bg-[var(--surface-subtle)] text-[var(--ink-muted)] border border-[var(--border)] text-[11px]">
                    {z}
                  </span>
                ))}
              </div>
            </div>
            <div className="pt-1"><StatusBadge status={t.is_active ? 'healthy' : 'cancelled'} /></div>
          </div>
        ))}
      </div>
    </div>
  )
}
