import React, {useEffect, useState} from 'react';
import {BarChart3, Check, FileText, Folder, FolderOpen, Pencil, Pin, Plus, Search, Trash2, SlidersHorizontal} from 'lucide-react';

const blankNote = {title:'', content:'', folder_id:null, pinned:false};

export function WorkspacePage({api, userId}) {
  const [data, setData] = useState({folders:[], notes:[]});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [folder, setFolder] = useState('all');
  const [search, setSearch] = useState('');
  const [draft, setDraft] = useState(null);
  const [original, setOriginal] = useState(null);
  const [folderForm, setFolderForm] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    api('/workspace?user_id=' + encodeURIComponent(userId))
      .then(result => {if (live) {setData(result); setError('');}})
      .catch(err => {if (live) setError(err.message);})
      .finally(() => {if (live) setLoading(false);});
    return () => {live = false;};
  }, [api, userId, refresh]);

  const dirty = draft && JSON.stringify(draft) !== JSON.stringify(original);
  function editNote(note) {
    const values = note ? {id:note.id, title:note.title, content:note.content, folder_id:note.folder_id, pinned:note.pinned} :
      {...blankNote, folder_id:typeof folder === 'number' ? folder : null};
    setDraft(values); setOriginal(values); setDeleting(null); setNotice('');
  }
  function chooseNote(note) {
    if (dirty) {setPending({note}); return;}
    editNote(note);
  }
  async function mutate(path, method, body) {
    if (busy) return null;
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await api(path, {method, body});
      setRefresh(n => n + 1);
      return result;
    } catch (err) {setError(err.message); return null;}
    finally {setBusy(false);}
  }
  async function saveNote(event) {
    event.preventDefault();
    if (!draft?.title.trim()) return;
    const result = await mutate('/workspace/notes' + (draft.id ? '/' + draft.id : ''), draft.id ? 'PUT' : 'POST',
      {title:draft.title.trim(), content:draft.content, folder_id:draft.folder_id, pinned:draft.pinned});
    if (result) {editNote(result); setNotice('Note saved.');}
  }
  async function saveFolder(event) {
    event.preventDefault();
    if (!folderForm?.title.trim()) return;
    const result = await mutate('/workspace/folders' + (folderForm.id ? '/' + folderForm.id : ''),
      folderForm.id ? 'PUT' : 'POST', {title:folderForm.title.trim()});
    if (result) {setFolderForm(null); setNotice('Folder saved.');}
  }
  async function remove() {
    if (!deleting) return;
    const {kind, id} = deleting;
    const result = await mutate('/workspace/' + kind + '/' + id + '?user_id=' + encodeURIComponent(userId), 'DELETE');
    if (!result) return;
    if (kind === 'notes' && draft?.id === id) {setDraft(null); setOriginal(null);}
    if (kind === 'folders') {
      if (folder === id) setFolder('all');
      if (draft?.folder_id === id) {
        setDraft({...draft, folder_id:null});
        setOriginal(previous => previous ? {...previous, folder_id:null} : previous);
      }
    }
    setDeleting(null); setNotice(kind === 'notes' ? 'Note deleted.' : 'Folder deleted. Notes were kept in Unfiled.');
  }
  async function togglePin(note) {
    const result = await mutate('/workspace/notes/' + note.id, 'PUT', {
      title:note.title, content:note.content, folder_id:note.folder_id, pinned:!note.pinned,
    });
    if (result) {
      if (draft?.id === note.id && !dirty) editNote(result);
      setNotice(result.pinned ? 'Note pinned.' : 'Note unpinned.');
    }
  }
  const filtered = data.notes.filter(note =>
    (folder === 'all' || (folder === 'unfiled' ? note.folder_id === null : note.folder_id === folder)) &&
    (note.title + ' ' + note.content).toLocaleLowerCase().includes(search.toLocaleLowerCase()));
  return <>
    <div className="eyebrow"><span className="dot"/> WORKSPACE</div>
    <div className="moduleheading"><div><h1>My Workspace</h1><p className="sub">Organize your notes and folders.</p></div>
      <button className="primary" onClick={() => chooseNote(null)}><Plus size={16}/> New note</button></div>
    {error && <div className="error" role="alert">{error}<button onClick={() => setRefresh(n => n + 1)}>Retry</button></div>}
    {notice && <p className="memoryhint" role="status">{notice}</p>}
    {pending && <div className="calendarpanel inlineconfirm">Discard unsaved note edits?
      <button className="secondary" onClick={() => {
        if (pending.note === undefined) {setDraft(null); setOriginal(null);} else editNote(pending.note);
        setPending(null);
      }}>Discard and continue</button>
      <button className="secondary" onClick={() => setPending(null)}>Keep editing</button></div>}
    {deleting && <div className="calendarpanel inlineconfirm">
      {deleting.kind === 'folders' ? 'Delete this folder? Its notes will move to Unfiled.' : 'Delete this note permanently?'}
      <button className="secondary" disabled={busy} onClick={remove}>Confirm deletion</button>
      <button className="secondary" onClick={() => setDeleting(null)}>Cancel</button>
    </div>}
    {folderForm && <form className="calendarpanel moduleform" onSubmit={saveFolder}>
      <h3>{folderForm.id ? 'Rename folder' : 'New folder'}</h3>
      <label>Folder name<input required maxLength={100} value={folderForm.title}
        onChange={e => setFolderForm({...folderForm, title:e.target.value})}/></label>
      <div className="calendarcontrols"><button className="primary" disabled={busy || !folderForm.title.trim()}>Save folder</button>
        <button type="button" className="secondary" onClick={() => setFolderForm(null)}>Cancel</button></div>
    </form>}
    <div className="workspacelayout">
      <section className="calendarpanel folderpanel"><div className="cardhead"><h2>Folders</h2>
        <button className="iconbutton" aria-label="New folder" onClick={() => setFolderForm({title:''})}><Plus size={16}/></button></div>
        <button className={'folderlink ' + (folder === 'all' ? 'active' : '')} onClick={() => setFolder('all')}><FileText size={16}/> All notes</button>
        <button className={'folderlink ' + (folder === 'unfiled' ? 'active' : '')} onClick={() => setFolder('unfiled')}><FolderOpen size={16}/> Unfiled</button>
        {data.folders.map(item => <div className="folderrow" key={item.id}>
          <button className={'folderlink ' + (folder === item.id ? 'active' : '')} onClick={() => setFolder(item.id)}><Folder size={16}/> {item.title}</button>
          <button className="iconbutton" aria-label={'Rename ' + item.title} onClick={() => setFolderForm({id:item.id, title:item.title})}><Pencil size={13}/></button>
          <button className="iconbutton" aria-label={'Delete folder ' + item.title} onClick={() => setDeleting({kind:'folders', id:item.id})}><Trash2 size={13}/></button>
        </div>)}
      </section>
      <section className="calendarpanel notespanel"><div className="cardhead"><h2>Notes</h2><span className="badge">{filtered.length}</span></div>
        <label className="notesearch"><Search size={15}/><input aria-label="Search notes" placeholder="Search notes" value={search} onChange={e => setSearch(e.target.value)}/></label>
        {loading ? <p className="focusstate">Loading notes…</p> : !filtered.length ? <p className="focusstate">No matching notes.</p> :
          filtered.map(note => <div className={'noterow ' + (draft?.id === note.id ? 'active' : '')} key={note.id}>
            <button className="noteselect" onClick={() => chooseNote(note)}><FileText size={16}/>
              <span><b>{note.title}</b><small>{note.content.slice(0, 65) || 'Empty note'}</small></span></button>
            <button className="iconbutton" aria-label={(note.pinned ? 'Unpin ' : 'Pin ') + note.title}
              onClick={() => togglePin(note)} disabled={busy || (draft?.id === note.id && dirty)}><Pin size={14}/></button>
          </div>)}
      </section>
      <section className="calendarpanel noteeditor">{draft ? <form className="moduleform" onSubmit={saveNote}>
        <div className="cardhead"><h2>{draft.id ? 'Edit note' : 'New note'}</h2>
          {draft.id && <button type="button" className="iconbutton" aria-label="Delete note"
            onClick={() => setDeleting({kind:'notes', id:draft.id})}><Trash2 size={15}/></button>}</div>
        <label>Title<input required maxLength={200} value={draft.title} onChange={e => setDraft({...draft, title:e.target.value})}/></label>
        <label>Folder<select value={draft.folder_id ?? ''} onChange={e => setDraft({...draft, folder_id:e.target.value ? Number(e.target.value) : null})}>
          <option value="">Unfiled</option>{data.folders.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>
        <label>Note<textarea rows={12} maxLength={50000} value={draft.content} onChange={e => setDraft({...draft, content:e.target.value})}/></label>
        <label className="checklabel"><input type="checkbox" checked={draft.pinned} onChange={e => setDraft({...draft, pinned:e.target.checked})}/> Pin note</label>
        <div className="calendarcontrols"><button className="primary" disabled={busy || !draft.title.trim() || !dirty && !!draft.id}><Check size={15}/> Save note</button>
          <button type="button" className="secondary" onClick={() => {
            if (dirty) setPending({note:undefined}); else {setDraft(null); setOriginal(null);}
          }}>Close editor</button></div>
      </form> : <div className="noteplaceholder"><div className="staticon"><FileText size={20}/></div>
        <h2>Select a note</h2><p>Open a saved note or create a new one.</p></div>}</section>
    </div>
  </>;
}

export function SettingsPage({settings, onSettings, onMemory}) {
  return <>
    <div className="eyebrow"><span className="dot"/> WORKSPACE</div>
    <h1>Settings</h1><p className="sub">Adjust this browser’s workspace preferences.</p>
    <section className="calendarpanel settingspanel">
      <div className="habithead"><div className="staticon"><SlidersHorizontal size={19}/></div><h2>Workspace appearance</h2></div>
      <label className="settingsrow"><span><b>Opening page</b><small>Used when you open the app without a page link.</small></span>
        <select value={settings.startPage} onChange={e => onSettings({...settings, startPage:e.target.value})}>
          <option value="Landing">Landing page</option><option value="Dashboard">Dashboard</option>
          <option value="Command Center">Command Center</option>
        </select>
      </label>
      <label className="settingsrow"><span><b>Reduce motion</b><small>Disable interface transitions and smooth scrolling.</small></span>
        <input type="checkbox" checked={settings.reduceMotion} onChange={e => onSettings({...settings, reduceMotion:e.target.checked})}/>
      </label>
    </section>
    <section className="calendarpanel settingspanel"><div className="habithead"><div className="staticon"><BarChart3 size={19}/></div>
      <h2>Planning preferences</h2></div><p className="focusstate">Language, focus duration and availability are managed in AI Memory.</p>
      <button className="secondary" onClick={onMemory}>Open AI Memory</button>
    </section>
    <p className="memoryhint" role="status">Settings are saved automatically in this browser.</p>
  </>;
}
