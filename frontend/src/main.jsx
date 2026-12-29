import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {
  LayoutDashboard, ListTodo, Timer, ChartNoAxesCombined, Brain, Sparkles,
  Search, FolderKanban, Plus, Send, Check, ArrowUpRight, ArrowRight, Flame, LayoutGrid, CalendarDays, FolderOpen, Settings, Menu, X, CircleCheck, Play, Pause, Square, Mic, Volume2
} from 'lucide-react';
import './style.css';
import './theme.css';
import {BrandMark, Illustration, Landscape} from './Illustrations.jsx';
import {CalendarPage, HabitsPage} from './CalendarHabits.jsx';
import {WorkspacePage, SettingsPage} from './WorkspacePages.jsx';
import {CommandPalette, OrganizationPage, TaskDialog, TaskDependencies} from './ProductPages.jsx';
import {ExecutionPage} from './ExecutionPages.jsx';
import {RoutinesPage, FocusExtras, BreakTimer} from './StudioPages.jsx';
import {ReviewPage} from './ReviewPage.jsx';
import {AutomationPage} from './AutomationPage.jsx';

const navigation = [
  ['Dashboard', LayoutGrid],
  ['Command Center', LayoutDashboard],
  ['My Tasks', ListTodo],
  ['Projects & Goals', FolderKanban],
  ['Rescheduler', CalendarDays],
  ['Notifications', Brain],
  ['Focus Studio', Timer],
  ['Calendar', CalendarDays],
  ['Habits', Flame],
  ['Routines', CalendarDays],
  ['My Workspace', FolderOpen],
  ['Insights', ChartNoAxesCombined],
  ['Reports', ChartNoAxesCombined],
  ['Automation Center', Sparkles],
  ['AI Memory', Brain],
  ['Settings', Settings],
];

const pageHashes = {
  'Landing': '#home', 'Dashboard': '#dashboard', 'Command Center': '#command', 'My Tasks': '#tasks', 'Focus Studio': '#focus',
  'Projects & Goals': '#organize', 'Rescheduler': '#reschedule', 'Notifications': '#notifications', 'Calendar': '#calendar', 'Habits': '#habits', 'Routines': '#routines', 'My Workspace': '#workspace', 'Insights': '#progress', 'Reports': '#reports', 'Automation Center': '#automation', 'AI Memory': '#memory', 'Settings': '#settings',
};
const defaultSettings = {startPage:'Landing', reduceMotion:false, accent:'violet', calendarView:'Month'};
function readSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem('action-os-display-settings') || '{}');
    return {startPage:['Landing','Dashboard','Command Center'].includes(saved.startPage) ? saved.startPage : 'Landing',
      reduceMotion:saved.reduceMotion === true,
      accent:['violet','teal','indigo'].includes(saved.accent) ? saved.accent : 'violet',
      calendarView:['Month','Week','Day','Agenda'].includes(saved.calendarView) ? saved.calendarView : 'Month'};
  } catch {return defaultSettings;}
}
function pageFromHash() {
  if (!window.location.hash) return readSettings().startPage;
  return Object.keys(pageHashes).find(page => pageHashes[page] === window.location.hash) || 'Landing';
}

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
const languageFor = text => /[\u0c00-\u0c7f]/u.test(text) ? 'te-IN' : 'en-IN';
const istTime = value => new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit',
}).format(new Date(value));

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
  const [page, setCurrentPage] = useState(pageFromHash);
  const [settings, setSettings] = useState(readSettings);
  const [menuOpen, setMenuOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [quickTask, setQuickTask] = useState(false);
  const [productTarget, setProductTarget] = useState(null);
  const [productIntent, setProductIntent] = useState(null);
  const [calendarCreate, setCalendarCreate] = useState(false);
  useEffect(() => {
    function shortcut(event) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault(); setPaletteOpen(true);
      }
    }
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle('reduce-motion', settings.reduceMotion);
    document.documentElement.dataset.accent = settings.accent;
    localStorage.setItem('action-os-display-settings', JSON.stringify(settings));
  }, [settings]);
  useEffect(() => {
    let live = true;
    async function deliverReminders() {
      if (!('Notification' in window) || Notification.permission !== 'granted' ||
          localStorage.getItem('action-os-browser-reminders') !== 'on') return;
      try {
        await api('/automations/run', {method:'POST', body:{}});
        const result = await api('/notifications?user_id=' + encodeURIComponent(userId));
        if (!live) return;
        const key = 'action-os-delivered-' + userId;
        const delivered = new Set(JSON.parse(localStorage.getItem(key) || '[]'));
        for (const item of result.notifications) {
          if (!item.read_at && !item.snoozed && !delivered.has(item.id)) {
            new Notification('ACTION OS', {body:item.title}); delivered.add(item.id);
          }
        }
        localStorage.setItem(key, JSON.stringify([...delivered].slice(-500)));
      } catch { /* The notification center remains available for retry. */ }
    }
    deliverReminders();
    const timer = setInterval(deliverReminders, 60000);
    return () => {live = false; clearInterval(timer);};
  }, []);
  const [tasks, setTasks] = useState([]);
  const [taskFilter, setTaskFilter] = useState('All');
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [chatHistory, setChatHistory] = useState([]);
  const [failedChat, setFailedChat] = useState(null);
  const [proposal, setProposal] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [focus, setFocus] = useState(null);
  const [focusBusy, setFocusBusy] = useState(false);
  const [tick, setTick] = useState(() => performance.now());
  const [rescheduling, setRescheduling] = useState(false);
  const [scheduledAt, setScheduledAt] = useState('');
  const [voiceLanguage, setVoiceLanguage] = useState('unknown');
  const [draftLanguage, setDraftLanguage] = useState(null);
  const [voiceState, setVoiceState] = useState('idle');
  const [transcriptReady, setTranscriptReady] = useState(false);
  const [playing, setPlaying] = useState(null);
  const [progress, setProgress] = useState(null);
  const [progressLoading, setProgressLoading] = useState(false);
  const [progressError, setProgressError] = useState('');
  const [progressRefresh, setProgressRefresh] = useState(0);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const recordingTimer = useRef(null);
  const audioRef = useRef(null);
  const playbackId = useRef(0);

  useEffect(() => () => {
    clearTimeout(recordingTimer.current);
    if (recorderRef.current) {
      recorderRef.current.onstop = null;
      if (recorderRef.current.state !== 'inactive') recorderRef.current.stop();
    }
    streamRef.current?.getTracks().forEach(track => track.stop());
    playbackId.current++;
    audioRef.current?.pause();
  }, []);

  async function recordVoice() {
    setError('');
    if (voiceState === 'recording') {
      recorderRef.current?.stop();
      return;
    }
    if (voiceState !== 'idle') return;
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('Recording is unavailable in this browser. You can type your goal instead.');
      return;
    }
    setVoiceState('starting');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({audio: true});
      streamRef.current = stream;
      const mimeType = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus']
        .find(type => MediaRecorder.isTypeSupported(type));
      const recorder = mimeType ? new MediaRecorder(stream, {mimeType}) : new MediaRecorder(stream);
      recorderRef.current = recorder;
      const chunks = [];
      const startedAt = performance.now();
      let failed = false;
      recorder.ondataavailable = event => {if (event.data.size) chunks.push(event.data);};
      recorder.onerror = () => {
        failed = true;
        setError('Recording failed. You can type your goal instead.');
        if (recorder.state !== 'inactive') recorder.stop();
      };
      recorder.onstop = async () => {
        clearTimeout(recordingTimer.current);
        stream.getTracks().forEach(track => track.stop());
        recorderRef.current = null;
        if (failed || !chunks.length) {
          setVoiceState('idle');
          if (!failed) setError('No audio was recorded. Please try again or type your goal.');
          return;
        }
        setVoiceState('transcribing');
        try {
          const type = recorder.mimeType || chunks[0].type;
          const extension = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : type.includes('wav') ? 'wav' : 'webm';
          const form = new FormData();
          form.append('file', new Blob(chunks, {type}), 'recording.' + extension);
          form.append('user_id', userId);
          form.append('language_code', voiceLanguage);
          form.append('recorded_seconds', String(Math.min(3600, (performance.now() - startedAt) / 1000)));
          const response = await fetch('/api/voice/transcribe', {method: 'POST', body: form});
          const result = await response.json();
          if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Transcription failed.');
          if (!result.transcript?.trim()) throw new Error('No speech was detected. Please try again or type your goal.');
          setInput(previous => previous ? previous + ' ' + result.transcript : result.transcript);
          setDraftLanguage(['en-IN', 'te-IN'].includes(result.language_code) ? result.language_code : null);
          setTranscriptReady(true);
        } catch (err) {
          setError(err.message || 'Transcription failed. You can type your goal instead.');
        } finally {
          setVoiceState('idle');
        }
      };
      recorder.start();
      setVoiceState('recording');
      recordingTimer.current = setTimeout(() => {
        if (recorder.state === 'recording') recorder.stop();
      }, 28000);
    } catch {
      streamRef.current?.getTracks().forEach(track => track.stop());
      setVoiceState('idle');
      setError('Microphone access was unavailable. You can type your goal instead.');
    }
  }

  async function playReply(index, message) {
    const generation = ++playbackId.current;
    audioRef.current?.pause();
    if (playing === index) {
      setPlaying(null);
      return;
    }
    setPlaying(index);
    setError('');
    try {
      const result = await api('/voice/synthesize', {method: 'POST', body: {
        text: message.text, language_code: message.language || languageFor(message.text),
      }});
      for (const encoded of result.audios) {
        if (generation !== playbackId.current) return;
        const audio = new Audio('data:audio/' + (result.format === 'mp3' ? 'mpeg' : 'wav') + ';base64,' + encoded);
        audioRef.current = audio;
        await new Promise((resolve, reject) => {
          audio.onended = resolve;
          audio.onpause = resolve;
          audio.onerror = reject;
          audio.play().catch(reject);
        });
      }
    } catch {
      if (generation === playbackId.current) setError('Playback failed. The reply is still available as text.');
    } finally {
      if (generation === playbackId.current) setPlaying(null);
    }
  }

  function setPage(next) {
    setMenuOpen(false);
    setProductTarget(null); setProductIntent(null); setCalendarCreate(false);
    window.scrollTo({top: 0, behavior: 'instant'});
    window.location.hash = pageHashes[next];
    setCurrentPage(next);
  }

  useEffect(() => {
    const onHashChange = () => setCurrentPage(pageFromHash());
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    if (!['Insights', 'Dashboard', 'Focus Studio'].includes(page)) return;
    let active = true;
    setProgressLoading(true);
    setProgressError('');
    async function loadProgress() {
      try {
        const result = await api('/progress?user_id=' + encodeURIComponent(userId));
        if (active) {
          setProgress(result);
          setProgressError('');
        }
      } catch (err) {
        if (active) setProgressError(err.message);
      } finally {
        if (active) setProgressLoading(false);
      }
    }
    loadProgress();
    const interval = setInterval(loadProgress, 10000);
    return () => {active = false; clearInterval(interval);};
  }, [page, progressRefresh]);

  function acceptFocus(session) {
    const receivedAt = performance.now();
    setFocus(session ? {session, receivedAt} : null);
    setTick(receivedAt);
  }

  async function refreshTasks() {
    const saved = await api('/tasks?user_id=' + encodeURIComponent(userId));
    setTasks(saved);
  }

  useEffect(() => {
    if (!['Dashboard', 'My Tasks', 'Projects & Goals', 'Focus Studio', 'Calendar'].includes(page)) return;
    let live = true;
    api('/tasks?user_id=' + encodeURIComponent(userId)).then(saved => {if (live) setTasks(saved);})
      .catch(err => {if (live) setError(err.message);});
    return () => {live = false;};
  }, [page]);

  useEffect(() => {
    let active = true;
    Promise.all([api('/health'), api('/tasks?user_id=' + encodeURIComponent(userId)),
      api('/focus?user_id=' + encodeURIComponent(userId))])
      .then(([, saved, current]) => {
        if (active) {
          setTasks(saved);
          acceptFocus(current.session);
          setConnected(true);
        }
      })
      .catch(() => {
        if (active) setError('Cannot reach the backend. Start the API server and refresh this page.');
      })
      .finally(() => {if (active) setLoading(false);});
    return () => {active = false;};
  }, []);

  const focusId = focus?.session.id;
  const focusState = focus?.session.state;
  useEffect(() => {
    if (focusState !== 'active') return;
    let active = true;
    const ticker = setInterval(() => setTick(performance.now()), 250);
    const poll = setInterval(async () => {
      try {
        const current = await api('/focus?user_id=' + encodeURIComponent(userId));
        if (!active) return;
        acceptFocus(current.session);
        if (current.session?.state !== 'active') {
          await refreshTasks();
        }
      } catch (err) {
        if (active) setError(err.message);
      }
    }, 3000);
    return () => {active = false; clearInterval(ticker); clearInterval(poll);};
  }, [focusId, focusState]);

  async function focusAction(action, taskId, minutes) {
    if (focusBusy) return;
    setFocusBusy(true);
    setError('');
    try {
      const path = action === 'start' ? '/focus/start' : '/focus/' + focusId + '/' + action;
      const result = await api(path, {method: 'POST', body: action === 'start' ? {task_id: taskId, planned_minutes:minutes} : {}});
      acceptFocus(result.session);
      setPage('Focus Studio');
      await refreshTasks();
    } catch (err) {
      setError(err.message);
      const current = await api('/focus?user_id=' + encodeURIComponent(userId)).catch(() => null);
      if (current) acceptFocus(current.session);
    } finally {
      setFocusBusy(false);
    }
  }

  async function checkIn(outcome) {
    if (focusBusy || !focusId) return;
    if (outcome === 'reschedule' && (!scheduledAt || !Number.isFinite(new Date(scheduledAt).getTime()))) {
      setError('Choose a date and time for the task.');
      return;
    }
    setFocusBusy(true);
    setError('');
    try {
      await api('/focus/' + focusId + '/check-in', {method: 'POST', body: {
        outcome, ...(outcome === 'reschedule' ? {scheduled_at: new Date(scheduledAt).toISOString()} : {}),
      }});
      acceptFocus(null);
      setRescheduling(false);
      setScheduledAt('');
      await refreshTasks();
      setPage('My Tasks');
    } catch (err) {
      setError(err.message);
    } finally {
      setFocusBusy(false);
    }
  }

  const remaining = focus ? Math.max(0, focus.session.remaining_seconds -
    (focusState === 'active' ? Math.floor((tick - focus.receivedAt) / 1000) : 0)) : 0;
  const timerText = String(Math.floor(remaining / 60)).padStart(2, '0') + ':' + String(remaining % 60).padStart(2, '0');

  async function send(event, retry = null) {
    event?.preventDefault();
    const message = (retry?.message ?? input).trim();
    if (!message || busy || voiceState !== 'idle') return;
    const language = retry ? retry.language : draftLanguage || (voiceLanguage !== 'unknown' ? voiceLanguage : null);
    setFailedChat(null);
    setInput('');
    setDraftLanguage(null);
    setTranscriptReady(false);
    setError('');
    setProposal(null);
    if (!retry) setMessages(previous => [...previous, {role: 'user', text: message}]);
    setBusy(true);
    try {
      const result = await api('/chat', {method: 'POST', body: {message, history: chatHistory, ...(language ? {response_language: language} : {})}});
      setConnected(true);
      setMessages(previous => [...previous, {role: 'agent', text: result.reply, language: languageFor(result.reply)}]);
      setChatHistory(previous => [...previous, {role: 'user', content: message},
        {role: 'assistant', content: result.reply}].slice(-12));
      setProposal(result.plan_id && result.plan ? {...result.plan, id: result.plan_id} : null);
    } catch (err) {
      setFailedChat({message, language});
      setError(err instanceof TypeError ? 'Could not reach the planning service. Please try again.' : err.message);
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

  function productNavigate(page, target = null) {
    setPage(page);
    setProductTarget(target);
    if (target?.kind === 'task') setTaskFilter('All');
  }
  function productAction(action) {
    if (action === 'Create task') {setQuickTask(true); return;}
    if (action === 'Add calendar event') {setPage('Calendar'); setCalendarCreate(true); return;}
    setPage('Projects & Goals');
    setProductIntent(action === 'Add goal' ? 'goals' : 'projects');
  }

  const completed = tasks.filter(task => task.status === 'completed').length;
  const open = tasks.filter(task => ['pending', 'in_progress', 'partly_done'].includes(task.status)).length;

  if (page === 'Landing') return <Landing onNavigate={setPage}/>;

  return <div className="shell">
    <aside>
      <button className="brand brandlink" onClick={() => setPage('Landing')} aria-label="Open landing page">
        <BrandMark id="sidebarBrand"/>
        <div>ACTION <strong>OS</strong><small>EXECUTION WORKSPACE</small></div>
      </button>
      <button className="mobilemenu secondary" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
        aria-expanded={menuOpen} onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X size={19}/> : <Menu size={19}/>} Menu</button>
      <div className="navlabel">WORKSPACE</div>
      <nav aria-label="Workspace" className={menuOpen ? 'menuopen' : ''}>
        {navigation.map(([name, Icon]) => <button key={name} title={name} aria-label={name}
          className={page === name ? 'selected' : ''} onClick={() => {setPage(name); setError('');}}>
          <Icon size={19}/>{name}
        </button>)}
      </nav>
      <div className="sidefoot"><div className="avatar">A</div><div>Personal workspace<small>Local workspace</small></div></div>
    </aside>
    {paletteOpen && <CommandPalette api={api} userId={userId} pages={navigation.map(([name]) => name)}
      onClose={() => setPaletteOpen(false)} onNavigate={productNavigate} onAction={productAction}/>}
    {quickTask && <TaskDialog api={api} onClose={() => setQuickTask(false)} onSaved={refreshTasks}/>}
    <main>
      <header>
        <div className="crumb">Workspace <span>/</span> <b>{page}</b></div>
        <button className="searchtrigger" onClick={() => setPaletteOpen(true)}><Search size={16}/> Search <kbd>⌘ / Ctrl K</kbd></button>
        <div className="date"><CalendarDays size={16}/>{new Date().toLocaleDateString(undefined, {month:'short', day:'numeric', year:'numeric'})}</div>
      </header>
      <section className="content">
        {error && <div className="error" role="alert">{error}
          {page === 'Command Center' && failedChat && <button className="secondary" disabled={busy}
            onClick={() => send(null, failedChat)}>Retry plan</button>}
          <button aria-label="Dismiss error" onClick={() => {setError(''); setFailedChat(null);}}>×</button></div>}
        {page === 'Dashboard' ? <Dashboard tasks={tasks} focus={focus} progress={progress}
          loading={loading || progressLoading} error={progressError}
          onStart={id => focusAction('start', id)} onRetry={() => setProgressRefresh(value => value + 1)}
          onNavigate={setPage} onAction={productAction}/> :
        page === 'Automation Center' ? <AutomationPage api={api} userId={userId}/> :
        page === 'Reports' ? <ReviewPage api={api} userId={userId}/> :
        page === 'Routines' ? <RoutinesPage api={api} userId={userId}/> :
        ['Rescheduler','Notifications'].includes(page) ? <ExecutionPage key={page} page={page}
          api={api} userId={userId} onNavigate={setPage} refreshTasks={refreshTasks}/> :
        page === 'Projects & Goals' ? <OrganizationPage key={productIntent || productTarget?.kind || 'default'}
          api={api} userId={userId} tasks={tasks} intent={productIntent} target={productTarget}/> :
        page === 'Calendar' ? <CalendarPage api={api} userId={userId} tasks={tasks} refreshTasks={refreshTasks}
          initialCreate={calendarCreate} target={productTarget} defaultView={settings.calendarView}/> :
        page === 'Habits' ? <HabitsPage api={api} userId={userId} target={productTarget}/> :
        page === 'My Workspace' ? <WorkspacePage api={api} userId={userId} target={productTarget}/> :
        page === 'Settings' ? <SettingsPage settings={settings} onSettings={setSettings} onMemory={() => setPage('AI Memory')}/> :
        page === 'Command Center' ? <>
          <div className="eyebrow"><span className="dot"/> YOUR AI WORKSPACE</div>
          <h1>Command Center</h1>
          <p className="sub">Turn your intentions into a clear path forward.</p>
          <div className="hero commandhero">
            <div className="heroicon"><Sparkles size={22}/></div>
            <div><div className="eyebrow light">ACTION OS AGENT</div>
              <h2>What would you like to get done?</h2>
              <p>Describe your goal. I’ll help you break it into actionable steps.</p>
            </div><Illustration kind="robot"/>
          </div>
          <div className="composer">
            <div className="cardhead"><b>Agent conversation</b><span className="online"><i/> {connected ? 'Ready' : 'Connecting'}</span></div>
            <div className="messages" aria-live="polite">
              {messages.length ? messages.map((message, index) => <div key={index} className={'bubble ' + message.role}>
                <span>{message.text}</span>
                {message.role === 'agent' && <button className="playreply" onClick={() => playReply(index, message)}
                  aria-label={playing === index ? 'Stop reply audio' : 'Play reply audio'}>
                  {playing === index ? <Square size={14}/> : <Volume2 size={15}/>}
                  {playing === index ? 'Stop' : 'Play'}
                </button>}
              </div>) : <>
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
              {transcriptReady && <div className="transcriptnote">Transcript ready. Edit it before sending.</div>}
              <textarea aria-label="Goal message" value={input} onChange={event => setInput(event.target.value)}
                placeholder="Describe a goal or ask ACTION OS to plan something…"
                onKeyDown={event => {if (event.key === 'Enter' && !event.shiftKey) send(event);}}/>
              <div className="inputbottom voicecontrols">
                <label>Speech language
                  <select value={voiceLanguage} disabled={voiceState !== 'idle'} onChange={event => setVoiceLanguage(event.target.value)}>
                    <option value="unknown">Auto detect</option>
                    <option value="en-IN">English</option>
                    <option value="te-IN">తెలుగు</option>
                  </select>
                </label>
                <button type="button" className="secondary" disabled={busy || ['starting', 'transcribing'].includes(voiceState)}
                  onClick={recordVoice}>
                  {voiceState === 'recording' ? <Square size={15}/> : <Mic size={15}/>}
                  {voiceState === 'recording' ? 'Stop recording' : voiceState === 'transcribing' ? 'Transcribing…' :
                    voiceState === 'starting' ? 'Opening microphone…' : 'Record'}
                </button>
                <button className="primary" disabled={busy || !input.trim() || voiceState !== 'idle'}><Send size={15}/> {busy ? 'Working…' : 'Send request'}</button>
              </div>
              {voiceState === 'recording' && <div className="recordingnote" role="status">Recording… Stops automatically after 28 seconds.</div>}
            </form>
          </div>
          <div className="sectiontitle"><div><div className="eyebrow">WORK OVERVIEW</div><h2>Your workspace</h2></div></div>
          {loading ? <div className="empty panel-empty">Loading workspace…</div> : tasks.length === 0 ?
            <div className="empty panel-empty">No saved tasks yet. Approve a plan to get started.</div> : <div className="stats">
            <Stat icon={ListTodo} value={open} label="Open tasks"/>
            <Stat icon={CircleCheck} value={completed} label="Completed"/>
            <Stat icon={ChartNoAxesCombined} value={tasks.length} label="Saved tasks"/>
          </div>}
        </> : <>
          <div className="eyebrow"><span className="dot"/> WORKSPACE</div>
          <h1>{page}</h1>
          {page === 'My Tasks' ? <>
            <p className="sub">Your saved tasks from approved plans.</p>
            <div className="taskfilters" role="group" aria-label="Filter tasks">
              {['All', 'Open', 'Awaiting', 'Completed'].map(filter => <button key={filter}
                className={taskFilter === filter ? 'active' : ''} aria-pressed={taskFilter === filter}
                onClick={() => setTaskFilter(filter)}>{filter}</button>)}
            </div>
            <div className="taskslayout">
            <div className="tasklist">
              {loading ? <div className="empty">Loading tasks…</div> : tasks.filter(task =>
                taskFilter === 'All' || (taskFilter === 'Open' && ['pending', 'in_progress', 'partly_done'].includes(task.status)) ||
                (taskFilter === 'Awaiting' && task.status === 'awaiting_confirmation') ||
                (taskFilter === 'Completed' && task.status === 'completed')).length ? tasks.filter(task =>
                taskFilter === 'All' || (taskFilter === 'Open' && ['pending', 'in_progress', 'partly_done'].includes(task.status)) ||
                (taskFilter === 'Awaiting' && task.status === 'awaiting_confirmation') ||
                (taskFilter === 'Completed' && task.status === 'completed')).map(task =>
                <div className={'task ' + (productTarget?.kind === 'task' && productTarget.id === task.id ? 'chosen' : '')} key={task.id} id={'task-' + task.id}>
                  <div className="staticon"><ListTodo size={17}/></div>
                  <div className="grow"><b>{task.title}</b><small>{task.minutes} min · {task.status}</small><TaskDependencies api={api} userId={userId} task={task} tasks={tasks}/></div>
                  <span className="badge">{task.priority}</span>
                  {task.scheduled_at && <small>Scheduled {new Date(task.scheduled_at).toLocaleString()}</small>}
                  <button className="secondary" disabled={focusBusy || !!focus || !['pending', 'partly_done'].includes(task.status)}
                    onClick={() => focusAction('start', task.id)}><Play size={15}/> Start</button>
                </div>) : <div className="empty taskempty"><ListTodo size={23}/>
                  <b>{tasks.length ? 'No matching tasks' : 'No saved tasks yet'}</b>
                  <span>{tasks.length ? 'Choose another filter to see your tasks.' : 'Create and approve a plan in Command Center.'}</span>
                </div>}
            </div>
            <div className="taskart"><Illustration kind="clipboard"/></div>
            </div>
            {focus && <button className="secondary backbutton" onClick={() => setPage('Focus Studio')}>View focus session</button>}
            <button className="primary backbutton" onClick={() => setPage('Command Center')}><Sparkles size={16}/> Open Command Center</button>
          </> : page === 'Focus Studio' ? <>
            <p className="sub">Focus on one task and check in when your session ends.</p>
            <div className="focuslayout">
            <div className="focuscard">
              <div className="eyebrow">FOCUS SESSION</div>
              {focus ? <>
                <div className="timerdial" style={{'--progress': (focus.session.planned_minutes ? Math.min(100, remaining / (focus.session.planned_minutes * 60) * 100) : 100) + '%'}}><div className="timer" aria-label="Time remaining">{timerText}</div></div>
                <h2>{focus.session.task_title}</h2>
                <p className="focusstate">{focusState.replaceAll('_', ' ')}</p>
                {focusState === 'active' && <button className="primary" disabled={focusBusy} onClick={() => focusAction('pause')}><Pause size={16}/> Pause</button>}
                {focusState === 'paused' && <button className="primary" disabled={focusBusy} onClick={() => focusAction('resume')}><Play size={16}/> Resume</button>}
                {['active', 'paused'].includes(focusState) && <button className="secondary" disabled={focusBusy} onClick={() => focusAction('end')}><Square size={16}/> End session</button>}
                {focusState === 'awaiting_confirmation' && <div className="checkin">
                  <h2>Did you complete the task?</h2>
                  <div className="focusactions">
                    <button className="primary" disabled={focusBusy} onClick={() => checkIn('completed')}><Check size={16}/> Completed</button>
                    <button className="secondary" disabled={focusBusy} onClick={() => checkIn('partly_done')}>Partly done</button>
                    <button className="secondary" disabled={focusBusy} onClick={() => setRescheduling(!rescheduling)}>Reschedule</button>
                  </div>
                  {rescheduling && <form className="reschedule" onSubmit={event => {event.preventDefault(); checkIn('reschedule');}}>
                    <label>New date and time <input type="datetime-local" required value={scheduledAt} onChange={event => setScheduledAt(event.target.value)}/></label>
                    <button className="primary" disabled={focusBusy}>Save schedule</button>
                  </form>}
                </div>}
              </> : <>
                <div className="staticon focus-empty-icon"><Timer size={24}/></div>
                <p className="focusstate">Choose a saved task to start a focus session.</p>
                <button className="primary" onClick={() => setPage('My Tasks')}><ListTodo size={16}/> Open My Tasks</button>
              </>}
            </div>
            <div className="focusart"><Illustration kind="focus"/>
              <div className="focusdetails"><div className="eyebrow">SESSION OVERVIEW</div>
                <h2>Focus activity</h2>
                {progress && !progressError ? <><p><b>{progress.total_focus_minutes} min</b> total focus time</p>
                  <p><b>{progress.today.sessions.length}</b> sessions started today in IST</p></> :
                  <p>{progressError ? 'Focus activity unavailable.' : 'Loading activity…'}</p>}
              </div>
            </div>
            </div>
            <BreakTimer/>
            <FocusExtras api={api} userId={userId} session={focus?.session} tasks={tasks}
              onStart={(id, minutes) => focusAction('start', id, minutes)} onCancel={async () => {
                const current = await api('/focus?user_id=' + encodeURIComponent(userId));
                acceptFocus(current.session); await refreshTasks();
              }}/>
          </> : page === 'Insights' ? <>
            <p className="sub">Your task and focus activity from saved workspace data.</p>
            {progressLoading ? <div className="focuscard">Loading progress…</div> :
              progressError ? <div className="focuscard" role="alert">
                <p>Could not load progress. {progressError}</p>
                <button className="secondary" onClick={() => setProgressRefresh(value => value + 1)}>Retry</button>
              </div> : !progress?.has_data ? <div className="focuscard coming">
                <div className="staticon"><ChartNoAxesCombined size={18}/></div>
                <h2>No progress yet</h2>
                <p>Approve a plan and run a focus session to see your activity here.</p>
                <button className="primary backbutton" onClick={() => setPage('Command Center')}>Open Command Center</button>
              </div> : <>
                <div className="stats progressstats">
                  <Stat icon={CircleCheck} value={progress.completed_tasks} label="Tasks completed"/>
                  <Stat icon={ListTodo} value={progress.open_tasks} label="Open tasks"/>
                  <Stat icon={Timer} value={progress.awaiting_confirmation_tasks} label="Awaiting confirmation"/>
                  <Stat icon={ChartNoAxesCombined} value={progress.total_focus_minutes} label="Total focus minutes"/>
                </div>
                <WeeklyInsights week={progress.week || []}/>
                <div className="sectiontitle"><div><div className="eyebrow">ASIA/KOLKATA</div>
                  <h2>Today's sessions</h2><p className="sub">{progress.today.date} · IST</p>
                </div></div>
                <div className="tasklist">
                  {progress.today.sessions.length ? progress.today.sessions.map(session =>
                    <div className="task" key={session.id}>
                      <div className="staticon"><Timer size={17}/></div>
                      <div className="grow"><b>{session.task_title}</b>
                        <small>{istTime(session.started_at)} IST · {Math.round(session.elapsed_seconds / 60 * 100) / 100} min</small>
                      </div>
                      <span className="badge">{session.state.replaceAll('_', ' ')}</span>
                    </div>) : <div className="empty">No focus sessions started today in IST.</div>}
                </div>
              </>}
          </> : page === 'AI Memory' ? <MemorySettings/> : null}
        </>}
      </section>
    </main>
  </div>;
}

function Landing({onNavigate}) {
  return <div className="landing">
    <div className="landingtop">
      <button className="brand brandlink" onClick={() => window.scrollTo({top: 0, behavior: readSettings().reduceMotion ? 'instant' : 'smooth'})} aria-label="ACTION OS home">
        <BrandMark id="landingBrand"/><div>ACTION <strong>OS</strong></div>
      </button>
      <nav className="landingnav" aria-label="Landing navigation">
        <a href="#landing-features" onClick={event => {event.preventDefault(); document.getElementById('landing-features')?.scrollIntoView({behavior:readSettings().reduceMotion ? 'instant' : 'smooth'});}}>Features</a>
        <a href="#landing-about" onClick={event => {event.preventDefault(); document.getElementById('landing-about')?.scrollIntoView({behavior:readSettings().reduceMotion ? 'instant' : 'smooth'});}}>About</a>
      </nav>
      <button className="primary" onClick={() => onNavigate('Dashboard')}>Open workspace <ArrowRight size={16}/></button>
    </div>
    <section className="landinghero">
      <Landscape/>
      <div className="landingcopy">
        <div className="eyebrow"><span className="dot"/> PERSONAL EXECUTION WORKSPACE</div>
        <h1>ACTION <span>OS</span></h1>
        <h2>From Intention to Execution.</h2>
        <p>Your AI execution assistant that plans, tracks and helps you turn everyday goals into focused action.</p>
        <div className="landingactions">
          <button className="primary" onClick={() => onNavigate('Dashboard')}>Get started <ArrowRight size={17}/></button>
          <button className="secondary" onClick={() => onNavigate('Command Center')}><Sparkles size={16}/> Open Command Center</button>
        </div>
      </div>
      <div className="landingart"><Illustration kind="robot"/></div>
    </section>
    <section id="landing-features" className="landingfeatures">
      <div className="eyebrow">EXPLORE THE WORKSPACE</div><h2>Plan. Execute. Achieve.</h2>
      <div className="featuregrid">
        {[[Sparkles, 'Command Center', 'Turn a goal into a plan for review.'],
          [ListTodo, 'My Tasks', 'View tasks from approved plans.'],
          [Timer, 'Focus Studio', 'Work through a task and check in.']].map(([Icon, name, description]) =>
          <button className="featurecard" key={name} onClick={() => onNavigate(name)}>
            <span className="staticon"><Icon size={19}/></span><b>{name}</b><span>{description}</span><ArrowUpRight size={16}/>
          </button>)}
      </div>
    </section>
    <section id="landing-about" className="landingabout"><h2>About ACTION OS</h2>
      <p>Review AI-generated plans before saving tasks. Use Focus Studio to track time and record your check-in.</p>
    </section>
  </div>;
}

function Dashboard({tasks, focus, progress, loading, error, onRetry, onNavigate, onStart, onAction}) {
  const [overview, setOverview] = useState(null);
  const [overviewError, setOverviewError] = useState('');
  const [overviewRefresh, setOverviewRefresh] = useState(0);
  const [brief, setBrief] = useState(null);
  const [briefBusy, setBriefBusy] = useState(false);
  const [briefError, setBriefError] = useState('');
  useEffect(() => {
    let live = true;
    api('/overview?user_id=' + encodeURIComponent(userId))
      .then(data => {if (live) {setOverview(data); setOverviewError('');}})
      .catch(err => {if (live) setOverviewError(err.message);});
    return () => {live = false;};
  }, [overviewRefresh, tasks]);
  const next = tasks.find(task => ['pending', 'partly_done'].includes(task.status));
  const total = progress ? progress.completed_tasks + progress.open_tasks + progress.awaiting_confirmation_tasks : 0;
  const completion = total ? Math.round(progress.completed_tasks / total * 100) : 0;
  return <>
    <div className="eyebrow"><span className="dot"/> YOUR WORKSPACE</div>
    <div className="dashboardheading"><div><h1>Dashboard</h1><p className="sub">Your tasks and focus activity at a glance.</p></div>
      {!loading && progress && !error && <div className="completionwidget">
        <div className="completionring" style={{'--completion': completion + '%'}}><span>{completion}%</span></div>
        <div><b>Task progress</b><small>{total ? progress.completed_tasks + ' of ' + total + ' tasks completed' : 'No tasks yet'}</small></div>
      </div>}
    </div>
    {error && <div className="error" role="alert">Could not load Insights. {error} <button onClick={onRetry}>Retry</button></div>}
    <div className="quickactions" aria-label="Quick actions">
      {['Create task','Create project','Add goal','Add calendar event'].map(action =>
        <button className="secondary" key={action} onClick={() => onAction(action)}><Plus size={15}/>{action}</button>)}
      <button className="secondary" onClick={() => onNavigate('Command Center')}><Sparkles size={15}/> Open Command Center</button>
      <button className="secondary" onClick={() => onNavigate('My Tasks')}><Timer size={15}/> Start focus</button>
    </div>
    {overviewError ? <div className="error" role="alert">{overviewError}
      <button onClick={() => setOverviewRefresh(n => n + 1)}>Retry</button></div> : !overview ?
      <p className="empty">Loading daily briefing…</p> : <section className="dashboardcard briefing">
        <div className="cardhead"><h2>Daily briefing</h2><span className="badge">{overview.date} · IST</span></div>
        <p>{overview.completed_today} completed today · {overview.pending} open · {overview.overdue} overdue</p>
        <p>{overview.habits_checked} of {overview.habit_count} habits checked today · Longest current streak {overview.habit_streak} days</p>
        <button className="secondary" disabled={briefBusy} onClick={async () => {
          setBriefBusy(true); setBriefError('');
          try {setBrief(await api('/overview/briefing', {method:'POST', body:{}}));}
          catch (err) {setBriefError(err.message);} finally {setBriefBusy(false);}
        }}>{briefBusy ? 'Preparing briefing…' : 'Generate AI briefing'}</button>
        {briefError && <p className="error" role="alert">{briefError}</p>}
        {brief && <div role="status"><p>{brief.summary}</p><p>{brief.next_action}</p></div>}
        <b>Suggested next action</b>
        <p>{overview.priorities[0] ? 'Work on ' + overview.priorities[0].title : 'Create a task or ask Command Center for a plan.'}</p>
        {overview.priorities.map(task => <div className="dashrow" key={task.id}>
          <span>{task.title}</span><small>{task.priority} · {task.due_date || 'No due date'}</small></div>)}
        <p className="memoryhint">Goal progress {overview.goals.length ? overview.goals.map(g => g.title + ' ' + g.progress + '%').join(' · ') : 'No goals yet'}</p>
      </section>}
    <div className="dashboardgrid">
      <div className="dashboardcard dashboardcommand"><div className="staticon"><Sparkles size={19}/></div>
        <h2>AI Command Center</h2><p>Describe your goal and review a plan before saving.</p>
        <button className="secondary" onClick={() => onNavigate('Command Center')}>Open conversation <ArrowRight size={15}/></button>
      </div>
      <div className="dashboardcard"><div className="cardhead"><h2>Today's schedule</h2><span className="badge">IST</span></div>
        {!overview ? <p>{overviewError ? 'Schedule unavailable.' : 'Loading schedule…'}</p> :
          overview.schedule.length ? overview.schedule.map((item, index) => <div className="dashrow" key={index}>
            <span className="schedulemark"/><span className="grow">{item.title}</span>
            <small>{istTime(item.at)} · {item.minutes} min {item.priority ? '· ' + item.priority : ''}</small>
          </div>) : <p>No tasks or events scheduled for today.</p>}
        <button className="textbutton" onClick={() => onNavigate('My Tasks')}>View tasks <ArrowRight size={14}/></button>
      </div>
    </div>
    <div className="sectiontitle"><div><div className="eyebrow">RECORDED ACTIVITY</div><h2>Workspace overview</h2></div></div>
    {loading ? <div className="empty panel-empty">Loading activity…</div> : progress && !error ?
      <div className="stats progressstats">
        <Stat icon={CircleCheck} value={progress.completed_tasks} label="Tasks completed"/>
        <Stat icon={ListTodo} value={progress.open_tasks} label="Open tasks"/>
        <Stat icon={Timer} value={progress.awaiting_confirmation_tasks} label="Awaiting confirmation"/>
        <Stat icon={ChartNoAxesCombined} value={progress.total_focus_minutes} label="Focus minutes"/>
      </div> : null}
    <button className="textbutton" onClick={() => onNavigate('Insights')}>View Insights <ArrowRight size={14}/></button>
    <div className="dashboardgrid dashboardsecondary">
      <div className="dashboardcard"><div className="staticon"><ListTodo size={19}/></div><h2>Next task</h2>
        {loading ? <p>Loading…</p> : next ? <><p className="nexttitle">{next.title} · {next.minutes} min</p>
          <button className="primary" disabled={!!focus} onClick={() => onStart(next.id)}><Play size={15}/> Start focus</button></> :
          <><p>No open tasks yet.</p><button className="textbutton" onClick={() => onNavigate('My Tasks')}>Open My Tasks <ArrowRight size={14}/></button></>}
      </div>
      <div className="dashboardcard"><div className="staticon"><Timer size={19}/></div><h2>Focus Studio</h2>
        <p>{focus ? focus.session.task_title : 'No active focus session.'}</p>
        <button className="textbutton" onClick={() => onNavigate('Focus Studio')}>Open Focus Studio <ArrowRight size={14}/></button>
      </div>
    </div>
  </>;
}

const emptyPreferences = {preferred_language: '', focus_minutes: '', daily_available_minutes: ''};

function MemorySettings() {
  const [saved, setSaved] = useState(null);
  const [draft, setDraft] = useState(emptyPreferences);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [reload, setReload] = useState(0);

  function applyValues(values) {
    const next = {
      preferred_language: values.preferred_language ?? '',
      focus_minutes: values.focus_minutes ?? '',
      daily_available_minutes: values.daily_available_minutes ?? '',
    };
    setSaved(next);
    setDraft(next);
  }

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    api('/memory?user_id=' + encodeURIComponent(userId))
      .then(values => {if (active) applyValues(values);})
      .catch(err => {if (active) setError(err.message);})
      .finally(() => {if (active) setLoading(false);});
    return () => {active = false;};
  }, [reload]);

  const hasSaved = saved && Object.values(saved).some(value => value !== '');
  const dirty = saved && Object.keys(draft).some(key => String(draft[key]) !== String(saved[key]));
  function change(key, value) {
    setDraft(previous => ({...previous, [key]: value}));
    setNotice('');
    setError('');
    setConfirmDelete(false);
  }

  async function save(event) {
    event.preventDefault();
    if (busy || !dirty) return;
    const number = value => value === '' ? null : Number(value);
    const values = {
      preferred_language: draft.preferred_language || null,
      focus_minutes: number(draft.focus_minutes),
      daily_available_minutes: number(draft.daily_available_minutes),
    };
    if (Object.values(values).every(value => value === null)) {
      setError('Use Delete memory to remove all saved preferences.');
      return;
    }
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api('/memory', {method: 'PUT', body: {...values, confirmed: true}});
      applyValues(result);
      setNotice('Preferences saved.');
      setConfirmDelete(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      await api('/memory?user_id=' + encodeURIComponent(userId), {method: 'DELETE'});
      applyValues(emptyPreferences);
      setConfirmDelete(false);
      setNotice('Saved preferences deleted.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return <>
    <p className="sub">Choose which preferences ACTION OS may use when planning.</p>
    <div className="memorylayout">
    <div className="focuscard memorycard">
      <div className="cardhead"><h2>Planning preferences</h2><div className="staticon"><Brain size={18}/></div></div>
      {loading ? <p className="empty">Loading preferences…</p> :
        !saved ? <button className="secondary" onClick={() => setReload(value => value + 1)}>Retry</button> : <>
        {!hasSaved && <p className="focusstate">No preferences saved yet. Set any fields you want to remember.</p>}
        <form className="memoryform" onSubmit={save}>
          <label>Preferred language
            <select value={draft.preferred_language} onChange={event => change('preferred_language', event.target.value)}>
              <option value="">No preference</option>
              <option value="en-IN">English</option>
              <option value="te-IN">Telugu</option>
            </select>
          </label>
          <label>Focus duration (minutes)
            <input type="number" min="1" max="180" step="1" value={draft.focus_minutes}
              placeholder="No preference" onChange={event => change('focus_minutes', event.target.value)}/>
          </label>
          <label>Daily availability (minutes)
            <input type="number" min="1" max="1440" step="1" value={draft.daily_available_minutes}
              placeholder="No preference" onChange={event => change('daily_available_minutes', event.target.value)}/>
          </label>
          <p className="memoryhint">These defaults apply to new plans. A time budget or language you specify in chat takes priority.</p>
          <div className="focusactions">
            <button className="primary" disabled={busy || !dirty}><Check size={16}/> Confirm and save</button>
            <button type="button" className="secondary" disabled={busy || !dirty}
              onClick={() => {setDraft(saved); setError(''); setNotice(''); setConfirmDelete(false);}}>Discard edits</button>
            {hasSaved && <button type="button" className="secondary" disabled={busy}
              onClick={() => setConfirmDelete(true)}>Delete memory</button>}
          </div>
        </form>
        {confirmDelete && <div className="checkin">
          <p>Delete all saved preferences for this workspace?</p>
          <div className="focusactions">
            <button className="primary" disabled={busy} onClick={remove}>Confirm deletion</button>
            <button className="secondary" disabled={busy} onClick={() => setConfirmDelete(false)}>Cancel</button>
          </div>
        </div>}
      </>}
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="memoryhint" role="status">{notice}</p>}
    </div>
    <div className="calendarpanel memoryartpanel"><div className="memoryart" aria-hidden="true"><Brain size={98} strokeWidth={1.2}/></div>
      <h2>Your planning defaults</h2><p>Only preferences you confirm are saved and used in new plans.</p>
    </div>
    </div>
  </>;
}

function WeeklyInsights({week}) {
  const maximum = Math.max(0, ...week.map(day => day.focus_minutes));
  const totalSessions = week.reduce((sum, day) => sum + day.sessions, 0);
  const totalCreated = week.reduce((sum, day) => sum + day.tasks_created, 0);
  return <section className="calendarpanel weeklyinsights">
    <div className="cardhead"><div><div className="eyebrow">LAST 7 DAYS · IST</div><h2>Focus activity</h2></div>
      <span className="badge">{totalSessions} sessions</span></div>
    {maximum === 0 ? <p className="focusstate">No focus minutes recorded in the last 7 days.</p> :
      <div className="linechart" role="img" aria-label={'Focus minutes by session start date: ' +
        week.map(day => day.date + ', ' + day.focus_minutes + ' minutes').join('; ')}>
        <svg viewBox="0 0 700 150" preserveAspectRatio="none" aria-hidden="true">
          <defs><linearGradient id="focusArea" x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="#a580ff" stopOpacity=".55"/><stop offset="1" stopColor="#7655df" stopOpacity=".03"/>
          </linearGradient></defs>
          {[20,75,130].map(y => <path key={y} d={'M 0 ' + y + ' H 700'} stroke="#393b56" strokeDasharray="4 5"/>)}
          <polygon points={'0,140 ' + week.map((day, i) => (i * 700 / (week.length - 1)) + ',' +
            (130 - day.focus_minutes / maximum * 110)).join(' ') + ' 700,140'} fill="url(#focusArea)"/>
          <polyline points={week.map((day, i) => (i * 700 / (week.length - 1)) + ',' +
            (130 - day.focus_minutes / maximum * 110)).join(' ')} fill="none" stroke="#b99aff" strokeWidth="3" vectorEffect="non-scaling-stroke"/>
          {week.map((day, i) => <circle key={day.date} cx={i * 700 / (week.length - 1)}
            cy={130 - day.focus_minutes / maximum * 110} r="4" fill="#c4b2ff"/>)}
        </svg>
        <div className="chartlabels">{week.map(day => <span key={day.date}>
          <b>{day.focus_minutes}m</b><small>{new Intl.DateTimeFormat('en-IN', {weekday:'short', timeZone:'UTC'}).format(new Date(day.date + 'T12:00:00Z'))}</small>
        </span>)}</div>
      </div>}
    <p className="memoryhint">{totalCreated} tasks created in this period. Focus time is grouped by session start date.</p>
  </section>;
}

function Stat({icon: Icon, value, label}) {
  return <div className="stat"><div className="staticon"><Icon size={18}/></div><strong>{value}</strong><small>{label}</small></div>;
}

createRoot(document.getElementById('root')).render(<App/>);
