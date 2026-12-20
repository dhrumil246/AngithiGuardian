import { useEffect, useState } from 'react'
import NightRoom, { type Chain } from './NightRoom'
import Trace from './Trace'

const contacts = ['Rahul', 'Meera', 'Neighbour']
const act = 8
const call = act + 10
const ring = 8
const timeout = call + contacts.length * ring
const rise = [145, 148, 144, 145, 247, 272, 301, 329, 348, 382, 415, 442, 470, 499, 522, 536, 551, 568]
const events: ReadonlyArray<readonly [number, string]> = [
  [0,'Baseline established'], [4,'Signal rising'], [act,'Occupant prompted'],
  ...contacts.map((name,i) => [call + i*ring, 'Simulated call to ' + name] as const),
]
const stamp = (seconds: number) => new Date(seconds * 1000).toISOString()
const clock = (seconds: number) => stamp(seconds).slice(11, 19)

function family(second: number, answered: boolean): Chain {
  const index = Math.min(contacts.length - 1, Math.floor((second - call) / ring))
  const missed = second >= timeout
  return {
    timestamp: stamp(call), callMode: 'fake', contacts, callIndex: index,
    callState: answered ? 'acknowledged' : missed ? 'exhausted' : 'calling',
    calls: contacts.slice(0, index + 1).map((name, i) => ({
      name, at: stamp(call + i * ring),
      status: i < index || missed ? 'no-answer' : answered ? 'answered' : 'ringing',
    })),
    ...(answered && { ackBy: contacts[index], acknowledgedAt: stamp(second), ackVia: 'app' }),
  }
}

// All readings, contacts and responses belong to this tab. No device or API client.
export default function VisitorDemo() {
  const [second, setSecond] = useState(0)
  const [answer, setAnswer] = useState<number>()
  const [paused, setPaused] = useState(false)
  const [voice, setVoice] = useState(false)
  const end = answer ?? timeout
  const done = second >= end + 6
  const awake = answer !== undefined && answer < call
  const stage = second >= end ? 'Recovery' : second >= call ? 'Call'
    : second >= act ? 'Act' : second >= 4 ? 'Watch' : 'Baseline'
  const chain = second >= call && !awake ? family(Math.min(second, end), answer !== undefined) : undefined
  const values = Array.from({length: second + 1}, (_, i) => {
    const peak = rise[end - 1] ?? 572
    const rawAdc = i >= end ? Math.round(145 + (peak - 145) * Math.max(0, 5 - (i-end)) / 6)
      : rise[i] ?? 572 + (i % 4) * 3
    return { timestamp: stamp(i), rawAdc }
  })

  useEffect(() => {
    if (paused || done) return
    const timer = window.setTimeout(() => setSecond(second + 1), 1000)
    return () => clearTimeout(timer)
  }, [second, paused, done])

  function restart() {
    setAnswer(undefined)
    setSecond(0)
    setPaused(false)
  }

  const guide = {
    Baseline: 'The room is quiet. Watch the sensor reading rise.',
    Watch: 'The signal is rising. The room will ask the occupant to respond.',
    Act: `Tap “I'm awake” or wait ${call - second}s for a simulated call.`,
    Call: `Press 1 to answer as ${chain?.contacts[chain.callIndex]}. Ringing for ${ring - (second-call) % ring}s more.`,
    Recovery: awake ? 'The occupant responded. No family calls were needed.'
      : answer !== undefined ? `${chain?.ackBy} answered. The call sequence stopped.`
      : 'Nobody answered. The demo stops here. No emergency number was dialled.',
  }[stage]

  return <main className="raw-view visitor" data-stage={stage}>
    <header className="raw-line">
      <h1>Angithi Guardian</h1>
      <a href="?" className="btn btn--ghost">Exit demo</a>
    </header>
    <p className="raw-note">Interactive demo · Simulated in this browser · No real phone calls</p>
    <div className="raw-controls">
      <strong>{done ? 'Demo complete' : clock(second)} · {stage}</strong>
      {!done && <button onClick={() => setPaused(!paused)}>{paused ? 'Resume' : 'Pause'}</button>}
      <button onClick={restart}>Restart</button>
      <button aria-pressed={voice} onClick={() => setVoice(!voice)}>Voice {voice ? 'on' : 'off'}</button>
    </div>
    <p className="demo-guide">{guide}</p>
    <div className="night-grid">
      <NightRoom stage={stage} awake={awake ? stamp(answer) : undefined} chain={chain}
        online elapsed voice={voice && !paused} respond={async () => {
          setAnswer(second)
          setPaused(false)
        }} />
      <section className="raw-panel">
        <div className="raw-line"><strong>Simulated MQ-2</strong><span>Raw ADC counts</span></div>
        <div className="raw-line raw-value">
          <b>{values.at(-1)?.rawAdc}</b><em>{stage}</em>
        </div>
        <Trace rows={values} elapsed />
      </section>
    </div>
    <div className="evidence">
      <b>What happened</b>
      <span>Room actions and readings are illustrative. No CO measurement or safety clearance.</span>
      <a href="https://youtu.be/2RBTKclk8K0" target="_blank" rel="noreferrer">Watch the real phone test ↗</a>
    </div>
    <section className="raw-events" aria-label="Demo events">
      {events.filter(([t]) => t <= second && t < end).map(([t, text]) =>
        <div className="raw-line" key={t}><small>{clock(t)}</small>{text}</div>)}
      {second >= end && <div className="raw-line"><small>{clock(end)}</small>{guide}</div>}
    </section>
  </main>
}
