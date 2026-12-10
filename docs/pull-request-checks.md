# Check skills on every pull request

Use **copies** when a team maintains separate versions of the same skill in multiple agent directories and expects their contents to match. Use **pins** when the team has committed a `skillctl.lock.json` and wants to preserve exactly those files, including deliberate customizations.

Save this as `.github/workflows/skills.yml` in the project that contains your skills. The action needs Python 3.10+ on the runner. The GitHub-hosted Ubuntu example uses the runner's Python and the action's bundled CLI.

```yaml
name: Check project skills
on: [pull_request, workflow_dispatch]
permissions:
  contents: read
jobs:
  skills:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803
        with:
          persist-credentials: false
      - uses: anan1999/skillctl@afe6aab55f810508a74a883b087de4915bdee137
        with:
          check: copies
```

The default project is the checkout root. For a monorepo, add `project: packages/my-project` under `with:`. If the skill folders should stay synchronized, start with `copies`. To enforce the project's saved versions, change the input to `check: pins`. [Create or update a project lockfile](project-lockfile.md)

## Read a result

If someone adds a line to the Claude copy and forgets the Codex copy, the check exits nonzero and the Actions log identifies the file:

```text
Skill check (copies): FAILED | comparisons: 1 | file differences: 1
  .claude/skills/handoff compared with .agents/skills/handoff
    modified: SKILL.md
```

To see the changed instructions locally, rerun `skillctl inspect . --check copies --diff`. For a pin check use `skillctl inspect . --check pins --diff`. These commands show the reference first (`-`) and the inspected copy second (`+`). Binary, non-UTF-8 and files over 1 MiB are identified without a line preview. The check keeps the same exit codes. Use `--diff --json` if you need patch contents in a machine-readable report.

Review the two files and put the intended contents in both locations. On the next run the same check passes. For pins, review the change and either restore the file or deliberately update the lockfile. To require the job before a merge, select the `skills` status check in your repository's branch rules.

| Mode | What a pass establishes | Scope |
| --- | --- | --- |
| `copies` | All discovered same-name physical copies match byte for byte for the files skillctl tracks. | Singletons and aliases supply no independent comparison. This mode checks existing copies and does not require a copy in every agent directory. |
| `pins` | Every locked skill name has a discovered copy and all its discovered copies match the pinned files. | Other names are outside the lock. Intentional differences from the upstream version are allowed when the pin includes them. |

The action is read-only. An incomplete inspection or zero comparisons exits nonzero. A missing pinned skill also fails. The check compares file contents and does not run the skills.

Run the same checks locally:

```sh
skillctl inspect . --check copies
skillctl inspect . --check pins --json
```

Plain `skillctl inspect .` keeps its existing inventory behavior. A difference is informational there.
