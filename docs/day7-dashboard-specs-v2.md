# Day 7 — Technical Specification v2

## Native `omni.ui` Operational Dashboard & Mock Alert System

**Project:** Starlink — Multi-Drone Data Center Digital Twin
**Runtime target:** Isaac Sim 5.1.0 (Omniverse Kit 107.3, Python 3.11) — **Windows GUI runtime only**
**Extension path:** `deps/thermalsight_dashboard/` (project-local extension)
**Time budget:** 5–7 hours, targeting ~6 hours (0.75 / 2.5 / 2.0 / 0.75 split across four phases). **Agent panel scaffolding is required Day 7, not optional** — Days 8/9 are reserved for agent logic, not UI work.
**Status:** Supersedes `docs/day5-visual-validation-plan.md` Objective B (FastAPI + httpx + Streamlit). No HTTP. In-process callbacks only.

---

## 1. Audience & Design Language

### 1.1 Dual audience, layered view

The dashboard is read by two distinct audiences at two different depths. The UI layout physically separates them so the first audience never needs to see the second.

| Layer | Audience | What they need to see | Default state |
|---|---|---|---|
| **Operator View** | Non-technical construction and safety workers | Drone intent, location, live hazard state, critical alerts | Expanded |
| **Engineering Diagnostics** | Graduate students, AECO practitioners, CMU evaluators, HelioViews technical reviewers | Systems telemetry, model endpoints, agent state, evaluation metrics | Collapsed by default, expandable |

Operator View uses plain English — the language a worker on a data-center construction site would use. Engineering Diagnostics uses precise technical terminology and exposes the ML/systems layer that makes the twin credible as a platform.

### 1.2 Tone

Clear, systems-oriented, technically rigorous. No marketing language. No emoji except the single `⚠` in critical alert cards. Every label names what it is; nothing is decorative.

### 1.3 Color palette (brand tokens)

These are the three core brand colors. Every other color in the UI is either derived from them or a functional state token (§1.4).

| Token | Hex | Semantic role | Primary use in UI |
|---|---|---|---|
| `--color-strategic` | `#002F3D` | Strategic systems layer | Window background, major panel frames, section headers |
| `--color-rigor` | `#727171` | Engineering rigor | Secondary labels, borders, muted routine log entries, units |
| `--color-nvidia` | `#76B900` | AI acceleration / NVIDIA ecosystem | AI Agent Diagnostics panel accents, `PATROL` = "Routine Scan" state, nominal-healthy indicators |

Use `#76B900` sparingly and only where the meaning is "nominal / NVIDIA stack active / healthy." If it appears everywhere, it means nothing.

### 1.4 Functional state tokens (derived)

Alarm colors — operational semantics, not brand. They exist because the brand palette alone cannot carry urgency.

| Token | Hex | Meaning | Where used |
|---|---|---|---|
| `--state-investigate` | `#E8A317` | Checking / caution | `INVESTIGATE` state, warning-level temps |
| `--state-return` | `#1D6F85` | Returning / transit | `RETURN` state (lighter derivative of `#002F3D`) |
| `--state-critical` | `#C8102E` | Critical hazard | Temp ≥ 85 °C, critical alert cards, hazard borders |
| `--state-surface` | `#0E4555` | Elevated panel surface | Card backgrounds (lighter variant of `#002F3D`) |
| `--text-primary` | `#F2F2F2` | Primary foreground on dark surfaces | Status values, temp readouts |

### 1.5 `omni.ui` color encoding — use the helper, never hand-compute

`omni.ui` integer colors are packed as **`0xAABBGGRR`** (alpha-blue-green-red), not ARGB. Hand-computing these from `#RRGGBB` strings is error-prone. Centralize the conversion:

```python
# deps/thermalsight_dashboard/thermalsight_dashboard/style.py
"""Palette and typography tokens. The hex strings are the source of truth."""

def _rgb(hex_str: str, alpha: int = 0xFF) -> int:
    """Convert '#RRGGBB' to omni.ui's 0xAABBGGRR packed integer.

    omni.ui expects alpha-blue-green-red byte order, not the more intuitive
    alpha-red-green-blue. Keeping this conversion in one place prevents
    byte-order bugs that manifest only at render time.
    """
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (alpha << 24) | (b << 16) | (g << 8) | r


# Brand tokens (§1.3)
COLOR_STRATEGIC = _rgb("#002F3D")
COLOR_RIGOR     = _rgb("#727171")
COLOR_NVIDIA    = _rgb("#76B900")

# Functional state tokens (§1.4)
STATE_INVESTIGATE = _rgb("#E8A317")
STATE_RETURN      = _rgb("#1D6F85")
STATE_CRITICAL    = _rgb("#C8102E")
STATE_SURFACE     = _rgb("#0E4555")
TEXT_PRIMARY      = _rgb("#F2F2F2")

# Typography (§1.6)
FONT_H1    = 28
FONT_H2    = 20
FONT_BODY  = 14
FONT_MONO  = 13
```

Unit tests for `_rgb` (two or three round-trip cases) belong in `tests/test_style.py` — cheap insurance against byte-order regressions.

### 1.6 Typography

Default Kit font throughout.

| Token | Size | Weight | Use |
|---|---|---|---|
| `FONT_H1`   | 28 | bold      | Drone status value (e.g., "Routine Scan") |
| `FONT_H2`   | 20 | bold      | Panel section headers, live temperature value |
| `FONT_BODY` | 14 | regular   | Log entries, labels |
| `FONT_MONO` | 13 | monospace | Diagnostics telemetry (latency, NIM endpoint) |

### 1.7 Style-dict idiom

`omni.ui` styles are dictionaries keyed by widget class plus an optional `::name` discriminator. This is the canonical Omniverse pattern — prefer it over per-widget `style=` kwargs sprinkled through build methods:

```python
STATUS_STYLE = {
    "Label":              {"color": TEXT_PRIMARY,      "font_size": FONT_H1},
    "Label::patrol":      {"color": COLOR_NVIDIA,      "font_size": FONT_H1},
    "Label::investigate": {"color": STATE_INVESTIGATE, "font_size": FONT_H1},
    "Label::return":      {"color": STATE_RETURN,      "font_size": FONT_H1},
    "Label::caption":     {"color": COLOR_RIGOR,       "font_size": FONT_BODY},
}

# In the panel builder:
self._status_label = ui.Label("Routine Scan", name="patrol", style=STATUS_STYLE)
# Later, to switch state visually, only change the name:
self._status_label.name = "investigate"
self._status_label.text = "Checking Hotspot"
```

This keeps palette changes localized to `style.py` and keeps state transitions as one-line identifier swaps — no re-building the widget tree.

---

## 2. Prerequisites & Context for Claude Code

Before planning, Claude Code must read the following in the `Explore` phase:

1. `CLAUDE.md` — especially "Two-Python Architecture" and "Explore → Plan → Code → Commit."
2. This file (`docs/day7-dashboard-specs-v2.md`).
3. `docs/day6-visual-physx-validation.md` — the geometry that aisle tracking consumes.
4. `thermalsight_ooda/waypoint_router.py` — `WaypointRouter.current_aisle()` is the source of truth for zone classification. Do not re-implement it.
5. `thermalsight_ooda/ooda_backend.py` — state machine transitions and **which thread the backend loop runs on** (§6.4 explains why this matters).
6. `thermalsight_ooda/decide.py` — INVESTIGATE → confirm-anomaly logic. Alert callback hooks here.
7. `config/rack_layout.yaml` — row X-coordinates, aisle Y-extents, `investigate_aisle` field.
8. `scripts/starlink_windows.py` — the Windows launcher. Understand how it boots Isaac Sim so you know how the extension gets auto-loaded.

If any file is missing, its public API differs from what this spec assumes, or `WaypointRouter.current_aisle` does not exist with a string-returning signature, **stop and report** before planning.

---

## 3. Architecture Decisions (why this shape)

### 3.1 Native `omni.ui` replaces FastAPI + httpx + Streamlit

The V1 plan had a dual-path HTTP client (FastAPI mock on localhost:8000 + Palantir Foundry REST). Day 7 drops this because:

- Isaac Sim's simulation loop and the UI live in the same Python 3.11 process. Adding HTTP is pure overhead.
- Removes CORS, retry logic, port management, mock-server lifecycle, and `uvicorn` as a dependency.
- Alert latency becomes effectively zero (a direct function call), which makes the "< 1 second Palantir alert latency" success criterion trivial for the mock path.
- Real Palantir Foundry integration at Day 12 re-introduces HTTP at the boundary — but only at the boundary. The dashboard contract stays the same; Day 12 swaps the sink, not the source.

### 3.2 The alert payload is the Day 12 contract

Mock alerts carry the **same shape** as the eventual `ThermalAlert` ontology object in Palantir Foundry. Day 12 becomes a one-line adapter swap:

```python
# thermalsight_ooda/alerts.py
from dataclasses import dataclass

@dataclass(frozen=True)
class ThermalAlert:
    timestamp: float          # Unix epoch seconds
    location: str             # e.g., "Row C", "Aisle A-B", "Perimeter"
    rack_id: str              # e.g., "Rack_C3"
    temperature_c: float      # measured at investigate hover
    severity: str             # "WARNING" | "CRITICAL"
    drone_id: str = "drone0"  # single-drone today; namespaced for Day 12 fleet
    ooda_cycle_id: int = 0    # monotonic counter across INVESTIGATE cycles
```

`frozen=True` prevents accidental mutation after publish. Both the OODA stack and the dashboard import from this one location.

### 3.3 Aisle classification: reuse `WaypointRouter.current_aisle()`

Day 6 already solved zone classification with bbox-measured boundaries. The dashboard reads drone position each Kit update frame (throttled), passes position to `WaypointRouter.current_aisle(position)`, and renders the returned string. This avoids re-implementing boundary logic (which V1 got wrong by using the Y axis — rows are separated along **X**).

If `current_aisle` returns something other than a plain `str` (enum, tuple), wrap it in a thin adapter inside `panels/spatial_telemetry.py`. Do not modify `WaypointRouter` itself.

### 3.4 Extension lives in the project, not in the Isaac Sim install

`deps/thermalsight_dashboard/` is a project-local extension. Isaac Sim discovers it via an Extension Search Path added at runtime.

Note on convention: standard Omniverse layout is `exts/<publisher>.<name>/` (e.g., `exts/helioviews.thermalsight_dashboard/`). We deliberately use `deps/thermalsight_dashboard/` for consistency with the existing `deps/pegasus/` submodule pattern and because this extension is not destined for the Omniverse Exchange. If that changes later, renaming is mechanical.

### 3.5 This extension is Windows-only by design

The extension only runs under Windows-native Isaac Sim. Docker headless does not load GUI extensions. `scripts/starlink_standalone.py` (Docker) remains the CI/headless entry point and does not reference this extension. Keeping these paths cleanly separated is part of Day 5's dual-runtime architecture.

---

## 4. Phase 1 — Extension Scaffolding (0.75 h)

### 4.1 Target structure

```
deps/thermalsight_dashboard/
├── config/
│   └── extension.toml
├── data/
│   └── icon.png                          # optional, 256×256 PNG
├── docs/
│   └── README.md                         # required by Omniverse convention
└── thermalsight_dashboard/
    ├── __init__.py
    ├── extension.py                      # omni.ext.IExt lifecycle
    ├── window.py                         # main omni.ui.Window composition
    ├── style.py                          # palette + typography tokens (§1.5)
    ├── panels/
    │   ├── __init__.py
    │   ├── drone_status.py
    │   ├── spatial_telemetry.py
    │   ├── live_temperature.py
    │   ├── hazard_log.py
    │   └── agent_diagnostics.py          # Day 8 placeholder
    └── events/
        ├── __init__.py
        ├── kit_update_bridge.py          # Kit update event stream → panels
        └── alert_bus.py                  # in-process pub/sub for ThermalAlert
```

### 4.2 `extension.toml`

```toml
[package]
version = "0.1.0"
title = "ThermalSight Dashboard"
description = "Operator-facing dashboard for the Starlink data center digital twin."
authors = ["Mel Torres"]
category = "simulation"
keywords = ["isaac", "thermalsight", "starlink", "dashboard"]
repository = ""
readme = "docs/README.md"
icon = "data/icon.png"

[package.target]
kit = ["107.3"]

# Do NOT add "omni.kit.app" here — it is a runtime Python module
# (reachable via `import omni.kit.app`), not a discoverable Kit extension,
# so Kit's dependency resolver reports it as unsatisfiable.
[dependencies]
"omni.ui" = {}
"omni.kit.uiapp" = {}
"omni.usd" = {}

[[python.module]]
name = "thermalsight_dashboard"

# thermalsight_ooda (sibling at project root) is exposed via sys.path
# insertion in thermalsight_dashboard/__init__.py. Kit 107.3's
# [[python.module]] path key only accepts directories INSIDE the
# extension root — see §4.2 Notes for evidence.

[settings]
exts."thermalsight_dashboard".window_title = "ThermalSight — Operator Dashboard"
```

Notes:

- **Do not declare `omni.isaac.*` dependencies.** The extension only needs Kit UI and USD interfaces; keeping the dependency list minimal speeds up load and isolates the extension from Isaac Sim internal churn.
- **Do not declare `omni.kit.app` as a dependency.** It is a runtime Python module auto-provided by Kit (reachable via `import omni.kit.app`) — not a discoverable extension in Kit's registry. Listing it in `[dependencies]` causes the resolver to report the extension as unsatisfiable with `version='^'` (its default constraint), which surfaces as `Can't find extension with name: omni.kit.app` on startup. Pegasus's working extension.toml (`deps/pegasus/extensions/pegasus.simulator/config/extension.toml`) is the reference — omit `omni.kit.app` even though the Python code imports it.
- **`[package.target]`** pins Kit compatibility so the extension refuses to load under future Kit versions until re-tested.
- **Sibling `thermalsight_ooda` import — use `sys.path` insertion in `__init__.py`, not `[[python.module]]` with a relative external path.** Kit 107.3's `[[python.module]] path = "..."` mechanism only exposes directories **inside** the extension root. A grep across ~600 shipped extensions (`/isaacsim/exts/` + `/isaacsim/extscache/`) returned zero uses of `..` in a `python.module` path; Pegasus's working `extension.toml` does not use `path` at all. An earlier draft of this spec recommended `path = "../../thermalsight_ooda"` — that form silently fails: the extension loads past dependency resolution, then `ModuleNotFoundError: No module named 'thermalsight_ooda'` fires when Kit's importer evaluates the package. The canonical workaround is `sys.path.insert(0, _PROJECT_ROOT)` at the top of `thermalsight_dashboard/__init__.py`, guarded by an existence check on `thermalsight_ooda/alerts.py` so a wrong `_PROJECT_ROOT` surfaces as a `carb.log_error` instead of a confusing downstream `ImportError`. Verify in Phase 1 acceptance by confirming `from thermalsight_ooda.alerts import ThermalAlert` works from the Kit Script Editor.

### 4.3 `extension.py` lifecycle skeleton

```python
import carb
import omni.ext

from .window import DashboardWindow
from .events.kit_update_bridge import KitUpdateBridge
from .events.alert_bus import AlertBus


class ThermalSightDashboardExtension(omni.ext.IExt):
    def on_startup(self, ext_id: str) -> None:
        carb.log_info(f"[ThermalSight] startup: {ext_id}")
        self._window: DashboardWindow | None = None
        self._update_bridge: KitUpdateBridge | None = None
        self._alert_bus: AlertBus | None = None

        self._window = DashboardWindow()
        self._window.deferred_dock_in("Property")

        self._update_bridge = KitUpdateBridge(
            on_drone_position=self._window.on_drone_position
        )

        self._alert_bus = AlertBus.get_instance()
        self._alert_bus.subscribe(self._window.on_thermal_alert)

    def on_shutdown(self) -> None:
        carb.log_info("[ThermalSight] shutdown")
        if self._alert_bus is not None:
            self._alert_bus.unsubscribe(self._window.on_thermal_alert)
            self._alert_bus = None
        if self._update_bridge is not None:
            self._update_bridge.shutdown()
            self._update_bridge = None
        if self._window is not None:
            self._window.destroy()
            self._window = None
```

Critical patterns:

- **Release every subscription and reference in `on_shutdown`.** Without this, callbacks outlive the extension and execute against destroyed objects on next hot-reload — a reliable segfault.
- **Use `carb.log_info` / `carb.log_warn` / `carb.log_error`**, not `print()`. Output flows to the Console window and is level-filterable.
- **Nullable-typed attributes** (`_window: DashboardWindow | None`) keep `on_shutdown` idempotent if `on_startup` partially failed.

### 4.4 `DashboardWindow` construction and docking

```python
# window.py (abbreviated)
import omni.ui as ui

class DashboardWindow:
    WINDOW_TITLE = "ThermalSight — Operator Dashboard"

    def __init__(self) -> None:
        self._window = ui.Window(
            self.WINDOW_TITLE,
            width=420,
            height=720,
            flags=ui.WINDOW_FLAGS_NO_SCROLLBAR,
        )
        with self._window.frame:
            self._build_ui()

    def deferred_dock_in(self, target: str) -> None:
        """Dock next to an existing target window (e.g., 'Property', 'Stage').

        The `dockPreference` kwarg on the Window constructor is advisory and
        often ignored on first creation. `deferred_dock_in` against a known
        peer window is the reliable Omniverse pattern.
        """
        self._window.deferred_dock_in(target, ui.DockPolicy.DO_NOTHING)

    def destroy(self) -> None:
        if self._window is not None:
            self._window.destroy()
            self._window = None
```

### 4.5 Phase 1 acceptance

- Extension loads in Windows Isaac Sim without errors.
- Empty dashboard window appears and docks next to the Property panel.
- `from thermalsight_ooda.alerts import ThermalAlert` resolves from the Kit script editor (proves the `[[python.module]]` path is correct).
- `on_shutdown` runs cleanly on disable (no tracebacks in the Console).
- Commit: `Day 7 Phase 1: thermalsight_dashboard extension scaffold + lifecycle`

---

## 5. Phase 2 — UI Layout & Design System (2.5 h)

### 5.1 Window composition

Single `omni.ui.Window`, width 420, min height 720, dockable right. Contents wrapped in an outer `VStack` with 8 px spacing. Outer background `COLOR_STRATEGIC` (`#002F3D`). Every panel sits on `STATE_SURFACE` (`#0E4555`) with a 1 px `COLOR_RIGOR` border and 6 px rounded corners.

Order top-to-bottom (deliberate — Operator View first, Diagnostics last):

1. Drone Status Panel (Operator)
2. Spatial Telemetry (Operator)
3. Live Temperature (Operator)
4. Safety & Hazard Log (Operator)
5. **— Collapsible divider labeled "Engineering Diagnostics" —**
6. AI Agent Diagnostics Panel (Engineering, Day 8)

Panels 1–4 are always visible. Panel 6 is inside a `ui.CollapsableFrame("Engineering Diagnostics", collapsed=True)`. Evaluators expand it. Field operators ignore it.

### 5.2 Panel 1 — Drone Status

Caption `"DRONE STATUS"` at `FONT_BODY` in `COLOR_RIGOR`, then an `FONT_H1` value label whose `name` attribute toggles among `patrol` / `investigate` / `return` using the style dict from §1.7.

Single translation function, one source of truth:

```python
# panels/drone_status.py
OODA_PRESENTATION = {
    "PATROL":      ("Routine Scan",      "patrol"),
    "INVESTIGATE": ("Checking Hotspot",  "investigate"),
    "RETURN":      ("Returning to Base", "return"),
}

def apply_ooda_state(label: "ui.Label", ooda_state: str) -> None:
    text, style_name = OODA_PRESENTATION.get(ooda_state, ("Unknown", "patrol"))
    label.text = text
    label.name = style_name
```

### 5.3 Panel 2 — Spatial Telemetry

`HStack`:
- Left: `FONT_BODY` caption `"LOCATION"` in `COLOR_RIGOR`.
- Right: `FONT_H2` bold value — e.g., `"Aisle A-B"`.

Value comes from `WaypointRouter.current_aisle(drone_position)`. Possible values: `"Row A"`, `"Row B"`, `"Row C"`, `"Aisle A-B"`, `"Aisle B-C"`, `"Perimeter"`. If the router returns a string not in that set, render `"Unknown"` and emit `carb.log_warn` **once per session** (guard with a flag — don't spam the log).

### 5.4 Panel 3 — Live Temperature

`FONT_H2` bold numeric readout in °C, one decimal, with the unit in `COLOR_RIGOR` at `FONT_BODY` size.

Color rules — **solid color, not flashing**:

| Temperature | Style `name` | Effective color |
|---|---|---|
| < 80.0 °C | `nominal` | `TEXT_PRIMARY` |
| 80.0 – 84.9 °C | `warning` | `STATE_INVESTIGATE` |
| ≥ 85.0 °C | `critical` | `STATE_CRITICAL`, bold |

When temperature is ≥ 85 °C, render a persistent 2 px left-edge bar in `STATE_CRITICAL` on the panel itself (a non-animated visual anchor). Flashing text was rejected — accessibility-hostile, requires a timer subscription, and reads less professional than sustained high-contrast treatment.

"Rack of interest" = the INVESTIGATE target when in INVESTIGATE/RETURN, otherwise the hottest rack reported by the thermal field.

### 5.5 Panel 4 — Safety & Hazard Log

`omni.ui.ScrollingFrame` containing a `VStack` of alert cards. New cards appended to the top (most recent first).

**Routine entry card** (e.g., "Routine scan started", "Transit A-B → B-C complete"):
- Single-line `FONT_BODY`, `COLOR_RIGOR` text.
- No border.

**Critical alert card** (`severity == "CRITICAL"`):
- Thick 2 px `STATE_CRITICAL` border.
- `STATE_SURFACE` background.
- Header row: `⚠` glyph + bold `STATE_CRITICAL` text — `"CRITICAL HEAT HAZARD"`.
- Body: `FONT_BODY` text with `rack_id`, temperature (1 decimal), zone, timestamp (local, `HH:MM:SS`).
- Minimum 64 px tall.

Cap stored alerts at 100; drop oldest. This is a UI buffer, not a data store.

### 5.6 Panel 5 — Divider

`ui.CollapsableFrame("Engineering Diagnostics", collapsed=True)`. Title text in `COLOR_RIGOR`. The collapse control itself is the signal that content below is for a different audience.

### 5.7 Panel 6 — AI Agent Diagnostics (Day 8 placeholder, Day 7 scaffolds the contract)

**This panel is required Day 7, not optional.** Days 8 and 9 are reserved for agent logic (ReAct loop, NIM tool calls, evaluation harness). If the panel is not scaffolded Day 7, that work leaks into Day 8. Scaffold all five components and all four public methods now so Day 8 can focus on populating them, not building them.

Distinct visual block. Background `STATE_SURFACE`. 1 px `COLOR_NVIDIA` border — the only place a green border appears in the whole UI, signaling "NVIDIA stack / AI layer."

Components (IDs must be stable — Day 8 binds by name):

| ID | Type | Initial text | Day 8 behavior |
|---|---|---|---|
| `agent.endpoint` | mono `FONT_H2` label | `NIM Endpoint: nvidia/nemotron-3-nano-30b-a3b` | Static; may add eval-mode indicator |
| `agent.state` | `FONT_BODY` label | `Status: IDLE` | Cycles `IDLE → REASONING → CALLING TOOL: <n> → SYNTHESIZING → IDLE` |
| `agent.telemetry` | `FONT_MONO` label | `Latency: -- ms  |  Dispatch Acc: --%` | Updated per invocation + rolling accuracy |
| `agent.recommendation` | `FONT_BODY` multi-line | `Awaiting thermal trigger…` | ReAct final answer text |
| `agent.reasoning` | `FONT_BODY` collapsible, multi-line | `(collapsed) No reasoning yet` | Scratchpad: Observation / Thought / Action trace |

Expose a single public interface on the panel instance:

```python
class AgentDiagnosticsPanel:
    def set_state(self, state: str) -> None: ...
    def set_recommendation(self, text: str) -> None: ...
    def set_telemetry(self, latency_ms: float | None, dispatch_acc_pct: float | None) -> None: ...
    def append_reasoning(self, line: str) -> None: ...
```

Day 7 wires *only* the state hook: when a `ThermalAlert` arrives, call `set_state("INITIATING EVALUATION")`. Everything else stays at initial values until Day 8.

### 5.8 Phase 2 acceptance

- All six panels render with correct palette tokens.
- Operator View is readable without opening Engineering Diagnostics.
- Color rules fire correctly when the OODA state machine value is manually forced. For validation, Claude Code may add a dev-only state dropdown next to the window title — **must be removed before the Phase 3 commit.**
- Commit: `Day 7 Phase 2: dashboard panels + palette + Day 8 agent panel contract`

---

## 6. Phase 3 — Event Wiring & Telemetry (2.0 h)

### 6.1 Why the Kit update event stream, not `omni.physx.subscribe_physics_step_events`

The V1 plan subscribed to physics step events. Two problems with that:

1. The physics step callback can fire on a worker thread. `omni.ui` is not thread-safe. UI mutations from that callback produce intermittent, hard-to-reproduce GUI corruption.
2. Physics-step precision (60 Hz+) is not needed for updating an aisle label. A UI update at ~5 Hz is plenty.

Use `omni.kit.app.get_app().get_update_event_stream()` instead. It fires on the Kit main thread each frame, is designed for UI-adjacent work, and eliminates the thread-safety concern entirely. Throttle inside the callback by frame count.

### 6.2 `KitUpdateBridge` — spatial telemetry source

```python
# events/kit_update_bridge.py
from __future__ import annotations
from typing import Callable

import carb
import omni.kit.app
import omni.usd
from pxr import Usd, UsdGeom

from thermalsight_ooda.waypoint_router import WaypointRouter


class KitUpdateBridge:
    """Reads drone transform from the stage on every Nth Kit update and
    emits (position, zone) to the dashboard. Runs on the main thread —
    safe to mutate omni.ui from the callback it drives.
    """

    THROTTLE_FRAMES = 12   # ~5 Hz at 60 fps
    DRONE_PRIM_PATH = "/World/drone0/body"

    def __init__(self, on_drone_position: Callable[[tuple, str], None]) -> None:
        self._cb = on_drone_position
        self._frame = 0
        self._xform_cache = UsdGeom.XformCache(Usd.TimeCode.Default())
        self._router = WaypointRouter.from_config("config/rack_layout.yaml")
        self._warned_unknown = False

        app = omni.kit.app.get_app()
        self._sub = app.get_update_event_stream().create_subscription_to_pop(
            self._on_update, name="thermalsight.dashboard.spatial"
        )

    def _on_update(self, _evt) -> None:
        self._frame += 1
        if self._frame % self.THROTTLE_FRAMES != 0:
            return
        stage = omni.usd.get_context().get_stage()
        if stage is None:
            return
        prim = stage.GetPrimAtPath(self.DRONE_PRIM_PATH)
        if not prim.IsValid():
            return
        world = self._xform_cache.GetLocalToWorldTransform(prim)
        p = world.ExtractTranslation()
        pos = (float(p[0]), float(p[1]), float(p[2]))
        try:
            zone = self._router.current_aisle(pos)
        except Exception as exc:  # defensive; router is Day 6 code
            if not self._warned_unknown:
                carb.log_warn(f"[ThermalSight] current_aisle raised: {exc!r}")
                self._warned_unknown = True
            zone = "Unknown"
        self._cb(pos, zone)

    def shutdown(self) -> None:
        self._sub = None     # dropping the reference unsubscribes
        self._xform_cache = None
```

Key correctness points:

- **Release the subscription in `shutdown`** by setting `_sub = None`. Kit subscription objects keep themselves alive via their reference; dropping the reference unsubscribes. Without this, the callback survives hot-reload and will execute against a deleted bridge.
- **Throttle by frame count inside the callback** — timer-based throttling drifts against frame rate under GUI load.
- **Guard every lookup** — `stage` may be `None` during scene transitions; `prim` may be invalid mid-reload.
- **Call `WaypointRouter.current_aisle`** — do not reimplement zone logic in the extension.

### 6.3 `AlertBus` — in-process pub/sub

```python
# events/alert_bus.py
from __future__ import annotations
from typing import Callable

import carb

from thermalsight_ooda.alerts import ThermalAlert


class AlertBus:
    """Process-global pub/sub for ThermalAlert. Single dashboard per Kit
    process, so singleton is fine. See §6.4 for thread-safety notes.
    """

    _instance: "AlertBus | None" = None

    @classmethod
    def get_instance(cls) -> "AlertBus":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self) -> None:
        self._subscribers: list[Callable[[ThermalAlert], None]] = []

    def subscribe(self, cb: Callable[[ThermalAlert], None]) -> None:
        if cb not in self._subscribers:
            self._subscribers.append(cb)

    def unsubscribe(self, cb: Callable[[ThermalAlert], None]) -> None:
        if cb in self._subscribers:
            self._subscribers.remove(cb)

    def publish(self, alert: ThermalAlert) -> None:
        # Snapshot to be safe against subscribers that unsubscribe mid-dispatch.
        for cb in list(self._subscribers):
            try:
                cb(alert)
            except Exception as exc:
                carb.log_error(f"[AlertBus] subscriber raised: {exc!r}")
```

Exception-swallowing in `publish` prevents a buggy UI handler from taking down the OODA controller.

### 6.4 Threading model — verify before wiring

State-back question #3 in the Claude Code prompt requires confirmation of which thread the OODA loop runs on. Two cases:

**Case A (expected) — OODA runs on the main Kit thread.** The Pegasus `Backend.update()` is called inline from the simulation tick on the main thread. `AlertBus.publish(...)` from `decide.py` fires the UI handler synchronously on the main thread. No deferral needed. The UI handler can directly mutate `omni.ui` state.

**Case B — OODA runs on a worker thread.** If verification shows the Pegasus backend drives a worker thread, the UI handler must defer to the main thread. Use this pattern:

```python
# window.py — Case B fallback only
def on_thermal_alert(self, alert: ThermalAlert) -> None:
    # Called from OODA thread. Enqueue; render on next Kit update.
    self._pending_alerts.append(alert)  # list.append is GIL-atomic in CPython

def _drain_pending_alerts(self) -> None:
    # Called from the KitUpdateBridge on main thread.
    while self._pending_alerts:
        self._render_alert(self._pending_alerts.pop(0))
```

Claude Code must pick the case based on evidence from `ooda_backend.py` and state which case it is selecting when presenting the Phase 3 plan. Do not guess.

### 6.5 OODA hook — where the alert fires

In `thermalsight_ooda/decide.py`, at the existing point where INVESTIGATE confirms the target's anomaly (`target_temp >= ANOMALY_THRESHOLD_C`), construct a `ThermalAlert` and publish it. The publish path must be import-tolerant so headless Docker runs (where the dashboard extension is never loaded) are unaffected:

```python
# thermalsight_ooda/decide.py
import time

from thermalsight_ooda.alerts import ThermalAlert

try:
    from thermalsight_dashboard.events.alert_bus import AlertBus
    def _publish_alert(alert: ThermalAlert) -> None:
        AlertBus.get_instance().publish(alert)
except ImportError:
    def _publish_alert(alert: ThermalAlert) -> None:
        # Headless: dashboard not loaded, no subscribers; no-op.
        pass
```

Fire-once-per-cycle guard must be enforced in `decide.py` — one alert per INVESTIGATE confirmation, keyed on `ooda_cycle_id`. Do not let the same cycle emit multiple alerts even if the anomaly persists across frames.

### 6.6 UI handler — receiving alerts

`DashboardWindow.on_thermal_alert(alert: ThermalAlert)` does three things (all synchronous in Case A):

1. Prepend a critical alert card to the Hazard Log.
2. Update the Live Temperature panel to the alert temperature (the triggering sample).
3. Call `AgentDiagnosticsPanel.set_state("INITIATING EVALUATION")`.

### 6.7 Phase 3 acceptance

- Spatial Telemetry label updates live as drone moves through zones in the Windows GUI.
- Forcing a synthetic alert from the Kit script editor (`AlertBus.get_instance().publish(ThermalAlert(...))`) produces a critical alert card and flips the Agent Diagnostics status.
- Full OODA cycle: PATROL → INVESTIGATE triggers alert + state flips → RETURN → PATROL without UI artifacts.
- Stopping and restarting the simulation cleanly re-attaches the update subscription without leaking the old one.
- Disabling the extension while simulation is running does not crash.
- Commit: `Day 7 Phase 3: Kit-update spatial telemetry + in-process alert bus + OODA hook`

---

## 7. Phase 4 — Validation (0.75 h)

Human-in-the-loop in Windows Isaac Sim 5.1.0. Full smoke test script below. All six checks must pass before declaring Day 7 complete.

| # | Check | Expected |
|---|---|---|
| 1 | Extension loads, dashboard docks next to Property panel | No Console errors |
| 2 | Press Play. Drone status shows `"Routine Scan"` in `#76B900` | Transition from idle |
| 3 | Spatial Telemetry updates as drone crosses **X** boundaries | Values cycle through Row A / Aisle A-B / Row B / etc. |
| 4 | Temperature panel shows nominal (< 80 °C) in `TEXT_PRIMARY` | White text |
| 5 | When Rack_C3 crosses 85 °C (≈ 30 s sim time), status flips to `"Checking Hotspot"` (`#E8A317`), temperature panel flips to `STATE_CRITICAL` with left-edge bar, critical alert card appears at top of Hazard Log | Within one Kit update of DecideModule firing |
| 6 | Expand Engineering Diagnostics. `Status:` has updated from `IDLE` to `INITIATING EVALUATION` | Green-bordered panel visible, state label correct |

Capture a screen recording of #2 → #5 → #6 for the CMU demo and the HelioViews portfolio.

---

## 8. Day 8 Handoff Contract

Day 7 ships these stable interfaces. Day 8 binds to them without modifying Day 7 code:

| Contract | Location | Day 8 consumer |
|---|---|---|
| `ThermalAlert` dataclass | `thermalsight_ooda/alerts.py` | Agent subscribes to alerts as ReAct-loop trigger |
| `AlertBus.publish / subscribe` | `deps/thermalsight_dashboard/.../events/alert_bus.py` | Agent publishes follow-up alerts with severity rollup |
| `AgentDiagnosticsPanel.set_state / set_recommendation / set_telemetry / append_reasoning` | `.../panels/agent_diagnostics.py` | Agent node drives these as ReAct loop runs |
| `WaypointRouter.current_aisle` | `thermalsight_ooda/waypoint_router.py` (Day 6) | Agent uses zone string when reasoning about dispatch |

Day 8 must not modify panel layout, change the palette, or move the hook points. If Day 8 needs new data surfaces (e.g., per-tool latency), add new fields to `AgentDiagnosticsPanel` — do not reshape existing ones.

---

## 9. Known Issues & Constraints

| Issue | Impact | Mitigation |
|---|---|---|
| `omni.ui` is not thread-safe | UI mutations from off-thread callbacks cause intermittent corruption | `KitUpdateBridge` runs on main thread (§6.1); §6.4 covers the OODA-thread fallback |
| `\\wsl$\...` path hot-reload is flaky | File-change events don't reliably cross the 9P boundary | Sync extension to `C:\starlink_win\deps\` for dev (Option B in ops guide) |
| Kit color format is `0xAABBGGRR`, not ARGB | Hand-computed literals are easy to get wrong | `_rgb()` helper in `style.py` (§1.5) |
| Extension unload during active physics step | Potential crash from dangling callback | Release `_sub` explicitly in `on_shutdown` (§4.3) |
| `[[python.module]]` path resolution | May fail if path wrong; extension will load but imports break | Validate `from thermalsight_ooda.alerts import ThermalAlert` in Phase 1 acceptance |
| MDL shader warnings from Day 6 | Cosmetic Console noise | Tracked separately; not Day 7 scope |

---

## 10. Files to Create / Modify

**Create:**
- `deps/thermalsight_dashboard/config/extension.toml`
- `deps/thermalsight_dashboard/docs/README.md`
- `deps/thermalsight_dashboard/data/icon.png` (optional, 256×256)
- `deps/thermalsight_dashboard/thermalsight_dashboard/__init__.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/extension.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/window.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/style.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/panels/__init__.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/panels/drone_status.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/panels/spatial_telemetry.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/panels/live_temperature.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/panels/hazard_log.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/panels/agent_diagnostics.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/events/__init__.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/events/kit_update_bridge.py`
- `deps/thermalsight_dashboard/thermalsight_dashboard/events/alert_bus.py`
- `thermalsight_ooda/alerts.py` — `ThermalAlert` dataclass
- `tests/test_alert_bus.py` — publish / subscribe / unsubscribe / empty-subscriber safety
- `tests/test_thermal_alert_schema.py` — dataclass field presence, severity rules
- `tests/test_style.py` — `_rgb()` round-trip for three colors
- `docs/day7-dashboard-specs-v2.md` — this file, committed to the repo

**Modify:**
- `thermalsight_ooda/decide.py` — add `_on_anomaly_confirmed` hook that publishes a `ThermalAlert` with fire-once-per-cycle guard
- `scripts/starlink_windows.py` — optionally add the extension search path programmatically so the demo boots in a known state
- `PROJECT_STARLINK_COMPLETE_V4.md` — Day 7 entry, files-changed table

**Do not modify:**
- Anything in `thermalsight_ooda/` beyond `decide.py` and the new `alerts.py`
- `scripts/starlink_standalone.py` (Docker headless — must remain dashboard-agnostic)
- The Day 6 `WaypointRouter` implementation
- Existing test logic

---

## 11. Out of Scope (explicitly not Day 7)

- Real Palantir Foundry REST integration (Day 12).
- Nemotron Nano agent logic (Day 8).
- Multi-drone dashboard (Day 12 stretch).
- MDL shader warning fix (separate TODO).
- Streamlit / FastAPI / httpx / uvicorn any path — deleted architecture, do not re-introduce.
- New OODA logic, PID retuning, new thermal models.
- New rack geometry or modifying `config/rack_layout.yaml`.
- Unit tests for `omni.ui` rendering — visual validation only.

---

## 12. Commit Plan

Four commits total, one per phase:

```
Day 7 Phase 1: thermalsight_dashboard extension scaffold + lifecycle
Day 7 Phase 2: dashboard panels + palette + Day 8 agent panel contract
Day 7 Phase 3: Kit-update spatial telemetry + in-process alert bus + OODA hook
Day 7 Phase 4: dashboard validated in Windows GUI — full OODA cycle demo
```

Run `ruff format` and `ruff check thermalsight_dashboard/ thermalsight_ooda/` before each commit. Run the test suite once before the final commit:

```bash
/isaac-sim/python.sh -m pytest tests/ -v --tb=short
```

Expected: 77 + 3 new tests (`test_alert_bus.py`, `test_thermal_alert_schema.py`, `test_style.py`) = 80 passing. No UI tests (Kit imports fail under Docker pytest — expected and acceptable).
