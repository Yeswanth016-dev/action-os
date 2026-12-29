import React, {useEffect, useRef, useState} from 'react';
import {GoalAssistant} from './GoalAssistant.jsx';
import {ArrowRight, CalendarDays, Check, FolderKanban, ListTodo, Plus, Search, Target, Trash2, X} from 'lucide-react';

const kinds = ['projects', 'goals'];
const periods = ['daily', 'weekly', 'monthly', 'yearly', 'academic', 'professional', 'personal', 'fitness'];
const emptyCollection = {title:'', description:'', due_date:'', priority:'medium', status:'active', period:'personal'};

export function Dialog({title, onClose, children}) {
  const ref = useRef(null);
  useEffect(() => {
    const previous = document.activeElement;
    const dialog = ref.current;
    dialog?.showModal();
    return () => {dialog?.close(); previous?.focus?.();};
  }, []);
  return <dialog ref={ref} className="productdialog" onCancel={onClose} onClick={e => {
    if (e.target === ref.current) onClose();
  }} aria-label={title}>
    <div className="cardhead"><h2>{title}</h2><button className="iconbutton" aria-label="Close" onClick={onClose}><X size={17}/></button></div>
    {children}
  </dialog>;
}

export function CommandPalette({api, userId, onClose, onNavigate, onAction, pages}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [state, setState] = useState('');
  useEffect(() => {
    let live = true;
    if (!query.trim()) {setResults([]); setState(''); return () => {live = false;};}
    setState('loading');
    const timer = setTimeout(() => {
      api('/search?user_id=' + encodeURIComponent(userId) + '&q=' + encodeURIComponent(query.trim()))
        .then(data => {if (live) {setResults(data); setState('');}})
        .catch(() => {if (live) {setResults([]); setState('error');}});
    }, 180);
    return () => {live = false; clearTimeout(timer);};
  }, [query, api, userId]);
  const matchingPages = pages.filter(page => !query || page.toLowerCase().includes(query.toLowerCase()));
  return <Dialog title="Search workspace" onClose={onClose}>
    <label className="searchfield"><Search size={17}/><input autoFocus placeholder="Search tasks, projects, goals and more"
      value={query} maxLength={100} onChange={e => setQuery(e.target.value)}/></label>
    <div className="paletteresults">
      {state === 'loading' && <p>Searching…</p>}
      {state === 'error' && <p role="alert">Search is unavailable. Try again.</p>}
      {!state && results.map(item => <button className="paletteitem" key={item.kind + item.id}
        onClick={() => {onNavigate(item.page, item); onClose();}}><span>{item.title}</span><small>{item.kind}</small><ArrowRight size={15}/></button>)}
      {query && !state && !results.length && !matchingPages.length && <p>No matching items.</p>}
      {matchingPages.map(page => <button className="paletteitem" key={page}
        onClick={() => {onNavigate(page); onClose();}}>Open {page}<ArrowRight size={15}/></button>)}
      {['Create task', 'Create project', 'Add goal', 'Add calendar event'].filter(action =>
        !query || action.toLowerCase().includes(query.toLowerCase())).map(action =>
        <button className="paletteitem" key={action} onClick={() => {onAction(action); onClose();}}><Plus size={15}/>{action}</button>)}
    </div>
  </Dialog>;
}

export function TaskDialog({api, onClose, onSaved}) {
  const [form, setForm] = useState({title:'', minutes:25, priority:'medium', due_date:''});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function save(e) {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      await api('/tasks', {method:'POST', body:{...form, minutes:Number(form.minutes), due_date:form.due_date || null}});
      await onSaved(); onClose();
    } catch (err) {setError(err.message);}
    finally {setBusy(false);}
  }
  return <Dialog title="Create task" onClose={onClose}><form className="moduleform" onSubmit={save}>
    <label>Task title<input required maxLength={200} value={form.title} onChange={e => setForm({...form, title:e.target.value})}/></label>
    <label>Minutes<input required type="number" min="1" max="1440" value={form.minutes} onChange={e => setForm({...form, minutes:e.target.value})}/></label>
    <label>Priority<select value={form.priority} onChange={e => setForm({...form, priority:e.target.value})}>
      {['low','medium','high'].map(value => <option key={value}>{value}</option>)}</select></label>
    <label>Due date<input type="date" value={form.due_date} onChange={e => setForm({...form, due_date:e.target.value})}/></label>
    {error && <p role="alert" className="error">{error}</p>}
    <button className="primary" disabled={busy || !form.title.trim()}>Save task</button>
  </form></Dialog>;
}

export function OrganizationPage({api, userId, tasks, intent, target}) {
  const [kind, setKind] = useState(intent || target?.kind === 'goal' ? (intent || 'goals') : 'projects');
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(target?.id || null);
  const [draft, setDraft] = useState(intent ? {...emptyCollection} : null);
  const [view, setView] = useState('Grid');
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [confirm, setConfirm] = useState(false);
  const [milestone, setMilestone] = useState('');
  const [linkId, setLinkId] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true; setLoading(true);
    api('/organize/' + kind + '?user_id=' + encodeURIComponent(userId))
      .then(data => {if (live) {setItems(data); setError('');}})
      .catch(err => {if (live) setError(err.message);})
      .finally(() => {if (live) setLoading(false);});
    return () => {live = false;};
  }, [api, userId, kind, refresh]);
  const current = items.find(item => item.id === selected);
  async function mutate(path, method, body) {
    setBusy(true); setError('');
    try {
      const result = await api(path, {method, body});
      setRefresh(n => n + 1); return result;
    } catch (err) {setError(err.message); return null;}
    finally {setBusy(false);}
  }
  async function save(e) {
    e.preventDefault();
    const result = await mutate('/organize/' + kind + (draft.id ? '/' + draft.id : ''), draft.id ? 'PUT' : 'POST',
      {...draft, due_date:draft.due_date || null});
    if (result) {setSelected(result.id); setDraft(null);}
  }
  function switchKind(next) {setKind(next); setSelected(null); setDraft(null); setConfirm(false); setItems([]);}
  async function addMilestone(e) {
    e.preventDefault();
    if (await mutate('/organize/' + kind + '/' + selected + '/milestones', 'POST', {title:milestone})) setMilestone('');
  }
  async function toggleMilestone(item) {
    await mutate('/organize/' + kind + '/' + selected + '/milestones/' + item.id, 'PUT',
      {title:item.title, due_date:item.due_date, completed:!item.completed});
  }
  const groups = view === 'Kanban' ? ['active','completed','archived'] : [''];
  return <>
    <div className="moduleheading"><div><div className="eyebrow">WORKSPACE</div><h1>Projects & Goals</h1>
      <p className="sub">Organize milestones and connect saved tasks.</p></div>
      <button className="primary" onClick={() => {setDraft({...emptyCollection}); setConfirm(false);}}><Plus size={16}/> New {kind === 'projects' ? 'project' : 'goal'}</button></div>
    <div className="taskfilters">{kinds.map(k => <button key={k} className={kind === k ? 'active' : ''}
      onClick={() => switchKind(k)}>{k === 'projects' ? 'Projects' : 'Goals'}</button>)}</div>
    <div className="taskfilters" aria-label="View">{['Grid','List','Kanban','Timeline'].map(v =>
      <button key={v} className={view === v ? 'active' : ''} onClick={() => setView(v)}>{v}</button>)}</div>
    {error && <p className="error" role="alert">{error} <button onClick={() => setRefresh(n => n + 1)}>Reload</button></p>}
    {draft && <Dialog title={draft.id ? 'Edit ' + kind.slice(0,-1) : 'New ' + kind.slice(0,-1)} onClose={() => setDraft(null)}>
      <form className="moduleform" onSubmit={save}>
        <label>Title<input required maxLength={200} value={draft.title} onChange={e => setDraft({...draft, title:e.target.value})}/></label>
        <label>Description<textarea rows={3} maxLength={10000} value={draft.description} onChange={e => setDraft({...draft, description:e.target.value})}/></label>
        <label>Target date<input type="date" value={draft.due_date || ''} onChange={e => setDraft({...draft, due_date:e.target.value})}/></label>
        <label>Priority<select value={draft.priority} onChange={e => setDraft({...draft, priority:e.target.value})}>
          {['low','medium','high'].map(v => <option key={v}>{v}</option>)}</select></label>
        <label>Status<select value={draft.status} onChange={e => setDraft({...draft, status:e.target.value})}>
          {['active','completed','archived'].map(v => <option key={v}>{v}</option>)}</select></label>
        {kind === 'goals' && <label>Goal type<select value={draft.period} onChange={e => setDraft({...draft, period:e.target.value})}>
          {periods.map(v => <option key={v}>{v}</option>)}</select></label>}
        <button className="primary" disabled={busy || !draft.title.trim()}>Save</button>
      </form>
    </Dialog>}
    {loading ? <p className="empty">Loading…</p> : !items.length ? <div className="calendarpanel"><p>No {kind} yet. Create one to get started.</p></div> :
      <div className={'collectionviews view-' + view.toLowerCase()}>{groups.map(group => <section key={group}>
        {group && <h3>{group}</h3>}
        {(view === 'Timeline' ? [...items].sort((a,b) => (a.due_date || '9999').localeCompare(b.due_date || '9999')) : items)
          .filter(item => !group || item.status === group).map(item => <button key={item.id}
            className={'calendarpanel collectioncard ' + (selected === item.id ? 'chosen' : '')}
            onClick={() => {setSelected(item.id); setConfirm(false);}}>
            <span className="staticon">{kind === 'projects' ? <FolderKanban size={18}/> : <Target size={18}/>}</span>
            <b>{item.title}</b><small>{item.due_date || 'No target date'} · {item.priority}</small>
            <span className="collectionbar"><i style={{width:item.progress + '%'}}/></span><small>{item.progress}% complete</small>
          </button>)}
      </section>)}</div>}
    {current && <section className="calendarpanel collectiondetail">
      <div className="cardhead"><h2>{current.title}</h2><button className="secondary" onClick={() => setDraft({...current})}>Edit</button></div>
      <p>{current.description || 'No description.'}</p>
      {kind === 'goals' && <GoalAssistant api={api} goalId={current.id} onSaved={() => setRefresh(n => n + 1)}/>}
      <h3>Milestones</h3>
      {current.milestones.map(m => <div className="dashrow" key={m.id}>
        <label><input type="checkbox" checked={!!m.completed} disabled={busy} onChange={() => toggleMilestone(m)}/> {m.title}</label>
        <button className="iconbutton" aria-label={'Delete ' + m.title} onClick={() => setConfirm('milestone:' + m.id)}><Trash2 size={14}/></button>
      </div>)}
      <form className="inlinefields" onSubmit={addMilestone}><input aria-label="Milestone title" placeholder="Milestone title" required maxLength={200}
        value={milestone} onChange={e => setMilestone(e.target.value)}/><button className="secondary" disabled={busy || !milestone.trim()}>Add milestone</button></form>
      <h3>Related tasks</h3>
      {current.tasks.map(t => <div className="dashrow" key={t.id}><span>{t.title} · {t.status}</span>
        <button className="textbutton" onClick={() => mutate('/organize/' + kind + '/' + selected + '/tasks/' + t.id + '?user_id=' + encodeURIComponent(userId), 'DELETE')}>Unlink</button></div>)}
      <div className="inlinefields"><select aria-label="Task to link" value={linkId} onChange={e => setLinkId(e.target.value)}>
        <option value="">Choose a task</option>{tasks.filter(t => !current.tasks.some(link => link.id === t.id)).map(t =>
          <option key={t.id} value={t.id}>{t.title}</option>)}</select>
        <button className="secondary" disabled={!linkId || busy} onClick={async () => {
          if (await mutate('/organize/' + kind + '/' + selected + '/tasks/' + linkId, 'PUT', {})) setLinkId('');
        }}>Link task</button></div>
      {confirm ? <div className="inlineconfirm">Confirm deletion?
        <button className="secondary" onClick={async () => {
          const base = '/organize/' + kind + '/' + selected;
          const path = confirm === true ? base : base + '/milestones/' + confirm.split(':')[1];
          if (await mutate(path + '?user_id=' + encodeURIComponent(userId), 'DELETE')) {
            if (confirm === true) setSelected(null); setConfirm(false);
          }
        }}>Confirm</button><button className="secondary" onClick={() => setConfirm(false)}>Cancel</button></div> :
        <button className="textbutton" onClick={() => setConfirm(true)}><Trash2 size={15}/> Delete {kind.slice(0,-1)}</button>}
    </section>}
  </>;
}

export function TaskDependencies({api, userId, task, tasks}) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [choice, setChoice] = useState('');
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [category, setCategory] = useState('');
  useEffect(() => {
    if (!open) return;
    let live = true;
    api('/tasks/' + task.id + '/category?user_id=' + encodeURIComponent(userId)).then(data => {if (live) setCategory(data.category || '');}).catch(err => {if (live) setError(err.message);});
    api('/tasks/' + task.id + '/dependencies?user_id=' + encodeURIComponent(userId))
      .then(result => {if (live) {setItems(result); setError('');}})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [api, userId, task.id, open, revision]);
  async function update(remove, id) {
    try {
      await api('/tasks/' + task.id + '/dependencies' + (remove ? '/' + id + '?user_id=' + encodeURIComponent(userId) : ''),
        {method:remove ? 'DELETE' : 'PUT', ...(remove ? {} : {body:{depends_on:Number(id)}})});
      setChoice(''); setRevision(n => n + 1);
    } catch (err) {setError(err.message);}
  }
  return <div className="taskdependencies"><button className="textbutton" onClick={() => setOpen(!open)}>{open ? 'Hide dependencies' : 'Dependencies'}</button>
    {open && <><label>Time category <select value={category} onChange={async e => {
      const value = e.target.value;
      try {await api('/tasks/' + task.id + '/category', {method:'PUT', body:{category:value || null}}); setCategory(value);}
      catch (err) {setError(err.message);}
    }}><option value="">Uncategorized</option>{['Education','Career','Fitness','Personal','Learning','Family','Other'].map(c =>
      <option key={c}>{c}</option>)}</select></label><div className="inlinefields"><select aria-label="Prerequisite task" value={choice} onChange={e => setChoice(e.target.value)}>
      <option value="">Choose prerequisite</option>{tasks.filter(t => t.id !== task.id && !items.some(i => i.id === t.id)).map(t =>
        <option key={t.id} value={t.id}>{t.title}</option>)}</select>
      <button className="secondary" disabled={!choice} onClick={() => update(false, choice)}>Add</button></div>
      {items.map(item => <div className="dashrow" key={item.id}>{item.title}<button className="textbutton" onClick={() => update(true, item.id)}>Remove</button></div>)}
      {error && <p role="alert" className="error">{error}</p>}</>}
  </div>;
}
