import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {
  LayoutDashboard, ListTodo, Timer, ChartNoAxesCombined, Brain, Sparkles,
  Send, Check, ArrowUpRight, Zap, CalendarDays, CircleCheck
} from 'lucide-react';
import './style.css';

const navigation = [
  ['Command Center', LayoutDashboard],
  ['My Tasks', ListTodo],
  ['Focus Mode', Timer],
  ['Progress', ChartNoAxesCombined],
  ['Memory', Brain],
];

function getUserId() {
  const key = 'action-os-user-id';
  let id = localStorage.getItem(key);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(key, id);
  }
  return id;
}

const userId = getUserId();

async function api(path, {method = 'GET', body} = {}) {
  const response = await fetch('/api' + path, {
    method,
    headers: {'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify({...body, user_id: userId}),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === 'string' ? detail : detail?.message || 'Request failed. Please try again.');
  }
  return data;
}

function App() {
  const [page, setPage] = useState('Command Center');
  const [tasks, setTasks] = useState([]);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [proposal, setProposal] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);

  async function refreshTasks() {
    const saved = await api('/tasks?user_id=' + encodeURIComponent(userId));
    setTasks(saved);
  }

  useEffect(() => {
    let active = true;
    Promise.all([api('/health'), api('/tasks?user_id=' + encodeURIComponent(userId))])
      .then(([, saved]) => {
        if (active) {
          setTasks(saved);
          setConnected(true);
        }
      })
      .catch(() => {
        if (active) setError('Cannot reach the backend. Start the API server and refresh this page.');
      })
      .finally(() => {if (active) setLoading(false);});
    return () => {active = false;};
  }, []);

  async function send(event) {
    event?.preventDefault();
    if (!input.trim() || busy) return;
    const message = input.trim();
    setInput('');
    setError('');
    setProposal(null);
    setMessages(previous => [...previous, {role: 'user', text: message}]);
    setBusy(true);
    try {
      const result = await api('/chat', {method: 'POST', body: {message}});
      setConnected(true);
      setMessages(previous => [...previous, {role: 'agent', text: result.reply}]);
      setProposal(result.plan_id && result.plan ? {...result.plan, id: result.plan_id} : null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    if (!proposal || busy) return;
    setBusy(true);
    setError('');
    try {
      await api('/plans/' + proposal.id + '/approve', {method: 'POST', body: {}});
      setProposal(null);
      setMessages(previous => [...previous, {role: 'agent', text: 'Your tasks have been saved. Open My Tasks to see them.'}]);
      await refreshTasks();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const completed = tasks.filter(task => task.status === 'completed').length;

  return <div className="shell">
    <aside>
      <div className="brand">
        <div className="mark"><Zap fill="currentColor" size={23}/></div>
        <div>ACTION <strong>OS</strong><small>EXECUTION WORKSPACE</small></div>
      </div>
      <div className="navlabel">WORKSPACE</div>
      <nav aria-label="Workspace">
        {navigation.map(([name, Icon]) => <button key={name} title={name} aria-label={name}
          className={page === name ? 'selected' : ''} onClick={() => {setPage(name); setError('');}}>
          <Icon size={19}/>{name}
        </button>)}
      </nav>
      <div className="sidefoot"><div className="avatar">A</div><div>Personal workspace<small>Local account</small></div></div>
    </aside>
    <main>
      <header>
        <div className="crumb">Workspace <span>/</span> <b>{page}</b></div>
        <div className="date"><CalendarDays size={16}/>{new Date().toLocaleDateString(undefined, {month:'short', day:'numeric', year:'numeric'})}</div>
      </header>
      <section className="content">
        {error && <div className="error" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError('')}>×</button></div>}
        {page === 'Command Center' ? <>
          <div className="eyebrow"><span className="dot"/> YOUR AI WORKSPACE</div>
          <h1>Command Center</h1>
          <p className="sub">Turn your intentions into a clear path forward.</p>
          <div className="hero">
            <div className="heroicon"><Sparkles size={22}/></div>
            <div><div className="eyebrow light">ACTION OS AGENT</div>
              <h2>What would you like to get done?</h2>
              <p>Describe your goal. I’ll help you break it into actionable steps.</p>
            </div><div className="orb"/>
          </div>
          <div className="composer">
            <div className="cardhead"><b>Agent conversation</b><span className="online"><i/> {connected ? 'Ready' : 'Connecting'}</span></div>
            <div className="messages" aria-live="polite">
              {messages.length ? messages.map((message, index) => <div key={index} className={'bubble ' + message.role}>{message.text}</div>) : <>
                <div className="agentline"><div className="mini"><Sparkles size={16}/></div>
                  <div><b>ACTION OS</b><p>Hi! Tell me what you’re working on, how much time you have, or what’s getting in your way.</p></div>
                </div>
                <div className="chips">{['Plan my study session', 'Organize my assignments', 'Help me focus for 25 minutes'].map(text =>
                  <button key={text} onClick={() => setInput(text)}>{text}<ArrowUpRight size={13}/></button>)}</div>
              </>}
              {proposal && <div className="proposal">
                <div className="cardhead"><b>Review proposed plan</b><span className="badge">{proposal.tasks.reduce((sum, task) => sum + task.minutes, 0)} min</span></div>
                {proposal.tasks.map((task, index) => <div className="task" key={index}>
                  <div className="grow"><b>{task.title}</b><small>{task.minutes} min</small></div>
                  <span className="badge">{task.priority}</span>
                </div>)}
                <button className="primary" disabled={busy} onClick={approve}><Check size={16}/> {busy ? 'Saving…' : 'Approve and save'}</button>
                <button className="secondary" disabled={busy} onClick={() => setProposal(null)}>Dismiss</button>
              </div>}
            </div>
            <form className="inputbox" onSubmit={send}>
              <textarea aria-label="Goal message" value={input} onChange={event => setInput(event.target.value)}
                placeholder="Describe a goal or ask ACTION OS to plan something…"
                onKeyDown={event => {if (event.key === 'Enter' && !event.shiftKey) send(event);}}/>
              <div className="inputbottom"><span>English · తెలుగు</span>
                <button className="primary" disabled={busy || !input.trim()}><Send size={15}/> {busy ? 'Working…' : 'Send request'}</button>
              </div>
            </form>
          </div>
          <div className="sectiontitle"><div><div className="eyebrow">WORK OVERVIEW</div><h2>Your workspace</h2></div></div>
          <div className="stats">
            <Stat icon={ListTodo} value={tasks.length - completed} label="Open tasks"/>
            <Stat icon={CircleCheck} value={completed} label="Completed"/>
            <Stat icon={ChartNoAxesCombined} value={tasks.length} label="Saved tasks"/>
          </div>
        </> : <>
          <div className="eyebrow"><span className="dot"/> WORKSPACE</div>
          <h1>{page}</h1>
          {page === 'My Tasks' ? <>
            <p className="sub">Your saved tasks from approved plans.</p>
            <div className="tasklist">
              {loading ? <div className="empty">Loading tasks…</div> : tasks.length ? tasks.map(task =>
                <div className="task" key={task.id}>
                  <div className="staticon"><ListTodo size={17}/></div>
                  <div className="grow"><b>{task.title}</b><small>{task.minutes} min · {task.status}</small></div>
                  <span className="badge">{task.priority}</span>
                </div>) : <div className="empty">No saved tasks yet. Create and approve a plan in Command Center.</div>}
            </div>
            <button className="primary backbutton" onClick={() => setPage('Command Center')}><Sparkles size={16}/> Open Command Center</button>
          </> : <>
            <p className="sub">This workspace feature is in development.</p>
            <div className="focuscard coming"><div className="staticon"><Sparkles size={18}/></div>
              <h2>Coming soon</h2><p>{page} will be available in a future release.</p>
            </div>
          </>}
        </>}
      </section>
    </main>
  </div>;
}

function Stat({icon: Icon, value, label}) {
  return <div className="stat"><div className="staticon"><Icon size={18}/></div><strong>{value}</strong><small>{label}</small></div>;
}

createRoot(document.getElementById('root')).render(<App/>);
