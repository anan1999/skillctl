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


def validate(doc):
    project = r"[a-z0-9][a-z0-9-]{0,38}/[a-z0-9][a-z0-9._-]{0,99}"
    require(isinstance(doc, dict) and set(doc) == {"schema", "harness", "projects", "turns"})
    require(doc["schema"] == "agentctl.daily.v1" and doc["harness"] == "codex")
    projects, rows = doc["projects"], doc["turns"]
    require(isinstance(projects, list) and all(matches(project, p) for p in projects)
            and len(set(projects)) == len(projects))
    require(isinstance(rows, list) and len(rows) <= 1000)
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"id", "via", "project", "level", "model",
                "recommended", "started_ms", "elapsed_ms", "state", "input_tokens", "output_tokens"})
        require(matches("[0-9a-f]{64}", row["id"]) and row["id"] not in seen)
        seen.add(row["id"])
        require(matches(project, row["project"]) and row["via"] in ("hook", "exec"))
        require(row["model"] is None or matches(r"gpt-[a-z0-9.-]{1,64}", row["model"]))
        require(row["level"] in ("simple", "standard", "complex", "critical"))
        require(number(row["started_ms"]) and row["state"] in ("started", "interrupted", "stopped"))
        require(row["elapsed_ms"] is None if row["state"] == "started" else number(row["elapsed_ms"]))
        skills = row["recommended"]
        require(isinstance(skills, list) and len(skills) <= 4
                and all(matches("[a-z0-9][a-z0-9_-]{0,63}", n) for n in skills)
                and len(skills) == len(set(skills)))
        counts = (row["input_tokens"], row["output_tokens"])
        require(counts == (None, None) or (row["state"] == "stopped" and all(number(n) and n > 0 for n in counts)))
        if row["via"] == "exec":
            require(not skills and counts[0] is not None)
    return doc
