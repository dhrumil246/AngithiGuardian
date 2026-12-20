import { useEffect, useState } from 'react'
import { config } from './config'
import { idToken, signOut } from './auth'
import { SignIn } from './screens/SignIn'
import './styles/raw.css'
import NightRoom, { type Chain } from './NightRoom'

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

function Trace({ rows }: { rows: Reading[] }) {
  const values = rows.map(r => r.rawAdc)
  const low = Math.min(...values)
  const high = Math.max(...values)
  const span = Math.max(50, high - low)
  const points = values.map((v, i) => [
    10 + 580 * i / Math.max(1, values.length - 1),
    90 - (v - (low + high) / 2) * 150 / span,
  ])
  const end = points[points.length - 1]
  return <div>
    <div className="raw-line"><h2>Signal history</h2><small>{low} – {high} ADC</small></div>
    <svg viewBox="0 0 600 180" role="img" aria-label={values.length + ' samples, latest ' + values.at(-1)}>
      <defs><linearGradient id="fade" x2="0" y2="1">
        <stop stopColor="currentColor" stopOpacity=".32"/><stop offset="1" stopColor="currentColor" stopOpacity="0"/>
      </linearGradient></defs>
      {[15, 65, 115, 165].map(y => <path key={y} d={'M0 ' + y + 'h600'} stroke="#ffffff22" strokeDasharray="3 5"/>)}
      <polygon points={'10,180 ' + points.join(' ') + ' ' + end[0] + ',180'} fill="url(#fade)"/>
      <polyline points={points.join(' ')} fill="none" stroke="currentColor" strokeWidth="3" strokeLinejoin="round"/>
      <circle cx={end[0]} cy={end[1]} r="6" fill="currentColor"/>
    </svg>
    <small className="raw-line"><span>{clock(rows[0])} UTC</span>{values.length} samples<span>{clock(rows[rows.length - 1])} UTC</span></small>
  </div>
}

export default function RawMonitor() {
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
        const response = await fetch(api + '/readings', {
          headers: token ? { Authorization: 'Bearer ' + token } : {},
          signal: AbortSignal.timeout(6000),
        })
        if (!response.ok) throw Error()
        const result: Reading[] = await response.json()
        if (!Array.isArray(result)) throw Error()
        if (active) { setRows(result); setChecked(Date.now()); setError('') }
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
  const armedLeft = last?.armedUntil ? Math.ceil((Date.parse(last.armedUntil) - checked) / 60000) : 0
  async function arm(on: boolean) {
    try {
      const token = await idToken()
      const res = await fetch(api+'/arm',{method:'POST',body:on?'':'off',headers:token?{Authorization:'Bearer '+token}:{},
        signal:AbortSignal.timeout(8000)})
      setNotice(res.ok ? (on ? 'Armed for 10 minutes. A real rise above the baseline now starts Watch, Act and Call.' : 'Disarmed.')
        : await res.text())
    } catch { setNotice('Could not reach AWS.') }
    window.setTimeout(()=>setNotice(''),8000)
  }
  const sensor = last?.sensor === 'mq2' ? 'MQ-2' : 'MQ-7'
  const session = rows.slice(rows.findLastIndex(r => r.mode !== last?.mode || r.sensor !== last?.sensor) + 1)
  const events = session.filter((r,i) => r.status !== session[i-1]?.status || r.trend !== session[i-1]?.trend)
  const call = session.slice(session.findLastIndex(r => r.status !== last?.status) + 1)[0]
  const ack = session.slice(session.findLastIndex(r => !['Recovery','Call'].includes(r.status))+1).find(r=>r.acknowledgedAt)?.acknowledgedAt
  const found = last && ['Call','Recovery'].includes(last.status) ? session.findLast(r => r.callState) : undefined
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
      {config.live && !login && <button onClick={async () => { await signOut(); setRows([]); setLogin(true) }}>Sign out</button>}
    </div>
    <p className="raw-note">Uncalibrated {last ? sensor : 'sensor'} · Prototype only. Never use for life safety.</p>
    {login ? <SignIn onSignedIn={() => setLogin(false)} /> : <>
      <section className="raw-controls">
        <strong>{local?'Local simulation':config.live?'AWS · Mumbai':'Setup required'}</strong>
        {config.live && <button disabled={starting} onClick={async()=>{
          setStarting(true)
          setNotice('Starting simulation…')
          try {
            const token=await idToken()
            const res=await fetch(api+'/replay',{method:'POST',headers:{Authorization:'Bearer '+token},signal:AbortSignal.timeout(12000)})
            setNotice(res.ok?'Simulated night started. Answer from either screen.':res.status===409?await res.text():'Could not start replay.')
          } catch { setNotice('Could not reach AWS.') }
          finally {setStarting(false); window.setTimeout(()=>setNotice(''),6000)}
        }}>Run the night</button>}
        {local && ['night','baseline','rising','critical'].map(s => <button key={s} onClick={async () => {
          try {
            if (!(await fetch(api + '/demo/' + s, {method:'POST'})).ok) throw Error()
          } catch { setError('Could not start simulation.') }
        }}>{s==='night'?'Run the night':s}</button>)}
        {last?.mode==='hardware' && fresh && <button onClick={()=>arm(armedLeft<=0)}>
          {armedLeft>0 ? `Disarm · ${armedLeft} min left` : 'Arm sensor demo'}</button>}
        <button aria-pressed={voice} onClick={()=>setVoice(!voice)}>Voice {voice?'on':'off'}</button>
      </section>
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
            {chain?.callMode === 'twilio' ? ' Family calls are real.' : ''} The room outputs are simulated.</p>}
          {last.mode === 'simulated' && <p>{chain?.callMode === 'twilio'
            ? 'Simulated stages and room. The family calls are real phone calls through Twilio.'
            : 'Simulated stages only. No calls or room actions.'}</p>}
          {events.slice(-5).reverse().map(r => <div className="raw-line" key={r.timestamp}>
            <small>{clock(r)}</small><span>{r.mode} · {r.status}</span><span>{r.trend}</span>
          </div>)}
        </section>
      </> : !error && (local || config.live) && <p>Waiting for telemetry…</p>}
    </>}
  </main>
}
