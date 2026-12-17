import type { Room, RoomState } from './types'

/** CO thresholds in ppm, from home CO alarm practice. Tune after testing the sensor. */
export const WATCH_PPM = 35
export const ACT_PPM = 70
export const CALL_PPM = 150

export function stateFromPpm(ppm: number): RoomState {
  if (ppm >= CALL_PPM) return 'danger'
  if (ppm >= ACT_PPM) return 'act'
  if (ppm >= WATCH_PPM) return 'watch'
  return 'safe'
}

/** Step on the six-step heat ramp. The ramp marks CO and nothing else. */
export function rampStep(ppm: number): number {
  if (ppm >= CALL_PPM) return 6
  if (ppm >= 110) return 5
  if (ppm >= ACT_PPM) return 4
  if (ppm >= WATCH_PPM) return 3
  if (ppm >= 20) return 2
  return 1
}

export const STATE_LABEL: Record<RoomState, string> = {
  safe: 'Safe',
  watch: 'Watch',
  act: 'Act',
  danger: 'Danger',
  offline: 'Offline',
  fault: 'Fault',
  warming: 'Warming up',
  test: 'Test mode',
}

export const STATE_MEANING: Record<RoomState, string> = {
  safe: `Under ${WATCH_PPM} ppm`,
  watch: `${WATCH_PPM} to ${ACT_PPM} ppm, countdown shown`,
  act: `${ACT_PPM} to ${CALL_PPM} ppm, device protects the room`,
  danger: `Above ${CALL_PPM} ppm, calling people`,
  offline: 'No data, never shown as safe',
  fault: 'A part has failed',
  warming: 'New sensor burning in',
  test: 'Self-test running',
}

/** States with a live CO reading sit on the ramp; the rest stay off it. */
export function onRamp(state: RoomState): boolean {
  return state === 'safe' || state === 'watch' || state === 'act' || state === 'danger'
}

/** Minutes until CALL_PPM from a straight-line fit of the last readings; null when not rising. */
export function minutesToDanger(trend: number[]): number | null {
  const pts = trend.slice(-5)
  if (pts.length < 2) return null
  const n = pts.length
  const mx = (n - 1) / 2
  const my = pts.reduce((a, b) => a + b, 0) / n
  let num = 0
  let den = 0
  pts.forEach((y, x) => {
    num += (x - mx) * (y - my)
    den += (x - mx) ** 2
  })
  const slope = num / den
  const last = pts[n - 1]
  if (slope <= 0 || last >= CALL_PPM) return null
  return Math.ceil((CALL_PPM - last) / slope)
}

const word = (n: number) => ['no', 'one', 'two', 'three', 'four', 'five', 'six'].at(n) ?? String(n)

const ORDER: RoomState[] = ['danger', 'act', 'fault', 'offline', 'watch', 'warming', 'test', 'safe']

/** One line for the house banner, worst state first. */
export function houseSummary(rooms: Room[]): { state: RoomState; text: string } {
  const worst = ORDER.find(s => rooms.some(r => r.state === s)) ?? 'safe'
  const count = (s: RoomState) => rooms.filter(r => r.state === s).length
  const danger = count('danger')
  const act = count('act')
  const watch = count('watch')
  const check = count('fault') + count('offline')
  const unguarded = count('warming') + count('test')
  if (danger) return { state: 'danger', text: danger === 1 ? 'One room in danger' : `${word(danger)} rooms in danger` }
  if (act) return { state: 'act', text: 'The device is protecting a room' }
  const parts: string[] = []
  if (watch) parts.push(watch === 1 ? 'one room to watch' : `${word(watch)} rooms to watch`)
  if (check) parts.push(check === 1 ? 'one needs a check' : `${word(check)} need a check`)
  // Warming up or self-testing is not protecting yet: never let the banner call that safe.
  if (unguarded) parts.push(unguarded === 1 ? 'one is not protecting yet' : `${word(unguarded)} are not protecting yet`)
  if (parts.length) {
    const text = parts.join(', ')
    return { state: worst, text: text[0].toUpperCase() + text.slice(1) }
  }
  return { state: 'safe', text: 'Every room is safe' }
}

/** "Papa and Mummy" → "Papa and Mummy’s room"; "Bathroom" stays "Bathroom". */
export const roomTitle = (name: string) => (/room|kitchen/i.test(name) ? name : `${name}’s room`)
