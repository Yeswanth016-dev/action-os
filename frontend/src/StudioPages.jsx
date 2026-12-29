import React, {useEffect, useState} from 'react';
import {Dialog} from './ProductPages.jsx';

export function RoutinesPage({api, userId}) {
  const [items, setItems] = useState(null);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(null);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [idea, setIdea] = useState('');
  useEffect(() => {
    let live = true;
    api('/routines?user_id=' + encodeURIComponent(userId)).then(data => {if (live) {setItems(data); setError('');}})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [api, userId, revision]);
  async function mutate(path, method, body) {
    setBusy(true); setError('');
    try {await api(path, {method, body}); setRevision(n => n + 1); return true;}
    catch (err) {setError(err.message); return false;} finally {setBusy(false);}
  }
  function edit(item) {
    setDraft(item ? {...item, stepsText:item.steps.join('\n'), time_of_day:item.time_of_day || ''} :
      {title:'', category:'custom', stepsText:'', time_of_day:'', reminder:false});
  }
  return <>
    <div className="moduleheading"><div><div className="eyebrow">WORKSPACE</div><h1>Routines</h1>
      <p className="sub">Arrange recurring activities and local reminders in IST.</p></div>
      <button className="primary" onClick={() => edit(null)}>New routine</button></div>
    {error && <p className="error" role="alert">{error}</p>}
    <form className="inlinefields" onSubmit={async e => {
      e.preventDefault(); setBusy(true); setError('');
      try {const result = await api('/routines/suggest', {method:'POST', body:{goal:idea}});
        setDraft({...result, id:null, stepsText:result.steps.join('\n'), time_of_day:result.time_of_day || ''});}
      catch (err) {setError(err.message);} finally {setBusy(false);}
    }}><input aria-label="Routine goal" placeholder="Describe a routine to suggest" required value={idea} onChange={e => setIdea(e.target.value)}/>
      <button className="secondary" disabled={busy}>Suggest routine</button></form>
    {draft && <Dialog title={draft.id ? 'Edit routine' : 'New routine'} onClose={() => setDraft(null)}>
      <form className="moduleform" onSubmit={async e => {
        e.preventDefault();
        const body = {title:draft.title, category:draft.category, steps:draft.stepsText.split('\n').map(s => s.trim()).filter(Boolean),
          time_of_day:draft.time_of_day || null, reminder:draft.reminder};
        if (await mutate('/routines' + (draft.id ? '/' + draft.id : ''), draft.id ? 'PUT' : 'POST', body)) setDraft(null);
      }}>
        <label>Title<input required maxLength={200} value={draft.title} onChange={e => setDraft({...draft, title:e.target.value})}/></label>
        <label>Category<select value={draft.category} onChange={e => setDraft({...draft, category:e.target.value})}>
          {['morning','evening','study','fitness','custom'].map(c => <option key={c}>{c}</option>)}</select></label>
        <label>Steps, one per line<textarea required rows={5} value={draft.stepsText} onChange={e => setDraft({...draft, stepsText:e.target.value})}/></label>
        <label>Time (IST)<input type="time" value={draft.time_of_day} required={draft.reminder} onChange={e => setDraft({...draft, time_of_day:e.target.value})}/></label>
        <label className="checklabel"><input type="checkbox" checked={draft.reminder} onChange={e => setDraft({...draft, reminder:e.target.checked})}/> Create daily reminder</label>
        <button className="primary" disabled={busy}>Save routine</button>
      </form>
    </Dialog>}
    {!items ? <p>Loading…</p> : !items.length ? <div className="calendarpanel"><h2>No routines yet</h2><p>Create a routine to arrange your steps.</p></div> :
      items.map(item => <section className="calendarpanel collectiondetail" key={item.id}>
        <div className="cardhead"><h2>{item.title}</h2><span className="badge">{item.category}</span></div>
        <ol>{item.steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
        <p>{item.reminder ? 'Daily reminder at ' + item.time_of_day + ' IST' : 'No reminder'}</p>
        <div className="quickactions"><button className="secondary" onClick={() => edit(item)}>Edit</button>
          <button className="secondary" onClick={() => setDeleting(item.id)}>Delete</button></div>
        {deleting === item.id && <div className="inlineconfirm">Delete routine?
          <button className="secondary" disabled={busy} onClick={async () => {
            if (await mutate('/routines/' + item.id + '?user_id=' + encodeURIComponent(userId), 'DELETE')) setDeleting(null);
          }}>Confirm</button><button className="secondary" onClick={() => setDeleting(null)}>Cancel</button></div>}
      </section>)}
  </>;
}

export function FocusExtras({api, userId, session, tasks, onStart, onCancel}) {
  const [task, setTask] = useState('');
  const [preset, setPreset] = useState('task');
  const [custom, setCustom] = useState(25);
  const [details, setDetails] = useState({notes:'', distractions:0});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [history, setHistory] = useState([]);
  const [cancel, setCancel] = useState(false);
  const sid = session?.id;
  useEffect(() => {
    let live = true;
    if (sid) api('/focus/' + sid + '/details?user_id=' + encodeURIComponent(userId))
      .then(data => {if (live) setDetails(data);}).catch(err => {if (live) setError(err.message);});
    api('/focus/history?user_id=' + encodeURIComponent(userId)).then(data => {if (live) setHistory(data);})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [api, userId, sid]);
  async function save(value) {
    try {await api('/focus/' + sid + '/details', {method:'PUT', body:value}); setDetails(value); setNotice('Session details saved.'); setError('');}
    catch (err) {setError(err.message);}
  }
  const presets = {pomodoro:25, deep:50, extended:90};
  return <section className="calendarpanel collectiondetail">
    <h2>Focus tools</h2>
    {error && <p className="error" role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!session ? <form className="moduleform" onSubmit={e => {
      e.preventDefault(); onStart(Number(task), preset === 'task' ? undefined : preset === 'custom' ? Number(custom) : presets[preset]);
    }}>
      <label>Task<select required value={task} onChange={e => setTask(e.target.value)}><option value="">Choose a task</option>
        {tasks.filter(t => ['pending','partly_done'].includes(t.status)).map(t => <option value={t.id} key={t.id}>{t.title}</option>)}</select></label>
      <label>Duration<select value={preset} onChange={e => setPreset(e.target.value)}>
        <option value="task">Task duration</option><option value="pomodoro">Pomodoro · 25 min</option>
        <option value="deep">Deep work · 50 min</option><option value="extended">Extended · 90 min</option><option value="custom">Custom</option>
      </select></label>
      {preset === 'custom' && <label>Minutes<input required type="number" min="1" max="1440" value={custom} onChange={e => setCustom(e.target.value)}/></label>}
      <button className="primary" disabled={!task}>Start focus</button>
    </form> : <>
      <label className="moduleform">Session notes<textarea rows={3} maxLength={10000} value={details.notes}
        onChange={e => setDetails({...details, notes:e.target.value})}/></label>
      <div className="quickactions"><button className="secondary" onClick={() => save(details)}>Save notes</button>
        <button className="secondary" onClick={() => save({...details, distractions:details.distractions + 1})}>Log distraction ({details.distractions})</button>
        {['active','paused'].includes(session.state) && <button className="secondary" onClick={() => setCancel(true)}>Cancel session</button>}</div>
      {cancel && <div className="inlineconfirm">Cancel this session?
        <button className="secondary" onClick={async () => {
          try {await api('/focus/' + sid + '/cancel', {method:'POST', body:{}}); setCancel(false); await onCancel();}
          catch (err) {setError(err.message);}
        }}>Confirm cancellation</button><button className="secondary" onClick={() => setCancel(false)}>Keep session</button></div>}
    </>}
    <h3>Session history</h3>
    {!history.length ? <p>No sessions recorded.</p> : history.map(s => <div className="dashrow" key={s.id}>
      <span>{s.task_title} · {s.state}</span><small>{Math.floor(s.elapsed_seconds / 60)} min · {s.distractions} distractions</small>
      {s.notes && <p>{s.notes}</p>}</div>)}
  </section>;
}

export function BreakTimer() {
  const [duration, setDuration] = useState(5);
  const [deadline, setDeadline] = useState(null);
  const [remaining, setRemaining] = useState(300);
  useEffect(() => {
    if (!deadline) return;
    const tick = () => {
      const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      setRemaining(seconds);
      if (!seconds) setDeadline(null);
    };
    tick(); const timer = setInterval(tick, 250);
    return () => clearInterval(timer);
  }, [deadline]);
  function reset(minutes = duration) {setDeadline(null); setRemaining(minutes * 60);}
  return <section className="calendarpanel collectiondetail">
    <h2>Break timer</h2>
    <p>Breaks are separate from recorded focus time.</p>
    <label>Break length <select value={duration} disabled={!!deadline} onChange={e => {
      const minutes = Number(e.target.value); setDuration(minutes); reset(minutes);
    }}>{[5,10,15].map(n => <option key={n} value={n}>{n} minutes</option>)}</select></label>
    <div className="timer" aria-label="Break time remaining">{String(Math.floor(remaining / 60)).padStart(2,'0')}:{String(remaining % 60).padStart(2,'0')}</div>
    <div className="quickactions"><button className="primary" onClick={() => {
      if (deadline) setDeadline(null);
      else {const seconds = remaining || duration * 60; setRemaining(seconds); setDeadline(Date.now() + seconds * 1000);}
    }}>{deadline ? 'Pause break' : remaining === duration * 60 || !remaining ? 'Start break' : 'Resume break'}</button>
      <button className="secondary" onClick={() => reset()}>Reset break</button></div>
    {remaining === 0 && <p role="status">Break finished.</p>}
  </section>;
}
