# skillctl

[Paired skill checks](docs/daily.md#paired-checks) · Compare scores, token changes and the tested version with your local SKILL.md.

[Daily Codex workflow](docs/daily.md) · Check suggested skills against your current Codex catalog without starting a model.

[Check a protected dispatch](docs/budget.md) with `skillctl budget --receipt dispatch.json`. Inspect a stop reason or check that the selected harness matches a named target.

skillctl helps teams inspect, install, and update `SKILL.md` files across Claude Code, Codex, Cursor, and Pi. Preview an upstream update, review it alongside local rules, and choose how to resolve conflicts before applying it. Use a portable lockfile to pin the skills a project depends on.

[Read the walkthrough](docs/demo.md) · [繁體中文快速入門](docs/quickstart.zh-TW.md) · [CLI guide](docs/guide.md) · [Agent integration](docs/integration.md)

## Try it without a project

With [uv](https://docs.astral.sh/uv/) and Git on your PATH, run this from any folder.

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl try
```

Watch an update stop before overwriting a local rule, merge both edits, then restore the previous copy. All six checks use temporary sample files. The command needs no agent, account or API key. The first download needs internet access.

[See the illustrated example](docs/demo.md) · [Other ways to try](docs/feedback.md) · [Share a first run](https://github.com/anan1999/skillctl/issues/new?template=01-trial.yml) · [Report a bug](https://github.com/anan1999/skillctl/issues/new?template=02-bug.yml) · [Suggest an improvement](https://github.com/anan1999/skillctl/issues/new?template=03-idea.yml)

## Bring your own harness

[Connect another harness](docs/harness-v1.md) · [Run the offline three-project demo](https://github.com/anan1999/agentctl/blob/main/docs/harness-v1.md)

Use `skillctl harnesses` for supported layouts. Explicitly bind a shared skill folder to a tool, pass selected file hashes to agentctl, and compare two harnesses on the same Token Lab fixture. No background service is required.

**[Pi and Codex on a real skillctl update](https://github.com/anan1999/codex-token-lab/tree/main/cases/pi-codex-review)** · Both passed 6/6 text reviews. In both harnesses, sending the skillctl diff instead of both full folders saved about 10,810 input tokens per review. Explore the paired results offline with `skillctl dashboard --demo-reports --open` and select **Codex 與 Pi 實測**.

## Start with your project

Run one command in a project to see installed copies, repeated names, differences and missing references. No configuration is needed. This view is read-only.

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl start --open
```

Already installed? Run `skillctl` for a terminal summary. Try `skillctl dashboard --demo --open` to preview, merge and undo an update in a temporary workspace.

![Guided skill management with copy status, filters and a safe merge exercise](docs/workspace-library.png)

[Explore usage, quality and Token Lab comparisons](docs/guide.md#read-the-evidence) with `skillctl dashboard --demo-reports --open`. The example uses synthetic skill reports and a separate, published Token Lab comparison.

**[Real review benchmark](https://github.com/anan1999/codex-token-lab/blob/main/cases/skillctl-review/README.md)** · On one historical update to `skillctl-manager`, sending the `inspect --diff --json` changes instead of both full skill folders saved 10,811 input tokens per review (37.03%). A scoped Git diff saved 36.98%. All nine live reviews passed the same checks.

## Inspect your own project

From a project that uses agent skills, run:

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl inspect .
```

See the skills under `skills/`, `.agents/skills/`, `.claude/skills/`, `.cursor/skills/` and `.pi/skills/`. When two folders contain the same skill name, see which files differ between copies, even without an upstream. Links to a discovered copy appear as aliases. Inspection reads the project without running its skills or creating configuration. If the project contains a `skillctl.lock.json`, it compares each same-named copy with the pinned files and any recorded upstream snapshot.

If inspection reports `modified: SKILL.md`, add `--diff` to the same command to see the actual instructions. For example, two copies of a handoff skill might differ by one rule:

```diff
--- .agents/skills/handoff/SKILL.md
+++ .claude/skills/handoff/SKILL.md
@@ -1 +1 @@
-Ask the reviewer.
+Ask the release lead.
```

The minus line comes from the comparison copy and the plus line from the inspected copy. You decide which rule belongs in each location. Plain inspection and the default GitHub Action show filenames only.

Already have a local upstream checkout? For a one-time run, pass the directory containing its skill folders:

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl inspect . --source ../team-skills/skills
```

The report lists files added, modified or removed relative to that local copy. An upstream marked **unknown** needs a reference before edits can be identified. Use `--json` for the per-file results. Differences exit successfully; incomplete inspections report the paths that need attention.

## Catch skill drift in pull requests

If a PR updates the Claude copy of a skill and leaves the Codex copy behind, the skillctl GitHub Action names the differing files and fails the check. A team with a committed lockfile can instead check its pinned contents, including approved customizations. [Copy the workflow into your project](docs/pull-request-checks.md)

## Try it on disposable skills

With **uv** and **Git** installed, run this from a writable directory:

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl demo --open
```

The demo runs five file checks in temporary directories, then opens `skillctl-demo.html`. Your installed skills stay untouched. To run in a terminal only, omit `--open`. Run it again with `--output another-report.html` to keep both reports.

To try the interactive management page with disposable skills:

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl dashboard --demo --open
```

Select **merge-demo** and **預覽合併更新** to see how your local edit combines with the upstream change. Stop the dashboard with Ctrl+C.

<details>
<summary>Use Python 3.10+ and Git from a source checkout</summary>

```sh
git clone https://github.com/anan1999/skillctl.git
cd skillctl
python -X utf8 demo.py --open
```

For the management commands below, replace `skillctl` with `python -X utf8 skill_manage.py`. The checkout runs with the Python standard library.

</details>

## Use it on your own skills

Install the CLI in a persistent environment so your saved configuration can keep using its bundled example skills:

```sh
uv tool install git+https://github.com/anan1999/skillctl.git
skillctl init
skillctl locations
```

During setup, choose the folder containing your upstream skills and the folder your agent reads. Review the paths before saving. Setup writes a configuration file. Your skills only change when you apply a plan. [Setup guide](docs/initialization.md)

With the bundled examples and a single target, try:

```sh
skillctl preview install skillctl-manager
```

Read the destination and file changes in the output. To install that exact plan, run `skillctl apply YOUR_PLAN_ID` with the returned ID. With several targets, pass the same `--target "NAME"` to both commands. [Agent setup](skills/skillctl-manager/references/setup.md)

## How we checked which skills Codex had read

We used skillctl to install `skillctl-manager` in our own Codex setup. After previewing and applying the install, we checked every installed file against the package and its receipt. An agent then read the installed `SKILL.md` through a tool.

From another working directory, we used the installed manager to search for skills by a symptom described in Chinese, query the 7-day and 30-day usage reports, and look up an existing quality evaluation. The new manager appeared in the confirmed-read records. Those counts give a lower bound on file reads. [Read the verification notes](docs/manager-verification.md#real-local-acceptance)

## What can I do with it?

| When you want to… | Start here |
| --- | --- |
| Update a customized skill and inspect conflicts | [Diff, keep, merge and rollback](docs/guide.md#understand-and-resolve-a-blocked-update) |
| Pin this project’s skills and restore them on another machine | [Portable lockfiles](docs/project-lockfile.md) |
| Bring existing skills under management | [Scan and adopt](docs/guide.md#manage-the-skills-you-already-have) |
| See which skills Codex has actually read | [Usage evidence and its limits](docs/guide.md#usage-and-quality-together) |
| Compare a skill with a no-skill baseline on copied projects | [Experimental task trials](docs/task-trials.md) |
| Manage skills through a local web page | [Open your configured locations with `skillctl dashboard --open`](docs/guide.md#local-management-page) |

Installation and updates work locally with Python and Git. Lockfiles contain the skill contents, including local edits, so review them before sharing. An observed file read measures loading. To evaluate the result of a task, use a task-specific check.

## Verification and feedback

CI checks local file links, images and Markdown heading links in this README and the `docs/` guides. The [test workflow](.github/workflows/checks.yml) also installs the package, runs the demo outside the checkout, and runs the test suite on Linux, Windows and macOS. From a checkout, run the suite with:

```sh
python -B -m unittest discover -s tests -v
```

Use `skillctl feedback bug` to preview a link and an optional environment summary. [How to give feedback](docs/feedback.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

[Preview skill suggestions against local guide versions](docs/daily.md).

[Audit context regressions and compare multiple skill trials](docs/daily.md).
