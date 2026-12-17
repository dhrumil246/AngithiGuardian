import { Curve, Status, StepList } from '../components/bits'
import { roomTitle } from '../levels'
import type { Room } from '../types'

export function Emergency({ room, onGoing }: { room: Room; onGoing: () => void }) {
  const first = room.sleepers[0] ?? 'the room'
  const going = room.alerted.some(s => s.label.startsWith('You are going'))
  return (
    <section className="screen screen--alert" aria-labelledby="alert-title" role="alert">
      <div>
        <Status state={room.state} />
        <h2 id="alert-title" className="screen-title">Gas in {roomTitle(room.name)}</h2>
      </div>
      <p className="figure big">
        {room.ppm}
        <small>ppm</small>
      </p>
      <p className="muted">{room.note}</p>
      <Curve trend={room.trend} label={`CO in ${roomTitle(room.name)} over the last ${room.trend.length} minutes, now ${room.ppm} ppm`} />

      {room.deviceDid.length > 0 && (
        <div>
          <h3 className="label">The device already</h3>
          <StepList steps={room.deviceDid} />
        </div>
      )}
      {room.alerted.length > 0 && (
        <div>
          <h3 className="label">Who has been alerted</h3>
          <StepList steps={room.alerted} />
        </div>
      )}

      <div className="actions">
        <a className="btn btn--primary btn--wide" href="tel:">Call {first}</a>
        <button className="btn btn--ghost btn--wide" type="button" onClick={onGoing} disabled={going}>
          {going ? 'Everyone knows you are going' : 'I’m going to the room'}
        </button>
        <a className="btn btn--ghost btn--wide" href="tel:">Call Sharma ji</a>
        <a className="btn btn--ghost btn--wide" href={`#/room/${room.id}`}>See the room</a>
      </div>
    </section>
  )
}
