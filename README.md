# Native Adaptive Engineering (NAE)

A portable engineering protocol for [Claude Code](https://code.claude.com/docs): global
instructions for planning, approval gates and verification, plus nine role-specific
subagents with fixed model and effort allocations. An optional integration covers
RTK output handling.

> NAE is an independent community project. It is not affiliated with, endorsed by or
> supported by Anthropic. "Claude" and "Claude Code" are trademarks of Anthropic, PBC,
> and are used here only to say what NAE works with.

## What it installs

The installer writes only these files under your Claude Code config directory
(`~/.claude`, or `%USERPROFILE%\.claude` on Windows):

| Path | Purpose |
|---|---|
| `native-engineering/ENGINEERING.md` | Approval protocol, precedence, execution rules |
| `native-engineering/SUBAGENT_ROUTING.md` | Adaptive delegation policy |
| `native-engineering/RESOURCE_MANAGEMENT.md` | Model, effort and quota guidance |
| `native-engineering/RTK_OUTPUT.md` | *Optional:* RTK output handling ([docs/rtk.md](docs/rtk.md)) |
| `native-engineering/.nae-manifest.json` | Checksums of everything NAE wrote |
| `agents/*.md` | The nine subagents listed below |
| `CLAUDE.md` | Only the lines between `# BEGIN native-engineering` and `# END native-engineering` |
| `nae-backups/` | Permanent, private backups made before every change |

The installer never reads or writes `settings.json`, permissions, hooks, other agents, or
anything outside the marked block in `CLAUDE.md`.

### Subagents

| Agent | Model | Effort | Tools |
|---|---|---|---|
| code-explorer | haiku | low | Read, Glob, Grep |
| deep-explorer | sonnet | medium | Read, Glob, Grep |
| quick-implementer | sonnet | low | Read, Glob, Grep, Edit, Write |
| implementer | sonnet | medium | Read, Glob, Grep, Edit, Write, Bash |
| complex-implementer | opus | high | Read, Glob, Grep, Edit, Write, Bash |
| code-validator | haiku | low | Read, Glob, Grep, Bash |
| code-reviewer | sonnet | medium | Read, Glob, Grep |
| critical-reviewer | opus | high | Read, Glob, Grep |
| commit-pusher | haiku | low | Read, Glob, Grep, Bash |

### Routing

Substantial implementation that a Sonnet agent can handle is delegated by default,
unless there is a concrete reason to work directly. Trivial edits and short checks stay
in the main session. Handoffs are compact packets with soft token budgets, and agents
report in proportion to complexity. Plans name the executor for each substantial
package, and deviations are reported. Delegation is never mandatory.

**Important:** NAE consists of instructions. Claude follows them, but they are not a
security boundary. Use Claude Code's permission settings and native Plan Mode for real
enforcement.

## Requirements

- Claude Code, tested with 2.1.340. Agent `effort` frontmatter needs a recent version.
- Python 3.9 or newer, standard library only. The `python3` that ships with macOS works.
- No administrator rights are needed.

## Install

Install a tagged release rather than the development branch:

```sh
git clone --branch v1.3.0 --depth 1 https://github.com/zeroruntime/native-adaptive-engineering.git
cd native-adaptive-engineering
python3 install.py install --dry-run   # review what will change
python3 install.py install
```

On Windows, use `py install.py install` (or `python`). You can also download a release
archive and check it against `SHA256SUMS` first. See [docs/installation.md](docs/installation.md).

Restart Claude Code afterwards, then run `/agents` to confirm the agents are loaded.

## Everyday commands

```sh
python3 install.py status             # what is installed, RTK detection, backups
python3 install.py verify             # integrity check (exit 3 on problems)
python3 install.py upgrade            # from a newer checkout or tag
python3 install.py rollback --list    # list backups
python3 install.py rollback           # undo the most recent NAE change
python3 install.py uninstall          # or: python3 uninstall.py
```

Every command that writes accepts `--dry-run`. The installer stops on conflicts. It
never overwrites a file it did not write: you choose `--replace PATH` or `--keep-mine`.
See [docs/upgrading.md](docs/upgrading.md).

## Known limitations

- **Symlinks are refused.** If `~/.claude`, `CLAUDE.md`, `agents/`, `native-engineering/`
  or a managed file is a symlink, junction or reparse point (common in dotfile setups),
  the installer stops before writing anything. Supporting symlinks safely is deferred.
- **`CLAUDE_CONFIG_DIR`.** Claude Code documents that this variable relocates settings,
  history and plugins. It does not document whether CLAUDE.md and agents move too. NAE
  honours the variable but asks you to confirm with `--yes`, or to pass `--config-dir`.
- **Platform verification.** The installer is tested in CI on macOS, Linux and Windows.
  Claude Code loading NAE has been verified manually on macOS only. See
  [docs/compatibility.md](docs/compatibility.md).

## Documentation

- [Installation](docs/installation.md) · [Upgrading](docs/upgrading.md) ·
  [RTK integration](docs/rtk.md)
- [Architecture](docs/architecture.md) · [Security model](docs/security-model.md) ·
  [Compatibility](docs/compatibility.md)
- [Release process](docs/release-process.md) ·
  [Future extensibility](docs/future-extensibility.md)
- [Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md) · [Changelog](CHANGELOG.md)

## Acknowledgements

NAE's architecture was inspired by the ideas in
subagents_configs and claude-pacing. NAE
contains no code or text from either project, and neither project is affiliated with or
endorses NAE.

## License

[MIT](LICENSE).
