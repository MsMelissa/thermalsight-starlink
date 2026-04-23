import { RIGOR_GRAY, TEXT_LIGHT } from '../theme/tokens'

/**
 * Agent Diagnostics — STATIC PLACEHOLDER for Phase 2 (ruling 7).
 *
 * Surfaces the autonomous Day 8/9 Nemotron Thermal Agent's state for
 * operator observation. This panel is intentionally READ-ONLY. There
 * is no chat input, no conversational affordance, ever.
 *
 * Forbidden and NOT present in this component:
 *   - Text input field
 *   - "Ask the AI assistant…" placeholder
 *   - Send button or paper-airplane icon
 *   - Any Q&A styling
 *
 * Phase 3 wires the `setState` method to the `agent_diagnostic` event.
 * Day 8+ wires the remaining three methods (recommendation, telemetry,
 * reasoning append).
 */
export default function AgentDiagnostics() {
  return (
    <div className="panel">
      <h2 className="panel-title">Agent Diagnostics</h2>

      <div style={{ color: RIGOR_GRAY, fontSize: 12 }}>
        NIM Endpoint: <span style={{ color: TEXT_LIGHT }}>nvidia/nemotron-3-nano-30b-a3b</span>
      </div>

      <div
        className="status-pill--small"
        style={{ backgroundColor: RIGOR_GRAY, color: '#002F3D' }}
      >
        IDLE
      </div>

      <div style={{ color: RIGOR_GRAY, fontSize: 12 }}>
        Latency: -- ms &nbsp;|&nbsp; Dispatch Acc: --%
      </div>

      <div style={{ color: TEXT_LIGHT, fontSize: 13 }}>
        Awaiting thermal trigger…
      </div>

      <details>
        <summary style={{ cursor: 'pointer', color: RIGOR_GRAY, fontSize: 12 }}>
          Reasoning scratchpad
        </summary>
        <div
          style={{
            padding: '8px 0 0',
            color: RIGOR_GRAY,
            fontSize: 12,
            fontStyle: 'italic',
          }}
        >
          No reasoning chain yet. Thermal agent will emit ReAct traces when active (Day 8).
        </div>
      </details>
    </div>
  )
}
