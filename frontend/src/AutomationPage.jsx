import React, {useEffect, useState} from 'react';
import {Dialog} from './ProductPages.jsx';

const triggers = {deadline:'Deadline approaching', overdue:'Task missed', habit:'Habit checked',
  milestone:'Milestone completed', new_day:'New day'};
export function AutomationPage({api, userId}) {
  const [rules, setRules] = useState([]);
  const [history, setHistory] = useState([]);
  const [draft, setDraft] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  useEffect(() => {
    let live = true;
    Promise.all([api('/automations?user_id=' + encodeURIComponent(userId)),
      api('/automations/history?user_id=' + encodeURIComponent(userId))])
      .then(([r,h]) => {if (live) {setRules(r); setHistory(h); setError('');}})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [api, userId, revision]);
  async function mutate(path, method, body) {
    try {const result = await api(path, {method, body}); setRevision(n => n + 1); setError(''); return result;}
    catch (err) {setError(err.message); return null;}
  }
  function edit(rule) {setDraft(rule ? {...rule, enabled:!!rule.enabled} : {title:'', trigger_type:'deadline', enabled:true});}
  return <>
    <div className="moduleheading"><div><div className="eyebrow">WORKSPACE</div><h1>Automation Center</h1>
      <p className="sub">Rules create suggestions in Notifications when evaluated.</p></div>
      <button className="primary" onClick={() => edit(null)}>New rule</button></div>
    {error && <p className="error" role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {draft && <Dialog title={draft.id ? 'Edit rule' : 'New rule'} onClose={() => setDraft(null)}>
      <form className="moduleform" onSubmit={async e => {
        e.preventDefault(); if (await mutate('/automations' + (draft.id ? '/' + draft.id : ''), draft.id ? 'PUT' : 'POST',
          {title:draft.title, trigger_type:draft.trigger_type, enabled:draft.enabled})) setDraft(null);
      }}>
        <label>Name<input required maxLength={200} value={draft.title} onChange={e => setDraft({...draft, title:e.target.value})}/></label>
        <label>When<select value={draft.trigger_type} onChange={e => setDraft({...draft, trigger_type:e.target.value})}>
          {Object.entries(triggers).map(([key,value]) => <option key={key} value={key}>{value}</option>)}</select></label>
        <p>Then create a notification suggestion.</p>
        <label className="checklabel"><input type="checkbox" checked={draft.enabled} onChange={e => setDraft({...draft, enabled:e.target.checked})}/> Enabled</label>
        <button className="primary">Save rule</button>
      </form>
    </Dialog>}
    {!rules.length && <div className="calendarpanel"><h2>No rules yet</h2><p>Create a rule to generate suggestions.</p></div>}
    {rules.map(r => <section className="calendarpanel collectiondetail" key={r.id}>
      <div className="cardhead"><h2>{r.title}</h2><span className="badge">{r.enabled ? 'Enabled' : 'Disabled'}</span></div>
      <p>When {triggers[r.trigger_type]} → Create notification</p>
      <div className="quickactions"><button className="secondary" onClick={() => edit(r)}>Edit</button>
        <button className="secondary" onClick={() => mutate('/automations/' + r.id, 'PUT', {...r, enabled:!r.enabled})}>{r.enabled ? 'Disable' : 'Enable'}</button>
        <button className="secondary" onClick={() => setDeleting(r.id)}>Delete</button></div>
      {deleting === r.id && <div className="inlineconfirm">Delete this rule?
        <button className="secondary" onClick={async () => {if (await mutate('/automations/' + r.id + '?user_id=' + encodeURIComponent(userId), 'DELETE')) setDeleting(null);}}>Confirm</button>
        <button className="secondary" onClick={() => setDeleting(null)}>Cancel</button></div>}
    </section>)}
    <button className="secondary" onClick={async () => {
      const result = await mutate('/automations/run', 'POST', {});
      if (result) setNotice(result.created + ' suggestions created.');
    }}>Evaluate enabled rules</button>
    <section className="calendarpanel collectiondetail"><h2>Execution history</h2>
      {!history.length ? <p>No executions recorded.</p> : history.map(h => <div className="dashrow" key={h.id}>
        <span>{h.title} · {h.outcome}</span><small>{new Date(h.created_at).toLocaleString()}</small></div>)}
    </section>
  </>;
}
