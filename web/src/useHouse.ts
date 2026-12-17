import { useCallback, useEffect, useRef, useState } from 'react'
import { DEMO_PPM, PAPA_ID, sampleHouse } from './mock'
import { ACT_PPM, CALL_PPM, minutesToDanger, stateFromPpm } from './levels'
import type { House, Room, Step } from './types'

/** Replace with the API Gateway call once the backend exists. */
async function getHouse(): Promise<House> {
  await new Promise(r => setTimeout(r, 500))
  return sampleHouse()
}

type Load = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ready'; house: House }

/** Applies one new CO reading to a room the way the device and Lambda would. */
function applyReading(room: Room, ppm: number, falling: boolean, acknowledged: boolean): Room {
  const trend = [...room.trend.slice(-29), ppm]
  const state = stateFromPpm(ppm)
  const acted = room.vent === 'open' || ppm >= ACT_PPM
  const called = room.alerted.length > 0 || ppm >= CALL_PPM

  const deviceDid: Step[] = acted
    ? [
        { label: 'Woke the room in Hindi', detail: '“उठिए! कमरे में ज़हरीली गैस है”', status: 'done' },
        { label: 'Opened the window', detail: 'Confirmed by the flap switch', status: 'done' },
        { label: 'Turned the fan on and the heater off', status: 'done' },
        { label: 'Papa has not pressed “I’m awake”', detail: 'Waiting for a press', status: acknowledged ? 'done' : 'waiting' },
      ]
    : []

  const alerted: Step[] = called
    ? acknowledged
      ? [
          { label: 'Dadi’s room speaker', detail: 'Played', status: 'done' },
          { label: 'You are going to the room', detail: 'Calls stopped', status: 'done' },
        ]
      : [
          { label: 'Dadi’s room speaker', detail: 'Played', status: 'done' },
          { label: 'Rahul', detail: 'Calling now', status: 'now' },
          { label: 'Sharma ji, neighbour', detail: 'Next, if nobody answers in 2 min', status: 'next' },
        ]
    : []

  const mins = minutesToDanger(trend)
  let note = 'Both asleep, window closed'
  if (state === 'watch' && !falling) note = mins ? `Unsafe in about ${mins} min` : 'CO rising'
  if (state === 'act') note = falling ? 'Falling, window open' : 'Window opened, fan on, heater off'
  if (state === 'danger') note = acknowledged ? 'Someone is going to the room' : 'Calling Rahul now'
  if (state === 'watch' && falling) note = 'Falling, window open'
  if (state === 'safe' && acted) note = 'Back to safe, window still open'

  return {
    ...room,
    ppm,
    trend,
    state,
    note,
    vent: acted ? 'open' : room.vent,
    fan: acted,
    heater: acted ? false : room.heater,
    deviceDid,
    alerted,
  }
}

export function useHouse() {
  const [load, setLoad] = useState<Load>({ status: 'loading' })
  const [demoRunning, setDemoRunning] = useState(false)
  const ack = useRef(false)

  const fetchHouse = useCallback(() => {
    getHouse()
      .then(house => setLoad({ status: 'ready', house }))
      .catch((e: unknown) => setLoad({ status: 'error', message: e instanceof Error ? e.message : 'Could not reach the house' }))
  }, [])

  useEffect(fetchHouse, [fetchHouse])

  const reload = useCallback(() => {
    setLoad({ status: 'loading' })
    fetchHouse()
  }, [fetchHouse])

  const updateRoom = useCallback((id: string, fn: (r: Room) => Room) => {
    setLoad(l => (l.status === 'ready' ? { ...l, house: { ...l.house, rooms: l.house.rooms.map(r => (r.id === id ? fn(r) : r)) } } : l))
  }, [])

  const runDemo = useCallback(() => {
    if (demoRunning) return
    setDemoRunning(true)
    ack.current = false
    const fast = matchMedia('(prefers-reduced-motion: reduce)').matches
    const peak = DEMO_PPM.indexOf(Math.max(...DEMO_PPM))
    DEMO_PPM.forEach((ppm, i) => {
      setTimeout(() => {
        updateRoom(PAPA_ID, r => applyReading(r, ppm, i > peak, ack.current))
        if (i === DEMO_PPM.length - 1) setDemoRunning(false)
      }, i * (fast ? 300 : 1100))
    })
  }, [demoRunning, updateRoom])

  const acknowledge = useCallback(
    (id: string) => {
      ack.current = true
      updateRoom(id, r => applyReading({ ...r, trend: r.trend.slice(0, -1) }, r.ppm ?? 0, false, true))
    },
    [updateRoom],
  )

  const openVent = useCallback((id: string) => updateRoom(id, r => ({ ...r, vent: 'open' })), [updateRoom])

  return { load, reload, runDemo, demoRunning, acknowledge, openVent }
}
