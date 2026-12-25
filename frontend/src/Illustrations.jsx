import React from 'react';

export function BrandMark({id = 'brand'}) {
  return <svg viewBox="0 0 48 48" aria-hidden="true" className="brandmark">
    <defs><linearGradient id={id} x1="0" y1="1" x2="1" y2="0">
      <stop stopColor="#7045ff"/><stop offset=".52" stopColor="#b16fff"/><stop offset="1" stopColor="#ffc379"/>
    </linearGradient></defs>
    <path fill={'url(#' + id + ')'} d="M19 5h9l18 37H34L23 17 13 42H2z"/>
    <path fill="#a86aff" d="M20 31h10l-5 8H16z"/>
  </svg>;
}

export function Illustration({kind = 'robot'}) {
  const id = React.useId().replace(/:/g, '');
  const g = name => 'url(#' + id + name + ')';
  return <svg className={'illustration illustration-' + kind} viewBox="0 0 440 310" aria-hidden="true">
    <defs>
      <linearGradient id={id+'violet'} x2=".85" y2="1"><stop stopColor="#b79aff"/><stop offset=".45" stopColor="#7251d9"/><stop offset="1" stopColor="#38266f"/></linearGradient>
      <linearGradient id={id+'edge'} x2="1" y2="1"><stop stopColor="#d5b7ff"/><stop offset=".5" stopColor="#7951c9"/><stop offset="1" stopColor="#34245f"/></linearGradient>
      <linearGradient id={id+'metal'} x2=".9" y2="1"><stop stopColor="#e6d8ff"/><stop offset=".35" stopColor="#b89cf5"/><stop offset=".7" stopColor="#765ac6"/><stop offset="1" stopColor="#342458"/></linearGradient>
      <linearGradient id={id+'warm'} x2=".8" y2="1"><stop stopColor="#ffe2a2"/><stop offset=".5" stopColor="#f6a274"/><stop offset="1" stopColor="#a65586"/></linearGradient>
      <radialGradient id={id+'glow'}><stop stopColor="#8a55e8" stopOpacity=".48"/><stop offset="1" stopColor="#7047e0" stopOpacity="0"/></radialGradient>
      <filter id={id+'shadow'} x="-35%" y="-35%" width="180%" height="190%"><feGaussianBlur stdDeviation="8"/></filter>
    </defs>
    <ellipse cx="237" cy="264" rx="165" ry="23" fill="#080817" opacity=".6" filter={g('shadow')}/>
    <ellipse cx="236" cy="157" rx="192" ry="145" fill={g('glow')}/>
    {kind === 'focus' ? <>
      <path d="M113 264h232l35 18H72z" fill={g('violet')}/>
      <path d="M147 252l16-114 72-67" fill="none" stroke="#362954" strokeWidth="15" strokeLinecap="round"/>
      <path d="M147 252l16-114 72-67" fill="none" stroke={g('metal')} strokeWidth="9" strokeLinecap="round"/>
      <circle cx="163" cy="138" r="9" fill={g('warm')}/>
      <path d="M225 62q35-12 56 23l-64 32q-9-34 8-55" fill={g('violet')}/>
      <path d="M217 117l64-32q-27 32-64 32" fill={g('warm')}/>
      <path d="M224 120l-36 126 156-2-66-151z" fill="#ffb36b" opacity=".10"/>
      <ellipse cx="145" cy="257" rx="36" ry="8" fill={g('edge')}/>
      <path d="M280 242h44l-6 27h-32z" fill={g('violet')}/>
      <path d="M302 242q-29-21-21-42 24 5 23 36 2-36 28-46 3 27-26 52" fill="#56a5a1"/>
    </> : <>
      {kind === 'robot' && <>
        <ellipse cx="246" cy="193" rx="177" ry="52" transform="rotate(-16 246 193)" fill="none" stroke="#b786fc" strokeWidth="2" opacity=".65"/>
        <path d="M299 122q22-14 42 2l15 42q-8 34-43 39l-24-18z" fill={g('metal')}/>
        <path d="M323 186q25-15 34-4l-8 22-24 13z" fill={g('violet')}/>
        <path d="M306 53l-6-17" stroke="#bd9cff" strokeWidth="5" strokeLinecap="round"/>
        <circle cx="299" cy="32" r="6" fill={g('warm')}/>
        <rect x="270" y="53" width="91" height="69" rx="32" transform="rotate(-8 315 88)" fill={g('metal')}/>
        <rect x="281" y="64" width="70" height="45" rx="22" transform="rotate(-8 315 88)" fill="#10182d" stroke="#9077cf" strokeWidth="2"/>
        <ellipse cx="301" cy="87" rx="5" ry="8" fill="#64e4ff"/><ellipse cx="329" cy="83" rx="5" ry="8" fill="#64e4ff"/>
        <ellipse cx="270" cy="91" rx="8" ry="16" fill={g('violet')}/>
        <path d="M74 72l4 11 11 4-11 4-4 11-4-11-11-4 11-4z" fill="#d6b6ff"/>
      </>}
      <g transform={kind === 'robot' ? 'translate(97 95) rotate(-12 95 90)' : 'translate(104 38) rotate(-7 110 110)'}>
        <rect x="6" y="7" width="189" height="184" rx="18" fill="#241a4c"/>
        <rect x="0" y="0" width="189" height="184" rx="18" fill={g('edge')}/>
        <rect x="8" y="8" width="173" height="167" rx="13" fill={g('violet')}/>
        <rect x="61" y="-8" width="65" height="21" rx="8" fill={g('metal')}/>
        {[42,78,114,150].map((y,i) => <g key={y}>
          <rect x="20" y={y-11} width="21" height="21" rx="6" fill={i === 3 ? '#9371e8' : '#b6a0ff'}/>
          <path d={'M25 '+y+'l4 4 8-9'} fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
          <path d={'M53 '+(y-3)+'h'+(i%2 ? 91 : 111)} stroke="#d5c6ff" opacity=".8" strokeWidth="5" strokeLinecap="round"/>
          <path d={'M53 '+(y+6)+'h'+(i%2 ? 58 : 76)} stroke="#b9a5f7" opacity=".65" strokeWidth="3" strokeLinecap="round"/>
        </g>)}
      </g>
      {kind === 'robot' && <><circle cx="83" cy="229" r="5" fill={g('warm')}/><path d="M89 229q84 39 198-15" fill="none" stroke="#bc8cf5" strokeWidth="2" opacity=".8"/></>}
    </>}
  </svg>;
}

export function Landscape() {
  return <svg className="landscape" viewBox="0 0 1400 650" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs>
      <linearGradient id="sunset" x2="0" y2="1"><stop stopColor="#ffcd81"/><stop offset=".6" stopColor="#ef8679"/><stop offset="1" stopColor="#a55293"/></linearGradient>
      <linearGradient id="dune" x2="1" y2=".8"><stop stopColor="#33245f"/><stop offset=".45" stopColor="#5e387d"/><stop offset=".75" stopColor="#c0648a"/><stop offset="1" stopColor="#f8a474"/></linearGradient>
      <linearGradient id="near" x2="1" y2="1"><stop stopColor="#181c3f"/><stop offset=".55" stopColor="#30285a"/><stop offset="1" stopColor="#614279"/></linearGradient>
    </defs>
    <circle cx="1192" cy="164" r="105" fill="url(#sunset)"/>
    <path d="M760 296l116-48 76 18 112-96 54 39 64-45 80 69 51-29 87 57v135H760z" fill="#3d2858"/>
    <path d="M859 321l101-38 102-81 38 38 32-9 48-47 30 38 18-10 69 54 103 45v105H859z" fill="#201c3e"/>
    <path d="M0 467q183-93 384-37t383-10q163-93 351-35t282-17v282H0z" fill="url(#near)"/>
    <path d="M0 539q227-78 406-24t378-23q170-91 319-58t297-34v250H0z" fill="url(#dune)"/>
    <path d="M0 567q191-75 406-22t407-21q174-77 316-53t271-34v213H0z" fill="url(#near)"/>
    <path d="M0 600q193-51 405-17t408-19q183-69 334-47t253-38v171H0z" fill="#15162f"/>
  </svg>;
}

export function CalendarArt() {
  const id = React.useId().replace(/:/g, '');
  return <svg className="calendarart" viewBox="0 0 230 150" aria-hidden="true">
    <defs>
      <linearGradient id={id+'cal'} x2=".8" y2="1"><stop stopColor="#c1a2ff"/><stop offset=".5" stopColor="#7953df"/><stop offset="1" stopColor="#42327f"/></linearGradient>
      <linearGradient id={id+'clock'} x2="1" y2="1"><stop stopColor="#a9ebff"/><stop offset="1" stopColor="#6254c4"/></linearGradient>
      <radialGradient id={id+'halo'}><stop stopColor="#8e5bf4" stopOpacity=".36"/><stop offset="1" stopColor="#8e5bf4" stopOpacity="0"/></radialGradient>
    </defs>
    <ellipse cx="114" cy="78" rx="105" ry="65" fill={'url(#'+id+'halo)'}/>
    <g transform="translate(36 27) rotate(-8 65 43)">
      <rect x="4" y="6" width="126" height="88" rx="13" fill="#31235c"/>
      <rect width="126" height="88" rx="13" fill={'url(#'+id+'cal)'}/>
      <rect x="7" y="25" width="112" height="56" rx="7" fill="#31295f"/>
      {[0,1,2].map(row => [0,1,2,3,4].map(col => <rect key={row+'-'+col} x={15+col*20} y={33+row*16} width="12" height="9" rx="3" fill={row===1 && col===2 ? '#f6ab80' : '#a890ef'}/>))}
      <path d="M25 0v13M99 0v13" stroke="#e1ccff" strokeWidth="7" strokeLinecap="round"/>
    </g>
    <circle cx="163" cy="103" r="29" fill="#38245f"/>
    <circle cx="160" cy="99" r="28" fill={'url(#'+id+'clock)'}/>
    <circle cx="160" cy="99" r="22" fill="#23264b"/>
    <path d="M160 84v15l11 7" fill="none" stroke="#e3d9ff" strokeWidth="3.5" strokeLinecap="round"/>
  </svg>;
}
