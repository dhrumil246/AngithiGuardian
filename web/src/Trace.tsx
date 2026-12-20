type Point = { rawAdc: number, timestamp: string }

export default function Trace({ rows, elapsed = false }: { rows: Point[], elapsed?: boolean }) {
  const clock = (r: Point) => r.timestamp.slice(11, 19) + (elapsed ? '' : ' UTC')
  const values = rows.map(r => r.rawAdc)
  const low = Math.min(...values)
  const high = Math.max(...values)
  const span = Math.max(50, high - low)
  const points = values.map((v, i) => [
    10 + 580 * i / Math.max(1, values.length - 1),
    90 - (v - (low + high) / 2) * 150 / span,
  ])
  const end = points[points.length - 1]
  return <div>
    <div className="raw-line"><h2>Signal history</h2><small>{low} – {high} ADC</small></div>
    <svg viewBox="0 0 600 180" role="img" aria-label={values.length + ' samples, latest ' + values.at(-1)}>
      <defs><linearGradient id="fade" x2="0" y2="1">
        <stop stopColor="currentColor" stopOpacity=".32"/><stop offset="1" stopColor="currentColor" stopOpacity="0"/>
      </linearGradient></defs>
      {[15, 65, 115, 165].map(y => <path key={y} d={'M0 ' + y + 'h600'} stroke="#ffffff22" strokeDasharray="3 5"/>)}
      <polygon points={'10,180 ' + points.join(' ') + ' ' + end[0] + ',180'} fill="url(#fade)"/>
      <polyline points={points.join(' ')} fill="none" stroke="currentColor" strokeWidth="3" strokeLinejoin="round"/>
      <circle cx={end[0]} cy={end[1]} r="6" fill="currentColor"/>
    </svg>
    <small className="raw-line"><span>{clock(rows[0])}</span>{values.length} samples<span>{clock(rows[rows.length - 1])}</span></small>
  </div>
}
