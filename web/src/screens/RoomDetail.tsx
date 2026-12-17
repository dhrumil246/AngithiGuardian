import { Curve, Glyph, Ramp, Status } from '../components/bits'
import { onRamp, roomTitle } from '../levels'
import type { Room } from '../types'

type Controls = { onOpenVent: () => void; onFan: () => void; onHeater?: () => void }

export function RoomDetail({ room, onOpenVent, onFan, onHeater }: { room: Room } & Controls) {
  const alarm = room.state === 'act' || room.state === 'danger'
  const reading = onRamp(room.state) && room.ppm !== null
  return (
    <section className="screen" aria-labelledby="room-title">
      <div>
        <a className="back" href="#/">All rooms</a>
        <h2 id="room-title" className="screen-title">{roomTitle(room.name)}</h2>
        <Status state={room.state} />
        <p className="muted">{room.note}</p>
      </div>

      {reading ? (
        <>
          <p className="figure big">
            {room.ppm}
            <small>ppm</small>
          </p>
          <Ramp room={room} />
          <Curve trend={room.trend} label={`CO over the last ${room.trend.length} minutes, now ${room.ppm} ppm`} />
        </>
      ) : (
        <div className="empty">
          <p>No CO reading from this room right now. Last seen {room.lastSeen}.</p>
          <a className="btn btn--ghost" href={`#/room/${room.id}/health`}>Check the device</a>
        </div>
      )}

      <table className="facts">
        <caption className="visually-hidden">Room sensors and device state</caption>
        <tbody>
          <tr><th scope="row">Sleeping here</th><td>{room.sleepers.length ? room.sleepers.join(' and ') : 'Nobody'}</td></tr>
          <tr><th scope="row">Door</th><td>{room.door === 'open' ? 'Open' : 'Closed'}</td></tr>
          <tr><th scope="row">Angithi</th><td>{room.angithi === 'lit' ? 'Lit' : 'Off'}</td></tr>
          <tr><th scope="row">Window vent</th><td>{room.vent === 'open' ? 'Open' : 'Closed'}</td></tr>
          <tr><th scope="row">Fan</th><td>{room.fan ? 'On' : 'Off'}</td></tr>
          <tr><th scope="row">Heater</th><td>{room.heater ? 'On' : 'Off'}</td></tr>
        </tbody>
      </table>

      <div className="actions">
        <button className="btn btn--primary btn--wide" type="button" onClick={onOpenVent} disabled={room.vent === 'open'}>
          {room.vent === 'open' ? 'Window vent is open' : 'Open the window vent'}
        </button>
        <button className="btn btn--ghost btn--wide" type="button" onClick={onFan} disabled={room.fan}>
          {room.fan ? 'Fan is on' : 'Run the fan for 10 minutes'}
        </button>
        {onHeater && !room.heater && (
          <button className="btn btn--ghost btn--wide" type="button" onClick={onHeater} disabled={alarm}>
            {alarm ? 'Heater stays off until the air is safe' : 'Turn the heater back on'}
          </button>
        )}
        <a className="btn btn--ghost btn--wide" href={`#/room/${room.id}/health`}>
          <Glyph kind={room.health.length > 0 && room.health.every(h => h.ok) ? 'safe' : 'check'} />
          Device health
        </a>
      </div>
    </section>
  )
}

export function Health({ room, onSelfTest }: { room: Room; onSelfTest: () => void }) {
  const passed = room.health.filter(h => h.ok).length
  return (
    <section className="screen" aria-labelledby="health-title">
      <div>
        <a className="back" href={`#/room/${room.id}`}>{roomTitle(room.name)}</a>
        <h2 id="health-title" className="screen-title">Device health</h2>
        <p className="muted">
          Last self-test {room.lastSelfTest.toLowerCase()}. {passed} of {room.health.length} parts passed. Last seen {room.lastSeen}.
        </p>
      </div>
      <table className="health">
        <thead>
          <tr><th scope="col">Part</th><th scope="col">Status</th></tr>
        </thead>
        <tbody>
          {room.health.map(h => (
            <tr key={h.part} data-ok={h.ok}>
              <td>{h.part}</td>
              <td>
                <span className="ok"><Glyph kind={h.ok ? 'safe' : 'check'} />{h.status}</span>
                <span>{h.detail}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="btn btn--ghost btn--wide" type="button" onClick={onSelfTest}>Run full self-test</button>
    </section>
  )
}
