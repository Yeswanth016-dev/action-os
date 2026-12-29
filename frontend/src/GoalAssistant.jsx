import React, {useState} from 'react';
import {Dialog} from './ProductPages.jsx';

export function GoalAssistant({api, goalId, onSaved}) {
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function suggest() {
    setBusy(true); setError('');
    try {setDraft(await api('/organize/goals/' + goalId + '/suggest', {method:'POST', body:{}}));}
    catch (err) {setError(err.message);} finally {setBusy(false);}
  }
  async function apply(e) {
    e.preventDefault(); setBusy(true); setError('');
    try {
      await api('/organize/goals/' + goalId + '/apply', {method:'POST', body:{milestones:draft.milestones, tasks:draft.tasks}});
      setDraft(null); onSaved();
    } catch (err) {setError(err.message);} finally {setBusy(false);}
  }
  return <section className="goalassistant"><button className="secondary" disabled={busy} onClick={suggest}>Suggest goal breakdown</button>
    {error && <p className="error" role="alert">{error}</p>}
    {draft && <Dialog title="Review goal breakdown" onClose={() => setDraft(null)}>
      <form className="moduleform" onSubmit={apply}>
        <label>Milestones, one per line<textarea required value={draft.milestones.join('\n')}
          onChange={e => setDraft({...draft, milestones:e.target.value.split('\n')})}/></label>
        <h3>Weekly activities and daily tasks</h3>
        {draft.tasks.map((task, i) => <div className="moduleform" key={i}>
          <label>Task<input required maxLength={200} value={task.title} onChange={e => setDraft({...draft,
            tasks:draft.tasks.map((t,n) => n === i ? {...t, title:e.target.value} : t)})}/></label>
          <label>Minutes<input type="number" min="1" max="1440" required value={task.minutes} onChange={e => setDraft({...draft,
            tasks:draft.tasks.map((t,n) => n === i ? {...t, minutes:Number(e.target.value)} : t)})}/></label>
          <button type="button" className="textbutton" onClick={() => setDraft({...draft, tasks:draft.tasks.filter((_,n) => n !== i)})}>Remove</button>
        </div>)}
        <h3>Suggested resources</h3><ul>{draft.resources.map((r,i) => <li key={i}>{r}</li>)}</ul>
        <h3>Completion criteria</h3><ul>{draft.completion_criteria.map((r,i) => <li key={i}>{r}</li>)}</ul>
        <button className="primary" disabled={busy || !draft.tasks.length || draft.milestones.some(m => !m.trim())}>Confirm and save</button>
      </form>
    </Dialog>}
  </section>;
}
