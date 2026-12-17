import { Ramp, Status } from '../components/bits'
import { houseSummary, onRamp, STATE_LABEL } from '../levels'
import type { House, Room } from '../types'

function RoomCard({ room }: { room: Room }) {
  const reading = onRamp(room.state) && room.ppm !== null
  return (
    <a className="room" data-state={room.state} href={`#/room/${room.id}`}>
      <h3>{room.name}{room.isYou && <span className="you"> (you)</span>}</h3>
      <p className="figure">
        {reading ? (
          <>
            {room.ppm}
            <small>ppm</small>
          </>
        ) : (
          STATE_LABEL[room.state]
        )}
      </p>
      <Ramp room={room} />
      <Status state={room.state} />
      <p className="note">{room.note}</p>
    </a>
  )
}

export function Overview({ house, me, onPresence }: { house: House; me: string | null; onPresence: (name: string, home: boolean) => void }) {
  const mine = house.members.find(m => m.name === me)
  const summary = houseSummary(house.rooms)
  return (
    <section className="screen" aria-labelledby="house-title">
      <div>
        <h2 id="house-title" className="screen-title">{house.name}</h2>
        <Status state={summary.state}>{summary.text}</Status>
        <p className="muted">
          Tonight is a {house.tonightRisk} risk night, {house.outsideC}°C outside
        </p>
        <p className="more-links">
          <a href="#/alerts">Alerts and calls</a>
          <a href="#/states">What each room state means</a>
        </p>
      </div>

      {house.rooms.length === 0 ? (
        <div className="empty">
          <p>No rooms yet. Plug in a device and add its room to start watching it.</p>
          <a className="btn btn--primary" href="#/setup">Add a room</a>
        </div>
      ) : (
        <div className="rooms">
          {house.rooms.map(r => (
            <RoomCard key={r.id} room={r} />
          ))}
        </div>
      )}

      <div>
        <h3 className="label">Who is home</h3>
        <ul className="members">
          {house.members.map(m => (
            <li key={m.name}>
              {m.name}, {m.home ? 'home' : 'away'}
            </li>
          ))}
        </ul>
        {house.admin && house.rooms.length > 0 && <a className="btn btn--ghost presence" href="#/setup">Add a room</a>}
        {mine && (
          <button className="btn btn--ghost presence" type="button" onClick={() => onPresence(mine.name, !mine.home)}>
            {mine.home ? 'I’m leaving home' : 'I’m home now'}
          </button>
        )}
      </div>
    </section>
  )
}
