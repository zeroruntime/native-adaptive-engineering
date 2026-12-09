# Security model

## Assets

The user's Claude Code configuration: instructions, settings, permissions, hooks, agents,
credentials and session history.

## Guarantees

| Area | Guarantee |
|---|---|
| Scope | Writes only the paths in `payload/payload.json`, the marked block in `CLAUDE.md`, the manifest, and `nae-backups/`. |
| Settings | Never opens `settings.json` for writing. It is read only by `status`, to count RTK hooks. |
| Permissions | Never changes Claude Code permissions. Every agent uses `permissionMode: default`. |
| Network | No network access, no telemetry, no update checks, no remote scripts. |
| Privileges | Runs as the current user. Never needs administrator rights. |
| Credentials | Never reads or collects credentials. Backups don't include `settings.json`. |
| Overwrites | Never overwrites content NAE didn't write unless you pass `--replace` explicitly. |
| Recovery | Each file is written atomically. A failed operation is rolled back. Backups are permanent. |

## Path safety

- Managed relative paths must use forward slashes only. They cannot be absolute or
  contain `..`, `.`, empty segments, backslashes, drive letters or NUL. This applies to
  the payload, the manifest and backups.
- Every component from the config root down to a target is checked with `lstat`. A
  symlink (`S_ISLNK`), a Windows reparse point (`FILE_ATTRIBUTE_REPARSE_POINT`, which
  includes junctions), or anything `os.path.isjunction` flags makes the operation abort
  before any write, naming the path. A file where a directory is expected, or the
  reverse, also aborts.
- Components above the config root are not checked (for example macOS
  `/var -> /private/var`).
- Paths named in the manifest and in backups must be ones NAE manages: payload targets,
  targets of known releases, `CLAUDE.md` and the manifest. A tampered manifest or backup
  that names `settings.json` or any other path is refused.
- Windows device names (`NUL`, `CON`, `COM1`, and so on), control characters, and path
  segments ending in a dot or space are rejected.
- Backup ids must match `^\d{8}T\d{12}Z$`. Every stored copy is checked against its
  recorded checksum before it is restored.

## Residual risks

- **Race between check and write.** A local process running as the same user could
  replace a directory with a link after the check. Paths are re-checked just before each
  write, which narrows the window but cannot close it. Anyone able to do this can already
  modify the configuration directly.
- **Windows backup privacy.** Backups inherit the permissions of your user profile
  folder, because POSIX modes don't apply on Windows. On macOS and Linux, backup folders
  are `0700` and files are `0600`.
- **Cloud-synced folders on Windows.** OneDrive placeholders and deduplicated files are
  reparse points too, so a config directory inside such a folder is refused. There is no
  override in v1.2.
- **Instructions are not enforcement.** The approval protocol is guidance that the model
  follows. Use Claude Code permissions and sandboxing for hard limits.
- **The payload itself.** Review `payload/` before installing. Release archives come with
  `SHA256SUMS`.
