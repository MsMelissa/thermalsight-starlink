import { SSE_URL } from './config'
import { useEventStream } from './hooks/useEventStream'
import AgentDiagnostics from './panels/AgentDiagnostics'
import DroneStatus from './panels/DroneStatus'
import LiveTemperature from './panels/LiveTemperature'
import MissionClock from './panels/MissionClock'
import SafetyHazardLog from './panels/SafetyHazardLog'
import SpatialTelemetry from './panels/SpatialTelemetry'
import { AMBER, NVIDIA_GREEN, RIGOR_GRAY } from './theme/tokens'

export default function App() {
  const stream = useEventStream(SSE_URL)

  const pillColor =
    stream.connected === 'LIVE'
      ? NVIDIA_GREEN
      : stream.connected === 'RECONNECTING'
        ? AMBER
        : RIGOR_GRAY

  const secs = stream.telemetry?.timestamp ?? 0
  const summaryText = `Mission elapsed ${secs.toFixed(1)}s | Cycle ${
    stream.maxCycleId || '—'
  } | ${stream.alerts.length} anomal${stream.alerts.length === 1 ? 'y' : 'ies'}`

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-title">Starlink Operations</div>
        <div className="connection-pill" style={{ color: pillColor }}>
          <span className="connection-pill__dot" />
          {stream.connected}
        </div>
      </header>

      <main>
        <section className="operator-grid" aria-label="Operator View">
          <DroneStatus telemetry={stream.telemetry} phase={stream.phase} />
          <LiveTemperature telemetry={stream.telemetry} />
          <SpatialTelemetry telemetry={stream.telemetry} />
          <SafetyHazardLog alerts={stream.alerts} />
        </section>

        <details className="engineering">
          <summary>Engineering Diagnostics</summary>
          <div className="engineering-grid">
            <MissionClock
              telemetry={stream.telemetry}
              phase={stream.phase}
              alertCount={stream.alerts.length}
              maxCycleId={stream.maxCycleId}
            />
            <AgentDiagnostics />
          </div>
          <div className="engineering__summary">{summaryText}</div>
        </details>
      </main>
    </div>
  )
}
