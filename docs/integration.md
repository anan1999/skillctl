# Agent integration

[Harness Adapter v1](harness-v1.md) adds an optional top-level `harness` ID to the v1 catalog for explicitly bound targets. No executable, prompt or path is included. Unbound catalogs keep their existing shape.

Run `skillctl list --catalog` with a configured target. Add `--target Project` to choose a target or `--query NAME` to filter the list. Ordinary `list` output stays unchanged.

The `skillctl.catalog.v1` object contains a sorted `skills` array. Each validated direct installation contributes only `name`, `status` and `sha256`. The digest covers the relative file names and their SHA-256 values serialized with Python's `json.dumps(files, sort_keys=True, separators=(',', ':'))`, ASCII encoded. Missing, invalid, linked and nested entries are omitted. Skill names can still be sensitive, so keep catalogs local.

[agentctl](https://github.com/anan1999/agentctl) can select current or local-only skills and save their fingerprints in a plan. [Codex Token Lab](https://github.com/anan1999/codex-token-lab) can carry that plan ID through a paired experiment. A fingerprint identifies installed content. It cannot establish whether a model read a skill or completed a task.

See the [three-repository walkthrough](https://github.com/anan1999/agentctl/blob/main/docs/integration.md) for an isolated demo.
