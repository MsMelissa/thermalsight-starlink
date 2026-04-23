/**
 * Wire-format types matching the Phase 1 event schema
 * (thermalsight_ooda/event_emitter.py + ooda_backend.py emit sites).
 *
 * Discriminated union on `event_type` so the useEventStream reducer
 * can switch exhaustively without casts or `any`.
 */

export type OodaPhase = 'PATROL' | 'INVESTIGATE' | 'RETURN'

export interface ThermalAlertPayload {
  timestamp: number
  location: string
  rack_id: string
  temperature_c: number
  severity: 'CRITICAL' | 'WARNING' | 'NORMAL'
  drone_id: string
  ooda_cycle_id: number
}

export interface PhaseChangePayload {
  timestamp: number
  from: OodaPhase
  to: OodaPhase
  ooda_cycle_id: number
  reason: string
}

export interface TelemetryPayload {
  timestamp: number
  drone_position: [number, number, number]
  current_aisle: number | null
  hot_rack: { id: string; temperature_c: number } | null
  ambient_f: number
  phase: OodaPhase
}

export type AgentState =
  | 'IDLE'
  | 'INITIATING_EVALUATION'
  | 'REASONING'
  | 'RECOMMENDATION_READY'

export interface AgentDiagnosticPayload {
  timestamp: number
  state: AgentState
  ooda_cycle_id: number
  recommendation: string | null
  latency_ms: number | null
  dispatch_accuracy_pct: number | null
  reasoning_append: string | null
}

export type StreamEvent =
  | { event_type: 'thermal_alert'; payload: ThermalAlertPayload }
  | { event_type: 'phase_change'; payload: PhaseChangePayload }
  | { event_type: 'telemetry'; payload: TelemetryPayload }
  | { event_type: 'agent_diagnostic'; payload: AgentDiagnosticPayload }

export type ConnectionState = 'LIVE' | 'RECONNECTING' | 'OFFLINE'
