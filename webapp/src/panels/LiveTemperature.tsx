import type { TelemetryPayload } from '../types/events'
import { CRITICAL_RED, NVIDIA_GREEN } from '../theme/tokens'

interface Props {
  telemetry: TelemetryPayload | null
}

const CRITICAL_THRESHOLD_C = 85
const EXTREME_AMBIENT_F = 100

export default function LiveTemperature({ telemetry }: Props) {
  const hot = telemetry?.hot_rack ?? null
  const temp = hot?.temperature_c ?? null
  const isCritical = temp !== null && temp >= CRITICAL_THRESHOLD_C
  const color = isCritical ? CRITICAL_RED : NVIDIA_GREEN
  const ambient = telemetry?.ambient_f ?? null
  const boosted = ambient !== null && ambient > EXTREME_AMBIENT_F

  return (
    <div className="panel">
      <h2 className="panel-title">Live Temperature</h2>
      <div className="live-temp__row">
        <div className="live-temp__value" style={{ color }}>
          {temp !== null ? `${temp.toFixed(1)} °C` : '—'}
        </div>
        <div className="panel-subtext">{hot?.id ?? 'awaiting telemetry…'}</div>
      </div>
      <div className="ambient-row">
        <span>
          Ambient:{' '}
          {ambient !== null ? `${ambient.toFixed(1)} °F` : '—'}
        </span>
        {boosted && (
          <span className="ambient-row__boost">1.3× cooling boost</span>
        )}
      </div>
    </div>
  )
}
