import os
import sys

import carb

# Kit 107.3's [[python.module]] path mechanism only exposes directories
# inside the extension root. A 600-extension grep across /isaacsim/exts
# and /isaacsim/extscache found zero uses of '..' in a python.module path;
# none of Pegasus, isaacsim.*, omni.* ship that pattern. thermalsight_ooda
# lives at the project root, outside this extension — so we insert it on
# sys.path here, before any downstream `from thermalsight_ooda...` import.
_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
_OODA_MARKER = os.path.join(_PROJECT_ROOT, "thermalsight_ooda", "alerts.py")

if not os.path.isfile(_OODA_MARKER):
    carb.log_error(
        f"[ThermalSight] thermalsight_ooda not found at expected "
        f"location: {_PROJECT_ROOT}. Extension will fail to import. "
        f"Run scripts/sync_to_windows.bat if this is the Windows runtime."
    )

if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from .extension import ThermalSightDashboardExtension  # noqa: E402

__all__ = ["ThermalSightDashboardExtension"]
