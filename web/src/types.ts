export type RoomState = 'safe' | 'watch' | 'act' | 'danger' | 'offline' | 'fault' | 'warming' | 'test'

export interface HealthItem {
  part: string
  ok: boolean
  status: string
  detail: string
}

export interface Step {
  label: string
  detail?: string
  /** done = happened, now = in progress, next = queued, waiting = needs a person */
  status: 'done' | 'now' | 'next' | 'waiting'
}

export interface Room {
  id: string
  name: string
  sleepers: string[]
  isYou?: boolean
  state: RoomState
  /** null when the device sends no reading (offline, fault, warming up) */
  ppm: number | null
  /** last readings, oldest first, one per minute */
  trend: number[]
  note: string
  door: 'open' | 'closed'
  angithi: 'lit' | 'off'
  vent: 'open' | 'closed'
  fan: boolean
  heater: boolean
  lastSeen: string
  health: HealthItem[]
  lastSelfTest: string
  /** filled while the room is in act or danger */
  deviceDid: Step[]
  alerted: Step[]
}

export interface Member {
  name: string
  home: boolean
  room?: string
  phone?: string
}

export interface House {
  name: string
  tonightRisk: 'low' | 'medium' | 'high'
  outsideC: number
  rooms: Room[]
  members: Member[]
  /** the signed-in member, from the admin-set Cognito attribute */
  me?: string
  admin?: boolean
  /** Web Push public key; empty when phone alerts are not set up */
  pushKey?: string
}

/** One line in the alerts inbox (backend events table) */
export interface HouseEvent {
  at: number
  roomId: string
  kind: string
  detail: string
}
