import { Ramp, Status } from '../components/bits'
import { STATE_MEANING } from '../levels'
import type { RoomState } from '../types'

const SAMPLE: { state: RoomState; ppm: number | null }[] = [
  { state: 'safe', ppm: 12 },
  { state: 'watch', ppm: 44 },
  { state: 'act', ppm: 120 },
  { state: 'danger', ppm: 182 },
  { state: 'offline', ppm: null },
  { state: 'fault', ppm: null },
  { state: 'warming', ppm: null },
  { state: 'test', ppm: null },
]

export function States() {
  return (
    <section className="screen screen--wide" aria-labelledby="states-title">
      <div>
        <a className="back" href="#/">All rooms</a>
        <h2 id="states-title" className="screen-title">What each room state means</h2>
      </div>
      <div className="states">
        {SAMPLE.map(s => (
          <div className="room" data-state={s.state} key={s.state}>
            <Status state={s.state} />
            <Ramp room={s} />
            <p className="note">{STATE_MEANING[s.state]}</p>
          </div>
        ))}
      </div>
    </section>
  )
}
