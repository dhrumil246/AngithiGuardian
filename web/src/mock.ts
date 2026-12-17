// Sample household used until the backend API exists. Swap getHouse() in api.ts for the real call.
import type { HealthItem, House, HouseEvent, Room } from './types'

const flat = (v: number, n = 30) => Array.from({ length: n }, (_, i) => v + ((i * 7) % 3) - 1)

const allWorking = (ppm: string): HealthItem[] => [
  { part: 'CO sensor (ZE07)', ok: true, status: 'Working', detail: `${ppm}, a reading every second` },
  { part: 'Smoke and LPG (MQ-2)', ok: true, status: 'Working', detail: 'Baseline stable' },
  { part: 'Door sensor', ok: true, status: 'Working', detail: 'Closed' },
  { part: 'Angithi sensor', ok: true, status: 'Working', detail: 'No flame' },
  { part: 'Vent servo', ok: true, status: 'Working', detail: 'Opened and closed in test, confirmed by the flap switch' },
  { part: 'Fan', ok: true, status: 'Working', detail: 'Ran 3 s in test' },
  { part: 'Heater relay', ok: true, status: 'Working', detail: 'Clicked in test' },
  { part: 'Speaker', ok: true, status: 'Working', detail: 'Test phrase played' },
  { part: '“I’m awake” button', ok: true, status: 'Working', detail: 'Pressed in the last test' },
  { part: 'Battery', ok: true, status: '92%', detail: 'Mains power on' },
  { part: 'Wi-Fi', ok: true, status: 'Strong', detail: '-58 dBm' },
]

const base = (r: Partial<Room> & Pick<Room, 'id' | 'name' | 'state'>): Room => ({
  sleepers: [],
  ppm: null,
  trend: [],
  note: '',
  door: 'closed',
  angithi: 'off',
  vent: 'closed',
  fan: false,
  heater: false,
  lastSeen: '2 s ago',
  health: allWorking('reading normally'),
  lastSelfTest: 'Today at 9:00 PM',
  deviceDid: [],
  alerted: [],
  ...r,
})

export const PAPA_ID = 'papa'

export const sampleHouse = (): House => ({
  name: 'Sharma house',
  tonightRisk: 'high',
  outsideC: 4,
  me: 'Rahul',
  admin: true,
  pushKey: '',
  members: [
    { name: 'Papa', home: true, room: PAPA_ID },
    { name: 'Mummy', home: true, room: PAPA_ID },
    { name: 'Dadi', home: true, room: 'dadi' },
    { name: 'Rahul', home: false, room: 'rahul' },
  ],
  rooms: [
    base({
      id: PAPA_ID,
      name: 'Papa and Mummy',
      sleepers: ['Papa', 'Mummy'],
      state: 'safe',
      ppm: 12,
      trend: flat(11),
      note: 'Both asleep, window closed',
      heater: true,
      health: [
        ...allWorking('12 ppm'),
      ].map(h => (h.part.startsWith('Smoke') ? { ...h, ok: false, status: 'Check', detail: 'Baseline drifting, recalibrate this week' } : h)),
    }),
    base({
      id: 'dadi',
      name: 'Dadi’s room',
      sleepers: ['Dadi'],
      state: 'watch',
      ppm: 41,
      trend: [...flat(14, 22), 18, 22, 26, 29, 32, 35, 38, 41],
      note: 'Door closed, angithi lit',
      angithi: 'lit',
      health: allWorking('41 ppm'),
    }),
    base({
      id: 'rahul',
      name: 'Rahul’s room',
      sleepers: ['Rahul'],
      isYou: true,
      state: 'safe',
      ppm: 8,
      trend: flat(8),
      note: 'You are away. Calls come to you.',
      door: 'open',
      health: allWorking('8 ppm'),
    }),
    base({
      id: 'bathroom',
      name: 'Bathroom',
      state: 'fault',
      note: 'CO sensor sent nothing for 6 min. Check the cable.',
      health: allWorking('').map(h =>
        h.part.startsWith('CO sensor') ? { ...h, ok: false, status: 'No data', detail: 'Nothing received for 6 min' } : h,
      ),
    }),
    base({
      id: 'kitchen',
      name: 'Kitchen',
      state: 'warming',
      note: 'New sensor, ready in 6 h. Not yet protecting.',
      health: allWorking('').map(h =>
        h.part.startsWith('CO sensor') ? { ...h, ok: false, status: 'Warming up', detail: 'Ready in 6 h' } : h,
      ),
    }),
    base({
      id: 'guest',
      name: 'Guest room',
      state: 'offline',
      note: 'Last seen 22 min ago. Not counted as safe.',
      lastSeen: '22 min ago',
    }),
  ],
})

/** The demo: an agarbatti under the jar heats Papa's room, the device acts, family is called, then it clears. */
export const DEMO_PPM = [12, 18, 26, 38, 52, 66, 82, 104, 128, 156, 182, 150, 110, 74, 44, 22, 14]

/** Sample alerts inbox: last night, newest first. */
export function sampleEvents(): HouseEvent[] {
  const at = (h: number, m: number) => {
    const d = new Date()
    d.setDate(d.getDate() - (h < 12 ? 0 : 1))
    d.setHours(h, m, 0, 0)
    return d.getTime()
  }
  return [
    { at: at(6, 40), roomId: 'bathroom', kind: 'state', detail: 'safe to fault: CO sensor not responding' },
    { at: at(2, 19), roomId: PAPA_ID, kind: 'state', detail: 'act to safe at 18 ppm' },
    { at: at(2, 9), roomId: PAPA_ID, kind: 'ack', detail: 'Rahul pressed 1 on the call and is going' },
    { at: at(2, 7), roomId: PAPA_ID, kind: 'call', detail: 'Rahul: Calling now' },
    { at: at(2, 6), roomId: PAPA_ID, kind: 'escalation', detail: 'Started calling family' },
    { at: at(2, 6), roomId: PAPA_ID, kind: 'state', detail: 'act to danger at 152 ppm' },
    { at: at(2, 1), roomId: PAPA_ID, kind: 'state', detail: 'watch to act at 74 ppm' },
    { at: at(21, 0), roomId: 'dadi', kind: 'selftest', detail: 'Self-test passed' },
    { at: at(22, 40), roomId: PAPA_ID, kind: 'state', detail: 'Door closed, angithi lit: bedtime warning played' },
  ].sort((a, b) => b.at - a.at)
}
