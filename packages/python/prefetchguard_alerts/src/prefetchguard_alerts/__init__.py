"""PrefetchGuard bounded asynchronous operational alerts."""

from .manager import Alert, AlertError, AlertManager, AlertRule, validate_webhook_url

DEFAULT_RULES = (
    AlertRule("policy_denied", "warning", "A speculative prefetch was denied"),
    AlertRule("budget_exhausted", "error", "A policy resource budget was exhausted"),
    AlertRule(
        "policy_misconfigured",
        "error",
        "A policy configuration could not be evaluated safely",
    ),
    AlertRule("telemetry_loss", "warning", "Telemetry delivery or collection was lost"),
    AlertRule("adapter_failure", "error", "An integration adapter failed"),
    AlertRule("adapter_timeout", "warning", "An integration adapter timed out"),
)

__all__ = [
    "Alert",
    "AlertError",
    "AlertManager",
    "AlertRule",
    "DEFAULT_RULES",
    "validate_webhook_url",
]
__version__ = "1.0.0-rc.1"
