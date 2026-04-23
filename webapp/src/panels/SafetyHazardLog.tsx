import { memo } from 'react'
import type { ThermalAlertPayload } from '../types/events'
import { CRITICAL_RED, NVIDIA_GREEN, RIGOR_GRAY, SLATE } from '../theme/tokens'
import { formatDualTimestamp } from '../util/format'

interface Props {
  alerts: ThermalAlertPayload[]
}

function severityColor(severity: ThermalAlertPayload['severity']): string {
  switch (severity) {
    case 'CRITICAL':
      return CRITICAL_RED
    case 'WARNING':
      return '#E8A317' // AMBER — literal only to keep this switch exhaustive
    case 'NORMAL':
      return NVIDIA_GREEN
  }
}

function SafetyHazardLog({ alerts }: Props) {
  return (
    <div className="panel panel--wide">
      <h2 className="panel-title">Safety &amp; Hazard Log</h2>
      <div className="hazard-log" role="log" aria-live="polite">
        {alerts.length === 0 ? (
          <div className="hazard-log__empty">
            No alerts logged — all systems normal.
          </div>
        ) : (
          alerts.map((a) => {
            const crit = a.severity === 'CRITICAL'
            return (
              <article
                key={`${a.ooda_cycle_id}-${a.rack_id}-${a.timestamp}`}
                className={`hazard-card ${crit ? 'hazard-card--critical' : ''}`}
              >
                <div className="hazard-card__top">
                  <span className="hazard-card__rack">{a.rack_id}</span>
                  <span
                    className="status-pill--small"
                    style={{
                      backgroundColor: severityColor(a.severity),
                      color: '#002F3D',
                    }}
                  >
                    {a.severity}
                  </span>
                </div>
                <div className="hazard-card__mid">
                  <span className="hazard-card__temp">
                    {a.temperature_c.toFixed(1)} °C
                  </span>
                  <span className="hazard-card__location" style={{ color: SLATE }}>
                    {a.location}
                  </span>
                </div>
                <div className="hazard-card__bottom" style={{ color: RIGOR_GRAY }}>
                  <span>{formatDualTimestamp(a.timestamp)}</span>
                  <span>Cycle {a.ooda_cycle_id}</span>
                </div>
              </article>
            )
          })
        )}
      </div>
    </div>
  )
}

export default memo(SafetyHazardLog)
