# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.3.0] - unreleased

Status: implemented, not publicly released.

Delegation-preferred routing. This is a behaviour change.

### Changed
- `SUBAGENT_ROUTING.md`: substantial Sonnet-capable implementation is delegated by
  default unless there is a concrete reason; compact handoff packets with soft token
  budgets; complexity-adaptive agent reports; executors are named in plans and
  deviations reported; a concise execution summary for substantial tasks (configured
  versus observed models); metrics are never invented.
- `RESOURCE_MANAGEMENT.md`: least costly capable executor weighing total consumption; no
  delegating solely to cut main-session context; no unevidenced savings claims; a
  limited-quota mode.

### Added
- `compat/v1.2.0.json`, so upgrades recognise pristine v1.2.0 files.

### Unchanged
- `ENGINEERING.md`, `RTK_OUTPUT.md`, all nine agent definitions and the installer.

## [1.2.0] - unreleased

Status: implemented, not publicly released.

Portable distribution. The engineering behaviour is the same as v1.1.

### Added
- Cross-platform installer (`install.py`): `install`, `upgrade`, `verify`, `status`,
  `rollback` and `uninstall`, all with `--dry-run`. Python 3.9+, standard library only.
- An installation manifest (`native-engineering/.nae-manifest.json`) with a checksum for
  every managed file. Version tracking and detection of your own modifications use it.
- Conflict detection. Files NAE did not write are never overwritten silently: you choose
  `--replace PATH` or `--keep-mine`.
- Permanent, private backups in `<config>/nae-backups/`, each with a manifest. Rollback
  checks for conflicts before restoring. If an operation fails partway, its changes are
  reverted automatically.
- Refusal of symlinks, junctions and reparse points in managed paths. Managed paths are
  validated against traversal.
- Automatic upgrade of an existing v1.1 installation, which has no manifest.
- Optional RTK integration (`--rtk auto|on|off`).
- `CLAUDE_CONFIG_DIR` and `--config-dir` support.
- Tests, a GitHub Actions workflow (macOS, Linux, Windows) and documentation.

### Changed
- The RTK output-handling section moved word for word from `RESOURCE_MANAGEMENT.md`
  into `RTK_OUTPUT.md`. It is imported only when the RTK integration is enabled. One
  sentence in `RESOURCE_MANAGEMENT.md` now refers to that file.
- Backups no longer copy `settings.json`, which NAE never modifies.

### Unchanged
- `ENGINEERING.md`, `SUBAGENT_ROUTING.md` and all nine agent definitions are
  byte-identical to v1.1.

## [1.1.0]

- Initial private release: engineering instructions, nine subagents and a minimal
  installer.

[Unreleased]: https://github.com/zeroruntime/native-adaptive-engineering/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/zeroruntime/native-adaptive-engineering/releases/tag/v1.3.0
[1.2.0]: https://github.com/zeroruntime/native-adaptive-engineering/releases/tag/v1.2.0
