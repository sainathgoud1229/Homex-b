import { useState } from 'react'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  Bell,
  BrainCircuit,
  Camera,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  Clock3,
  FileBarChart,
  FileText,
  LayoutDashboard,
  Menu,
  MonitorPlay,
  MoreHorizontal,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Users,
  Video,
  X,
  type LucideIcon,
} from 'lucide-react'
import './App.css'
import VideoAnalysis from './components/VideoAnalysis'
import LiveMonitoring from './components/LiveMonitoring'

type Page =
  | 'Overview'
  | 'Video Analysis'
  | 'Live Monitoring'
  | 'Movement Timeline'
  | 'Event Review'
  | 'Observability'
  | 'Session Reports'
  | 'Settings'

type NavItem = {
  label: Page
  icon: LucideIcon
}

const primaryNavigation: NavItem[] = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Video Analysis', icon: Video },
  { label: 'Live Monitoring', icon: Camera },
  { label: 'Movement Timeline', icon: Activity },
]

const reviewNavigation: NavItem[] = [
  { label: 'Event Review', icon: ShieldCheck },
  { label: 'Observability', icon: BrainCircuit },
  { label: 'Session Reports', icon: FileBarChart },
]

const pageDescriptions: Record<Page, string> = {
  Overview: 'Monitor sessions, review activity, and understand system status.',
  'Video Analysis': 'Upload and analyse a recorded video session.',
  'Live Monitoring': 'Monitor a live camera feed with real-time pose processing.',
  'Movement Timeline': 'Explore timestamped movement observations across a session.',
  'Event Review': 'Review machine-generated event candidates and record human decisions.',
  Observability: 'Understand frame analysability and landmark visibility.',
  'Session Reports': 'Access session summaries and generated analysis reports.',
  Settings: 'Manage application preferences and privacy controls.',
}

function SidebarLink({
  item,
  active,
  onClick,
}: {
  item: NavItem
  active: boolean
  onClick: () => void
}) {
  const Icon = item.icon

  return (
    <button
      className={`nav-link ${active ? 'active' : ''}`}
      onClick={onClick}
      type="button"
    >
      <Icon size={18} strokeWidth={1.8} />
      <span>{item.label}</span>
      {item.label === 'Event Review' && <span className="nav-dot" />}
    </button>
  )
}

function Sidebar({
  activePage,
  onNavigate,
  mobileOpen,
  onClose,
}: {
  activePage: Page
  onNavigate: (page: Page) => void
  mobileOpen: boolean
  onClose: () => void
}) {
  const navigate = (page: Page) => {
    onNavigate(page)
    onClose()
  }

  return (
    <>
      {mobileOpen && <button className="sidebar-backdrop" onClick={onClose} aria-label="Close menu" />}
      <aside className={`sidebar ${mobileOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">
            <Activity size={23} strokeWidth={2.2} />
          </div>
          <div className="brand-copy">
            <span className="brand-name">SAACHIVYA</span>
            <span className="brand-subtitle">MEDICAL</span>
          </div>
          <button className="mobile-close icon-button" onClick={onClose} aria-label="Close navigation">
            <X size={19} />
          </button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">SM</div>
          <div className="workspace-copy">
            <span>Medical Workspace</span>
            <small>Local environment</small>
          </div>
          <ChevronDown size={15} className="muted-icon" />
        </div>

        <div className="nav-section">
          <span className="nav-heading">WORKSPACE</span>
          {primaryNavigation.map((item) => (
            <SidebarLink
              key={item.label}
              item={item}
              active={activePage === item.label}
              onClick={() => navigate(item.label)}
            />
          ))}
        </div>

        <div className="nav-section">
          <span className="nav-heading">INSIGHTS & REVIEW</span>
          {reviewNavigation.map((item) => (
            <SidebarLink
              key={item.label}
              item={item}
              active={activePage === item.label}
              onClick={() => navigate(item.label)}
            />
          ))}
        </div>

        <div className="sidebar-spacer" />

        <button
          className={`nav-link settings-link ${activePage === 'Settings' ? 'active' : ''}`}
          onClick={() => navigate('Settings')}
          type="button"
        >
          <Settings size={18} />
          <span>Settings</span>
        </button>

        <div className="sidebar-footer">
          <div className="profile-avatar">SG</div>
          <div className="profile-copy">
            <strong>Workspace User</strong>
            <span>Administrator</span>
          </div>
          <MoreHorizontal size={19} className="muted-icon" />
        </div>
      </aside>
    </>
  )
}

function Topbar({
  activePage,
  onMenuClick,
}: {
  activePage: Page
  onMenuClick: () => void
}) {
  return (
    <header className="topbar">
      <div className="topbar-left">
        <button className="icon-button menu-button" onClick={onMenuClick} aria-label="Open navigation">
          <Menu size={20} />
        </button>
        <div className="breadcrumb">
          <span>Workspace</span>
          <span className="breadcrumb-divider">/</span>
          <strong>{activePage}</strong>
        </div>
      </div>

      <div className="topbar-actions">
        <div className="environment-pill">
          <span className="status-dot" />
          Local environment
        </div>
        <button className="icon-button search-button" aria-label="Search">
          <Search size={18} />
        </button>
        <button className="icon-button notification-button" aria-label="Notifications">
          <Bell size={18} />
          <span />
        </button>
        <div className="topbar-divider" />
        <button className="help-button" type="button">
          <CircleHelp size={17} />
          <span>Help</span>
        </button>
      </div>
    </header>
  )
}

function SectionTitle({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="section-title-row">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      {action && <div className="section-action">{action}</div>}
    </div>
  )
}

function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
  tone,
}: {
  label: string
  value: string
  detail: string
  icon: LucideIcon
  tone: string
}) {
  return (
    <article className="metric-card">
      <div className="metric-top">
        <span>{label}</span>
        <div className={`metric-icon ${tone}`}><Icon size={18} /></div>
      </div>
      <div className="metric-value">{value}</div>
      <div className="metric-detail">{detail}</div>
    </article>
  )
}

function Overview({ onNavigate }: { onNavigate: (page: Page) => void }) {
  return (
    <>
      <SectionTitle
        eyebrow="WORKSPACE OVERVIEW"
        title="Good to see you."
        description="Here's the current status of your movement analysis workspace."
        action={
          <button className="primary-button" onClick={() => onNavigate('Video Analysis')}>
            <Plus size={17} />
            New analysis
          </button>
        }
      />

      <div className="welcome-banner">
        <div className="welcome-content">
          <div className="welcome-label"><span className="welcome-pulse" /> WORKSPACE READY</div>
          <h2>Movement insights, made clearer.</h2>
          <p>
            Analyse recorded videos, monitor live camera sessions, and review
            timestamped movement observations in one workspace.
          </p>
          <div className="welcome-actions">
            <button className="banner-button" onClick={() => onNavigate('Video Analysis')}>
              <Video size={16} /> Analyse a video <ArrowRight size={15} />
            </button>
            <button className="banner-link" onClick={() => onNavigate('Live Monitoring')}>
              Open live monitoring
            </button>
          </div>
        </div>
        <div className="welcome-visual" aria-hidden="true">
          <div className="visual-orbit orbit-one" />
          <div className="visual-orbit orbit-two" />
          <div className="visual-core"><Activity size={42} /></div>
          <div className="visual-chip chip-top"><span className="status-dot" /> Pose pipeline</div>
          <div className="visual-chip chip-bottom"><ShieldCheck size={14} /> Human review</div>
        </div>
      </div>

      <div className="metrics-grid">
        <MetricCard label="Total sessions" value="—" detail="No sessions loaded yet" icon={MonitorPlay} tone="blue" />
        <MetricCard label="Video analyses" value="—" detail="Awaiting backend connection" icon={Video} tone="purple" />
        <MetricCard label="Review candidates" value="—" detail="Human review workflow" icon={Users} tone="amber" />
        <MetricCard label="System status" value="Ready" detail="Frontend running locally" icon={CheckCircle2} tone="green" />
      </div>

      <div className="content-grid">
        <section className="panel sessions-panel">
          <div className="panel-heading">
            <div>
              <h3>Recent sessions</h3>
              <p>Your latest recorded and live analysis sessions</p>
            </div>
            <button className="text-button" onClick={() => onNavigate('Session Reports')}>
              View reports <ArrowRight size={14} />
            </button>
          </div>
          <div className="empty-state">
            <div className="empty-icon"><FileText size={22} /></div>
            <strong>No sessions available</strong>
            <p>Processed sessions will appear here once the backend is connected.</p>
            <button className="secondary-button" onClick={() => onNavigate('Video Analysis')}>
              Start with a video <ArrowRight size={14} />
            </button>
          </div>
        </section>

        <section className="panel status-panel">
          <div className="panel-heading">
            <div>
              <h3>System overview</h3>
              <p>Application components</p>
            </div>
            <button className="icon-button subtle-button" aria-label="More system options"><MoreHorizontal size={19} /></button>
          </div>
          <div className="system-list">
            <div className="system-row">
              <div className="system-row-icon blue"><MonitorPlay size={17} /></div>
              <div className="system-row-copy"><strong>Web application</strong><span>Frontend interface</span></div>
              <span className="system-state state-ready"><span /> Running</span>
            </div>
            <div className="system-row">
              <div className="system-row-icon purple"><BrainCircuit size={17} /></div>
              <div className="system-row-copy"><strong>AI processing API</strong><span>FastAPI connection</span></div>
              <span className="system-state state-pending"><span /> Not connected</span>
            </div>
            <div className="system-row">
              <div className="system-row-icon green"><Activity size={17} /></div>
              <div className="system-row-copy"><strong>Pose pipeline</strong><span>MediaPipe ONNX</span></div>
              <span className="system-state state-pending"><span /> Not connected</span>
            </div>
            <div className="system-row">
              <div className="system-row-icon amber"><Camera size={17} /></div>
              <div className="system-row-copy"><strong>Camera access</strong><span>Browser permission</span></div>
              <span className="system-state state-neutral"><span /> Not started</span>
            </div>
          </div>
          <div className="system-note">
            <AlertCircle size={15} />
            Backend and camera checks will become active during integration.
          </div>
        </section>
      </div>

      <div className="bottom-grid">
        <section className="panel quick-panel">
          <div className="panel-heading">
            <div><h3>Quick access</h3><p>Choose where you want to work</p></div>
          </div>
          <div className="quick-links">
            <button onClick={() => onNavigate('Video Analysis')} className="quick-link">
              <div className="quick-icon blue"><Video size={19} /></div>
              <span><strong>Video analysis</strong><small>Recorded footage</small></span>
              <ArrowUpRight size={16} />
            </button>
            <button onClick={() => onNavigate('Live Monitoring')} className="quick-link">
              <div className="quick-icon purple"><Camera size={19} /></div>
              <span><strong>Live monitoring</strong><small>Camera sessions</small></span>
              <ArrowUpRight size={16} />
            </button>
            <button onClick={() => onNavigate('Event Review')} className="quick-link">
              <div className="quick-icon amber"><ShieldCheck size={19} /></div>
              <span><strong>Event review</strong><small>Human verification</small></span>
              <ArrowUpRight size={16} />
            </button>
          </div>
        </section>

        <section className="panel note-panel">
          <div className="note-heading"><ShieldCheck size={17} /><span>Clinical safety principles</span></div>
          <p>
            This workspace records observable movement information. Machine-generated
            candidates require human review and are not medical diagnoses.
          </p>
          <div className="note-footer"><CheckCircle2 size={14} /> Human review remains essential</div>
        </section>
      </div>
    </>
  )
}

function FeaturePlaceholder({
  page,
  onNavigate,
}: {
  page: Page
  onNavigate: (page: Page) => void
}) {
  const configs: Record<Exclude<Page, 'Overview'>, {
    icon: LucideIcon
    title: string
    subtitle: string
    steps: string[]
  }> = {
    'Video Analysis': {
      icon: Video,
      title: 'Recorded video analysis',
      subtitle: 'Upload a recording and process it through the MediaPipe pose pipeline.',
      steps: ['Select a video file', 'Create an analysis session', 'Process frames and landmarks', 'Review timestamped observations'],
    },
    'Live Monitoring': {
      icon: Camera,
      title: 'Live camera monitoring',
      subtitle: 'Use your browser camera for a live movement observation session.',
      steps: ['Request camera permission', 'Start a monitoring session', 'Stream frames to the processing API', 'Stop and review the session'],
    },
    'Movement Timeline': {
      icon: Activity,
      title: 'Movement timeline',
      subtitle: 'Explore movement observations using synchronized session timestamps.',
      steps: ['Select a processed session', 'Load timestamped observations', 'Inspect movement intervals', 'Open related review candidates'],
    },
    'Event Review': {
      icon: ShieldCheck,
      title: 'Event review centre',
      subtitle: 'Review machine-generated candidates and record independent human decisions.',
      steps: ['Load pending candidates', 'Inspect evidence and video clips', 'Accept, correct, or dismiss a candidate', 'Save reviewer notes'],
    },
    Observability: {
      icon: BrainCircuit,
      title: 'Observability analytics',
      subtitle: 'Understand when the pose pipeline can and cannot observe body landmarks.',
      steps: ['Frame analysability', 'Landmark visibility by body region', 'Tracking quality warnings', 'Unavailable and occluded intervals'],
    },
    'Session Reports': {
      icon: FileBarChart,
      title: 'Session reports',
      subtitle: 'Access processing summaries, observability metrics, and review outcomes.',
      steps: ['Session processing summary', 'Frame and landmark statistics', 'Event review status', 'Exportable session reports'],
    },
    Settings: {
      icon: Settings,
      title: 'Workspace settings',
      subtitle: 'Application configuration and privacy controls.',
      steps: ['Local processing configuration', 'Camera permissions', 'Data retention preferences', 'Session deletion controls'],
    },
  }

  if (page === 'Overview') return null

  const config = configs[page]
  const Icon = config.icon

  return (
    <>
      <SectionTitle
        eyebrow="WORKSPACE"
        title={config.title}
        description={pageDescriptions[page]}
      />
      <section className="feature-intro panel">
        <div className="feature-icon"><Icon size={27} /></div>
        <div>
          <div className="eyebrow">MODULE INITIALIZED</div>
          <h2>{config.title}</h2>
          <p>{config.subtitle}</p>
        </div>
      </section>

      <section className="panel workflow-panel">
        <div className="panel-heading">
          <div><h3>Planned workflow</h3><p>These steps will be enabled as the backend is integrated.</p></div>
          <span className="coming-soon">Integration pending</span>
        </div>
        <div className="workflow-list">
          {config.steps.map((step, index) => (
            <div className="workflow-step" key={step}>
              <div className="workflow-number">{String(index + 1).padStart(2, '0')}</div>
              <span>{step}</span>
              <Clock3 size={16} className="muted-icon" />
            </div>
          ))}
        </div>
        <div className="integration-notice">
          <AlertCircle size={17} />
          <div>
            <strong>This module is not connected to the AI backend yet.</strong>
            <p>No analysis is being performed and no results are being simulated.</p>
          </div>
        </div>
        <button className="secondary-button back-button" onClick={() => onNavigate('Overview')}>
          Return to overview <ArrowRight size={14} />
        </button>
      </section>
    </>
  )
}

function App() {
  const [activePage, setActivePage] = useState<Page>('Overview')
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
      />

      <main className="main-area">
        <Topbar activePage={activePage} onMenuClick={() => setMobileOpen(true)} />

        <div className="page-content">
          {activePage === 'Overview' ? (
            <Overview onNavigate={setActivePage} />
          ) : activePage === 'Video Analysis' ? (
            <VideoAnalysis />
          ) : activePage === 'Live Monitoring' ? (
            <LiveMonitoring />
          ) : (
            <FeaturePlaceholder page={activePage} onNavigate={setActivePage} />
          )}

          <footer className="app-footer">
            <span>SAACHIVYA MEDICAL <span className="footer-separator">·</span> Local workspace</span>
            <span>Movement observation platform <span className="footer-separator">·</span> v0.1.0</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App
