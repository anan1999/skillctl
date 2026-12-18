"""Read-only validation of agentctl v1 receipts. No imports from the producer."""
import re

ROUTES = {"codex": "codex-subscription", "openai-responses": "api-grant"}
GRANT = {"grant_unknown", "grant_expired", "insufficient_grant",
         "confirmation_used", "confirmation_stale", "key_unavailable"}
QUOTA = {"quota_unknown", "extra_credits_possible", "subscription_required", "subscription_unavailable",
         "quota_guard", "codex_unavailable"}
FAILURES = {"api_unconfirmed", "api_rejected", "limit_or_quota", "response_mismatch"}
COMMON = {"answer_write_failed", "usage_unknown"}


def require(ok):
    if not ok:
        raise ValueError("Inconsistent agentctl dispatch receipt")


def integer(n, low=0, high=10**12):
    return type(n) is int and low <= n <= high


def validate(row):
    require(isinstance(row, dict) and row.get("schema") == "agentctl.dispatch.v1")
    fields = {"schema", "id", "harness", "source", "level", "status", "reason", "reserved_cents",
              "input_tokens", "output_tokens"}
    require(fields <= row.keys() and isinstance(row["id"], str) and re.fullmatch("[a-f0-9]{32}", row["id"]))
    h, status, reason = row["harness"], row["status"], row["reason"]
    require(isinstance(h, str) and h in ROUTES and row["source"] == ROUTES[h])
    require(row["level"] in ("simple", "standard", "complex", "critical"))
    require(reason is None or isinstance(reason, str))
    api = h == "openai-responses"
    if api:
        require(row["level"] in ("simple", "standard"))
    if status == "completed":
        require(reason is None and integer(row["input_tokens"], 1) and integer(row["output_tokens"], 1))
        if api:
            require(row["input_tokens"] <= 128000 and row["output_tokens"] <= 512)
    else:
        require(row["input_tokens"] is None and row["output_tokens"] is None)
        if status == "preview":
            require(reason in (GRANT | {None} if api else {"check_at_execution"}))
        else:
            require(status == "stopped" and reason in (
                (GRANT | FAILURES if api else QUOTA | {"codex_unconfirmed", "codex_stopped"}) | COMMON))
    held = api and status != "preview" and reason not in GRANT
    require(integer(row["reserved_cents"]) and row["reserved_cents"] == (3 if held else 0))
    if held:
        fields.update(("remaining_cents", "expires_at"))
        require(integer(row.get("remaining_cents"), 100, 9997) and integer(row.get("expires_at"), 1))
    require(set(row) == fields)
    return row


def require_unprotected():
    """Legacy model commands cannot enforce the protected dispatch contract."""
    import os
    from pathlib import Path
    home = Path(os.environ.get("AGENTCTL_HOME") or Path.home() / ".config" / "agentctl")
    if any(os.path.lexists(home / name) for name in ("protected-v1", "grant-v1.json", "dispatch.lock")):
        raise ValueError("Protected agent home. Use agentctl auto and a dispatch receipt.")
