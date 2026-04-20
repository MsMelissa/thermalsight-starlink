# Day 7 — Retrospective: v2 Architecture Pivot to Pandora (WebRTC)

**Date:** 2026-04-20
**Outcome:** Day 7 v2 (native `omni.ui` in-process dashboard) abandoned. Day 7 v3 will adopt the NVIDIA GTC 2026 Pandora reference architecture (React + TypeScript frontend + WebRTC video/data channels).

---

## What v2 tried to do

Build `deps/thermalsight_dashboard/` as a project-local Kit 107.3 extension. Operator View + Engineering Diagnostics panels rendered in native `omni.ui`, wired to the OODA stack via an in-process `AlertBus` singleton and a `KitUpdateBridge` reading drone telemetry off Kit's update event stream. No HTTP layer; zero-latency in-process callbacks. `thermalsight_ooda` imported as a sibling Python package via `[[python.module]]` in `extension.toml`. Extension auto-enabled at boot by `scripts/starlink_windows.py`. Specs and instructions: `docs/day7-*-v2-SUPERSEDED.md`.

---

## Four Kit 107.3 quirks hit in sequence

| # | Quirk | Surfaced in | Attempted fix | Outcome |
|---|---|---|---|---|
| 1 | `\\wsl$\` UNC paths not accepted as Kit extension search folders | `56e4770` | `d1a0c65` (derive path from `--project-root` argparse, use Windows-native `C:\starlink_win\deps` mirror via `sync_to_windows.bat`) | Fix worked — extension was discovered after the change. |
| 2 | `omni.kit.app` declared under `[dependencies]` in `extension.toml`; Kit resolver reported "Can't find extension with name: omni.kit.app" because it is a runtime Python module, not a discoverable extension | `56e4770` (per v2 spec §4.2 example) | `7042aa6` (dropped the line, referenced Pegasus as the working model) | Fix worked. Spec §4.2 recipe corrected in the same commit. |
| 3 | `[[python.module]] path = "../../thermalsight_ooda"` unsupported. A 600-extension grep across `/isaacsim/exts/` + `/isaacsim/extscache/` found zero working examples of `..` in a `python.module` path — the mechanism only exposes directories inside the extension root | `56e4770` (per v2 spec §4.2) | `4d984a6` (switched to `sys.path.insert` in the package `__init__.py` with a `carb.log_error` visibility guard) | Fix worked. Evidence cited in the spec correction so the recipe cannot regress. |
| 4 | Extension-discovery race: `set_extension_enabled_immediate("thermalsight_dashboard", True)` called immediately after path registration runs before Kit scans the newly-registered folder, and silently does nothing. Coupled with a pre-emptive "enabled from \<path\>" print line, this masked the failure. | `d1a0c65` (investigated, but the failure mode is architectural — Kit has no synchronous "scan folder now" API that ordering can rely on) | Post-call verification via `ext_manager.is_extension_enabled(...)` caught the false-success, but there is no reliable Kit API to force a deterministic scan before the enable call | **Unresolved** — this is the quirk that made us realize we were fighting Kit's architecture rather than using it. Triggered the pivot. |

Commit record (reverted today): `56e4770` → `7042aa6` → `4d984a6` → `d1a0c65`. Reverts: `b8b490c`, `1e2c0d9`, `fb9238c`. The intermediate `7042aa6` (omni.kit.app fix) was not reverted separately — its changes rolled into the deleted directory and the SUPERSEDED spec.

---

## Why the pivot to Pandora is the right call

NVIDIA's GTC 2026 session *"Develop AI-Powered Operational Dashboards for Digital Twin Applications"* establishes this canonical 2026 reference pattern for exactly this problem domain:

- **React + TypeScript frontend** as a separate web app.
- **WebRTC video stream** from Kit to the browser (replaces the in-process viewport).
- **WebRTC data channel** for bi-directional messaging (ThermalAlerts, agent state, operator commands).
- **Kit stays a pure backend** — no `omni.ui` extension required.

This sidesteps every Kit quirk we hit today, simultaneously:

- **No omni.ui extension to discover** → quirks 1 and 4 vanish (no search-path registration, no enable race).
- **No sibling-package import** → quirk 3 vanishes (the frontend lives in its own repo/build; `thermalsight_ooda` stays in Python land, speaks only to Kit).
- **No `[dependencies]` block to mis-author** → quirk 2 vanishes.

Beyond the quirks: the Pandora pattern is strictly better for the demo narrative (CMU evaluators, HelioViews reviewers, construction-site operators), the stakeholder comparison is cleaner (browser UI is universally familiar), and Day 12's Palantir Foundry integration is an HTTP-over-HTTP proxy rather than a runtime module swap. V1's FastAPI-adjacent instincts were correct; v2 over-optimized away the boundary that made v1 extensible.

---

## What remains valid from today's work

- **`thermalsight_ooda/alerts.py` — `ThermalAlert` dataclass.** Transport-agnostic 7-field schema. Day 7 v3 WebRTC data channel serializes this exact shape to JSON; Day 12 Palantir Foundry adapter consumes the same. Preserved and restored post-revert. 5 schema tests still passing.
- **Diagnostic-first debugging pattern.** The Day 6 bbox probe set the precedent: measure before fixing. Today's wins applied the same rule — Pegasus `extension.toml` as the reference for quirk 2, the 600-extension grep as the evidence for quirk 3. "Show me a working reference in your own tree" is the Day 7 v3 default.
- **`scripts/sync_to_windows.bat` + Windows-native mirror precedent.** Validated that the Day 5 dual-runtime convention (WSL as source of truth, Windows as visual-validation mirror) holds up under Day 7 pressure. The sync + mirror pattern carries forward; only what gets synced changes.
- **Docker/Windows dual-runtime validated in this session.** Docker headless continues to run the full OODA loop cleanly (unchanged today); Windows GUI was observed rendering the datacenter scene and PATROL → INVESTIGATE → RETURN cycles at `rack_11` anomaly — the earlier stuck-in-PATROL symptom was resolved when the failed Kit extension load stopped churning the extension graph.
- **Honest-logging pattern.** The "Attempting" + post-verification branching in `d1a0c65` (now reverted) is a design lesson worth preserving: never declare a success line based on a void-returning call. v3 will inherit this discipline for its WebRTC handshake logs.

---

## Day 7 v3 budget

**12 hours across two 6-hour sessions.**

- **Session 1 (6 h):** Pandora backend on Kit side — WebRTC signaling, video streaming from the existing simulation, data-channel message protocol, ThermalAlert serialization. End state: headless test client receives video + alert messages.
- **Session 2 (6 h):** React + TypeScript frontend — layout parity with the v2 Operator View / Engineering Diagnostics panels (design system carries), WebRTC client, alert card rendering, agent diagnostics placeholder for Day 8. End state: browser dashboard docked alongside a running Isaac Sim session, full OODA cycle visible end-to-end.

v3 spec to be authored before session 1. This retrospective will be linked from the v3 spec as the "why not v2" reference.
