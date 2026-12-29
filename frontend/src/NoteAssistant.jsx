import React, {useState} from 'react';

export function NoteAssistant({api, noteId}) {
  const [suggestion, setSuggestion] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  async function suggest() {
    setBusy(true); setError(''); setNotice('');
    try {setSuggestion(await api('/workspace/notes/' + noteId + '/suggest', {method:'POST', body:{}}));}
    catch (err) {setError(err.message);} finally {setBusy(false);}
  }
  async function save() {
    setBusy(true); setError('');
    try {
      const plan = await api('/workspace/notes/' + noteId + '/propose', {method:'POST', body:{tasks:suggestion.actions}});
      await api('/plans/' + plan.plan_id + '/approve', {method:'POST', body:{}});
      setSuggestion(null); setNotice('Reviewed tasks saved to My Tasks.');
    } catch (err) {setError(err.message);} finally {setBusy(false);}
  }
  function update(index, patch) {
    setSuggestion({...suggestion, actions:suggestion.actions.map((a,i) => i === index ? {...a, ...patch} : a)});
  }
  return <section className="noteassistant">
    <h3>AI note assistant</h3>
    <button type="button" className="secondary" disabled={busy} onClick={suggest}>Summarize and suggest actions</button>
    {error && <p className="error" role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {suggestion && <><p>{suggestion.summary}</p><h3>Review suggested tasks</h3>
      {suggestion.actions.map((action, i) => <div className="moduleform" key={i}>
        <label>Title<input value={action.title} onChange={e => update(i, {title:e.target.value})}/></label>
        <label>Minutes<input type="number" min="1" max="1440" value={action.minutes} onChange={e => update(i, {minutes:Number(e.target.value)})}/></label>
        <label>Priority<select value={action.priority} onChange={e => update(i, {priority:e.target.value})}>
          {['low','medium','high'].map(p => <option key={p}>{p}</option>)}</select></label>
        <button type="button" className="textbutton" onClick={() => setSuggestion({...suggestion, actions:suggestion.actions.filter((_, n) => n !== i)})}>Remove action</button>
      </div>)}
      <button type="button" className="primary" disabled={busy || !suggestion.actions.length ||
        suggestion.actions.some(a => !a.title.trim() || a.minutes < 1 || a.minutes > 1440)} onClick={save}>Confirm and save tasks</button>
    </>}
  </section>;
}
