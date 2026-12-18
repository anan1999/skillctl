# Connect a harness

A **target** is a directory of installed skills. A **harness ID** identifies the tool that will consume those files. An **adapter** is an explicitly chosen local executable that translates a job into calls understood by that tool. Registering a target never launches the adapter.

## Review with Pi

The [Pi SDK adapter](https://github.com/anan1999/agentctl/blob/68afc055e5fce110fa386517870b667f834fef49/docs/pi-adapter.md) supports a single text review through an existing Codex subscription login. For a normal Pi installation, bind the target explicitly with `--harness Team=pi`. Use the same directory for the adapter's `--skills` option. It checks the complete installed fingerprint before including the selected SKILL.md text in a role request. Benchmark prompts use supplied evidence only.

To inspect the [public paired review](https://github.com/anan1999/codex-token-lab/tree/main/cases/pi-codex-review), run `skillctl dashboard --demo-reports --open`. Select **Codex 與 Pi 實測** and choose inspect, git-diff or snapshots. The percentage compares inclusive input counts. Each total includes output as well. The [12 local records](pi-review.json) contain no answer text or authentication data. Both tools passed every check on this one review. Pi ran with no tools or automatic discovery. Do not extrapolate the result to full development sessions.

## Try it offline

[Run the three-project exercise](https://github.com/anan1999/agentctl/blob/main/docs/harness-v1.md) to try two synthetic harnesses with no account or model. For your own integration, use a separate configuration file first. The example below assumes a local skillctl checkout in the current directory.

```sh
skillctl harnesses
skillctl --config ./local-manager.json init --source . --target Team=../demo-project/.agents/skills --harness Team=my-tool --state ../demo-state --dry-run
```

Review the paths. Repeat with `--yes` in place of `--dry-run` to create the configuration. Neither command installs a skill. Existing configuration files are kept unchanged. To bind an existing target, add a top-level mapping such as `"harnesses": {"Team": "my-tool"}` alongside the existing `targets`. Keep paths and local configuration out of Git.

## Check the binding

```sh
skillctl --config ./local-manager.json locations
skillctl --config ./local-manager.json list --target Team --catalog
skillctl harnesses --adapter ./adapter.json
```

An explicit binding takes priority over path hints in the CLI and dashboard, including shared `.agents/skills` directories. The target selector displays the harness ID. Configurations without a binding keep legacy discovery. IDs contain lowercase letters, digits, hyphens and underscores, start with a letter or digit and have at most 80 characters. Each binding references an existing target label.

Use a separate trusted [adapter profile](https://github.com/anan1999/agentctl/blob/main/docs/harness-v1.md) for execution. The last command checks the local executable path and declared capabilities without running the file or sending a job. It cannot establish that a harness supports the advertised capabilities. A custom directory works for tools reading ordinary skill folders. Tools with different formats require translation in their adapter.

## Inspect evidence

After running a saved plan through agentctl, point to the updated plan file.

```sh
skillctl --config ./local-manager.json evidence --target Team --plan ./agent-home/plans/PLAN_ID.json
```

The report shows the current content match separately from each role's reported reads. An unavailable installation gives `installed_match: null`. A changed installation gives `false`. Missing read evidence stays `null`, an explicit empty list means the adapter reported no reads. The file is a local claim, not authenticated proof of which bytes the model saw. Synthetic records retain their label. Native session aggregation remains Codex-only. No adapter results are added to the 7/30-day counters.

For paired Token Lab output, import the JSON locally in the dashboard. When a batch contains two harness IDs, select a fixed variant and compare the harnesses within that variant. The report preserves missing usage and every correctness regression.

## 繁體中文

先用 `--target` 指定技能目錄，再用 `--harness Team=my-tool` 綁定工具。兩者共用相同的目標名稱。這樣其他工具即使使用 `.agents/skills`，也不會誤用 Codex 的使用次數。管理頁可直接切換已設定的目標。執行後用 `evidence` 對照計畫記載的版本和目前安裝的內容。讀取紀錄、技能版本與任務驗收分開呈現。
