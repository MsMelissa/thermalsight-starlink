import type { PhaseChangePayload, TelemetryPayload } from '../types/events'
import {
  AMBER,
  CRITICAL_RED,
  NVIDIA_GREEN,
  TEXT_LIGHT,
} from '../theme/tokens'
import { formatClock } from '../util/format'

interface Props {
  telemetry: TelemetryPayload | null
  phase: PhaseChangePayload | null
  alertCount: number
  maxCycleId: number
}

export default function MissionClock({
  telemetry,
  phase,
  alertCount,
  maxCycleId,
}: Props) {
  const seconds = telemetry?.timestamp ?? 0
  const currentPhase = telemetry?.phase ?? phase?.to ?? 'PATROL'
  const investigating = currentPhase === 'INVESTIGATE'

  const cycleText =
    maxCycleId === 0
      ? 'Cycle —'
      : investigating
        ? `Cycle ${maxCycleId} — INVESTIGATING`
        : `Cycle ${maxCycleId}`
  const cycleColor = investigating ? AMBER : TEXT_LIGHT

  const anomalyText =
    alertCount === 0
      ? '0 anomalies — all systems normal'
      : `${alertCount} anomal${alertCount === 1 ? 'y' : 'ies'}`
  const anomalyColor = alertCount === 0 ? NVIDIA_GREEN : CRITICAL_RED

  return (
    <div className="panel">
      <h2 className="panel-title">Mission Clock</h2>
      <div className="live-temp__value" style={{ fontSize: 36 }}>
        {formatClock(seconds)}
      </div>
      <div style={{ color: cycleColor, fontWeight: 600 }}>{cycleText}</div>
      <div style={{ color: anomalyColor, fontWeight: 600 }}>{anomalyText}</div>
    </div>
  )
}
