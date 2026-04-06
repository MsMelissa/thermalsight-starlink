"""validate_hover.py — Automated pass/fail validation for PID hover performance.

Reads the flight log .npz saved by OODABackend.stop() and asserts quantitative
criteria. Exit code 0 = all pass, 1 = at least one fail.

Usage:
    python scripts/validate_hover.py [--log path/to/ooda_flight_log.npz]

Criteria:
    1. Hover stability: z ∈ [1.4, 1.6] after settling
    2. Overshoot: max(z) < 1.575 (< 5% of 1.5m setpoint)
    3. Settling time: < 2.0 seconds (uses actual dt from log, not hardcoded Hz)
    4. OODA loop latency: mean < 20ms
"""

import argparse
import sys

import numpy as np


def validate(log_path: str) -> bool:
    """Run all validation checks. Returns True if all pass."""
    data = np.load(log_path)

    time_s = data["time"]  # Actual simulation time in seconds
    position = data["position"]  # Nx3 [x, y, z]
    loop_ms = data["loop_ms"]  # Per-tick OODA latency

    z = position[:, 2]
    n_samples = len(z)
    setpoint = 1.5

    print(f"[validate] Loaded {n_samples} samples, {time_s[-1]:.2f}s total")
    print(f"[validate] z range: [{z.min():.4f}, {z.max():.4f}]")
    print()

    all_pass = True

    # --- Criterion 1: Hover stability after settling ---
    # Use time-based settling window: after 2.0s of sim time
    settle_mask = time_s >= 2.0
    if not np.any(settle_mask):
        print("FAIL  [hover stability] Not enough data after 2.0s settling window")
        all_pass = False
    else:
        z_settled = z[settle_mask]
        z_mean = z_settled.mean()
        z_min_settled = z_settled.min()
        z_max_settled = z_settled.max()
        stable = (z_min_settled >= 1.4) and (z_max_settled <= 1.6)
        status = "PASS" if stable else "FAIL"
        if not stable:
            all_pass = False
        print(
            f"{status}  [hover stability] z ∈ [1.4, 1.6] after 2.0s | "
            f"actual: [{z_min_settled:.4f}, {z_max_settled:.4f}], mean={z_mean:.4f}"
        )

    # --- Criterion 2: Overshoot ---
    max_z = z.max()
    overshoot_pct = (max_z - setpoint) / setpoint * 100
    overshoot_ok = overshoot_pct < 5.0
    status = "PASS" if overshoot_ok else "FAIL"
    if not overshoot_ok:
        all_pass = False
    print(
        f"{status}  [overshoot < 5%] max(z)={max_z:.4f} | "
        f"overshoot={overshoot_pct:.2f}%"
    )

    # --- Criterion 3: Settling time ---
    # Find first time where z stays within ±0.075m of setpoint for remainder
    tolerance = 0.075
    settled_idx = None
    for i in range(len(z)):
        if np.all(np.abs(z[i:] - setpoint) < tolerance):
            settled_idx = i
            break
    if settled_idx is not None:
        settling_time = time_s[settled_idx]
        settle_ok = settling_time < 2.0
        status = "PASS" if settle_ok else "FAIL"
        if not settle_ok:
            all_pass = False
        print(f"{status}  [settling < 2.0s] settled at t={settling_time:.3f}s")
    else:
        print("FAIL  [settling < 2.0s] never settled within ±0.075m of setpoint")
        all_pass = False

    # --- Criterion 4: OODA loop latency ---
    mean_ms = loop_ms.mean()
    max_ms = loop_ms.max()
    p99_ms = np.percentile(loop_ms, 99)
    latency_ok = mean_ms < 20.0
    status = "PASS" if latency_ok else "FAIL"
    if not latency_ok:
        all_pass = False
    print(
        f"{status}  [OODA latency < 20ms] mean={mean_ms:.2f}ms, "
        f"p99={p99_ms:.2f}ms, max={max_ms:.2f}ms"
    )

    print()
    if all_pass:
        print("ALL CHECKS PASSED")
    else:
        print("SOME CHECKS FAILED")

    return all_pass


def main():
    parser = argparse.ArgumentParser(description="Validate PID hover performance")
    parser.add_argument(
        "--log",
        default="logs/ooda_flight_log.npz",
        help="Path to flight log .npz file",
    )
    args = parser.parse_args()

    try:
        passed = validate(args.log)
    except FileNotFoundError:
        print(f"ERROR: Log file not found: {args.log}")
        print("Run a headless simulation first to generate the log:")
        print(
            "  /isaac-sim/python.sh scripts/starlink_standalone.py --headless --num-steps 500"
        )
        sys.exit(1)

    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
