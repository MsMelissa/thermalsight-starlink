"""PalantirClient — Dual-path client for Palantir Foundry + FastAPI mock fallback.

Tries real Palantir Foundry Developer Tier (REST API + OAuth 2.0) first.
Falls back to local FastAPI mock server on localhost:8000 if Foundry is
unreachable or rate-limited. Alert dispatch is non-blocking to preserve
the 20ms OODA loop budget.
"""


class PalantirClient:
    """Dual-path Palantir Foundry client with automatic mock fallback."""

    def __init__(self):
        pass

    def send_alert(self, alert):
        """Send thermal alert — tries real Foundry, falls back to mock."""
        pass

    def get_alerts(self):
        """Retrieve recent alerts from Foundry or mock."""
        pass
