import { useCallback, useEffect, useState } from 'react'
import './App.css'

const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const TODAY_LABEL = new Date().toLocaleDateString('en-US', {
  weekday: 'long',
  month: 'long',
  day: 'numeric',
}).toUpperCase()

async function request(path, token, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: ['B', 'earer ', token].join('') } : {}),
      ...options.headers,
    },
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(data.detail || 'Something went wrong. Please try again.')
  }
  return response.status === 204 ? null : response.json()
}

function Auth({ onLogin }) {
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      const path = mode === 'login' ? '/api/auth/login' : '/api/auth/register'
      const result = await request(path, null, {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      onLogin(result.access_token)
    } catch (issue) {
      setError(issue.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-panel">
        <Brand />
        <div className="auth-copy">
          <span className="eyebrow">YOUR LEAD ENGINE</span>
          <h1>Turn every visit into a conversation.</h1>
          <p>Build a simple lead form, embed it anywhere, and keep every inquiry in one place.</p>
        </div>
        <form className="auth-form" onSubmit={submit}>
          <h2>{mode === 'login' ? 'Welcome back' : 'Create your workspace'}</h2>
          <label>Email address<input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
          <label>Password<input type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} minLength={12} required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
          {error && <p className="error" role="alert">{error}</p>}
          <button className="button primary full" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'} <span aria-hidden="true">→</span></button>
          <p className="switch-mode">{mode === 'login' ? 'New to FlyRank?' : 'Already have an account?'} <button type="button" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>{mode === 'login' ? 'Create account' : 'Sign in'}</button></p>
        </form>
        <p className="auth-foot">Local-first lead capture · No third-party data storage</p>
      </div>
      <div className="auth-art" aria-hidden="true">
        <div className="art-orbit orbit-one" /><div className="art-orbit orbit-two" />
        <div className="preview-card">
          <div className="preview-top"><span className="preview-dot" /><span>New lead captured</span><strong>just now</strong></div>
          <div className="preview-avatar">AM</div>
          <strong>Alex Morgan</strong><span className="preview-muted">alex@northstar.studio</span>
          <div className="preview-line" /><div className="preview-line short" />
          <div className="preview-tag">Qualified lead <span>↗</span></div>
        </div>
        <div className="floating-note">✦ &nbsp; Your next great client is out there.</div>
      </div>
    </main>
  )
}

function Brand() {
  return <a className="brand" href="/" aria-label="FlyRank home"><span className="brand-mark">f</span> flyrank<span className="brand-period">.</span></a>
}

function Dashboard({ token, onLogout }) {
  const [widgets, setWidgets] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [leads, setLeads] = useState([])
  const [analytics, setAnalytics] = useState({ total_leads: 0, leads_today: 0, widgets: 0 })
  const [snippet, setSnippet] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [editorOpen, setEditorOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({ name: '', headline: "Let's get in touch", description: "Leave your details and we'll be in touch.", button_text: 'Send message', webhook_url: '' })
  const selected = widgets.find((widget) => widget.id === selectedId)
  const visibleLeads = selected ? leads : []

  const loadData = useCallback(async () => {
    try {
      const [nextWidgets, nextAnalytics] = await Promise.all([
        request('/api/widgets', token),
        request('/api/analytics', token),
      ])
      setWidgets(nextWidgets)
      setAnalytics(nextAnalytics)
      setSelectedId((id) => nextWidgets.some((widget) => widget.id === id) ? id : nextWidgets[0]?.id || '')
    } catch (issue) {
      setError(issue.message)
      if (issue.message.includes('token')) onLogout()
    } finally {
      setLoading(false)
    }
  }, [token, onLogout])

  useEffect(() => {
    let active = true
    Promise.all([
      request('/api/widgets', token),
      request('/api/analytics', token),
    ]).then(([nextWidgets, nextAnalytics]) => {
      if (!active) return
      setWidgets(nextWidgets)
      setAnalytics(nextAnalytics)
      setSelectedId((id) => nextWidgets.some((widget) => widget.id === id) ? id : nextWidgets[0]?.id || '')
    }).catch((issue) => {
      if (!active) return
      setError(issue.message)
      if (issue.message.includes('token')) onLogout()
    }).finally(() => {
      if (active) setLoading(false)
    })
    return () => { active = false }
  }, [token, onLogout])
  useEffect(() => {
    if (!selectedId) return
    let active = true
    Promise.all([
      request(`/api/widgets/${selectedId}/leads`, token),
      request(`/api/widgets/${selectedId}/snippet`, token),
    ]).then(([nextLeads, embed]) => {
      if (!active) return
      setLeads(nextLeads)
      setSnippet(embed.snippet)
    }).catch((issue) => {
      if (active) setError(issue.message)
    })
    return () => { active = false }
  }, [selectedId, token])

  function openEditor(widget = null) {
    setEditing(widget)
    setForm(widget ? {
      name: widget.name,
      headline: widget.headline,
      description: widget.description,
      button_text: widget.button_text,
      webhook_url: widget.webhook_url || '',
    } : { name: '', headline: "Let's get in touch", description: "Leave your details and we'll be in touch.", button_text: 'Send message', webhook_url: '' })
    setEditorOpen(true)
    setError('')
  }

  async function saveWidget(event) {
    event.preventDefault()
    setError('')
    try {
      const payload = { ...form, webhook_url: form.webhook_url.trim() || null }
      const saved = await request(editing ? `/api/widgets/${editing.id}` : '/api/widgets', token, {
        method: editing ? 'PATCH' : 'POST',
        body: JSON.stringify(payload),
      })
      setEditorOpen(false)
      setNotice(editing ? 'Widget updated.' : 'Widget created.')
      setTimeout(() => setNotice(''), 3000)
      await loadData()
      setSelectedId(saved.id)
    } catch (issue) {
      setError(issue.message)
    }
  }

  async function deleteWidget(widget) {
    if (!window.confirm(`Delete “${widget.name}” and its captured leads? This cannot be undone.`)) return
    try {
      await request(`/api/widgets/${widget.id}`, token, { method: 'DELETE' })
      setNotice('Widget and its leads deleted.')
      await loadData()
    } catch (issue) {
      setError(issue.message)
    }
  }

  async function copySnippet() {
    try {
      await navigator.clipboard.writeText(snippet)
      setNotice('Embed code copied.')
      setTimeout(() => setNotice(''), 2500)
    } catch {
      setNotice('Copy failed — select and copy the embed code.')
    }
  }

  if (loading) return <div className="loading-screen"><Brand /><span>Loading your workspace…</span></div>

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="workspace-switch"><span className="workspace-icon">F</span><span><strong>My workspace</strong><small>Free plan</small></span><span className="chevron">⌄</span></div>
        <span className="nav-caption">WORKSPACE</span>
        <nav><a className="nav-item active" href="#overview"><span>◫</span> Overview</a><a className="nav-item" href="#widgets"><span>▤</span> Widgets <span className="nav-count">{widgets.length}</span></a><a className="nav-item" href="#leads"><span>♧</span> Leads <span className="nav-count">{analytics.total_leads}</span></a></nav>
        <div className="sidebar-bottom"><div className="help-card"><span className="help-icon">✦</span><strong>Make it yours</strong><p>Add a widget to your site and meet your next customer.</p><button className="button small light" onClick={() => openEditor()}>Create a widget <span>→</span></button></div><button className="profile-button" onClick={onLogout}><span className="profile-avatar">Y</span><span><strong>Your account</strong><small>Sign out</small></span><span className="profile-more">···</span></button></div>
      </aside>

      <main className="main-area">
        <header className="topbar"><div className="breadcrumbs">Workspace <span>/</span> <strong>Overview</strong></div><div className="top-actions"><span className="system-status"><i /> All systems operational</span><button className="icon-button" aria-label="Notifications">♧</button><button className="top-avatar" aria-label="Sign out" onClick={onLogout}>Y</button></div></header>
        <div className="content">
          <div className="welcome-row"><div><span className="eyebrow">{TODAY_LABEL}</span><h1>Your leads, at a glance<span className="brand-period">.</span></h1><p>Here’s what’s happening across your widgets today.</p></div><button className="button primary" onClick={() => openEditor()}><span>＋</span> Create widget</button></div>
          {error && <div className="notice error" role="alert">{error}<button onClick={() => setError('')}>×</button></div>}
          {notice && <div className="notice success" role="status">{notice}<button onClick={() => setNotice('')}>×</button></div>}
          <section className="stats-grid" id="overview">
            <article className="stat-card"><div className="stat-heading"><span>Total leads</span><span className="stat-icon violet">♧</span></div><strong>{analytics.total_leads}</strong><small>All time</small><span className="stat-spark spark-violet">⌁</span></article>
            <article className="stat-card"><div className="stat-heading"><span>New today</span><span className="stat-icon mint">↗</span></div><strong>{analytics.leads_today}</strong><small>Leads received today</small><span className="stat-spark spark-mint">⌁</span></article>
            <article className="stat-card"><div className="stat-heading"><span>Active widgets</span><span className="stat-icon blue">▤</span></div><strong>{analytics.widgets}</strong><small>Published and collecting</small><span className="stat-spark spark-blue">⌁</span></article>
            <article className="stat-card tip-card"><div className="tip-glow">✦</div><span className="eyebrow">QUICK TIP</span><strong>Good forms start conversations.</strong><p>Keep it short, personal, and easy to fill out.</p></article>
          </section>

          <section className="panel widgets-panel" id="widgets">
            <div className="section-heading"><div><h2>Your widgets</h2><p>Manage your forms and embed them on any website.</p></div>{widgets.length > 0 && <button className="button subtle" onClick={() => openEditor()}>＋ New widget</button>}</div>
            {widgets.length === 0 ? <div className="empty-state"><div className="empty-icon">▤</div><h3>Your first widget starts here</h3><p>Create a lead form, then copy its script to any site.</p><button className="button primary" onClick={() => openEditor()}>Create your first widget <span>→</span></button></div> : <div className="widget-layout">
              <div className="widget-list">{widgets.map((widget) => <button key={widget.id} className={`widget-row ${selectedId === widget.id ? 'selected' : ''}`} onClick={() => setSelectedId(widget.id)}><span className="widget-symbol">▤</span><span className="widget-info"><strong>{widget.name}</strong><small>Created {new Date(widget.created_at).toLocaleDateString()}</small></span><span className="live-pill"><i /> Live</span></button>)}</div>
              {selected && <div className="widget-detail"><div className="detail-top"><span className="widget-symbol large">▤</span><span className="live-pill"><i /> Live</span><div className="menu-wrap"><button className="icon-button" aria-label="Widget actions" onClick={() => openEditor(selected)}>···</button><button className="text-button delete-button" onClick={() => deleteWidget(selected)}>Delete</button></div></div><h3>{selected.name}</h3><p className="detail-desc">{selected.headline}</p><div className="embed-box"><div className="embed-label"><span>EMBED CODE</span><button className="text-button" onClick={copySnippet}>Copy code ↗</button></div><code>{snippet || 'Loading embed code…'}</code></div><div className="embed-hint"><span>ⓘ</span> Paste this snippet into your website where the form should appear.</div></div>}
            </div>}
          </section>

          <section className="panel leads-panel" id="leads">
            <div className="section-heading"><div><h2>Recent leads</h2><p>{selected ? `Latest inquiries for ${selected.name}.` : 'New submissions from your widgets will appear here.'}</p></div>{selected && <span className="table-count">{leads.length} total</span>}</div>
            {visibleLeads.length === 0 ? <div className="leads-empty">No leads yet <span>— your next one could be just around the corner.</span></div> : <div className="table-scroll"><table><thead><tr><th>CONTACT</th><th>MESSAGE</th><th>LOCATION</th><th>RECEIVED</th><th>DELIVERY</th></tr></thead><tbody>{visibleLeads.slice(0, 8).map((lead) => <tr key={lead.id}><td><strong>{lead.name}</strong><small>{lead.email}</small></td><td className="message-cell">{lead.message || '—'}</td><td>{lead.city || lead.country || '—'}</td><td>{new Date(lead.created_at).toLocaleDateString()}</td><td><span className={`delivery ${lead.delivery_status}`}>{lead.delivery_status.replace('_', ' ')}</span></td></tr>)}</tbody></table></div>}
          </section>
          <footer className="footer"><span>Made for better conversations <b>✦</b></span><span>FlyRank · Local-first lead capture</span></footer>
        </div>
      </main>
      {editorOpen && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setEditorOpen(false) }}><form className="widget-modal" onSubmit={saveWidget}><div className="modal-heading"><div><span className="eyebrow">{editing ? 'WIDGET SETTINGS' : 'NEW WIDGET'}</span><h2>{editing ? 'Edit your widget' : 'Create a widget'}</h2></div><button type="button" className="icon-button" aria-label="Close" onClick={() => setEditorOpen(false)}>×</button></div><label>Widget name<input required maxLength={100} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. Contact form" /></label><label>Form headline<input maxLength={140} value={form.headline} onChange={(event) => setForm({ ...form, headline: event.target.value })} placeholder="Let's get in touch" /></label><label>Description<textarea maxLength={300} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} placeholder="Leave your details and we'll be in touch." /></label><label>Button text<input maxLength={40} value={form.button_text} onChange={(event) => setForm({ ...form, button_text: event.target.value })} /></label><label>Webhook URL <span className="optional">(optional)</span><input type="url" maxLength={2048} value={form.webhook_url} onChange={(event) => setForm({ ...form, webhook_url: event.target.value })} placeholder="https://your-allowlisted-host.example/hooks" /></label><p className="form-note">Webhook delivery is enabled only for hosts in your server’s <code>WEBHOOK_ALLOWED_HOSTS</code> setting.</p>{error && <p className="error" role="alert">{error}</p>}<div className="modal-actions"><button type="button" className="button subtle" onClick={() => setEditorOpen(false)}>Cancel</button><button className="button primary">{editing ? 'Save changes' : 'Create widget'} <span>→</span></button></div></form></div>}
    </div>
  )
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('flyrank-token'))
  const logout = useCallback(() => {
    sessionStorage.removeItem('flyrank-token')
    setToken(null)
  }, [])
  function login(accessToken) {
    sessionStorage.setItem('flyrank-token', accessToken)
    setToken(accessToken)
  }
  return token ? <Dashboard token={token} onLogout={logout} /> : <Auth onLogin={login} />
}
