import React, {useEffect, useRef, useState} from 'react';
import {CalendarArt} from './Illustrations.jsx';
import {ChevronLeft, ChevronRight, Check, Flame, Pencil, Plus, Trash2, ListTodo, X} from 'lucide-react';

const zone = 'Asia/Kolkata';
function istParts(value = new Date()) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(value);
  return Object.fromEntries(parts.map(part => [part.type, part.value]));
}
function istDay(value = new Date()) {
  const p = istParts(value);
  return p.year + '-' + p.month + '-' + p.day;
}
function istInput(value) {
  const p = istParts(new Date(value));
  return p.year + '-' + p.month + '-' + p.day + 'T' + p.hour + ':' + p.minute;
}
function addDays(day, count) {
  const d = new Date(day + 'T12:00:00Z');
  d.setUTCDate(d.getUTCDate() + count);
  return d.toISOString().slice(0, 10);
}
function weekday(day) { return new Date(day + 'T12:00:00Z').getUTCDay(); }
function monthStart(day) { return day.slice(0, 7) + '-01'; }
function moveMonth(day, count) {
  const d = new Date(monthStart(day) + 'T12:00:00Z');
  d.setUTCMonth(d.getUTCMonth() + count);
  return d.toISOString().slice(0, 10);
}
function displayDay(day, options) {
  return new Intl.DateTimeFormat('en-IN', {timeZone:'UTC', ...options}).format(new Date(day + 'T12:00:00Z'));
}
function displayTime(value) {
  return new Intl.DateTimeFormat('en-IN', {timeZone:zone, hour:'numeric', minute:'2-digit'}).format(new Date(value));
}
function toUTC(value) { return new Date(value + '+05:30').toISOString(); }
function eventOnDay(event, day) {
  const last = new Date(new Date(event.ends_at).getTime() - 1);
  return istDay(new Date(event.starts_at)) <= day && istDay(last) >= day;
}

export function CalendarPage({api, userId, tasks, refreshTasks, initialCreate, target, defaultView}) {
  const today = istDay();
  const [month, setMonth] = useState(() => monthStart(target?.date || today));
  const [selected, setSelected] = useState(target?.date || today);
  const [view, setView] = useState(defaultView || 'Month');
  const [data, setData] = useState({events: [], tasks: []});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [form, setForm] = useState(() => initialCreate ? {kind:"event", title:"", start:"", end:""} : null);
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);
  const [conflict, setConflict] = useState(null);
  const start = addDays(month, -weekday(month));
  const end = addDays(moveMonth(month, 1), (7 - weekday(moveMonth(month, 1))) % 7);
  const days = [];
  for (let day = start; day < end; day = addDays(day, 1)) days.push(day);

  useEffect(() => {
    let live = true;
    setLoading(true);
    setError('');
    api('/calendar?user_id=' + encodeURIComponent(userId) + '&start=' + start + '&end=' + end)
      .then(result => { if (live) setData(result); })
      .catch(err => { if (live) setError(err.message); })
      .finally(() => { if (live) setLoading(false); });
    return () => {live = false;};
  }, [api, userId, start, end, refresh]);

  const openedTarget = useRef(null);
  useEffect(() => {
    if (target?.kind !== 'event' || openedTarget.current === target.id) return;
    const event = data.events.find(item => item.id === target.id);
    if (event) {openedTarget.current = target.id; setForm({kind:'event', id:event.id, title:event.title,
      start:istInput(event.starts_at), end:istInput(event.ends_at)});}
  }, [target, data.events]);
  function changeMonth(offset) {
    const next = ['Month','Agenda'].includes(view) ? moveMonth(month, offset) : addDays(selected, offset * (view === 'Week' ? 7 : 1));
    setMonth(monthStart(next));
    setSelected(next);
    setForm(null);
    setDeleting(null);
  }
  function chooseDay(day) {
    setSelected(day);
    setForm(null);
    setDeleting(null);
    if (monthStart(day) !== month) setMonth(monthStart(day));
  }
  function openEvent(event = null) {
    setError(''); setConflict(null);
    setDeleting(null);
    setForm({kind:'event', id:event?.id, title:event?.title || '',
      start:event ? istInput(event.starts_at) : '', end:event ? istInput(event.ends_at) : ''});
  }
  function openSchedule() {
    setError(''); setConflict(null);
    setDeleting(null);
    setForm({kind:'task', taskId:'', start:''});
  }
  async function save(event) {
    event.preventDefault();
    if (!form || busy) return;
    setBusy(true);
    setError('');
    try {
      if (!conflict?.confirmed) {
        const starts = toUTC(form.start);
        const ends = form.kind === 'event' ? toUTC(form.end) :
          new Date(new Date(starts).getTime() + (tasks.find(t => t.id === Number(form.taskId))?.minutes || 0) * 60000).toISOString();
        const overlaps = await api('/calendar/conflicts', {method:'POST', body:{starts_at:starts, ends_at:ends,
          event_id:form.kind === 'event' ? form.id || null : null, task_id:form.kind === 'task' ? Number(form.taskId) : null}});
        if (overlaps.length) {setConflict({items:overlaps}); return;}
      }
      setConflict(null);
      if (form.kind === 'event') {
        await api('/calendar/events' + (form.id ? '/' + form.id : ''), {
          method: form.id ? 'PUT' : 'POST',
          body: {title:form.title, starts_at:toUTC(form.start), ends_at:toUTC(form.end),
            recurrence:form.recurrence || 'none', occurrences:Number(form.occurrences || 1)},
        });
        setSelected(form.start.slice(0, 10));
        setMonth(monthStart(form.start));
      } else {
        await api('/calendar/tasks/' + form.taskId, {method:'PATCH', body:{scheduled_at:toUTC(form.start)}});
        await refreshTasks();
        setSelected(form.start.slice(0, 10));
        setMonth(monthStart(form.start));
      }
      setForm(null);
      setRefresh(n => n + 1);
    } catch (err) {setError(err.message || 'Could not save.');}
    finally {setBusy(false);}
  }
  async function removeEvent(id) {
    setBusy(true);
    setError('');
    try {
      await api('/calendar/events/' + id + '?user_id=' + encodeURIComponent(userId), {method:'DELETE'});
      setDeleting(null);
      setRefresh(n => n + 1);
    } catch (err) {setError(err.message);}
    finally {setBusy(false);}
  }
  async function unschedule(id) {
    setBusy(true);
    setError('');
    try {
      await api('/calendar/tasks/' + id, {method:'PATCH', body:{scheduled_at:null}});
      await refreshTasks();
      setRefresh(n => n + 1);
    } catch (err) {setError(err.message);}
    finally {setBusy(false);}
  }
  const visibleDays = view === 'Month' ? days : view === 'Week' ?
    Array.from({length:7}, (_, i) => addDays(selected, i - weekday(selected))) : [selected];
  const selectedEvents = data.events.filter(event => eventOnDay(event, selected));
  const selectedTasks = data.tasks.filter(task => istDay(new Date(task.scheduled_at)) === selected);
  return <>
    <div className="eyebrow"><span className="dot"/> WORKSPACE</div>
    <h1>Calendar</h1><p className="sub">Your scheduled tasks and events in IST.</p>
    <div className="calendarlayout">
      <section className="calendarpanel">
        <div className="calendarbar">
          <h2>{displayDay(month, {month:'long', year:'numeric'})}</h2>
          <div className="calendarcontrols">
            <button className="iconbutton" aria-label={'Previous ' + view.toLowerCase()} onClick={() => changeMonth(-1)}><ChevronLeft size={18}/></button>
            <button className="secondary" onClick={() => {setMonth(monthStart(today)); setSelected(today); setForm(null);}}>Today</button>
            <button className="iconbutton" aria-label={'Next ' + view.toLowerCase()} onClick={() => changeMonth(1)}><ChevronRight size={18}/></button>
          </div>
        </div>
        <div className="calendarviews" role="group" aria-label="Calendar view">
          {['Month','Week','Day','Agenda'].map(option => <button key={option} aria-pressed={view === option}
            className={view === option ? 'active' : ''} onClick={() => {setView(option); setForm(null);}}>{option}</button>)}
        </div>
        {!['Day','Agenda'].includes(view) && <div className="calendarweek">{['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].map(d => <span key={d}>{d}</span>)}</div>}
        {view === 'Agenda' ? <div className="agendalist">{loading ? <p>Loading…</p> :
          !data.events.length && !data.tasks.length ? <p>No items this month.</p> :
          [...data.events.map(e => ({...e, at:e.starts_at})), ...data.tasks.map(t => ({...t, at:t.scheduled_at}))]
            .sort((a,b) => a.at.localeCompare(b.at)).map((item,i) => <button className="paletteitem" key={i}
              onClick={() => {chooseDay(istDay(new Date(item.at))); setView('Day');}}>
              {displayDay(istDay(new Date(item.at)), {month:'short', day:'numeric'})} · {displayTime(item.at)} · {item.title}
            </button>)}</div> : <div className={'monthgrid view-' + view.toLowerCase()}>{visibleDays.map(day => {
          const dayTasks = data.tasks.filter(t => istDay(new Date(t.scheduled_at)) === day);
          const dayEvents = data.events.filter(e => eventOnDay(e, day));
          const count = dayTasks.length + dayEvents.length;
          return <button key={day} className={'daycell' + (monthStart(day) !== month ? ' outside' : '') +
            (day === selected ? ' selectedday' : '') + (day === today ? ' todaycell' : '')}
            aria-label={displayDay(day, {weekday:'long', day:'numeric', month:'long', year:'numeric'}) + (count ? ', ' + count + ' items' : '')}
            aria-pressed={day === selected} onClick={() => chooseDay(day)}
            onDragOver={e => e.preventDefault()} onDrop={e => {
              e.preventDefault();
              try {
                const item = JSON.parse(e.dataTransfer.getData('text/plain'));
                chooseDay(day);
                if (item.kind === 'event') {
                  const event = data.events.find(v => v.id === item.id);
                  if (event) {const start = istInput(event.starts_at), end = istInput(event.ends_at);
                    const delta = new Date(day + 'T00:00:00Z') - new Date(start.slice(0,10) + 'T00:00:00Z');
                    const shift = value => new Date(new Date(value + 'Z').getTime() + delta).toISOString().slice(0,16);
                    setForm({kind:'event', id:event.id, title:event.title, start:shift(start), end:shift(end)});}
                } else if (item.kind === 'task') {
                  const task = data.tasks.find(v => v.id === item.id);
                  if (task) setForm({kind:'task', taskId:String(task.id), start:day + 'T' + istInput(task.scheduled_at).slice(11)});
                }
              } catch {}
            }}>
            <span>{Number(day.slice(-2))}</span>{!loading && count > 0 && <i/>}
            {view === 'Week' && !loading && [...dayEvents, ...dayTasks].slice(0, 2).map((item, index) =>
              <small className="weekitem" key={index}>{item.title}</small>)}
          </button>;
        })}</div>}
      </section>
      <section className="calendarpanel daypanel">
        <div className="eyebrow">DAILY SCHEDULE</div>
        <h2>{displayDay(selected, {weekday:'long', day:'numeric', month:'short'})}</h2>
        <div className="calendarcontrols">
          <button className="primary" onClick={() => openEvent()}><Plus size={15}/> Add event</button>
          <button className="secondary" onClick={openSchedule}><ListTodo size={15}/> Schedule task</button>
        </div>
        {loading ? <p className="focusstate">Loading schedule…</p> : error && !form ? <div className="error" role="alert">{error}
          <button onClick={() => setRefresh(n => n + 1)}>Retry</button></div> :
          !selectedEvents.length && !selectedTasks.length && !form ? <p className="focusstate">Nothing scheduled for this day.</p> : null}
        {!loading && selectedEvents.map(event => <div className="scheduleitem" key={'event' + event.id} draggable onDragStart={e =>
          e.dataTransfer.setData('text/plain', JSON.stringify({kind:'event', id:event.id}))}>
          <div className="schedulemark"/><div className="grow"><b>{event.title}</b><small>{displayTime(event.starts_at)} – {displayTime(event.ends_at)} · Event</small></div>
          <button className="iconbutton" aria-label={'Edit ' + event.title} onClick={() => openEvent(event)}><Pencil size={14}/></button>
          <button className="iconbutton" aria-label={'Delete ' + event.title} onClick={() => setDeleting(event.id)}><Trash2 size={14}/></button>
          {deleting === event.id && <div className="inlineconfirm">Delete this event?
            <button className="secondary" disabled={busy} onClick={() => removeEvent(event.id)}>Confirm</button>
            <button className="secondary" onClick={() => setDeleting(null)}>Cancel</button></div>}
        </div>)}
        {!loading && selectedTasks.map(task => <div className="scheduleitem" key={'task' + task.id} draggable onDragStart={e =>
          e.dataTransfer.setData('text/plain', JSON.stringify({kind:'task', id:task.id}))}>
          <div className="staticon"><ListTodo size={15}/></div><div className="grow"><b>{task.title}</b>
            <small>{displayTime(task.scheduled_at)} · {task.minutes} min · Task</small></div>
          <button className="iconbutton" aria-label={'Unschedule ' + task.title} disabled={busy} onClick={() => unschedule(task.id)}><X size={15}/></button>
        </div>)}
        {!form && <div className="calartpanel"><CalendarArt/></div>}
        {form && <form className="moduleform" onSubmit={save}>
          <h3>{form.kind === 'task' ? 'Schedule a task' : form.id ? 'Edit event' : 'New event'}</h3>
          {form.kind === 'event' ? <label>Event title<input required maxLength={200} value={form.title}
            onChange={e => setForm({...form, title:e.target.value})}/></label> :
            <label>Saved task<select required value={form.taskId} onChange={e => setForm({...form, taskId:e.target.value})}>
              <option value="">Choose a task</option>
              {tasks.filter(t => ['pending','partly_done','in_progress'].includes(t.status)).map(t =>
                <option key={t.id} value={t.id}>{t.title}</option>)}
            </select></label>}
          <label>{form.kind === 'event' ? 'Start (IST)' : 'Scheduled time (IST)'}
            <input type="datetime-local" required value={form.start} onChange={e => {setConflict(null); setForm({...form, start:e.target.value});}}/></label>
          {form.kind === 'event' && <label>End (IST)<input type="datetime-local" required value={form.end}
            onChange={e => {setConflict(null); setForm({...form, end:e.target.value});}}/></label>}
          {form.kind === 'task' && !tasks.some(t => ['pending','partly_done','in_progress'].includes(t.status)) &&
            <p className="focusstate">No open tasks to schedule. Approve a plan in Command Center first.</p>}
          {form.kind === 'event' && !form.id && <>
            <label>Repeat<select value={form.recurrence || 'none'} onChange={e => setForm({...form, recurrence:e.target.value})}>
              <option value="none">Does not repeat</option><option value="daily">Daily</option><option value="weekly">Weekly</option>
            </select></label>
            {form.recurrence && form.recurrence !== 'none' && <label>Occurrences<input type="number" min="1" max="52" required
              value={form.occurrences || 1} onChange={e => setForm({...form, occurrences:e.target.value})}/></label>}
          </>}
          {error && <p className="error" role="alert">{error}</p>}
          {conflict && !conflict.confirmed && <div className="inlineconfirm" role="alert">
            This overlaps {conflict.items.map(i => i.title).join(', ')}.
            <button type="button" className="secondary" onClick={() => setConflict({confirmed:true})}>Allow overlap</button>
            <button type="button" className="secondary" onClick={() => setConflict(null)}>Choose another time</button></div>}
          <div className="calendarcontrols"><button className="primary" disabled={busy || (form.kind === 'task' && !form.taskId)}>Save</button>
            <button type="button" className="secondary" onClick={() => {setForm(null); setError('');}}>Cancel</button></div>
        </form>}
      </section>
    </div>
  </>;
}

export function HabitsPage({api, userId, target}) {
  const [habits, setHabits] = useState([]);
  const [today, setToday] = useState(istDay());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [form, setForm] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let live = true;
    setLoading(true);
    api('/habits?user_id=' + encodeURIComponent(userId))
      .then(result => {if (live) {setHabits(result.habits); setToday(result.today); setError('');}})
      .catch(err => {if (live) setError(err.message);})
      .finally(() => {if (live) setLoading(false);});
    return () => {live = false;};
  }, [api, userId, refresh]);
  useEffect(() => {
    let day = istDay();
    const timer = setInterval(() => {
      const next = istDay();
      if (next !== day) {day = next; setRefresh(n => n + 1);}
    }, 60000);
    return () => clearInterval(timer);
  }, []);
  async function perform(path, method, body) {
    if (busy) return false;
    setBusy(true);
    setError('');
    try {
      await api(path, {method, body});
      setRefresh(n => n + 1);
      return true;
    } catch (err) {setError(err.message); return false;}
    finally {setBusy(false);}
  }
  async function save(event) {
    event.preventDefault();
    if (!form?.title.trim()) return;
    if (await perform('/habits' + (form.id ? '/' + form.id : ''), form.id ? 'PUT' : 'POST', {title:form.title.trim()})) setForm(null);
  }
  const week = Array.from({length:7}, (_, i) => addDays(today, i - 6));
  const monthDays = Array.from({length:30}, (_, i) => addDays(today, i - 29));
  return <>
    <div className="eyebrow"><span className="dot"/> WORKSPACE</div>
    <div className="moduleheading"><div><h1>Habits</h1><p className="sub">Track daily habits and streaks from your check-ins.</p></div>
      <button className="primary" onClick={() => {setForm({title:''}); setDeleting(null);}}><Plus size={16}/> New habit</button></div>
    {error && <div className="error" role="alert">{error}<button onClick={() => setRefresh(n => n + 1)}>Retry</button></div>}
    {form && <form className="moduleform calendarpanel" onSubmit={save}>
      <h2>{form.id ? 'Edit habit' : 'New habit'}</h2>
      <label>Habit name<input required maxLength={200} value={form.title} onChange={e => setForm({...form, title:e.target.value})}/></label>
      <div className="calendarcontrols"><button className="primary" disabled={busy || !form.title.trim()}>Save habit</button>
        <button type="button" className="secondary" onClick={() => setForm(null)}>Cancel</button></div>
    </form>}
    {loading ? <div className="empty panel-empty">Loading habits…</div> : !habits.length ?
      <div className="calendarpanel habitsempty"><div className="staticon"><Flame size={19}/></div>
        <h2>No habits yet</h2><p>Create a habit to start recording daily check-ins.</p></div> :
      <section className="calendarpanel habittracker">
        <div className="habithead"><div className="staticon"><Flame size={19}/></div><h2>Habit Tracker</h2></div>
        <p className="habitcaption">Last 7 days · any habit checked in</p>
        <div className="habitweek trackerweek" aria-label="Daily activity">{week.map(day => {
          const checked = habits.some(habit => habit.checkin_dates.includes(day));
          return <div key={day}><small>{displayDay(day, {weekday:'short'})}</small>
            <span className={checked ? 'daychecked' : ''} title={day} aria-label={day + (checked ? ', checked in' : ', no check-ins')}>
              {checked ? <Check size={16}/> : Number(day.slice(-2))}
            </span></div>;
        })}</div>
        <div className="habitlist">{habits.map(habit => {
          const count = week.filter(day => habit.checkin_dates.includes(day)).length;
          return <section className={"habitcard " + (target?.kind === "habit" && target.id === habit.id ? "chosen" : "")} key={habit.id} id={"habit-" + habit.id}>
            <div className="habithead"><div className="staticon"><Flame size={19}/></div>
              <div className="grow"><h2>{habit.title}</h2><small>{habit.streak} day streak · Longest {habit.longest_streak} days · {habit.completion_percent}%</small></div>
              <button className="iconbutton" aria-label={'Edit ' + habit.title} onClick={() => {setForm({id:habit.id, title:habit.title}); setDeleting(null);}}><Pencil size={16}/></button>
              <button className="iconbutton" aria-label={'Delete ' + habit.title} onClick={() => {setDeleting(habit.id); setForm(null);}}><Trash2 size={16}/></button>
            </div>
            <div className="habitmeter"><div><span>Last 7 days</span><b>{count}/7 days</b></div>
              <div className="habittrack"><i style={{width: (count / 7 * 100) + '%'}}/></div>
            </div>
            <div className="habitheatmap" aria-label="Last 30 days">{monthDays.map(day =>
              <span key={day} className={habit.checkin_dates.includes(day) ? 'daychecked' : ''} title={day + (habit.checkin_dates.includes(day) ? ' checked' : ' no check-in')}/>)}</div>
            <button className={habit.checked_today ? 'secondary' : 'primary'} disabled={busy}
              onClick={() => perform('/habits/' + habit.id + '/check-in', 'PUT', {checked:!habit.checked_today})}>
              <Check size={16}/> {habit.checked_today ? 'Undo today’s check-in' : 'Check off today'}
            </button>
            {deleting === habit.id && <div className="inlineconfirm">Delete this habit and its check-ins?
              <button className="secondary" disabled={busy} onClick={async () => {
                if (await perform('/habits/' + habit.id + '?user_id=' + encodeURIComponent(userId), 'DELETE')) setDeleting(null);
              }}>Confirm deletion</button><button className="secondary" onClick={() => setDeleting(null)}>Cancel</button></div>}
          </section>;
        })}</div>
      </section>}
  </>;
}
