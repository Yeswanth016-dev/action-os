import React, {useEffect, useRef, useState} from 'react';
import {dashboardZone as zone, taskProgress, nextScheduled, completedDays} from './dashboard-data.mjs';
import {ArrowRight, CalendarDays, Check, CircleCheck, Command, Flame, FolderKanban,
  LayoutGrid, ListTodo, Plus, Search, Sparkles, Target, Timer, TrendingUp, AlertCircle,
  Bell, UserRound, Settings, Brain, FolderPlus, Play, CalendarPlus} from 'lucide-react';

const formatDate = value => new Intl.DateTimeFormat('en-IN', {timeZone:zone, weekday:'long', day:'numeric', month:'long'}).format(new Date(value));
const formatTime = value => new Intl.DateTimeFormat('en-IN', {timeZone:zone, hour:'numeric', minute:'2-digit'}).format(new Date(value));
const shortDay = day => new Intl.DateTimeFormat('en-IN', {timeZone:'UTC', weekday:'short'}).format(new Date(day + 'T12:00:00Z'));
const statusLabel = value => (value || 'scheduled').replaceAll('_',' ');
const greeting = () => {
  const hour = new Date().getHours();
  return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
};

export function DashboardHeader({onSearch, onNavigate}) {
  const [open, setOpen] = useState(false);
  const menu = useRef(null);
  useEffect(() => {
    if (!open) return;
    const outside = e => {if (!menu.current?.contains(e.target)) setOpen(false);};
    const escape = e => {if (e.key === 'Escape') setOpen(false);};
    document.addEventListener('pointerdown', outside); document.addEventListener('keydown', escape);
    return () => {document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape);};
  }, [open]);
  const go = page => {setOpen(false); onNavigate(page);};
  return <header className="dash-topbar">
    <div className="dash-crumb"><LayoutGrid size={16}/><span>Workspace</span><span className="crumbslash">/</span><b>Dashboard</b></div>
    <div className="dash-toptools">
      <button className="dash-search" aria-label="Search workspace" onClick={onSearch}><Search size={16}/><span>Search workspace</span><kbd>⌘ / Ctrl K</kbd></button>
      <span className="dash-topdate"><CalendarDays size={15}/>{new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',year:'numeric'}).format(new Date())}</span>
      <button className="dash-iconbtn" aria-label="Notifications" onClick={() => go('Notifications')}><Bell size={18}/></button>
      <div className="dash-profile" ref={menu}>
        <button className="dash-avatar" aria-label="Workspace profile menu" aria-expanded={open} onClick={() => setOpen(!open)}><UserRound size={18}/></button>
        {open && <div className="dash-profilemenu">
          <b>Personal workspace</b>
          <button onClick={() => go('Settings')}><Settings size={16}/> Settings</button>
          <button onClick={() => go('AI Memory')}><Brain size={16}/> AI Memory</button>
        </div>}
      </div>
    </div>
  </header>;
}

function CardTitle({icon: Icon, eyebrow, title, action, onAction}) {
  return <div className="dash-cardhead"><div className="dash-titlegroup">
    <span className="dash-headicon"><Icon size={17}/></span><div>{eyebrow && <small>{eyebrow}</small>}<h2>{title}</h2></div>
  </div>{action && <button className="dash-link" onClick={onAction}>{action}<ArrowRight size={14}/></button>}</div>;
}
function Meter({value, label}) {
  const safe = Math.max(0, Math.min(100, value || 0));
  return <div className="dash-meter" role="progressbar" aria-label={label} aria-valuenow={safe} aria-valuemin={0} aria-valuemax={100}><i style={{width:safe + '%'}}/></div>;
}
function Metric({icon:Icon, value, label, tone}) {
  return <div className={'dash-metric tone-' + tone}><span className="dash-metricicon"><Icon size={19}/></span>
    <div><strong>{value}</strong><span>{label}</span></div></div>;
}
const actions = [
  ['Create task', Plus], ['Create project', FolderPlus], ['Add goal', Target],
  ['Add calendar event', CalendarPlus], ['Open Command Center', Sparkles], ['Start focus', Timer],
];

function Analytics({week, tasks, onNavigate}) {
  const [metric, setMetric] = useState('Focus time');
  const days = completedDays(week || [], tasks);
  const key = metric === 'Focus time' ? 'focus_minutes' : 'completed';
  const max = Math.max(0, ...days.map(d => d[key]));
  const unit = key === 'focus_minutes' ? 'm' : '';
  return <section className="dash-panel dash-analytics">
    <CardTitle icon={TrendingUp} eyebrow="LAST 7 DAYS · IST" title="Productivity analytics" action="View insights" onAction={() => onNavigate('Insights')}/>
    <div className="dash-charttabs" role="group" aria-label="Chart metric">{['Focus time','Tasks completed'].map(v =>
      <button key={v} aria-pressed={metric === v} className={metric === v ? 'active' : ''} onClick={() => setMetric(v)}>{v}</button>)}</div>
    {!max ? <div className="dash-chartempty"><TrendingUp size={23}/><b>No {metric.toLowerCase()} recorded yet</b><span>Activity will appear here as you work.</span></div> :
      <div className="dash-chart" role="img" aria-label={days.map(d => d.date + ': ' + d[key] + unit).join(', ')}>
        <div className="dash-chartgrid"><span>{max}{unit}</span><span>{Math.round(max / 2 * 100) / 100}{unit}</span><span>0</span></div>
        <div className="dash-bars">{days.map(d => <div key={d.date} className="dash-barcol">
          <div className="dash-bartrack"><i style={{height:(d[key] / max * 100) + '%'}}/></div><small>{shortDay(d.date)}</small>
        </div>)}</div>
      </div>}
  </section>;
}

export function Dashboard({api, userId, tasks, focus, progress, loading, error, onRetry, onNavigate, onOpenItem, onAction, onStart}) {
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [revision, setRevision] = useState(0);
  const [brief, setBrief] = useState(null);
  const [briefBusy, setBriefBusy] = useState(false);
  const [briefError, setBriefError] = useState('');
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {const id = setInterval(() => setNow(new Date()), 60000); return () => clearInterval(id);}, []);
  useEffect(() => {
    let live = true;
    const query = '?user_id=' + encodeURIComponent(userId);
    Promise.all([api('/overview' + query), api('/organize/projects' + query),
      api('/organize/goals' + query), api('/habits' + query)])
      .then(([overview, projects, goals, habits]) => {if (live) {setData({overview, projects, goals, habits:habits.habits}); setLoadError('');}})
      .catch(err => {if (live) setLoadError(err.message);});
    return () => {live = false;};
  }, [api, userId, tasks, revision]);
  const overview = data?.overview;
  const {total, percent} = taskProgress(progress);
  const schedule = [...(overview?.schedule || [])].sort((a,b) => a.at.localeCompare(b.at));
  const upcoming = nextScheduled(schedule, now);
  const collections = [...(data?.projects || []).map(x => ({...x, kind:'Project'})), ...(data?.goals || []).map(x => ({...x, kind:'Goal'}))]
    .filter(x => x.status === 'active').sort((a,b) => (a.due_date || '9999').localeCompare(b.due_date || '9999'));
  const milestones = collections.flatMap(c => c.milestones.filter(m => !m.completed && m.due_date).map(m => ({...m, parent:c.title})))
    .sort((a,b) => a.due_date.localeCompare(b.due_date));
  async function generate() {
    setBriefBusy(true); setBriefError('');
    try {setBrief(await api('/overview/briefing', {method:'POST', body:{}}));}
    catch (err) {setBriefError(err.message);} finally {setBriefBusy(false);}
  }
  return <div className="premium-dashboard">
    <section className="dash-welcome">
      <div className="dash-welcomecopy">
        <div className="dash-kicker"><span/> EXECUTION WORKSPACE</div>
        <h1>{greeting()}<span className="dash-period">.</span></h1>
        <p>{brief?.summary || 'Your daily workspace for turning plans into progress.'}</p>
        <div className="dash-welcomedate"><CalendarDays size={15}/>{formatDate(now)} <span>· IST</span></div>
      </div>
      <div className="dash-ringpanel">
        <div className="dash-ring" style={{'--ring':percent + '%'}}><span>{loading || !progress ? '—' : percent + '%'}</span></div>
        <div><b>Task progress</b><small>{progress ? progress.completed_tasks + ' of ' + total + ' completed' : 'Loading activity'}</small></div>
      </div>
    </section>
    <section className="dash-actions" aria-label="Quick actions">
      <div className="dash-sectionlabel">Quick actions</div>
      <div>{actions.map(([label, Icon]) => <button key={label} onClick={() => {
        if (label === 'Open Command Center') onNavigate('Command Center');
        else if (label === 'Start focus') onNavigate('Focus Studio');
        else onAction(label);
      }}><Icon size={16}/>{label}</button>)}</div>
    </section>
    {error && <div className="dash-error" role="alert">Activity could not be loaded. {error} <button onClick={onRetry}>Retry</button></div>}
    <section className="dash-metrics" aria-label="Workspace overview">
      <Metric icon={CircleCheck} value={loading || !progress ? '—' : progress.completed_tasks} label="Tasks completed" tone="teal"/>
      <Metric icon={ListTodo} value={loading || !progress ? '—' : progress.open_tasks} label="Open tasks" tone="violet"/>
      <Metric icon={AlertCircle} value={loading || !progress ? '—' : progress.awaiting_confirmation_tasks} label="Awaiting confirmation" tone="amber"/>
      <Metric icon={Timer} value={loading || !progress ? '—' : progress.total_focus_minutes} label="Focus minutes" tone="blue"/>
    </section>
    {loadError && <div className="dash-error" role="alert">{loadError} <button onClick={() => setRevision(n => n + 1)}>Retry</button></div>}
    {!data && !loadError && <div className="dash-skeleton" aria-label="Loading dashboard" aria-busy="true"><i/><i/></div>}
    <div className="dash-primarygrid">
      <section className="dash-panel dash-brief">
        <CardTitle icon={Sparkles} eyebrow="DAILY OVERVIEW" title="Daily briefing"/>
        {overview && <>
          <div className="dash-briefstats"><span><b>{overview.completed_today}</b> done today</span><span><b>{overview.pending}</b> open</span><span><b>{overview.overdue}</b> overdue</span></div>
          <div className="dash-recommend"><Sparkles size={17}/><div><b>Suggested next action</b>
            <p>{brief?.next_action || (overview.priorities[0] ? 'Work on ' + overview.priorities[0].title : 'Create a task or plan a goal to get started.')}</p></div></div>
          <div className="dash-listlabel">Priority tasks</div>
          {overview.priorities.length ? <div className="dash-taskrows">{overview.priorities.map(task =>
            <button className="dash-taskrow" key={task.id} onClick={() => onOpenItem('My Tasks', {kind:'task', id:task.id})}>
              <span className="dash-taskdot"/><span className="dash-rowmain"><b>{task.title}</b><small>{task.due_date ? 'Due ' + task.due_date : 'No deadline'} · {statusLabel(task.status)}</small></span>
              <span className={'dash-priority p-' + task.priority}>{task.priority}</span>
            </button>)}</div> : <p className="dash-empty">No open tasks to prioritize.</p>}
          <button className="dash-ai-button" disabled={briefBusy} onClick={generate}><Sparkles size={15}/>{briefBusy ? 'Preparing briefing…' : 'Generate AI briefing'}</button>
          {briefError && <p className="dash-error" role="alert">{briefError}</p>}
        </>}
      </section>
      <section className="dash-panel dash-schedule">
        <CardTitle icon={CalendarDays} eyebrow="TODAY · IST" title="Today's schedule" action="View calendar" onAction={() => onNavigate('Calendar')}/>
        {overview && (schedule.length ? <>
          {upcoming && <div className="dash-next"><span>Next up</span><b>{upcoming.title}</b><small>{formatTime(upcoming.at)} · {upcoming.minutes} min</small></div>}
          <div className="dash-timeline">{schedule.map((item,i) => <div className="dash-timeitem" key={i}>
            <i/><div><small>{formatTime(item.at)} · {item.minutes} min</small><b>{item.title}</b>
              <span>{item.priority ? item.priority + ' · ' : ''}{statusLabel(item.status || (item.kind === 'event' ? 'event' : 'scheduled'))}</span></div>
          </div>)}</div>
        </> : <p className="dash-empty">Nothing scheduled today. Add an event or schedule a task in Calendar.</p>)}
      </section>
    </div>
    <div className="dash-secondarygrid">
      <section className="dash-panel dash-command">
        <span className="dash-commandicon"><Command size={23}/></span>
        <div><div className="dash-kicker">AI WORKSPACE</div><h2>Command Center</h2>
          <p>Tell ACTION OS what you want to accomplish today.</p>
          <div className="dash-prompt">“Plan my day based on my available time.”</div>
          <button className="dash-commandbtn" onClick={() => onNavigate('Command Center')}>Open conversation <ArrowRight size={15}/></button>
        </div>
      </section>
      <section className="dash-panel dash-habits">
        <CardTitle icon={Flame} eyebrow="DAILY CHECK-IN" title="Habit snapshot" action="View habits" onAction={() => onNavigate('Habits')}/>
        {data && <>
          <div className="dash-habitstats"><b>{overview.habits_checked}/{overview.habit_count}</b><span>checked today</span><small><Flame size={14}/> {overview.habit_streak} day streak</small></div>
          <Meter value={overview.habit_count ? overview.habits_checked / overview.habit_count * 100 : 0} label="Habits checked today"/>
          {data.habits.length ? data.habits.slice(0,4).map(h => <div className="dash-habitrow" key={h.id}><span>{h.title}</span>
            <small>{h.checked_today ? <><Check size={14}/> Done</> : 'Pending'}</small></div>) : <p className="dash-empty">No habits created yet.</p>}
        </>}
      </section>
    </div>
    <div className="dash-secondarygrid">
      <Analytics week={progress?.week} tasks={tasks} onNavigate={onNavigate}/>
      <section className="dash-panel dash-collections">
        <CardTitle icon={FolderKanban} eyebrow="ACTIVE WORK" title="Projects & goals" action="View all" onAction={() => onNavigate('Projects & Goals')}/>
        {data && (collections.length ? collections.slice(0,5).map(c => <button className="dash-collectionrow" key={c.kind + c.id}
          onClick={() => onOpenItem('Projects & Goals', {kind:c.kind.toLowerCase(), id:c.id})}>
          <span><b>{c.title}</b><small>{c.kind} · {c.due_date ? 'Due ' + c.due_date : 'No deadline'}</small></span>
          <strong>{c.progress}%</strong><Meter value={c.progress} label={c.title + ' progress'}/>
        </button>) : <p className="dash-empty">No active projects or goals yet.</p>)}
        {!!milestones.length && <div className="dash-milestones"><b>Upcoming milestones</b>{milestones.slice(0,3).map(m =>
          <p key={m.id}>{m.title} · {m.parent} · {m.due_date}</p>)}</div>}
      </section>
    </div>
    {!!focus && <button className="dash-link" onClick={() => onNavigate('Focus Studio')}><Play size={14}/> Return to focus session</button>}
  </div>;
}
