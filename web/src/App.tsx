import { useEffect, useRef, useState } from 'react'
import { useHouse } from './useHouse'
import { Overview } from './screens/Overview'
import { Emergency } from './screens/Emergency'
import { Health, RoomDetail } from './screens/RoomDetail'
import { States } from './screens/States'
import { roomTitle } from './levels'

export const APP_NAME = 'Angithi Guardian'

/** Tiny hash router: #/, #/room/:id, #/room/:id/health, #/alert/:id, #/states */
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
  return hash.replace(/^#\/?/, '').split('/')
}

export default function App() {
  const { load, reload, runDemo, demoRunning, acknowledge, openVent } = useHouse()
  const [page, id, sub] = useRoute()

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
    if (page === 'room' && room && sub === 'health') body = <Health room={room} />
    else if (page === 'room' && room) body = <RoomDetail room={room} onOpenVent={() => openVent(room.id)} />
    else if (page === 'alert' && room) body = <Emergency room={room} onGoing={() => acknowledge(room.id)} />
    else if (page === 'states') body = <States />
    else body = <Overview house={load.house} />
  }

  return (
    <>
      <header className="bar">
        <a className="wordmark" href="#/">{APP_NAME}</a>
        <nav aria-label="Main">
          <a href="#/states">Room states</a>
          <button className="btn btn--ghost" type="button" onClick={runDemo} disabled={demoRunning || load.status !== 'ready'}>
            {demoRunning ? 'Test running' : 'Run the agarbatti test'}
          </button>
        </nav>
      </header>
      {danger && page !== 'alert' && (
        <a className="alert-strip" href={`#/alert/${danger.id}`} role="alert">
          Danger in {roomTitle(danger.name)}. Open the alert.
        </a>
      )}
      <main className="container">{body}</main>
    </>
  )
}
