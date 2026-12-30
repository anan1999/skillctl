"""Validate only sanitized daily turn evidence, never transcripts or code."""
import json
import re


def require(ok):
    if not ok:
        raise ValueError("Invalid agentctl daily report")


def unique(items):
    result = dict(items)
    require(len(items) == len(result))
    return result


def load_report(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular daily report")
    with path.open("rb") as stream:
        data = stream.read(2_097_153)
    require(len(data) <= 2_097_152)
    return validate(json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique))


def matches(pattern, text):
    return isinstance(text, str) and re.fullmatch(pattern, text)


def number(n):
    return type(n) is int and 0 <= n < 2**63


def desktop_sample(sample, row, v4):
    require(isinstance(sample, dict) and set(sample) == {"status", "events", "reads", "usage"})
    status = sample["status"]
    require(status in ("verified", "pending", "missing", "interrupted", "inconsistent")
            or (v4 and status in ("partial", "reconciled")))
    require(row["via"] in ("hook", "desktop", "recovered") and row["input_tokens"] is None and row["output_tokens"] is None)
    if status == "inconsistent":
        require(sample["events"] is None and sample["reads"] is None)
    else:
        require(number(sample["events"]))
        reads = sample["reads"]
        require(isinstance(reads, list) and len(reads) <= 32
                and all(matches("[a-z0-9][a-z0-9_-]{0,63}", n) for n in reads)
                and len(reads) == len(set(reads)))
    u = sample["usage"]
    if status not in ("verified", "partial", "reconciled"):
        require(u is None)
        return
    require(row["state"] == ("interrupted" if status == "partial" else "stopped") and sample["events"] > 0)
    require(isinstance(u, dict) and set(u) == {"input_tokens", "cached_input_tokens", "output_tokens",
                                              "reasoning_output_tokens", "total_tokens"})
    require(all(number(n) for n in u.values()))
    require(u["cached_input_tokens"] <= u["input_tokens"] and u["reasoning_output_tokens"] <= u["output_tokens"]
            and u["total_tokens"] == u["input_tokens"] + u["output_tokens"])


def validate(doc):
    project = r"[a-z0-9][a-z0-9-]{0,38}/[a-z0-9][a-z0-9._-]{0,99}"
    require(isinstance(doc, dict) and set(doc) == {"schema", "harness", "projects", "turns"})
    require(doc["schema"] in ("agentctl.daily.v1", "agentctl.daily.v2", "agentctl.daily.v3", "agentctl.daily.v4") and doc["harness"] == "codex")
    v4 = doc["schema"] == "agentctl.daily.v4"
    v3 = v4 or doc["schema"] == "agentctl.daily.v3"
    if v3:
        project = "(?:" + project + "|project-[0-9a-f]{24})"
    projects, rows = doc["projects"], doc["turns"]
    require(isinstance(projects, list) and all(matches(project, p) for p in projects)
            and len(set(projects)) == len(projects))
    require(isinstance(rows, list) and len(rows) <= 1000)
    seen = set()
    for row in rows:
        require(isinstance(row, dict))
        extended = doc["schema"] != "agentctl.daily.v1" and "desktop" in row
        require(set(row) - ({"desktop"} if extended else set()) == {"id", "via", "project", "level", "model",
                "recommended", "started_ms", "elapsed_ms", "state", "input_tokens", "output_tokens"})
        require(matches("[0-9a-f]{64}", row["id"]) and row["id"] not in seen)
        seen.add(row["id"])
        require(matches(project, row["project"]) and (row["via"] in ("hook", "exec") or (extended and (row["via"] == "desktop" or (v3 and row["via"] == "recovered")))))
        require(row["model"] is None or matches(r"gpt-[a-z0-9.-]{1,64}", row["model"]))
        require((row["level"] == "unknown" if row["via"] in ("desktop", "recovered") else row["level"] in ("simple", "standard", "complex", "critical")))
        require(number(row["started_ms"]) and row["state"] in ("started", "interrupted", "stopped"))
        require(row["elapsed_ms"] is None if row["state"] == "started" else number(row["elapsed_ms"]))
        skills = row["recommended"]
        require(isinstance(skills, list) and len(skills) <= 4
                and all(matches("[a-z0-9][a-z0-9_-]{0,63}", n) for n in skills)
                and len(skills) == len(set(skills)))
        counts = (row["input_tokens"], row["output_tokens"])
        require(counts == (None, None) or (row["state"] == "stopped" and all(number(n) and n > 0 for n in counts)))
        if extended:
            desktop_sample(row["desktop"], row, v4)
        if "/" not in row["project"]:
            require(skills in ([], ["safe-change"]))
            if extended:
                require(row["desktop"]["reads"] in (None, []))
        if row["via"] == "recovered":
            require(row["state"] != "started" and row["model"] is None)
        if row["via"] in ("desktop", "recovered"):
            require(not skills)
        if row["via"] == "exec":
            require(not skills and counts[0] is not None)
    return doc
