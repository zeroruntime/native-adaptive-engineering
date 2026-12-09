# Installation

## 1. Get a specific release

Pick a tagged release. Don't install from `main`, which can change at any time.

**Using git:**

```sh
git clone --branch v1.3.0 --depth 1 https://github.com/zeroruntime/native-adaptive-engineering.git
cd native-adaptive-engineering
git tag -v v1.3.0   # only if tags are signed; see the release notes
```

**Using a release archive:** download `native-adaptive-engineering-1.3.0.tar.gz` (or
`.zip`) and `SHA256SUMS` from the GitHub release page, then check the archive:

```sh
sha256sum -c SHA256SUMS                       # Linux
shasum -a 256 -c SHA256SUMS                   # macOS
Get-FileHash .\native-adaptive-engineering-1.3.0.zip -Algorithm SHA256   # Windows
```

NAE never downloads or runs anything from the network. Don't pipe remote scripts into a
shell.

## 2. Review, then install

Read the files in `payload/` first. They are the only content NAE installs. Then:

| Platform | Command |
|---|---|
| macOS / Linux | `python3 install.py install --dry-run`, then `python3 install.py install` |
| Windows (PowerShell or CMD) | `py install.py install --dry-run`, then `py install.py install` |

The installer:

1. Finds your config directory: `--config-dir`, then `CLAUDE_CONFIG_DIR` (which needs
   `--yes`), then `~/.claude`.
2. Checks every managed path for symlinks, junctions and traversal, and stops if it finds
   any.
3. Compares existing files against the manifest and known NAE releases, and stops on
   conflicts.
4. Backs up every file it is about to change to `nae-backups/<id>/`.
5. Writes the files atomically, updates the marked block in `CLAUDE.md`, and records a
   manifest.
6. Runs `verify`.

## 3. Options

| Option | Meaning |
|---|---|
| `--dry-run` | Print the plan and write nothing |
| `--rtk auto\|on\|off` | Optional RTK integration ([rtk.md](rtk.md)). `auto` keeps your previous choice. On a first install, it turns the integration on only if `CLAUDE.md` already imports `@RTK.md`. |
| `--replace PATH` | Overwrite one conflicting managed file, such as `agents/implementer.md` (repeatable) |
| `--keep-mine` | Keep every conflicting file as your own unmanaged version |
| `--config-dir DIR` | Use another config directory |
| `--yes` | Confirm a directory taken from `CLAUDE_CONFIG_DIR` |

## 4. After installing

1. Restart Claude Code.
2. Run `/agents` and check the nine NAE agents are listed.
3. Use `/model` and `/effort` to choose your main-session model and effort.
4. Run `python3 install.py status` at any time.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success, or nothing to do |
| 1 | Error. Any partial change was reverted. |
| 2 | Conflict or unsafe path. Nothing was written. |
| 3 | Verification or integrity failure |
