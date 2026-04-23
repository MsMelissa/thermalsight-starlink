import { useEffect, useReducer } from 'react'
import { HEALTH_URL } from '../config'
import type {
  AgentDiagnosticPayload,
  ConnectionState,
  PhaseChangePayload,
  StreamEvent,
  TelemetryPayload,
  ThermalAlertPayload,
} from '../types/events'

const ALERT_CAP = 50

/** Sustained >10 ev/sec for 5s triggers a console.warn (30s cooldown). */
const RATE_WINDOW_MS = 5_000
const RATE_WINDOW_CAP = 50
const RATE_COOLDOWN_MS = 30_000

interface State {
  alerts: ThermalAlertPayload[]
  telemetry: TelemetryPayload | null
  phase: PhaseChangePayload | null
  agent: AgentDiagnosticPayload | null
  maxCycleId: number
  connected: ConnectionState
}

type Action =
  | { type: 'event'; event: StreamEvent }
  | { type: 'connection'; state: ConnectionState }
  | { type: 'reset' }

const INITIAL_STATE: State = {
  alerts: [],
  telemetry: null,
  phase: null,
  agent: null,
  maxCycleId: 0,
  connected: 'OFFLINE',
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'connection':
      return { ...state, connected: action.state }
    case 'reset':
      return INITIAL_STATE
    case 'event': {
      const ev = action.event
      switch (ev.event_type) {
        case 'thermal_alert': {
          const alerts = [ev.payload, ...state.alerts].slice(0, ALERT_CAP)
          return {
            ...state,
            alerts,
            maxCycleId: Math.max(state.maxCycleId, ev.payload.ooda_cycle_id),
          }
        }
        case 'phase_change':
          return {
            ...state,
            phase: ev.payload,
            maxCycleId: Math.max(state.maxCycleId, ev.payload.ooda_cycle_id),
          }
        case 'telemetry':
          return { ...state, telemetry: ev.payload }
        case 'agent_diagnostic':
          return {
            ...state,
            agent: ev.payload,
            maxCycleId: Math.max(state.maxCycleId, ev.payload.ooda_cycle_id),
          }
      }
    }
  }
}

export interface UseEventStreamResult {
  alerts: ThermalAlertPayload[]
  telemetry: TelemetryPayload | null
  phase: PhaseChangePayload | null
  agent: AgentDiagnosticPayload | null
  maxCycleId: number
  connected: ConnectionState
}

/**
 * Subscribes to the FastAPI SSE bridge (Phase 1 palantir_integration/
 * event_service.py). One EventSource per mount; cleanup on unmount or
 * url change. Native EventSource auto-retries on disconnect.
 *
 * Observability:
 *   - GET /health on mount, console.log only, non-gating.
 *   - Rolling 5s window: warns once per 30s if sustained >10 ev/sec.
 */
export function useEventStream(url: string): UseEventStreamResult {
  const [state, dispatch] = useReducer(reducer, INITIAL_STATE)

  useEffect(() => {
    let cancelled = false
    fetch(HEALTH_URL)
      .then((r) => r.json())
      .then((j) => {
        if (!cancelled) console.log('[starlink] /health', j)
      })
      .catch((err) => {
        if (!cancelled) console.warn('[starlink] /health unreachable:', err)
      })

    const es = new EventSource(url)
    const recentTimestamps: number[] = []
    let lastWarnAt = 0

    es.onopen = () => dispatch({ type: 'connection', state: 'LIVE' })
    es.onerror = () => {
      // readyState: 0 = CONNECTING (auto-retry), 2 = CLOSED
      const next: ConnectionState =
        es.readyState === EventSource.CLOSED ? 'OFFLINE' : 'RECONNECTING'
      dispatch({ type: 'connection', state: next })
    }
    es.onmessage = (msg) => {
      const now = performance.now()
      recentTimestamps.push(now)
      while (
        recentTimestamps.length > 0 &&
        now - recentTimestamps[0]! > RATE_WINDOW_MS
      ) {
        recentTimestamps.shift()
      }
      if (
        recentTimestamps.length > RATE_WINDOW_CAP &&
        now - lastWarnAt > RATE_COOLDOWN_MS
      ) {
        lastWarnAt = now
        console.warn(
          'useEventStream: event rate exceeded 10 ev/sec for 5s sustained. Panel render strategy may need throttling.',
        )
      }
      try {
        const parsed = JSON.parse(msg.data) as StreamEvent
        dispatch({ type: 'event', event: parsed })
      } catch (err) {
        console.warn('[starlink] malformed SSE payload:', err, msg.data)
      }
    }

    return () => {
      cancelled = true
      es.close()
    }
  }, [url])

  return state
}
