# Check a protected dispatch

Use [agentctl protected routing](https://github.com/anan1999/agentctl/blob/main/docs/budget.md) to choose the harness and check its funding. Share the same private `AGENTCTL_HOME` across the three tools. It defaults to `~/.config/agentctl`.

```sh
anan-agentctl budget protect
anan-agentctl --json auto --task-file review.txt > preview.json
skillctl budget --receipt preview.json
skillctl budget --receipt preview.json --target Team
```

The last command is optional and requires a configured target. Its explicit or inferred harness must match. Use `skillctl list --target Team --catalog` to export a catalog and pass it to `auto --skills catalog.json` to check an explicit binding before dispatch.

A preview never confirms a call. A stopped dispatch exits 1 with a reason. Invalid receipts and target mismatches exit 2. A completed receipt records reported usage, not task correctness or proof of payment. The reader rejects extra fields and never launches a model. Run `python ../codex-token-lab/budget_audit.py dispatch.json` to aggregate execution receipts.

With protection enabled, `task run` and live `compare` commands stop before loading arbitrary adapters. Use the protected entry point for new reviews. Other homes, older versions and external tools remain outside this protection. Free credits require a fresh, single-use operator check in agentctl. Keep the API path closed whenever billing eligibility is uncertain.
