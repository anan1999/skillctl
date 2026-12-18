# Contributing to skillctl

[Try the sample](docs/feedback.md) or [choose a feedback form](https://github.com/anan1999/skillctl/issues/new/choose). English and Traditional Chinese are welcome. You can report an installation problem even if you never ran a command.

## Reporting a problem

[Search open and closed issues](https://github.com/anan1999/skillctl/issues?q=is%3Aissue) first. If the same bug exists, add only new details. Give the smallest example you can reproduce with fictional names, what you expected and what happened. Everything posted is public. Keep credentials, private paths, skill content, conversation logs and unredacted screenshots out of issues.

## How maintainers handle feedback

1. Review first runs under [Trial reports](https://github.com/anan1999/skillctl/issues?q=is%3Aissue%20%22%5BTrial%5D%22%20in%3Atitle). Preserve the reported outcome and step. Separate completed samples, interrupted runs, setup failures and walkthrough-only feedback.
2. Reproduce problems with a disposable example. Label actionable reports `bug`, `documentation` or `enhancement`. Link duplicates to the original issue. Ask for a minimal example if evidence is missing.
3. Link the fix and regression test. Include the first fixed version when available. Invite the reporter to retry. Record maintainer verification and reporter confirmation separately.
4. Treat voluntary reports as qualitative feedback. Never infer an install count, success rate or real-project adoption from issue counts. Keep missing outcomes and the default “Not confirmed” separate from successful or failed runs.

## Testing a change

Use Python 3.10+ and Git. From the checkout, run the following commands.

```sh
python -B -X utf8 skill_manage.py try
python -B -X utf8 -m unittest discover -s tests
```

For dashboard changes, follow the Chrome setup in the [checks workflow](.github/workflows/checks.yml). Use temporary sample data, explain the user-visible change in the pull request and include a regression test for behavior changes.
