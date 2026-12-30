# Daily skill suggestions

[Register projects and review the Codex hooks](https://github.com/anan1999/agentctl/blob/main/docs/daily.md) first. Then export a private UTF-8 report and inspect it locally.

```sh
anan-agentctl daily report --limit 100 > daily.json
skillctl daily --report daily.json
skillctl daily --report daily.json --target Team
```

The first check requires no skillctl setup. The optional target must be configured for Codex. It compares suggested names with the current catalog. A missing catalog entry can mean the skill is absent or excluded. Without a target, membership is unknown. Suggestions do not prove that Codex read or followed a skill. A stopped task has no implied quality verdict.

The reader validates the report and rejects duplicate IDs, invalid lifecycle data and unexpected fields. It never launches an adapter or saves a transcript. Keep reports outside Git. Use [Token Lab](https://github.com/anan1999/codex-token-lab/blob/main/DAILY.md) to see interruptions and token coverage.

## Paired checks

```sh
skillctl pairs --report /private/run/results.json --skills ./skills
```

Read a trusted local [Token Lab comparison](https://github.com/anan1999/codex-token-lab/blob/main/cases/skill-pairs/README.md). No configured target, installation or model call is required. The optional skills root compares each tested SKILL.md with the corresponding local file after newline normalization. `matched` confirms text identity alone. Changed, missing or unchecked versions cannot inherit a result. This check does not verify helper scripts.

Each group includes per-case scores, lost checks, missing tasks, and signed token deltas. Shared controls are counted once per batch. Use `anan-agentctl daily import-pairs /private/run/results.json` for the private UTC weekly view. The reader validates shape and bindings but cannot authenticate a locally supplied file.

## Weekly skill evidence

Version 0.10 reads agentctl daily v1 through v4. In `weeks_utc`, the ISO week and project identify the group. `observable` counts completed named turns with available read evidence. Within those turns, `suggested` counts turns with a suggestion, `read` counts turns with an observed read, and `matched` counts turns with at least one suggested skill read. A zero denominator cannot establish a match rate. Anonymous turns do not contribute to these counters.

`partial` counts interruptions with observed usage. `reconciled` counts completed corrections. Neither establishes task quality or token savings. For the full private journal week, use `anan-agentctl daily weekly`. This reader groups only the supplied daily export.

## Desktop evidence

The reader accepts original v1 reports and the opt-in v2 Desktop extension. Each project separates `recommended` from `observed_reads`. The latter counts at most one observation per skill per turn, from a successful direct file read with a matching skill header. Partial reads can count. Composite commands, different front matter, loading by an internal client, or truncated output may leave no evidence. `read_evidence_turns` counts turns with an available read check, including empty results. No observation establishes task quality.

A turn imported with `anan-agentctl daily sync` can have reads without any hook recommendations. Membership refers to the current catalog, even for old turns. Private prompts, output, paths and additional fields are rejected by the report schema.

## Local Git and recovered usage

The v3 reader also accepts local aliases such as `project-0123456789abcdef01234567`. In [agentctl](https://github.com/anan1999/agentctl/blob/main/docs/daily.md), local Git discovery is opt-in. New unnamed checkouts have a per-installation pseudonym and only the generic safe-change suggestion. Their skill file names are withheld. The read counter excludes them.

A recovered turn comes from the Desktop journal after a missed submission. It has no inferred recommendations. The report lists recovered turns separately. A project alias is linkable across reports. Keep exports local.

## Phase 1.9 · Preview a recommendation

Pipe a short task on stdin to check one project against a trusted pair report and your installed guides.

```sh
printf '%s' 'Diagnose a failed test log' | skillctl pairs --report /private/results.json --skills ~/.codex/skills --suggest-for anan1999/codex-token-lab
```

The command returns one selected guide at most, candidate reasons, and an optional excerpt helper. The local directory is read only. Use UTF-8 input up to 32 KiB. The first 8,192 characters are considered. Guides must match the tested version, allowing Windows and Unix line endings. A recent complete comparison needs at least two pairs, no lost checks, and either a quality gain or fewer tokens with all checks passing. A missing skill, drift, an unrelated task or insufficient evidence means no promotion. The comparison expires after 90 days.

The preview considers the three supported names in the supplied report. The agentctl hook also restricts suggestions to registered hints and checks recent imports. The helper is a suggestion for the original log experiment only. Nothing is installed or executed. A recommendation does not establish skill use or success.

## Phase 2 · Audit a context study

```sh
skillctl context-gate --report /private/study/results.json
```

Audit a trusted [six-case study](https://github.com/anan1999/codex-token-lab/blob/main/cases/context/README.md) offline. Exit 0 requires every case to pass. A valid report with any blocked case returns JSON and exit 1. Inspect each verdict, lost field numbers, cached input, uncached input and output. The original comparison has one blocked case. A report fingerprint binds the public plan, not the truth of local counters.

For Skill selection add one `--history PRIOR_REPORT` per earlier batch to `pairs --suggest-for` (up to 31). Duplicate batch IDs are rejected. Only comparable history contributes. A prior loss or incomplete comparison on the same guide, runner, model and effort prevents promotion. Ordinary project hints stay independent of measured skill ranking.
