#!/usr/bin/env bash
# ==============================================================================
# Project Starlink — Pegasus v5.1.0 Setup
# ==============================================================================
# Adds Pegasus Simulator as a git submodule pinned to v5.1.0.
# Run from the project root: bash scripts/setup_pegasus.sh
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PEGASUS_DIR="$PROJECT_ROOT/deps/pegasus"
PEGASUS_TAG="v5.1.0"
PEGASUS_REPO="https://github.com/PegasusSimulator/PegasusSimulator.git"

echo "=========================================="
echo "Project Starlink — Pegasus Setup"
echo "=========================================="

# Check if already set up
if [ -d "$PEGASUS_DIR/.git" ] || [ -f "$PEGASUS_DIR/.git" ]; then
    echo "[INFO] Pegasus submodule already exists at deps/pegasus"
    cd "$PEGASUS_DIR"
    CURRENT_TAG=$(git describe --tags --exact-match 2>/dev/null || echo "unknown")
    echo "[INFO] Current version: $CURRENT_TAG"
    if [ "$CURRENT_TAG" = "$PEGASUS_TAG" ]; then
        echo "[OK] Pegasus is already at $PEGASUS_TAG"
    else
        echo "[WARN] Pegasus is at $CURRENT_TAG, expected $PEGASUS_TAG"
        echo "[ACTION] Run: cd deps/pegasus && git checkout $PEGASUS_TAG"
    fi
    exit 0
fi

echo "[STEP 1/4] Adding Pegasus as git submodule..."
cd "$PROJECT_ROOT"

# Remove .gitkeep placeholder if present
rm -f "$PEGASUS_DIR/.gitkeep" 2>/dev/null || true
rmdir "$PEGASUS_DIR" 2>/dev/null || true

git submodule add "$PEGASUS_REPO" deps/pegasus

echo "[STEP 2/4] Checking out tag $PEGASUS_TAG..."
cd "$PEGASUS_DIR"
git checkout "$PEGASUS_TAG"

echo "[STEP 3/4] Installing Pegasus in editable mode..."
cd "$PROJECT_ROOT"
# Pegasus's setup.py/pyproject.toml is in the repo root
if [ -f "$PEGASUS_DIR/setup.py" ] || [ -f "$PEGASUS_DIR/pyproject.toml" ]; then
    pip install -e "$PEGASUS_DIR"
else
    # Some versions have it in a subdirectory
    echo "[WARN] No setup.py or pyproject.toml found in Pegasus root."
    echo "[INFO] Checking subdirectories..."
    if [ -f "$PEGASUS_DIR/extensions/pegasus.simulator/setup.py" ]; then
        pip install -e "$PEGASUS_DIR/extensions/pegasus.simulator"
        echo "[OK] Installed from extensions/pegasus.simulator/"
    else
        echo "[WARN] Could not find installable package. Manual setup may be needed."
        echo "[INFO] Pegasus may need to be loaded as an Omniverse extension instead."
        echo "[INFO] Check: https://pegasussimulator.github.io/PegasusSimulator/"
    fi
fi

echo "[STEP 4/4] Registering submodule commit..."
cd "$PROJECT_ROOT"
git add .gitmodules deps/pegasus
echo ""
echo "=========================================="
echo "[DONE] Pegasus $PEGASUS_TAG installed"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Verify: python -c 'import pegasus; print(pegasus.__version__)'"
echo "  2. Commit: git commit -m 'Add Pegasus v5.1.0 submodule'"
echo "  3. Continue to Day 1 Session C: validate scene"
