import React, {useEffect, useState} from 'react';
import {CalendarDays, Bell} from 'lucide-react';

function display(value) {
  return value ? new Intl.DateTimeFormat('en-IN', {timeZone:'Asia/Kolkata', dateStyle:'medium', timeStyle:'short'}).format(new Date(value)) : 'None';
}
function inputTime(value) {
  if (!value) return '';
  const parts = new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Kolkata', year:'numeric', month:'2-digit', day:'2-digit',
    hour:'2-digit', minute:'2-digit', hourCycle:'h23'}).formatToParts(new Date(value));
  const p = Object.fromEntries(parts.map(part => [part.type, part.value]));
  return p.year + '-' + p.month + '-' + p.day + 'T' + p.hour + ':' + p.minute;
}

export function ExecutionPage({page, api, userId, onNavigate, refreshTasks}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [edit, setEdit] = useState(null);
  const [busy, setBusy] = useState(false);
  const [hidden, setHidden] = useState([]);
  const [browserEnabled, setBrowserEnabled] = useState(() => localStorage.getItem('action-os-browser-reminders') === 'on');
  async function toggleBrowser() {
    if (browserEnabled) {localStorage.removeItem('action-os-browser-reminders'); setBrowserEnabled(false); return;}
    if (!('Notification' in window)) {setError('Browser notifications are unavailable here.'); return;}
    const permission = await Notification.requestPermission();
    if (permission !== 'granted') {setError('Browser notification permission was not granted.'); return;}
    localStorage.setItem('action-os-browser-reminders', 'on'); setBrowserEnabled(true); setError('');
  }
  const reload = () => setRevision(n => n + 1);
  useEffect(() => {
    let live = true;
    const prepare = page === 'Notifications' ? api('/automations/run', {method:'POST', body:{}}) : Promise.resolve();
    prepare.then(() => api((page === 'Rescheduler' ? '/reschedule' : '/notifications') + '?user_id=' + encodeURIComponent(userId)))
      .then(result => {if (live) {setData(result); setError('');}})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [page, api, userId, revision]);
  async function run(path, method, body) {
    setBusy(true); setError('');
    try {await api(path, {method, body}); reload(); return true;}
    catch (err) {setError(err.message); return false;}
    finally {setBusy(false);}
  }
  async function accept(item, date) {
    if (await run('/reschedule/' + item.task.id + '/accept', 'POST', {scheduled_at:date})) {
      setEdit(null); await refreshTasks();
    }
  }
  return <>
    <div className="moduleheading"><div><div className="eyebrow">WORKSPACE</div><h1>{page}</h1>
      <p className="sub">{page === 'Rescheduler' ? 'Review alternative times before moving a task.' : 'Local reminders from your saved tasks and milestones.'}</p></div></div>
    {error && <p className="error" role="alert">{error} <button onClick={reload}>Retry</button></p>}
    {!data ? <p className="empty">Loading…</p> : page === 'Rescheduler' ? <>
      {!data.filter(item => !hidden.includes(item.task.id)).length && <div className="calendarpanel"><h2>No suggestions</h2><p>Missed scheduled tasks will appear here.</p></div>}
      {data.filter(item => !hidden.includes(item.task.id)).map(item => <section className="calendarpanel collectiondetail" key={item.task.id}>
        <div className="cardhead"><h2><CalendarDays size={17}/> {item.task.title}</h2><span className="badge">{item.task.priority}</span></div>
        <p>{item.reason} · Original {display(item.task.scheduled_at)}</p>
        <p>{item.blocked_by.length ? 'Complete first: ' + item.blocked_by.map(d => d.title).join(', ') : 'Suggested ' + display(item.suggested_at)}</p>
        {edit?.id === item.task.id ? <form className="inlinefields" onSubmit={e => {
          e.preventDefault(); const date = new Date(edit.time + '+05:30');
          if (Number.isFinite(date.getTime())) accept(item, date.toISOString());
        }}><input aria-label="New time (IST)" required type="datetime-local" value={edit.time} onChange={e => setEdit({...edit, time:e.target.value})}/>
          <button className="primary" disabled={busy}>Confirm time</button><button type="button" className="secondary" onClick={() => setEdit(null)}>Cancel</button></form> :
          <div className="quickactions"><button className="primary" disabled={busy || !item.suggested_at} onClick={() => accept(item, item.suggested_at)}>Accept</button>
            <button className="secondary" disabled={!!item.blocked_by.length} onClick={() => setEdit({id:item.task.id, time:inputTime(item.suggested_at)})}>Edit time</button>
            <button className="secondary" onClick={() => setHidden([...hidden, item.task.id])}>Dismiss for now</button></div>}
      </section>)}
    </> : <>
      <div className="quickactions">
        <label className="checklabel"><input type="checkbox" checked={data.enabled} onChange={e => run('/notifications/settings','PUT',{enabled:e.target.checked})}/> Generate reminders</label>
        <button className="secondary" onClick={toggleBrowser}>{browserEnabled ? 'Disable browser notifications' : 'Enable browser notifications'}</button>
        <button className="secondary" disabled={busy || !data.notifications.some(n => !n.read_at)} onClick={() => run('/notifications/read-all','POST',{})}>Mark all read</button>
      </div>
      {!data.notifications.length && <div className="calendarpanel"><h2>No notifications</h2><p>Due reminders will appear here when you open this page.</p></div>}
      {data.notifications.map(n => <section className="calendarpanel collectiondetail" key={n.id}>
        <div className="cardhead"><h2><Bell size={16}/> {n.title}</h2><span className="badge">{n.snoozed ? 'Snoozed' : n.read_at ? 'Read' : 'Unread'}</span></div>
        <p>{n.category} · {display(n.created_at)}</p>
        <div className="quickactions">
          {!n.read_at && <button className="secondary" disabled={busy} onClick={() => run('/notifications/' + n.id + '/read','POST',{})}>Mark read</button>}
          <button className="secondary" disabled={busy} onClick={() => run('/notifications/' + n.id + '/snooze','POST',{until:new Date(Date.now()+3600000).toISOString()})}>Snooze 1 hour</button>
          <button className="secondary" disabled={busy} onClick={() => run('/notifications/' + n.id + '?user_id=' + encodeURIComponent(userId),'DELETE')}>Delete</button>
          {n.category === 'overdue' && <button className="secondary" onClick={() => onNavigate('Rescheduler')}>Review schedule</button>}
        </div>
      </section>)}
    </>}
  </>;
}
