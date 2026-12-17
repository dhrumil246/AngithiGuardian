import { useState } from 'react'
import { Curve, Status, StepList } from '../components/bits'
import { roomTitle, STATE_LABEL } from '../levels'
import type { Member, Room } from '../types'

export function Emergency({ room, members, me, onGoing }: { room: Room; members: Member[]; me?: string; onGoing: () => Promise<boolean> }) {
  const [sent, setSent] = useState(false)
  const title = roomTitle(room.name)
  const going = sent || room.alerted.some(s => s.label === `${me} is going to the room` || s.label.startsWith('You are going'))
  // Phone numbers of the people asleep in that room, from the house list.
  const callable = members.filter(m => room.sleepers.includes(m.name) && m.phone && m.name !== me).slice(0, 2)
  const headline =
    room.state === 'danger' ? `Gas in ${title}` : room.state === 'act' ? `Gas rising in ${title}` : `${title}: ${STATE_LABEL[room.state]}`
  const reading = room.ppm === null ? 'no reading' : `${room.ppm} ppm`
  return (
    <section className="screen screen--alert" aria-labelledby="alert-title">
      <div>
        <Status state={room.state} />
        <h2 id="alert-title" className="screen-title">{headline}</h2>
      </div>
      <p className="figure big">
        {room.ppm === null ? 'No reading' : room.ppm}
        {room.ppm !== null && <small>ppm</small>}
      </p>
      <p className="muted" role="alert">{room.note}</p>
      <Curve trend={room.trend} label={`CO in ${title} over the last ${room.trend.length} minutes, now ${reading}`} />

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
        {callable.map(m => (
          <a key={m.name} className="btn btn--primary btn--wide" href={`tel:${m.phone}`}>Call {m.name}</a>
        ))}
        <button
          className="btn btn--ghost btn--wide"
          type="button"
          disabled={going}
          onClick={() => onGoing().then(setSent)}
        >
          {going ? 'Everyone knows you are going' : 'I’m going to the room'}
        </button>
        <a className="btn btn--ghost btn--wide" href="tel:112">Call 112, emergency</a>
        <a className="btn btn--ghost btn--wide" href={`#/room/${room.id}`}>See the room</a>
      </div>
    </section>
  )
}
