"""Alert evaluation for NASIM — thresholds, severities, Persian messages.

See :mod:`nasim.alerts.engine` for the pure evaluation function and
:mod:`nasim.alerts.models` for the threshold schema (documented
defaults from public reference scales).
"""

from __future__ import annotations

from nasim.alerts.engine import evaluate_alerts
from nasim.alerts.models import (
    ALERTS_DISCLAIMER_FA,
    Alert,
    AlertKind,
    AlertSeverity,
    AlertThresholds,
)

__all__ = [
    "ALERTS_DISCLAIMER_FA",
    "Alert",
    "AlertKind",
    "AlertSeverity",
    "AlertThresholds",
    "evaluate_alerts",
]
