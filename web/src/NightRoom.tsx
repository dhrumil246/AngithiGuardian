import { useEffect, useState } from 'react'

type Stage = 'Baseline' | 'Armed' | 'Watch' | 'Act' | 'Call' | 'Recovery'
type Step = {name:string, status:string, at:string}
export type Chain = {timestamp:string, callState:string, callMode?:string, callIndex:number, contacts:string[],
  calls:Step[], ackBy?:string, ackVia?:string, acknowledgedAt?:string}

const LABEL:Record<string,string> = {ringing:'Ringing…','no-answer':'No answer',busy:'Busy',failed:'Call failed',
  'no-key':'Picked up, no 1 pressed',canceled:'Cancelled'}

function Calls({chain, elapsed}:{chain:Chain, elapsed:boolean}) {
  const app = chain.ackVia === 'app'
  const head = {calling:'Calling '+chain.contacts[chain.callIndex], acknowledged:'Family acknowledged',
    exhausted:'Nobody answered', ended:'Calls stopped'}[chain.callState] ?? 'Family response'
  return <div className="chain">
    <b>{head}</b>
    <p>{chain.callState==='acknowledged'
      ? `${chain.ackBy} ${app?'answered in the app':'pressed 1 on the call'} · ${chain.acknowledgedAt?.slice(11,19)}${elapsed ? ' elapsed' : ' UTC'}`
      : chain.callMode==='twilio' ? 'Real phone calls through Twilio' : 'Simulated calls · no phone dialled'}</p>
    <ol>
      {chain.contacts.map((name,i)=>{
        const s = chain.calls[i]
        return <li key={name} data-status={s?.status ?? 'waiting'}><span>{name}</span>
          <em>{!s ? 'Waiting' : s.status==='answered' ? (app?'Answered in app':'Pressed 1') : LABEL[s.status] ?? s.status}</em></li>
      })}
      <li data-status={chain.callState==='exhausted'?'next':'waiting'}><span>112 emergency</span>
        <em>{chain.callState==='exhausted'?'Next step · not dialled in this demo':'Only if nobody answers'}</em></li>
    </ol>
  </div>
}

function Bedroom({active, lit}: {active:boolean, lit:boolean}) {
  return <svg className="bedroom" viewBox="0 0 620 320" role="img" aria-label={active ? 'Model room, fan turning and vent open' : 'Model room at night'}>
    <defs>
      <linearGradient id="wall" x2="0" y2="1"><stop stopColor="#33354c"/><stop offset="1" stopColor="#181a2c"/></linearGradient>
      <linearGradient id="blanket" x2="1" y2=".4"><stop stopColor="#566692"/><stop offset="1" stopColor="#2b3456"/></linearGradient>
      <radialGradient id="halo"><stop stopColor="currentColor" stopOpacity=".38"/><stop offset="1" stopColor="currentColor" stopOpacity="0"/></radialGradient>
      <pattern id="quilt" width="36" height="36" patternUnits="userSpaceOnUse"><path d="M0 18L18 0 36 18 18 36Z" fill="none" stroke="#aab8dd" opacity=".2"/></pattern>
      <path id="cover" d="M109 221Q122 184 167 183Q202 167 231 189Q300 184 335 201Q365 200 368 224V264H109Z"/>
    </defs>
    <rect width="620" height="320" rx="20" fill="url(#wall)"/>
    <path d="M0 270H620V303Q620 320 601 320H19Q0 320 0 302Z" fill="#111422"/>
    <rect x="46" y="40" width="182" height="108" rx="4" fill="#151c38" stroke="#565774" strokeWidth="7"/>
    <path d="M50 130V112H76V95H107V122H136V106H155V120H190V92H224V144H50" fill="#263358"/>
    <path d="M88 58a20 20 0 1 0 26 24A22 22 0 0 1 88 58" fill="#fff0c8"/>
    {[64,137,155,202,182,72,123].map((x,i)=><circle key={x} cx={x} cy={55+i*7%41} r="1.6" fill="#e5ecff"/>)}
    <path d="M137 40V148M46 97H228" stroke="#565774" strokeWidth="5"/>
    <path d="M31 29H244" stroke="#9e8790" strokeWidth="5" strokeLinecap="round"/>
    <path d="M35 31H81L56 123L70 172H31ZM237 31H192L215 120L203 173H243Z" fill="#774a58"/>
    <rect x="277" y="55" width="68" height="70" rx="6" fill="#191d33" stroke="#85766e" strokeWidth="4"/>
    <path d="M284 106L300 83L310 94L322 76L338 106Z" fill="#58648b"/><circle cx="299" cy="73" r="6" fill="#e19b67"/>
    <rect x="410" y="40" width="146" height="80" rx="7" fill="#111729" stroke="#64657b" strokeWidth="5"/>
    <g stroke={active ? '#86ded5':'#60627c'} strokeWidth="5" strokeLinecap="round">
      {[56,72,88,104].map(y=><path key={y} d={'M421 '+y+'h49'} style={{transform:active?'skewY(-10deg)':'none', transformBox:'fill-box',transformOrigin:'center',transition:'transform .6s'}}/>)}
    </g>
    <circle cx="515" cy="80" r="29" fill="#232e46"/>
    <g className={active?'rotor on':'rotor'}>{[0,90,180,270].map(a=><path key={a} transform={'rotate('+a+' 515 80)'} fill={active?'#97dbd1':'#64657b'} d="M515 80Q490 55 516 55Q530 55 515 80"/>)}</g>
    {active && <g className="air" fill="none" stroke="#96ded8" strokeWidth="3" strokeLinecap="round">{[0,20,40].map(x=><path key={x} d={'M'+(350+x)+' 160q72 0 72 -54'}/>)}</g>}
    <ellipse cx="206" cy="281" rx="185" ry="15" fill="#090c17"/>
    <path d="M40 277V180Q40 169 52 169H63V240H356V222H378V277H359V261H60V277Z" fill="#734850"/>
    <rect x="58" y="220" width="296" height="23" rx="9" fill="#c0b7b2"/>
    <path d="M63 214Q63 193 111 201L154 214V222H63Z" fill="#ebe0d5"/>
    <circle cx="107" cy="194" r="21" fill="#c48664"/><path d="M98 211C64 206 81 159 116 174L110 182L98 186Z" fill="#15172a"/>
    <path d="M111 194q5 3 9 -1" fill="none" stroke="#342538" strokeWidth="2"/>
    <use href="#cover" fill="url(#blanket)"/><use href="#cover" fill="url(#quilt)"/>
    <path d="M139 189Q122 222 128 264" stroke="#b8b2c0" strokeWidth="8" fill="none"/>
    <rect x="391" y="213" width="77" height="62" rx="6" fill="#68434b"/><rect x="397" y="220" width="65" height="24" rx="4" fill="#825663"/>
    <circle cx="430" cy="231" r="3" fill="#efb879"/>
    <circle cx="430" cy="196" r="95" fill="url(#halo)"/>
    <rect x="407" y="178" width="46" height="35" rx="9" fill="#ded4bf"/>
    <rect x="413" y="184" width="34" height="22" rx="6" fill="#121827"/>
    <circle cx="430" cy="195" r="6" fill="currentColor"/>
    {active && [22,32].map(r=><path key={r} d={'M'+(433+r)+' 180q12 14 0 29'} fill="none" stroke="currentColor" strokeWidth="3"/>)}
    <ellipse cx="540" cy="285" rx="58" ry="10" fill="#090c17"/>
    {lit && <circle cx="540" cy="247" r="80" fill="url(#halo)" color="#ff773d"/>}
    <path d="M504 241H576L562 277H518Z" fill="#985950"/><path d="M520 277L516 285M560 277L564 285" stroke="#aa7968" strokeWidth="6"/>
    <ellipse cx="540" cy="241" rx="36" ry="9" fill="#342027"/>
    {[517,531,546,561].map((x,i)=><ellipse key={x} cx={x} cy={241-i%2*4} rx="8" ry="5" fill={lit?'#ff9650':'#555060'}/>)}
  </svg>
}

export default function NightRoom({stage,ack,awake,chain,respond,online,voice,elapsed = false}:{
  stage:Stage, ack?:string, awake?:string, chain?:Chain, respond:()=>Promise<void>, online:boolean, voice:boolean, elapsed?:boolean
}) {
  const [failed,setFailed] = useState(false)
  const [busy,setBusy] = useState(false)
  const active = ['Act','Call','Recovery'].includes(stage)
  const call = stage === 'Call'
  const [contact,setContact] = useState(0)
  useEffect(()=>{
    if (!call || ack || !online || chain) return
    const id = window.setInterval(()=>setContact(i=>Math.min(2,i+1)),5000)
    return ()=>clearInterval(id)
  },[call,ack,online,chain])
  useEffect(()=>{
    if (!voice || !online || ack || awake || !(call || stage==='Act')) return
    const sound = new Audio(call ? '/call.mp3' : '/act.mp3')
    void sound.play().catch(()=>setFailed(true))
    return ()=>sound.pause()
  },[stage,voice,online,call,ack,awake])
  const title = {Baseline:'A quiet night',Armed:'Armed · watching the real sensor',Watch:'The signal is rising',Act:'Wake the room',Call:'Reach the family',Recovery:'The signal is falling'}[stage]
  return <section className="night">
    <div className="raw-line"><h2>{title}</h2><small>SIMULATED ROOM</small></div>
    <Bedroom active={active && online} lit={!['Recovery','Baseline','Armed'].includes(stage)} />
    <div className="outputs">{['Vent','Fan','Heater','Voice'].map((label,i)=><div key={label}>{label}
      <b>{!online?'—':(active?['Open','On','Off',stage==='Recovery'?'Quiet':'Alert']:['Closed','Off','On','Quiet'])[i]}</b></div>)}</div>
    <div className="family" aria-live="polite">
      {awake ? <div><b>Occupant responded</b><p>{awake.slice(11,19)} {elapsed ? 'elapsed' : 'UTC'} · Escalation skipped</p></div> : chain ? <Calls chain={chain} elapsed={elapsed}/> : <div><b>{!online?'Replay paused':ack?'Family acknowledged':call?'Calling '+['Rahul','Meera','neighbour'][contact]:stage==='Act'?'Are you awake?':'Family response'}</b>
      <p>{!online?'Showing the last stored sample.':ack?'Confirmed at '+ack.slice(11,19)+' UTC':call?'Waiting for the call status':stage==='Act'?'उठिए! कमरे से बाहर जाइए।':stage==='Recovery'?'Scripted recovery · no clearance implied':'Waiting for a simulated escalation.'}</p></div>
      }
      {(call || stage==='Act') && online && !ack && !awake && (!chain || chain.callState==='calling') && <button disabled={busy} onClick={async()=>{
        setBusy(true)
        try { await respond() } catch { setFailed(true) } finally { setBusy(false) }
      }}>{failed?'Retry':call?'Press 1 to answer':"I'm awake"}</button>}
    </div>
  </section>
}
