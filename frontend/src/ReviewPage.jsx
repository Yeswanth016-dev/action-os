import React, {useEffect, useState} from 'react';

export function ReviewPage({api, userId}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [tab, setTab] = useState('Weekly review');
  const [summary, setSummary] = useState(null);
  const [summarizing, setSummarizing] = useState(false);
  useEffect(() => {
    let live = true;
    api('/review?user_id=' + encodeURIComponent(userId)).then(result => {if (live) {setData(result); setError('');}})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [api, userId, revision]);
  return <>
    <div className="eyebrow">RECORDED ACTIVITY</div><h1>Productivity reports</h1>
    <div className="taskfilters">{['Weekly review','Life balance','Achievements'].map(t => <button key={t}
      className={t === tab ? 'active' : ''} onClick={() => setTab(t)}>{t}</button>)}</div>
    {error ? <p className="error" role="alert">{error} <button onClick={() => setRevision(n => n + 1)}>Retry</button></p> :
      !data ? <p>Loading report…</p> : <section className="calendarpanel collectiondetail">
        <div className="cardhead"><h2>{tab}</h2><span className="badge">{data.start} · IST</span></div>
        {tab === 'Weekly review' ? <>
          <p>{data.created} tasks created · {data.completed} completed · {data.currently_overdue} currently overdue</p>
          <p>{data.focus_minutes} focus minutes · {data.average_focus_minutes} min average · {data.sessions} sessions</p>
          <p>{data.habit_checkins} of {data.habit_opportunities} possible habit check-ins so far</p>
          <div className="reviewdays">{Object.entries(data.days).map(([day, values]) => <div className="dashrow" key={day}>
            <b>{day}</b><small>{values.completed} completed · {values.focus_minutes} min · {values.habit_checkins} check-ins</small>
          </div>)}</div>
          <a className="secondary" href={'/api/review.csv?user_id=' + encodeURIComponent(userId)} download>Export CSV</a>
          <button className="secondary" onClick={() => window.print()}>Print / save PDF</button>
          <button className="secondary" disabled={summarizing} onClick={async () => {
            setSummarizing(true); setError('');
            try {setSummary(await api('/review/summary', {method:'POST', body:{}}));}
            catch (err) {setError(err.message);} finally {setSummarizing(false);}
          }}>{summarizing ? 'Generating review…' : 'Generate AI review'}</button>
          {summary && <div className="calendarpanel collectiondetail"><h3>AI review</h3>
            <p>{summary.went_well}</p><p>{summary.needs_attention}</p>
            <ul>{summary.next_steps.map((step,i) => <li key={i}>{step}</li>)}</ul></div>}
          <h3>Review prompts</h3><p>{data.currently_overdue ? 'Review overdue tasks before planning the next week.' :
            'Review your upcoming goals and schedule when planning the next week.'}</p>
          {[...data.projects, ...data.goals].map((item, i) => <div className="dashrow" key={i}><span>{item.title}</span><small>{item.progress}%</small></div>)}
        </> : tab === 'Life balance' ? <>
          <p>Focus time by category assigned to each task. Set a category in My Tasks.</p>
          {Object.keys(data.categories).length ? Object.entries(data.categories).map(([category, minutes]) =>
            <div className="dashrow" key={category}><b>{category}</b><small>{minutes} min</small></div>) : <p>No focus sessions this week.</p>}
        </> : <>
          <p>Milestones calculated from your saved activity.</p>
          {data.achievements.map(a => <div className="dashrow" key={a.title}><span>{a.title}</span><span className="badge">{a.earned ? 'Earned' : 'Not yet earned'}</span></div>)}
        </>}
      </section>}
  </>;
}
