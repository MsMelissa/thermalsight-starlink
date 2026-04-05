"""validate_environment.py — Verify all Project Starlink dependencies.

Checks Isaac Sim, Pegasus, PhysX, ROS 2, and Python versions against
the version locks defined in CLAUDE.md. Run this first on Day 1 to
confirm the environment is correctly configured.

Usage:
    python scripts/validate_environment.py
    # or inside Isaac Sim:
    isaac_run scripts/validate_environment.py
"""

import importlib
import subprocess
import sys

# ==============================================================================
# Version locks from CLAUDE.md — do not change without explicit discussion
# ==============================================================================
EXPECTED_VERSIONS = {
    "python": "3.11",
    "isaac_sim": "5.1.0",
    "pegasus": "5.1.0",
    "ros2": "humble",
}

RESULTS = []


def check(name: str, passed: bool, detail: str):
    """Record a check result."""
    status = "PASS" if passed else "FAIL"
    RESULTS.append((name, status, detail))
    icon = "[OK]  " if passed else "[FAIL]"
    print(f"  {icon} {name}: {detail}")


def check_python():
    """Check Python version is 3.11.x."""
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    check(
        "Python",
        version == EXPECTED_VERSIONS["python"],
        f"{sys.version} (expected 3.11.x)",
    )


def check_isaac_sim():
    """Check Isaac Sim is importable and version is 5.1.0."""
    try:
        # NOTE: This import only works inside an Isaac Sim environment
        # (Docker container or pip-installed isaacsim)
        import isaacsim  # noqa: F401

        version = getattr(isaacsim, "__version__", "unknown")
        check("Isaac Sim", "5.1" in str(version), f"version {version}")
    except ImportError:
        check(
            "Isaac Sim",
            False,
            "Not installed. Run inside Docker container or pip install isaacsim==5.1.0.0",
        )


def check_pegasus():
    """Check Pegasus Simulator is importable."""
    try:
        # Pegasus imports require Isaac Sim to be initialized first
        # This check just verifies the package is on the path
        spec = importlib.util.find_spec("pegasus")
        if spec is not None:
            check("Pegasus", True, f"Found at {spec.origin}")
        else:
            check("Pegasus", False, "Package not found on Python path")
    except Exception as e:
        check("Pegasus", False, f"Error: {e}")


def check_ros2():
    """Check ROS 2 Humble is installed."""
    try:
        result = subprocess.run(
            ["ros2", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            check("ROS 2", True, f"version {result.stdout.strip()}")
        else:
            check("ROS 2", False, f"ros2 command failed: {result.stderr.strip()}")
    except FileNotFoundError:
        check(
            "ROS 2", False, "ros2 command not found. Source /opt/ros/humble/setup.bash"
        )
    except Exception as e:
        check("ROS 2", False, f"Error: {e}")


def check_nvidia_gpu():
    """Check NVIDIA GPU is accessible."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            gpu_info = result.stdout.strip()
            check("NVIDIA GPU", True, gpu_info)
        else:
            check("NVIDIA GPU", False, "nvidia-smi failed")
    except FileNotFoundError:
        check("NVIDIA GPU", False, "nvidia-smi not found")
    except Exception as e:
        check("NVIDIA GPU", False, f"Error: {e}")


def check_python_deps():
    """Check required Python packages are installed."""
    packages = ["numpy", "scipy", "httpx", "fastapi", "uvicorn", "pyyaml", "ruff"]
    for pkg in packages:
        try:
            mod = importlib.import_module(pkg)
            version = getattr(mod, "__version__", "installed")
            check(f"Python/{pkg}", True, f"version {version}")
        except ImportError:
            check(f"Python/{pkg}", False, "Not installed")


def main():
    """Run all environment checks."""
    print("=" * 60)
    print("Project Starlink — Environment Validation")
    print("=" * 60)
    print()

    print("Python:")
    check_python()
    print()

    print("NVIDIA GPU:")
    check_nvidia_gpu()
    print()

    print("Isaac Sim:")
    check_isaac_sim()
    print()

    print("Pegasus Simulator:")
    check_pegasus()
    print()

    print("ROS 2:")
    check_ros2()
    print()

    print("Python Dependencies:")
    check_python_deps()
    print()

    # Summary
    passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
    failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
    total = len(RESULTS)

    print("=" * 60)
    print(f"Results: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    if failed > 0:
        print("\nFailed checks:")
        for name, status, detail in RESULTS:
            if status == "FAIL":
                print(f"  - {name}: {detail}")
        return 1
    else:
        print("\nAll checks passed! Ready for Day 1 Session C.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
