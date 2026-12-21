import useOverview from './components/useOverview'
import './components/Overview.css'
import { useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  Bell,
  BrainCircuit,
  Camera,
  CheckCircle2,
  CircleHelp,
  RefreshCw,
  FileBarChart,
  FileText,
  LayoutDashboard,
  Menu,
  MonitorPlay,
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
import MovementTimeline from './components/MovementTimeline'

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

        </div>
      </aside>
    </>
  )
}

function Topbar({
  activePage,
  onMenuClick,
  onNavigate,
}: {
  activePage: Page
  onMenuClick: () => void
  onNavigate: (page: Page) => void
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
        <button className="icon-button search-button" aria-label="Search sessions" title="Search sessions" onClick={() => onNavigate('Session Reports')}>
          <Search size={18} />
        </button>
        <button className="icon-button notification-button" aria-label="Review events" title="Review events" onClick={() => onNavigate('Event Review')}>
          <Bell size={18} />
        </button>
        <div className="topbar-divider" />
        <button className="help-button" type="button" onClick={() => window.alert(pageDescriptions[activePage] + '\n\nSelect a saved recording with replay to inspect a track. Save decisions before leaving. Missing observations cannot establish inactivity.')}>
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

function Overview({ onNavigate, refresh, hideNames }: {
  onNavigate: (page: Page, session?: string) => void
  refresh: boolean
  hideNames: boolean
}) {
  const {finished,replays,recent,status,ready,review,camera,reload} = useOverview(refresh)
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
          <div className="welcome-label"><span className="welcome-pulse" /> LOCAL WORKSPACE</div>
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
        <MetricCard label="Finished sessions" value={ready ? String(finished.length) : '—'} detail="Latest 100 history entries" icon={MonitorPlay} tone="blue" />
        <MetricCard label="Video replays" value={ready ? String(replays.length) : '—'} detail="Recordings with saved files" icon={Video} tone="purple" />
        <MetricCard label="Pending reviews" value={review} detail={review === '—' ? 'No verified count' : 'Both types · latest ' + Math.min(5,replays.length) + ' replays'} icon={Users} tone="amber" />
        <MetricCard label="History API" value={status} detail="Local session history" icon={CheckCircle2} tone={ready ? 'green' : 'amber'} />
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
          {recent.length ? <div className="scarb-recent">
            {recent.map(row => <button key={row.session_id} onClick={() => onNavigate('Session Reports',row.session_id)}>
              {row.job_id ? <Video size={17}/> : <FileText size={17}/>}
              <span>{hideNames ? row.session_id : row.original_filename || 'Live camera'}
                <small>{new Date(row.created_at).toLocaleString()} · {row.job_id ? 'Replay' : 'No replay'}{hideNames ? '' : ' · ' + row.session_id}</small>
              </span><ArrowRight size={15}/>
            </button>)}
          </div> : <div className="empty-state" role="status">
            <div className="empty-icon"><FileText size={22} /></div>
            <strong>{ready ? 'No finished sessions' : status === 'Checking' ? 'Loading session history…' : 'Session history unavailable'}</strong>
            {ready ? <button className="secondary-button" onClick={() => onNavigate('Video Analysis')}>Start with a video</button>
              : <button className="secondary-button" onClick={reload}>Retry</button>}
          </div>}
        </section>

        <section className="panel status-panel">
          <div className="panel-heading">
            <div>
              <h3>System overview</h3>
              <p>Application components</p>
            </div>
            <button className="icon-button subtle-button" aria-label="Refresh dashboard" title="Refresh dashboard" onClick={reload}><RefreshCw size={17} /></button>
          </div>
          <div className="system-list">
            <div className="system-row">
              <div className="system-row-icon blue"><MonitorPlay size={17} /></div>
              <div className="system-row-copy"><strong>Web application</strong><span>Frontend interface</span></div>
              <span className="system-state state-ready"><span /> Running</span>
            </div>
            <div className="system-row">
              <div className="system-row-icon purple"><BrainCircuit size={17} /></div>
              <div className="system-row-copy"><strong>Session history API</strong><span>FastAPI connection</span></div>
              <span className={'system-state ' + (ready ? 'state-ready' : 'state-pending')}><span /> {status}</span>
            </div>
            <div className="system-row">
              <div className="system-row-icon green"><Activity size={17} /></div>
              <div className="system-row-copy"><strong>Video replays</strong><span>Saved recordings</span></div>
              <span className="system-state state-neutral"><span /> {ready ? replays.length + ' available' : 'Unknown'}</span>
            </div>
            <div className="system-row">
              <div className="system-row-icon amber"><Camera size={17} /></div>
              <div className="system-row-copy"><strong>Camera access</strong><span>Browser permission</span></div>
              <span className="system-state state-neutral"><span /> {camera}</span>
            </div>
          </div>
          <div className="system-note">
            <AlertCircle size={15} />
            History connectivity does not verify model readiness. Camera access is checked without starting capture.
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

function preference(key:string) {
  try { return localStorage.getItem('scarb.'+key) === 'true' } catch { return false }
}

function App() {
  const [activePage, setActivePage] = useState<Page>('Overview')
  const [mobileOpen, setMobileOpen] = useState(false)

  const [session,setSession] = useState('')
  const [refresh,setRefresh] = useState(() => preference('refresh'))
  const [hideNames,setHideNames] = useState(() => preference('hideNames'))
  const [notice,setNotice] = useState('')
  useEffect(() => { document.title = 'SAACHIVYA MEDICAL · ' + activePage },[activePage])
  function savePreference(key:string,value:boolean) {
    try {
      localStorage.setItem('scarb.'+key,String(value))
      setNotice('Saved in this browser.')
    } catch { setNotice('Browser storage unavailable. Changes apply until reload.') }
  }

  const [reviewDirty, setReviewDirty] = useState(false)
  function navigate(page: Page, sid = '') {
    if (activePage === page) return
    if (reviewDirty && !window.confirm('Leave Event Review and discard unsaved changes?')) return
    setReviewDirty(false)
    setSession(sid)
    setActivePage(page)
  }

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={navigate}
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
      />

      <main className="main-area">
        <Topbar onNavigate={navigate} activePage={activePage} onMenuClick={() => setMobileOpen(true)} />

        <div className="page-content">
          {activePage === 'Overview' ? (
            <Overview onNavigate={navigate} refresh={refresh} hideNames={hideNames} />
          ) : activePage === 'Video Analysis' ? (
            <VideoAnalysis />
          ) : activePage === 'Live Monitoring' ? (
            <LiveMonitoring />
          ) : activePage === 'Movement Timeline' ? (
            <MovementTimeline key="timeline" />
          ) : activePage === 'Event Review' ? (
            <MovementTimeline key="events" onDirty={setReviewDirty} />
          ) : activePage === 'Observability' || activePage === 'Session Reports' ? (
            <MovementTimeline key={activePage} initialSession={session} insight={activePage} />
          ) : (
            <section className="panel scarb-settings">
              <h1>Workspace settings</h1>
              <p>Overview preferences are saved in this browser.</p>
              <label><input type="checkbox" checked={hideNames} onChange={e => {
                setHideNames(e.target.checked)
                savePreference('hideNames',e.target.checked)
              }}/>Show session IDs instead of filenames on Overview</label>
              <label><input type="checkbox" checked={refresh} onChange={e => {
                setRefresh(e.target.checked)
                savePreference('refresh',e.target.checked)
              }}/>Refresh Overview when this window regains focus</label>
              <p role="status">{notice}</p>
              <h3>Local data and camera</h3>
              <p>Use browser site permissions to manage the camera. These preferences leave recordings, saved reviews and analysis thresholds unchanged.</p>
              <button className="secondary-button" onClick={() => navigate('Session Reports')}>Open session reports</button>
            </section>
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
