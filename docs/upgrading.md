# Upgrading, rollback and uninstall

## Upgrading

```sh
git fetch --tags && git checkout v1.3.1    # or extract the new release archive
python3 install.py upgrade --dry-run
python3 install.py upgrade
```

`upgrade` is the same command as `install`. For each managed file it does one of these:

| Current file | Action |
|---|---|
| Missing | Created |
| Identical to the new release | Left alone |
| Identical to what NAE installed, or to any known NAE release | Replaced |
| Anything else (you edited it, or NAE didn't create it) | **Conflict**: the upgrade stops and nothing is written |

To resolve a conflict, look at the difference first:

```sh
diff ~/.claude/agents/implementer.md payload/agents/implementer.md
```

Then choose one:

- `--replace agents/implementer.md`: take NAE's version. Your file is kept in the backup.
- `--keep-mine`: keep your version. It becomes unmanaged, so later upgrades and uninstalls
  leave it alone.

If someone edited the marked block in `CLAUDE.md`, that is also a conflict. Resolve it
with `--replace CLAUDE.md`.

### From v1.2

Pristine v1.2.0 `SUBAGENT_ROUTING.md` and `RESOURCE_MANAGEMENT.md` are recognised via
`compat/v1.2.0.json` and replaced. If you modified either file, it is a conflict: resolve
it with `--replace PATH` or `--keep-mine`. Nothing else changes.

### From v1.1

v1.1 did not write a manifest. The installer recognises pristine v1.1 files by checksum
(`compat/v1.1.0.json`) and upgrades them. What changes:

- `RESOURCE_MANAGEMENT.md`: the RTK section moves out, and one sentence changes.
- `RTK_OUTPUT.md` is added and imported, but only if `CLAUDE.md` imports `@RTK.md`.
- A manifest is written, and the block in `CLAUDE.md` gets one more import line when RTK
  is detected.
- Agents, `ENGINEERING.md` and `SUBAGENT_ROUTING.md` are unchanged.

Old `~/.claude-backup-*` folders created by v1.1 are left as they are. NAE does not manage
them.

## Rollback

```sh
python3 install.py rollback --list
python3 install.py rollback                 # latest complete backup
python3 install.py rollback --to 20261209T101500123456Z
```

Rollback:

- puts back the affected files exactly as they were before that operation, including
  their permission bits;
- deletes files the operation created.

If a file has changed since the backup was taken, rollback stops. Pass `--force` to
overwrite it.

Rollback makes its own backup first, so running `rollback` again undoes the rollback.

## Uninstall

```sh
python3 install.py uninstall --dry-run
python3 install.py uninstall                # or: python3 uninstall.py
```

What uninstall removes:

- managed files that are unchanged since installation;
- the marked block in `CLAUDE.md`. If NAE created `CLAUDE.md` and it is now empty, the
  file is deleted too;
- the manifest.

Files you modified are kept and listed. Pass `--force` to remove them as well; they stay
recoverable from the backup.

If the marked block in `CLAUDE.md` was edited, uninstall stops with a conflict and changes
nothing. Removing the files would otherwise leave the block's imports pointing at missing
files. Restore the block, or use `--force`.

If `CLAUDE.md` did not end with a newline before installation, it ends with one after
uninstall. Every other byte outside the block is preserved.

Uninstall never removes `nae-backups/`. Delete it yourself when you no longer need it.
