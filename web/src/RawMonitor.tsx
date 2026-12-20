import Trace from './Trace'
import { useEffect, useState } from 'react'
import { config } from './config'
import { idToken, signOut } from './auth'
import { SignIn } from './screens/SignIn'
import './styles/raw.css'
import NightRoom, { type Chain } from './NightRoom'

type Control = {
  configured: 'off' | 'fake' | 'twilio'
  kind?: 'hardware' | 'replay'
  mode?: 'off' | 'fake' | 'twilio'
  until?: string
  chain?: Chain
}

type Reading = {
  sensor?: string
  timestamp: string
  rawAdc: number
  status: 'Baseline' | 'Armed' | 'Watch' | 'Act' | 'Call' | 'Recovery' | 'Monitoring'
  armedUntil?: string
  faultAt?: string
  acknowledgedAt?: string
  awakeAt?: string
  receivedAt: string
  trend: string
  mode: 'hardware' | 'simulated'
} & Partial<Chain>

const local = !config.live && import.meta.env.DEV && !config.apiUrl && !config.clientId && !config.userPoolId
const api = local ? 'http://127.0.0.1:8787' : config.apiUrl
const clock = (r: Reading) => r.timestamp.slice(11, 19)

export default function RawMonitor() {
  const [control, setControl] = useState<Control>()
  const [rows, setRows] = useState<Reading[]>([])
  const [error, setError] = useState('')
  const [login, setLogin] = useState(false)
  const [checked, setChecked] = useState(0)
  const [voice, setVoice] = useState(false)
  const [notice, setNotice] = useState('')
  const [starting, setStarting] = useState(false)
  useEffect(() => {
    if (login || (!local && !config.live)) return
    let active = true
    let timer: number
    async function refresh() {
      try {
        const token = await idToken()
        if (!active) return
        if (!local && !token) { setLogin(true); return }
        const response = await fetch(api + (local ? '/readings' : '/readings?view=dashboard'), {
          headers: token ? { Authorization: 'Bearer ' + token } : {},
          signal: AbortSignal.timeout(6000),
        })
        if (!response.ok) throw Error()
        const result = await response.json()
        const data = Array.isArray(result) ? result : result.rows
        if (!Array.isArray(data)) throw Error()
        if (active) {
          setControl(local ? { configured: 'fake' } : result.control)
          setRows(data)
          setChecked(Date.now())
          setError('')
        }
      } catch {
        if (active) setError('Feed unavailable. Check the API connection.')
      }
      if (active) timer = window.setTimeout(refresh, local ? 800 : 2000)
    }
    void refresh()
    return () => { active = false; clearTimeout(timer) }
  }, [login])

  const last = rows.at(-1)
  // The bench traces varied from 0 to 3 counts at the ADC floor.
  const lowSignal = last?.mode === 'hardware' && last.rawAdc <= 3
  const endpoint = lowSignal || (last?.mode === 'hardware' && last.rawAdc === 4095)
  const fresh = last && !error && checked - Date.parse(last.timestamp) < 15000
  const remaining = control?.until ? Math.max(0,Math.ceil((Date.parse(control.until)-checked)/60000)) : 0
  const hardware = last?.mode === 'hardware' && !!fresh
  const target = hardware ? 'sensor' : 'replay'
  async function launch(action: 'sensor'|'replay'|'stop', live = false) {
    if (starting) return
    if (live && !window.confirm(
      (action === 'sensor' ? 'Arm the real sensor for 10 minutes?' : 'Start a scripted emergency?') +
      '\nThis can place real Twilio calls to up to three family contacts. Confirm only with their consent. Charges may apply.'
    )) return
    setStarting(true)
    setNotice(action==='stop'?'Stopping…':'Starting…')
    try {
      const token = await idToken()
      const res = await fetch(api+(action==='replay'?'/replay':'/arm'),{
        method:'POST',body:action==='stop'?'off':live?'confirm-real-calls':'fake',
        headers:token?{Authorization:'Bearer '+token}:{},signal:AbortSignal.timeout(15000)})
      if (!res.ok || action==='stop') setNotice(await res.text())
      else setNotice((action==='sensor'?'Sensor armed. ':'Scripted night started. ')+
        (live?'Real calls enabled.':'No phones will ring.'))
    } catch { setNotice('Request unconfirmed. Check the active drill before retrying.') }
    finally { setStarting(false); window.setTimeout(()=>setNotice(''),8000) }
  }
  const sensor = last?.sensor === 'mq2' ? 'MQ-2' : 'MQ-7'
  const session = rows.slice(rows.findLastIndex(r => r.mode !== last?.mode || r.sensor !== last?.sensor) + 1)
  const events = session.filter((r,i) => r.status !== session[i-1]?.status || r.trend !== session[i-1]?.trend)
  const call = session.slice(session.findLastIndex(r => r.status !== last?.status) + 1)[0]
  const ack = session.slice(session.findLastIndex(r => !['Recovery','Call'].includes(r.status))+1).find(r=>r.acknowledgedAt)?.acknowledgedAt
  const found = control?.chain ?? (!control?.kind && last && ['Call','Recovery'].includes(last.status)
    ? session.slice(session.findLastIndex(r=>!['Call','Recovery'].includes(r.status))+1).findLast(r=>r.callState)
    : undefined)
  const chain = found?.callState && found.callState !== 'skipped' ? found as Chain : undefined
  async function respond() {
    const token = await idToken()
    if (!call || !fresh) throw Error()
    const ringing = chain?.callState === 'calling' && call.status === 'Call'
    const response = await fetch(api+(ringing?'/voice/answer':'/acknowledge'), {method:'POST',body:ringing?chain.timestamp:(call.status==='Act'?'awake:':'')+call.timestamp,
      headers:token ? {Authorization:'Bearer '+token}:{},signal:AbortSignal.timeout(5000)})
    if (!response.ok) throw Error()
  }
  return <main className="raw-view" data-stage={last?.status}>
    <div className="raw-line"><h1>Angithi Guardian</h1>
      {config.live && !login && <button onClick={async () => { await signOut(); setRows([]); setControl(undefined); setLogin(true) }}>Sign out</button>}
    </div>
    <p className="raw-note">Uncalibrated {last ? sensor : 'sensor'} · Prototype only. Never use for life safety.</p>
    {login ? <>
      <SignIn onSignedIn={() => setLogin(false)} />
      <section className="demo-entry">
        <a href="?demo=1" className="btn btn--primary btn--wide">Try Interactive Demo</a>
        <p>Explore a simulated night in under a minute. No login, hardware or real calls.</p>
      </section>
    </> : <>
      <section className="raw-controls">
        <strong>{local?'Local simulation':config.live?'AWS · Mumbai':'Setup required'}</strong>
        {config.live && control && !control.kind && !error && <>
          <button disabled={starting} onClick={()=>launch(target)}>
            {hardware?'Arm sensor · no calls':'Run the night · no calls'}</button>
          {control.configured==='twilio' && <button className="live-call" disabled={starting}
            onClick={()=>launch(target,true)}>{hardware?'Arm sensor':'Run replay'} · real calls…</button>}
        </>}
        {config.live && control?.kind && <button className="live-call" disabled={starting}
          onClick={()=>launch('stop')}>{control.kind==='hardware'?'Disarm':'Stop replay'} and cancel calls</button>}
        {local && ['night','baseline','rising','critical'].map(s => <button key={s} onClick={async () => {
          try {
            if (!(await fetch(api + '/demo/' + s, {method:'POST'})).ok) throw Error()
          } catch { setError('Could not start simulation.') }
        }}>{s==='night'?'Run the night':s}</button>)}
        <button aria-pressed={voice} onClick={()=>setVoice(!voice)}>Voice {voice?'on':'off'}</button>
      </section>
      {config.live && <p className="call-mode" role="status">
        <b>{error ? 'Status unavailable' : !control ? 'Checking call settings…' :
          control.kind ? (control.mode==='twilio'?'Real calls enabled':'Phone-free drill') :
          control.configured==='twilio'?'Twilio available · idle':'Phone calls disabled'}</b>
        {control?.kind && <span>{control.kind==='hardware'?'Sensor':'Replay'} · {remaining} min left
          {control.chain && control.chain.callState!=='calling' ? ' · Chain finished. Stop before another run.' : ''}</span>}
        {control?.chain?.callState==='calling' && !fresh && <span>Last contact: {control.chain.contacts[control.chain.callIndex]}. Check the call before leaving.</span>}
      </p>}
      {notice && <p role="status">{notice}</p>}
      {!local && !config.live && <p>Configure all three AWS settings to connect.</p>}
      {error && <p role="alert">{error}</p>}
      {last ? <><div className="night-grid">
        {last.status!=='Monitoring' && <NightRoom key={call?.timestamp || last.status}
          stage={last.status} online={!!fresh} awake={last.awakeAt} ack={ack} chain={chain} respond={respond} voice={voice}/>}
        <section className="raw-panel">
          <div className="raw-line"><strong>{last.mode} · device-001</strong>
            <span>{fresh ? 'Connected' : 'No recent signal'}</span></div>
          <div className="raw-line raw-value">
            <div>Raw {sensor} ADC<b>{last.rawAdc}</b></div>
            <div><em>{endpoint ? 'Check signal' : last.status}</em>{last.trend}</div>
          </div>
          {last.faultAt && !endpoint && <div className="raw-warning" role="status">
            <b>Signal jumped · check the wiring</b>
            <p>A sudden jump or a reading near 0 or 2800 looks like a loose wire, not gas. The armed demo will not
              escalate for 30 seconds after it.</p>
          </div>}
          {endpoint && <div className="raw-warning" role="status">
            <b>{lowSignal ? 'Near the lower limit' : 'At the upper limit'}</b>
            <p>{lowSignal
              ? 'The signal may be below the ADC range. A zero reading does not mean zero CO.'
              : 'The ADC may be saturated. The input could exceed the measurable range.'}</p>
            <p>Check sensor power, wiring and the divider voltage.</p>
          </div>}
          <small>Last reading · {last.timestamp.replace('T',' ').replace('Z',' UTC')}</small>
          <Trace rows={session} />
        </section>
        </div>
        <div className="evidence"><b>{local?'Local replay · AWS emulated':'AWS · authenticated history'}</b>
          <span>{local?'Rule envelope':'IoT Core'} → Lambda → DynamoDB → API</span>
          <span>Stored {clock({...last,timestamp:last.receivedAt})} UTC</span></div>
        <section className="raw-events">
          <h2>Recent events</h2>
          {last.mode === 'hardware' && last.status !== 'Monitoring' && <p>Real {sensor} readings. Stages follow a rise
            above the baseline taken when armed. That is a relative change in an uncalibrated signal, not a gas level.
            {(control?.mode ?? chain?.callMode) === 'twilio' ? ' Family calls are real.' : ''} The room outputs are simulated.</p>}
          {last.mode === 'simulated' && <p>{(control?.mode ?? chain?.callMode) === 'twilio'
            ? 'Simulated stages and room. The family calls are real phone calls through Twilio.'
            : 'The sensor trace and room actions are simulated.'}</p>}
          {events.slice(-5).reverse().map(r => <div className="raw-line" key={r.timestamp}>
            <small>{clock(r)}</small><span>{r.mode} · {r.status}</span><span>{r.trend}</span>
          </div>)}
        </section>
      </> : !error && (local || config.live) && <p>Waiting for telemetry…</p>}
    </>}
  </main>
}
