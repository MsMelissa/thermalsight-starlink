import type { PhaseChangePayload, TelemetryPayload } from '../types/events'
import { AMBER, NVIDIA_GREEN, SLATE } from '../theme/tokens'
import { phaseLabel } from '../util/format'

interface Props {
  telemetry: TelemetryPayload | null
  phase: PhaseChangePayload | null
}

export default function DroneStatus({ telemetry, phase }: Props) {
  const current = telemetry?.phase ?? 'PATROL'
  const color =
    current === 'PATROL'
      ? NVIDIA_GREEN
      : current === 'INVESTIGATE'
        ? AMBER
        : SLATE

  return (
    <div className="panel">
      <h2 className="panel-title">Drone Status</h2>
      <div className="status-pill" style={{ backgroundColor: color, color: '#002F3D' }}>
        {phaseLabel(current)}
      </div>
      <div className="panel-subtext">
        drone0 · {telemetry ? `${telemetry.timestamp.toFixed(1)} s` : 'awaiting telemetry…'}
      </div>
      {phase && (
        <div className="panel-subtext">
          Last change: {phaseLabel(phase.from)} → {phaseLabel(phase.to)} ({phase.reason})
        </div>
      )}
    </div>
  )
}
