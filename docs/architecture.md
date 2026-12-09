# Architecture

```
payload/                  content installed into the Claude config directory
  payload.json            target path, component (core|rtk), import flag, sha256
  native-engineering/     instruction files imported from CLAUDE.md
  agents/                 nine subagent definitions
compat/vX.Y.Z.json        checksums of earlier releases, used to recognise pristine files
nae_installer/
  paths.py                config-dir discovery, relative-path validation, link checks
  fsops.py                hashing, atomic write (temp file + fsync + os.replace)
  claude_md.py            find and replace only the marked block; line endings kept
  manifest.py             native-engineering/.nae-manifest.json
  backup.py               nae-backups/<id>/backup.json + files/
  ops.py                  plan → conflicts → backup → apply → finalize, auto-revert
  frontmatter.py          flat-YAML validator for agents
  cli.py                  argparse front end
install.py, uninstall.py  entry points (Python ≥ 3.9 check)
```

## Instruction loading

Claude Code loads `~/.claude/CLAUDE.md` in every session. NAE adds a block:

```
# BEGIN native-engineering
@native-engineering/ENGINEERING.md
@native-engineering/SUBAGENT_ROUTING.md
@native-engineering/RESOURCE_MANAGEMENT.md
@native-engineering/RTK_OUTPUT.md        <- only when the RTK integration is on
# END native-engineering
```

Each `@` import resolves relative to the file that contains it, and imports can nest up
to four levels deep. User-level agents in `~/.claude/agents/` take priority over agents
from plugins.

## Operation lifecycle

1. **Preflight.** Validate every managed path. Refuse symlinks, junctions and reparse
   points from the config root down.
2. **Plan.** Compare each target with the payload, the manifest and known releases.
   Produce actions and conflicts.
3. **Stop on conflict.** Exit with code 2 before anything is written.
4. **Back up.** Copy every affected path into `nae-backups/<id>/files/`, and record
   whether it existed, its checksum, size and mode.
5. **Apply.** Re-check each path, then write it atomically.
6. **Finalize.** Record the checksum after the change for each entry, which lets rollback
   detect later edits. Mark the backup complete.
7. **On any failure in steps 5–6:** restore everything from that backup, mark it failed,
   and exit 1.

## Idempotence

The manifest stores checksums but no timestamp in its compared fields. If nothing differs,
a repeat install writes nothing and creates no backup.
