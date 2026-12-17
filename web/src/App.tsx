import { useEffect, useRef, useState } from 'react'
import { useHouse } from './useHouse'
import { Overview } from './screens/Overview'
import { Emergency } from './screens/Emergency'
import { Health, RoomDetail } from './screens/RoomDetail'
import { States } from './screens/States'
import { roomTitle } from './levels'
import { SignIn } from './screens/SignIn'
import { config } from './config'
import { signOut } from './auth'
import { Alerts } from './screens/Alerts'
import { Setup } from './screens/Setup'

export const APP_NAME = 'Angithi Guardian'

/** Tiny hash router: #/, #/room/:id, #/room/:id/health, #/alert/:id, #/alerts, #/setup, #/states */
function useRoute() {
  const [hash, setHash] = useState(() => location.hash || '#/')
  useEffect(() => {
    const on = () => {
      setHash(location.hash || '#/')
      window.scrollTo(0, 0)
    }
    addEventListener('hashchange', on)
    return () => removeEventListener('hashchange', on)
  }, [])
  // After the new screen renders, move focus to its heading so screen readers hear the page change.
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    const h = document.querySelector<HTMLElement>('main h2')
    if (h) {
      h.tabIndex = -1
      h.focus({ preventScroll: true })
    }
  }, [hash])
  return hash.replace(/^#\/?/, '').split('/')
}

/** Re-renders every few seconds, for "not updated for" messages. */
function useNow(ms: number) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), ms)
    return () => clearInterval(t)
  }, [ms])
  return now
}

export default function App() {
  const { load, reload, fetchHouse, runDemo, demoRunning, acknowledge, openVent, selfTest, runFan, heaterOn, setPresence, actionError, lastOk } =
    useHouse()
  const [page, id, sub] = useRoute()
  const now = useNow(5000)
  // A failed poll keeps the last data on screen; past 15 s say so, so an old "safe" is never trusted.
  const staleFor = config.live && load.status === 'ready' && lastOk ? Math.floor((now - lastOk) / 1000) : 0
  const stale = staleFor > 15

  // A room entering danger takes over the screen once per episode.
  const lastDanger = useRef<string | null>(null)
  const danger = load.status === 'ready' ? load.house.rooms.find(r => r.state === 'danger') : undefined
  const dangerId = danger?.id ?? null
  useEffect(() => {
    if (dangerId && dangerId !== lastDanger.current) location.hash = `#/alert/${dangerId}`
    lastDanger.current = dangerId
  }, [dangerId])

  let body
  if (load.status === 'loading') {
    body = (
      <div className="screen" aria-busy="true" aria-label="Loading the house">
        <div className="skeleton skeleton--title" />
        <div className="rooms">
          {Array.from({ length: 4 }, (_, i) => <div className="room skeleton" key={i} />)}
        </div>
      </div>
    )
  } else if (load.status === 'signedOut') {
    body = <SignIn onSignedIn={reload} />
  } else if (load.status === 'noHouse') {
    body = (
      <div className="screen">
        <h2 className="screen-title">No house on this account yet</h2>
        <p className="muted">{load.message}. Ask your family admin to link your account to the house, then sign in again.</p>
        <button className="btn btn--ghost" type="button" onClick={() => signOut().then(fetchHouse)}>Sign out</button>
      </div>
    )
  } else if (load.status === 'error') {
    body = (
      <div className="screen">
        <h2 className="screen-title">Can’t reach the house</h2>
        <p className="muted">{load.message}. The devices keep protecting every room on their own; only this view is out of date.</p>
        <button className="btn btn--primary" type="button" onClick={reload}>Try again</button>
      </div>
    )
  } else {
    const room = load.house.rooms.find(r => r.id === id)
    if (page === 'room' && room && sub === 'health') body = <Health room={room} onSelfTest={() => selfTest(room.id)} />
    else if (page === 'room' && room)
      body = (
        <RoomDetail
          room={room}
          onOpenVent={() => openVent(room.id)}
          onFan={() => runFan(room.id)}
          onHeater={load.house.admin ? () => heaterOn(room.id) : undefined}
        />
      )
    else if (page === 'alert' && room)
      body = <Emergency room={room} members={load.house.members} me={load.house.me} onGoing={() => acknowledge(room.id)} />
    else if (page === 'states') body = <States />
    else if (page === 'alerts') body = <Alerts house={load.house} />
    else if (page === 'setup') body = <Setup admin={Boolean(load.house.admin)} onAdded={fetchHouse} />
    else body = <Overview house={load.house} me={load.house.me ?? null} onPresence={setPresence} />
  }

  return (
    <>
      <header className="bar">
        <a className="wordmark" href="#/">{APP_NAME}</a>
        <nav aria-label="Main">
          <a href="#/alerts">Alerts</a>
          <a href="#/states">Room states</a>
          {config.live ? (
            load.status !== 'signedOut' && (
              <button className="btn btn--ghost" type="button" onClick={() => signOut().then(fetchHouse)}>Sign out</button>
            )
          ) : (
            <button className="btn btn--ghost" type="button" onClick={runDemo} disabled={demoRunning || load.status !== 'ready'}>
              {demoRunning ? 'Test running' : 'Run the agarbatti test'}
            </button>
          )}
        </nav>
      </header>
      {danger && page !== 'alert' && (
        <div role="alert">
          <a className="alert-strip" href={`#/alert/${danger.id}`}>
            Danger in {roomTitle(danger.name)}. Open the alert.
          </a>
        </div>
      )}
      {actionError && (
        <p className="action-error" role="alert">{actionError}</p>
      )}
      {stale && (
        <p className="stale" role="status">
          Not updated for {staleFor < 120 ? `${staleFor} seconds` : `${Math.floor(staleFor / 60)} minutes`}. This view may be out of date; the devices keep protecting every room.
        </p>
      )}
      <main className="container" data-stale={stale || undefined}>{body}</main>
      {!config.live && <p className="mode-note">Sample data. Set the API in web/.env.local to see your house.</p>}
    </>
  )
}
