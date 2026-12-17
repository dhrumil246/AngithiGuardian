import type { JSX, ReactNode } from 'react'
import { ACT_PPM, CALL_PPM, onRamp, rampStep, STATE_LABEL } from '../levels'
import type { Room, RoomState, Step } from '../types'

const PATHS: Record<RoomState | 'check', JSX.Element> = {
  safe: <><circle cx="10" cy="10" r="8" /><path d="M6 10.5l2.6 2.6L14 7.5" /></>,
  watch: <><path d="M10 2.5l8 14.5H2z" /><path d="M10 8v4M10 14.5v.5" /></>,
  act: <><rect x="2.5" y="2.5" width="15" height="15" rx="3" /><path d="M7 10h6M10 7v6" /></>,
  danger: <><path d="M10 1.5l8.5 8.5-8.5 8.5L1.5 10z" /><path d="M10 6v5M10 13.5v.5" /></>,
  offline: <><circle cx="10" cy="10" r="8" strokeDasharray="3 3" /><path d="M6 6l8 8" /></>,
  fault: <><rect x="2.5" y="2.5" width="15" height="15" rx="1" /><path d="M10 6v5M10 13.5v.5" /></>,
  warming: <path d="M5 2.5h10M5 17.5h10M6 2.5c0 5 8 5 8 7.5s-8 2.5-8 7.5M14 2.5c0 5-8 5-8 7.5" />,
  test: <><rect x="2.5" y="2.5" width="15" height="15" rx="3" strokeDasharray="3 2.5" /><path d="M7 10h6" /></>,
  check: <><path d="M10 2.5l8 14.5H2z" /><path d="M10 8v4M10 14.5v.5" /></>,
}

export function Glyph({ kind }: { kind: RoomState | 'check' }) {
  return (
    <svg className="glyph" viewBox="0 0 20 20" aria-hidden="true">
      {PATHS[kind]}
    </svg>
  )
}

export function Status({ state, children }: { state: RoomState; children?: ReactNode }) {
  return (
    <p className="status">
      <Glyph kind={state} />
      <span>{children ?? STATE_LABEL[state]}</span>
    </p>
  )
}

export function Ramp({ room }: { room: Pick<Room, 'state' | 'ppm'> }) {
  if (!onRamp(room.state) || room.ppm === null) return <div className="ramp-none" aria-hidden="true" />
  return (
    <div className="ramp" data-step={rampStep(room.ppm)} aria-hidden="true">
      <i /><i /><i /><i /><i /><i />
    </div>
  )
}

const STEP_GLYPH: Record<Step['status'], RoomState | 'check'> = { done: 'safe', now: 'act', next: 'test', waiting: 'check' }

export function StepList({ steps }: { steps: Step[] }) {
  return (
    <ul className="checks">
      {steps.map(s => (
        <li key={s.label} data-status={s.status}>
          <Glyph kind={STEP_GLYPH[s.status]} />
          <div>
            {s.label}
            {s.detail && <span>{s.detail}</span>}
          </div>
        </li>
      ))}
    </ul>
  )
}

/** CO over the last readings; each segment takes the ramp colour of where it ends. */
export function Curve({ trend, label }: { trend: number[]; label: string }) {
  const W = 340
  const H = 140
  const top = Math.max(200, ...trend)
  const x = (i: number) => 10 + (i / Math.max(1, trend.length - 1)) * (W - 20)
  const y = (v: number) => 120 - (v / top) * 100
  const last = trend.length - 1
  return (
    <svg className="curve" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      <line className="grid" x1="10" x2={W - 10} y1={y(ACT_PPM)} y2={y(ACT_PPM)} />
      <line className="grid" x1="10" x2={W - 10} y1={y(CALL_PPM)} y2={y(CALL_PPM)} />
      <text x="10" y={y(ACT_PPM) - 5}>{ACT_PPM} ppm, device acts</text>
      <text x="10" y={y(CALL_PPM) - 5}>{CALL_PPM} ppm, family called</text>
      {trend.slice(1).map((v, i) => (
        <line key={i} className={`h${rampStep(v)}`} x1={x(i)} y1={y(trend[i])} x2={x(i + 1)} y2={y(v)} />
      ))}
      {last >= 0 && <circle cx={x(last)} cy={y(trend[last])} r="5" />}
      <text x="10" y="134">{trend.length} min ago</text>
      <text x={W - 10} y="134" textAnchor="end">now</text>
    </svg>
  )
}
