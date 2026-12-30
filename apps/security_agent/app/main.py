"""Compatibility entry point for the security agent process.

The canonical template entry point is ``app.main``. This module keeps the
previous ``apps.security_agent.app.main:app`` command working while reusing the
same graph, state, configuration and lifecycle.
"""

from app.main import app

__all__ = ["app"]
