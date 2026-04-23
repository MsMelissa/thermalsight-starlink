import type { TelemetryPayload } from '../types/events'

interface Props {
  telemetry: TelemetryPayload | null
}

function aisleText(aisle: number | null | undefined): string {
  if (aisle === 1 || aisle === 2) return `Aisle ${aisle}`
  return 'In Transit'
}

export default function SpatialTelemetry({ telemetry }: Props) {
  const transit = telemetry?.current_aisle == null
  const pos = telemetry?.drone_position
  return (
    <div className="panel">
      <h2 className="panel-title">Spatial Telemetry</h2>
      <div className={`aisle-label ${transit ? 'aisle-label--transit' : ''}`}>
        {aisleText(telemetry?.current_aisle ?? null)}
      </div>
      <dl className="xyz-row">
        <dt>X</dt>
        <dd>{pos ? pos[0].toFixed(2) : '—'}</dd>
        <dt>Y</dt>
        <dd>{pos ? pos[1].toFixed(2) : '—'}</dd>
        <dt>Z</dt>
        <dd>{pos ? pos[2].toFixed(2) : '—'}</dd>
      </dl>
    </div>
  )
}
