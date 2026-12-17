import { useEffect, useState } from 'react'
import { api } from '../api'
import { config } from '../config'
import { roomTitle } from '../levels'
import { sampleEvents } from '../mock'
import { enablePush, pushEnabled, pushSupported } from '../push'
import type { House, HouseEvent } from '../types'

const KIND: Record<string, string> = {
  state: 'Room changed', call: 'Call', ack: 'Answered', escalation: 'Calling family', vent: 'Window vent',
  fan: 'Fan', heater: 'Heater', selftest: 'Self-test', offline: 'Device offline', setup: 'New room',
}

const day = (at: number) => new Date(at).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })
const time = (at: number) => new Date(at).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })

function PhoneAlerts({ pushKey }: { pushKey?: string }) {
  const [on, setOn] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    pushEnabled(pushKey).then(setOn)
  }, [pushKey])
  if (!config.live || !pushKey) return <p className="muted">Phone alerts turn on once the backend has push keys.</p>
  if (on) return <p className="muted">Alerts are on for this phone.</p>
  return (
    <div className="actions">
      <button
        className="btn btn--primary btn--wide"
        type="button"
        disabled={busy || !pushSupported()}
        onClick={() => {
          setBusy(true)
          setError('')
          enablePush(pushKey)
            .then(() => setOn(true))
            .catch(e => setError(e instanceof Error ? e.message : 'Could not turn alerts on'))
            .finally(() => setBusy(false))
        }}
      >
        Turn on alerts on this phone
      </button>
      {!pushSupported() && <p className="muted">On iPhone, add the app to the Home Screen first, then open it from there.</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </div>
  )
}

export function Alerts({ house }: { house: House }) {
  const [events, setEvents] = useState<HouseEvent[] | null>(config.live ? null : sampleEvents())
  const [error, setError] = useState('')
  useEffect(() => {
    if (!config.live) return
    const load = () =>
      api
        .events()
        .then(list => {
          setEvents(list)
          setError('')
        })
        .catch(e => setError(e instanceof Error ? e.message : 'Could not load alerts'))
    load()
    const timer = setInterval(load, 10000)  // keep up during an incident
    return () => clearInterval(timer)
  }, [])
  const name = (id: string) => roomTitle(house.rooms.find(r => r.id === id)?.name ?? id)

  const days: [string, HouseEvent[]][] = []
  for (const e of events ?? []) {
    const d = day(e.at)
    if (days.at(-1)?.[0] !== d) days.push([d, []])
    days.at(-1)![1].push(e)
  }

  return (
    <section className="screen" aria-labelledby="alerts-title">
      <div>
        <a className="back" href="#/">All rooms</a>
        <h2 id="alerts-title" className="screen-title">Alerts</h2>
        <p className="muted">Everything the devices did and who answered, newest first.</p>
      </div>
      <PhoneAlerts pushKey={house.pushKey} />
      {error && <p className="form-error" role="alert">{error}</p>}
      {events === null && !error && <div className="skeleton skeleton--title" aria-busy="true" aria-label="Loading alerts" />}
      {events?.length === 0 && <div className="empty"><p>No alerts yet. Quiet nights show up here as nothing at all.</p></div>}
      {days.map(([d, list]) => (
        <div key={d}>
          <h3 className="label">{d}</h3>
          <ol className="events">
            {list.map(e => (
              <li key={`${e.at}${e.roomId}${e.detail}`} data-kind={e.kind}>
                <time dateTime={new Date(e.at).toISOString()}>{time(e.at)}</time>
                <div>
                  <strong>{name(e.roomId)}</strong> {KIND[e.kind] ?? e.kind}
                  <span>{e.detail.charAt(0).toUpperCase() + e.detail.slice(1)}</span>
                </div>
              </li>
            ))}
          </ol>
        </div>
      ))}
    </section>
  )
}
