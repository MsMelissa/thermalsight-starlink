"""MockServer — FastAPI fallback for Palantir Foundry integration testing.

Runs on localhost:8000. Provides REST endpoints matching the Palantir Foundry
API surface used by the dual-path client. Stores alerts in alerts.json for
offline inspection. Used when real Foundry is unreachable or rate-limited.
"""


class MockServer:
    """FastAPI mock of Palantir Foundry REST endpoints."""

    def __init__(self):
        pass

    def start(self):
        """Start the mock server on localhost:8000."""
        pass
