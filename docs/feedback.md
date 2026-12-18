# Try skillctl and share feedback

[First run / 試用心得](https://github.com/anan1999/skillctl/issues/new?template=01-trial.yml) · [Bug / 回報問題](https://github.com/anan1999/skillctl/issues/new?template=02-bug.yml) · [Idea / 提出建議](https://github.com/anan1999/skillctl/issues/new?template=03-idea.yml)

## Pick a starting point

- **No setup** — [See the illustrated walkthrough](demo.md). You can report a confusing step even if you could not install the tool.
- **With [uv](https://docs.astral.sh/uv/) and Git** — run the sample from any folder. The first run downloads the tool. The trial itself runs locally with no model calls.

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl try
```

- **With Python 3.10+ and Git** — use a fresh checkout. On Windows you can substitute `py -3` for `python`.

```sh
git clone https://github.com/anan1999/skillctl.git
cd skillctl
python -B -X utf8 skill_manage.py try
```

- **Already installed** — run `skillctl --version` and `skillctl try` (v0.3.0 or later). For an interactive exercise, run `skillctl dashboard --demo --open`. Stop the local dashboard with Ctrl+C.

## What success means

The sample creates two temporary installations. An ordinary update stops because one copy contains a local rule. The preview leaves the files alone. Merging keeps both edits and leaves the second copy unchanged. Rollback restores the first copy, including its local edit. Six `[ok]` lines and `Trial passed` confirm this example worked. The command does not scan your project or write a report to it.

If the command is missing, check `uvx --version` and `git --version`, or use the fresh checkout above. If the download fails, choose **Could not start** in the first-run form. If the trial stops, include the failed step. You can share a report directly from this page even when the CLI never starts.

## Review before sharing

Run `skillctl feedback` for the trial form, `skillctl feedback bug` for a defect or `skillctl feedback idea` for a feature request. The commands print a link and an optional environment line. Add `--open` to open an empty form in your browser. To get the same choices in the dashboard, select **試用回饋 / Feedback** at the bottom of the page.

Only the skillctl version, OS family, Python major/minor and whether Git is on PATH appear in the environment line. Copy it only if you want to. The tool never posts an issue. GitHub requires sign-in to submit. Anyone can read submitted issues. Use fictional examples and omit credentials, private paths, skill files, chat logs, raw reports and unredacted screenshots.

A sentence like “I reached rollback but couldn’t tell which copy would change” is useful. [Search existing reports](https://github.com/anan1999/skillctl/issues?q=is%3Aissue) before filing a bug. See [how reports are handled](../CONTRIBUTING.md).

## 繁體中文

沒有現成專案也能試。可先看[圖解](demo.md)，或用上方的 uvx 指令。沒有 uv 就用 Git 和 Python 3.10 以上版本下載原始碼執行。已安裝的使用者可直接執行 `skillctl try`。這六項檢查只操作暫存範例，不會讀取你的專案或上傳試用結果。

- 連安裝都沒成功也能填[試用心得](https://github.com/anan1999/skillctl/issues/new?template=01-trial.yml)，選「無法開始」並寫下卡住的步驟。
- 功能出錯時用[問題表單](https://github.com/anan1999/skillctl/issues/new?template=02-bug.yml)，寫下如何重現、預期結果和實際結果。想改善操作流程可填[建議表單](https://github.com/anan1999/skillctl/issues/new?template=03-idea.yml)。
- 執行 `skillctl feedback bug` 或在管理頁底部選「試用回饋 / Feedback」，確認後可自行複製環境摘要。加上 `--open` 只會開啟空白表單。

送出前需要登入 GitHub。內容會公開，請用虛構的範例，避免貼上金鑰、真實路徑、技能原文、對話、完整報表或未遮蔽的截圖。若暫時無法登入，可先自行留下一句心得，之後再送出。
