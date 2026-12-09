# Compatibility

## Requirements

| Component | Requirement |
|---|---|
| Python | 3.9 or newer, standard library only |
| Claude Code | Tested with 2.1.340. Needs a version that supports `effort` in subagent frontmatter. |
| Privileges | Normal user account |

## Verification status (v1.3.0)

| Platform | Installer (CI, Python 3.9 + 3.13) | Claude Code loads NAE (manual) |
|---|---|---|
| macOS | Tested locally; CI configured | Verified on macOS with Claude Code 2.1.340 (the v1.1 content) |
| Linux | CI configured | Not yet verified |
| Windows (PowerShell/CMD) | CI configured | Not yet verified |
| WSL 2 | Treated as Linux | Not yet verified |

"CI configured" becomes "tested" once the GitHub Actions workflow has passed on that
platform. Only claim platforms that have been verified.

## Config directory

| Platform | Default |
|---|---|
| macOS / Linux | `~/.claude` |
| Windows | `%USERPROFILE%\.claude` |

`CLAUDE_CONFIG_DIR` overrides the default. Claude Code documents that it moves settings,
history and plugins. It does not document whether `CLAUDE.md` and `agents/` move with it,
so the installer asks for `--yes` before using it.

## Manual verification checklist

Use this for each platform:

1. `install.py install` into a test account or a copy of the config directory.
2. Start Claude Code and run `/agents`: the nine agents are listed with the expected
   models.
3. `/memory` lists the imported `native-engineering/*.md` files.
4. Ask a planning question and check that Claude presents a plan and waits for approval.
5. `install.py uninstall` leaves the original configuration in place.

## Static tests vs behavioural evaluation

The static tests (`tests/test_content.py`) only lock instruction wording and agent
allocations. They do not show how a model behaves; that is checked manually. For each
scenario, record the observed result; do not infer it.

| Scenario | Expected outcome |
|---|---|
| Trivial single-file edit | Done directly; no execution summary |
| Ordinary multi-file feature | Plan names implementer (Sonnet); delegated after approval; summary reports counts |
| Security-sensitive change | critical-reviewer is used |
| Sonnet attempt fails twice | Reassess or escalate to complex-implementer |

The observed runtime model may not be visible. Report the configured model and say that
the observed model could not be seen.
