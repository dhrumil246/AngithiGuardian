import { useCallback, useEffect, useRef, useState } from 'react'
import { DEMO_PPM, PAPA_ID, sampleHouse } from './mock'
import { ACT_PPM, CALL_PPM, minutesToDanger, stateFromPpm } from './levels'
import { api, ApiError } from './api'
import { config, POLL_MS } from './config'
import type { House, Room, Step } from './types'

export type Load =
  | { status: 'loading' }
  | { status: 'signedOut' }
  | { status: 'noHouse'; message: string }
  | { status: 'error'; message: string }
  | { status: 'ready'; house: House }

/** Sample mode only: applies one CO reading the way the device and backend would. */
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
  if (state === 'watch') note = falling ? 'Falling, window open' : mins ? `Unsafe in about ${mins} min` : 'CO rising'
  if (state === 'act') note = falling ? 'Falling, window open' : 'Window opened, fan on, heater off'
  if (state === 'danger') note = acknowledged ? 'Someone is going to the room' : 'Calling Rahul now'
  if (state === 'safe' && acted) note = 'Back to safe, window still open'

  return { ...room, ppm, trend, state, note, vent: acted ? 'open' : room.vent, fan: acted, heater: acted ? false : room.heater, deviceDid, alerted }
}

export function useHouse() {
  const [load, setLoad] = useState<Load>({ status: 'loading' })
  const [demoRunning, setDemoRunning] = useState(false)
  const [actionError, setActionError] = useState('')
  const [lastOk, setLastOk] = useState(0)
  const ack = useRef(false)

  const fetchHouse = useCallback(async () => {
    if (!config.live) {
      await new Promise(r => setTimeout(r, 400))
      setLoad(l => (l.status === 'ready' ? l : { status: 'ready', house: sampleHouse() }))
      return
    }
    try {
      setLoad({ status: 'ready', house: await api.house() })
      setLastOk(Date.now())
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setLoad({ status: 'signedOut' })
      else if (e instanceof ApiError && (e.status === 403 || e.status === 404)) setLoad({ status: 'noHouse', message: e.message })
      // Keep showing the last good data on a failed poll; only an empty screen turns into the error state.
      else setLoad(l => (l.status === 'ready' ? l : { status: 'error', message: e instanceof Error ? e.message : 'Could not reach the house' }))
    }
  }, [])

  useEffect(() => {
    const first = setTimeout(fetchHouse, 0)
    if (!config.live) return () => clearTimeout(first)
    const timer = setInterval(fetchHouse, POLL_MS)
    return () => {
      clearTimeout(first)
      clearInterval(timer)
    }
  }, [fetchHouse])

  const reload = useCallback(() => {
    setLoad({ status: 'loading' })
    fetchHouse()
  }, [fetchHouse])

  const updateRoom = useCallback((id: string, fn: (r: Room) => Room) => {
    setLoad(l => (l.status === 'ready' ? { ...l, house: { ...l.house, rooms: l.house.rooms.map(r => (r.id === id ? fn(r) : r)) } } : l))
  }, [])

  /** Live: send to the backend, then refresh. Sample: change the room locally. True when it went through. */
  const act = useCallback(
    async (live: () => Promise<unknown>, sample: () => void) => {
      setActionError('')
      if (!config.live) {
        sample()
        return true
      }
      try {
        await live()
        await fetchHouse()
        return true
      } catch (e) {
        setActionError(e instanceof Error ? e.message : 'That did not go through. Try again.')
        return false
      }
    },
    [fetchHouse],
  )

  const runDemo = useCallback(() => {
    if (demoRunning || config.live) return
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

  const acknowledge = (id: string) =>
    act(
      () => api.acknowledge(id),
      () => {
        ack.current = true
        updateRoom(id, r => applyReading({ ...r, trend: r.trend.slice(0, -1) }, r.ppm ?? 0, false, true))
      },
    )
  const openVent = (id: string) => act(() => api.openVent(id), () => updateRoom(id, r => ({ ...r, vent: 'open' })))
  const selfTest = (id: string) => act(() => api.selfTest(id), () => undefined)
  const runFan = (id: string) => act(() => api.fan(id), () => updateRoom(id, r => ({ ...r, fan: true })))
  const heaterOn = (id: string) => act(() => api.heater(id), () => updateRoom(id, r => ({ ...r, heater: true })))
  const setPresence = (name: string, home: boolean) =>
    act(
      () => api.presence(home),
      () => setLoad(l => (l.status === 'ready' ? { ...l, house: { ...l.house, members: l.house.members.map(m => (m.name === name ? { ...m, home } : m)) } } : l)),
    )

  return { load, reload, fetchHouse, runDemo, demoRunning, acknowledge, openVent, selfTest, runFan, heaterOn, setPresence, actionError, lastOk }
}
