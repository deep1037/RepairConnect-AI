import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Calendar,
  FileSearch,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  ListChecks,
  Menu,
  Moon,
  PhoneCall,
  Settings,
  Sun,
  Users,
  Wrench,
  X,
} from 'lucide-react'
import { OverviewPage } from './pages/OverviewPage'
import { CallSimulatorPage } from './pages/CallSimulatorPage'
import { AgentWorkflowPage } from './pages/AgentWorkflowPage'
import { CalendarPage } from './pages/CalendarPage'
import { TechniciansPage } from './pages/TechniciansPage'
import { CustomersPage } from './pages/CustomersPage'
import { WaitlistPage } from './pages/WaitlistPage'
import { HumanReviewPage } from './pages/HumanReviewPage'
import { KnowledgeBasePage } from './pages/KnowledgeBasePage'
import { EvaluationLabPage } from './pages/EvaluationLabPage'
import { AuditLogsPage } from './pages/AuditLogsPage'
import { SettingsHealthPage } from './pages/SettingsHealthPage'

const NAV_ITEMS = [
  { id: 'overview', label: 'Operations Overview', icon: LayoutDashboard, group: 'Control Tower' },
  { id: 'simulator', label: 'Voice AI Simulator', icon: PhoneCall, group: 'Control Tower' },
  { id: 'workflow', label: 'Agent Workflow', icon: GitBranch, group: 'Control Tower' },
  { id: 'calendar', label: 'Appointment Calendar', icon: Calendar, group: 'Scheduling' },
  { id: 'technicians', label: 'Technicians', icon: Wrench, group: 'Scheduling' },
  { id: 'customers', label: 'Customers & DND', icon: Users, group: 'Scheduling' },
  { id: 'waitlist', label: 'Smart Waitlist', icon: ListChecks, group: 'Scheduling' },
  { id: 'reviews', label: 'Human Review Queue', icon: AlertTriangle, group: 'AI Governance' },
  { id: 'knowledge', label: 'Knowledge Base', icon: BookOpen, group: 'AI Governance' },
  { id: 'evaluation', label: 'AI Evaluation Lab', icon: FlaskConical, group: 'AI Governance' },
  { id: 'audit', label: 'Audit & MongoDB', icon: FileSearch, group: 'Platform' },
  { id: 'settings', label: 'Health & Settings', icon: Settings, group: 'Platform' },
]

export function App() {
  const [page, setPage] = useState('overview')
  const [dark, setDark] = useState(() => localStorage.getItem('rc_theme') === 'dark')
  const [mobileOpen, setMobileOpen] = useState(false)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('rc_theme', dark ? 'dark' : 'light')
  }, [dark])

  const renderPage = () => {
    switch (page) {
      case 'overview':
        return <OverviewPage onNavigate={setPage} />
      case 'simulator':
        return <CallSimulatorPage />
      case 'workflow':
        return <AgentWorkflowPage />
      case 'calendar':
        return <CalendarPage />
      case 'technicians':
        return <TechniciansPage />
      case 'customers':
        return <CustomersPage />
      case 'waitlist':
        return <WaitlistPage />
      case 'reviews':
        return <HumanReviewPage />
      case 'knowledge':
        return <KnowledgeBasePage />
      case 'evaluation':
        return <EvaluationLabPage />
      case 'audit':
        return <AuditLogsPage />
      case 'settings':
        return <SettingsHealthPage />
      default:
        return <OverviewPage onNavigate={setPage} />
    }
  }

  const groups = ['Control Tower', 'Scheduling', 'AI Governance', 'Platform']

  const SidebarContent = (
    <div className="flex flex-col h-full">
      <div className="px-4 h-14 flex items-center gap-2.5 border-b border-[var(--border)] shrink-0">
        <div className="w-8 h-8 rounded-lg bg-teal-700 text-white flex items-center justify-center shrink-0">
          <Activity className="w-4 h-4" />
        </div>
        <div className="min-w-0">
          <div className="text-sm font-bold tracking-tight truncate">RepairConnect AI</div>
          <div className="text-[10px] font-mono text-[var(--ink-faint)]">v2.0 · Offline-Ready</div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-2.5 space-y-3">
        {groups.map((grp) => (
          <div key={grp}>
            <div className="px-2.5 mb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-faint)]">
              {grp}
            </div>
            <div className="space-y-0.5">
              {NAV_ITEMS.filter((n) => n.group === grp).map((item) => {
                const Icon = item.icon
                const active = page === item.id
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setPage(item.id)
                      setMobileOpen(false)
                    }}
                    className={`w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded-lg text-[12.5px] font-medium transition ${
                      active
                        ? 'bg-teal-700 text-white shadow-sm'
                        : 'text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </button>
                )
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-2.5 border-t border-[var(--border)] shrink-0">
        <button
          onClick={() => setDark((d) => !d)}
          className="w-full rc-btn-secondary justify-between text-xs py-1.5"
        >
          <span>{dark ? 'Light Theme' : 'Dark Theme'}</span>
          {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-[var(--canvas)] text-[var(--ink)]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 bg-[var(--surface)] border-r border-[var(--border)] sticky top-0 h-screen">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 bg-[var(--surface)] border-r border-[var(--border)] h-full shadow-xl">
            <div className="flex justify-end p-2 border-b border-[var(--border)]">
              <button onClick={() => setMobileOpen(false)} className="p-1.5 rounded-lg hover:bg-[var(--surface-subtle)]">
                <X className="w-4 h-4" />
              </button>
            </div>
            {SidebarContent}
          </div>
          <div className="flex-1 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="lg:hidden h-14 px-4 flex items-center justify-between bg-[var(--surface)] border-b border-[var(--border)] sticky top-0 z-40">
          <button onClick={() => setMobileOpen(true)} className="p-1.5 rounded-lg hover:bg-[var(--surface-subtle)]">
            <Menu className="w-5 h-5" />
          </button>
          <span className="text-sm font-bold">RepairConnect AI 2.0</span>
          <button onClick={() => setDark((d) => !d)} className="p-1.5 rounded-lg hover:bg-[var(--surface-subtle)]">
            {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
          </button>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {renderPage()}
        </main>
      </div>
    </div>
  )
}
export default App
