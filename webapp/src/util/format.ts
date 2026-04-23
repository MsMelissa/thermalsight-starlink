/** `73.5` → "t = 73.5s (00:01:13)" — dual timestamp for Hazard Log cards. */
export function formatDualTimestamp(seconds: number): string {
  const s = Math.max(0, seconds)
  const mm = Math.floor(s / 60)
    .toString()
    .padStart(2, '0')
  const ss = Math.floor(s % 60)
    .toString()
    .padStart(2, '0')
  const hh = Math.floor(s / 3600)
    .toString()
    .padStart(2, '0')
  return `t = ${s.toFixed(1)}s (${hh}:${mm}:${ss})`
}

/** `73.5` → "01:13.5" — MM:SS.s for the Mission Clock primary readout. */
export function formatClock(seconds: number): string {
  const s = Math.max(0, seconds)
  const mm = Math.floor(s / 60)
    .toString()
    .padStart(2, '0')
  const ss = (s % 60).toFixed(1).padStart(4, '0')
  return `${mm}:${ss}`
}

/** Plain-English translation per spec §3 (operator-view). */
export function phaseLabel(phase: 'PATROL' | 'INVESTIGATE' | 'RETURN'): string {
  switch (phase) {
    case 'PATROL':
      return 'Routine Scan'
    case 'INVESTIGATE':
      return 'Checking Hotspot'
    case 'RETURN':
      return 'Returning to Base'
  }
}
