# Daily skill suggestions

[Register projects and review the Codex hooks](https://github.com/anan1999/agentctl/blob/main/docs/daily.md) first. Then export a private UTF-8 report and inspect it locally.

```sh
anan-agentctl daily report --limit 100 > daily.json
skillctl daily --report daily.json
skillctl daily --report daily.json --target Team
```

The first check requires no skillctl setup. The optional target must be configured for Codex. It compares suggested names with the current catalog. A missing catalog entry can mean the skill is absent or excluded. Without a target, membership is unknown. Suggestions do not prove that Codex read or followed a skill. A stopped task has no implied quality verdict.

The reader validates the report and rejects duplicate IDs, invalid lifecycle data and unexpected fields. It never launches an adapter or saves a transcript. Keep reports outside Git. Use [Token Lab](https://github.com/anan1999/codex-token-lab/blob/main/DAILY.md) to see interruptions and token coverage.
