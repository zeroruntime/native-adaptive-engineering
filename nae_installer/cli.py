"""Command-line interface: install | upgrade | verify | status | rollback | uninstall."""
from __future__ import annotations

import argparse
import sys

from . import backup as backup_mod
from . import ops, payload as payload_mod
from .errors import ConflictError, NAEError
from .paths import resolve_config_dir

WRITE_COMMANDS = {"install", "upgrade", "uninstall", "rollback"}


def _parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config-dir", metavar="DIR",
                        help="Claude Code config directory (default: $CLAUDE_CONFIG_DIR "
                             "or ~/.claude)")
    common.add_argument("--yes", action="store_true",
                        help="confirm using a config directory taken from CLAUDE_CONFIG_DIR")
    p = argparse.ArgumentParser(
        prog="install.py",
        description="Install, verify, upgrade, roll back or remove Native Adaptive "
                    "Engineering for Claude Code. Only NAE-managed files are touched.")
    sub = p.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True
    for name, hlp in (("install", "install or upgrade NAE"),
                      ("upgrade", "same as install")):
        s = sub.add_parser(name, parents=[common], help=hlp)
        s.add_argument("--dry-run", action="store_true", help="show actions; write nothing")
        s.add_argument("--rtk", choices=("auto", "on", "off"), default="auto",
                       help="optional RTK integration (auto: keep previous choice, else "
                            "enable only if CLAUDE.md imports @RTK.md)")
        s.add_argument("--replace", action="append", default=[], metavar="PATH",
                       help="replace this conflicting managed file (relative path, e.g. "
                            "agents/implementer.md); repeatable")
        s.add_argument("--keep-mine", action="store_true",
                       help="keep conflicting files as your own unmanaged versions")
    sub.add_parser("verify", parents=[common], help="check installation integrity")
    sub.add_parser("status", parents=[common], help="show installation and RTK status")
    s = sub.add_parser("rollback", parents=[common], help="restore an NAE backup")
    s.add_argument("--to", metavar="BACKUP_ID", help="backup id (default: latest complete)")
    s.add_argument("--list", action="store_true", help="list backups and exit")
    s.add_argument("--force", action="store_true",
                   help="overwrite files changed since the backup")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("uninstall", parents=[common], help="remove NAE-managed files")
    s.add_argument("--force", action="store_true",
                   help="also remove managed files you modified (they are backed up)")
    s.add_argument("--dry-run", action="store_true")
    return p


def _print_plan(plan, dry_run):
    for n in plan.notes:
        print("  - " + n)
    if plan.noop:
        print("Nothing to do.")
        return
    print("Planned changes%s:" % (" (dry run, nothing written)" if dry_run else ""))
    for a in plan.actions:
        print("  %-8s %s" % (a.kind, a.rel))


def main(argv=None, environ=None) -> int:
    args = _parser().parse_args(argv)
    root, source = resolve_config_dir(args.config_dir, environ)
    try:
        if (args.command in WRITE_COMMANDS and source == "CLAUDE_CONFIG_DIR"
                and not args.yes and not getattr(args, "dry_run", False)
                and not getattr(args, "list", False)):
            print("Config directory %s comes from CLAUDE_CONFIG_DIR. Claude Code does not "
                  "document that this variable relocates CLAUDE.md and agents/. Re-run "
                  "with --yes or --config-dir to confirm." % root, file=sys.stderr)
            return 2
        payload = payload_mod.load()
        print("NAE %s - config directory: %s" % (payload.version, root))

        if args.command == "status":
            print("\n".join(ops.status(root, payload, source)))
            return 0

        if args.command == "verify":
            problems, info = ops.verify(root, payload)
            for line in info:
                print("  - " + line)
            for line in problems:
                print("  FAIL " + line)
            print("Verification %s." % ("failed" if problems else "passed"))
            return 3 if problems else 0

        if args.command == "rollback" and args.list:
            for b in backup_mod.list_backups(root):
                d = b.data
                if "error" in d:
                    print("  %s  ERROR %s" % (b.id, d["error"]))
                else:
                    print("  %s  %-9s NAE %-6s %s%s" % (
                        b.id, d.get("operation"), d.get("nae_version"),
                        "complete" if d.get("complete") else "incomplete",
                        " (failed, reverted)" if d.get("failed") else ""))
            return 0

        if args.command in ("install", "upgrade"):
            replace = [r.replace("\\", "/") for r in args.replace]
            plan = ops.plan_install(root, payload, args.rtk, replace, args.keep_mine)
        elif args.command == "uninstall":
            plan = ops.plan_uninstall(root, payload, args.force)
        else:
            plan = ops.plan_rollback(root, payload, args.to, args.force)

        _print_plan(plan, args.dry_run)
        if args.dry_run or plan.noop:
            return 0
        b = ops.execute(root, plan, payload.version)
        print("Done. Backup: %s" % b.dir)
        if args.command in ("install", "upgrade"):
            problems, _ = ops.verify(root, payload)
            if problems:
                for line in problems:
                    print("  FAIL " + line)
                return 3
            print("Verified. Restart Claude Code to load the changes.")
        return 0
    except ConflictError as e:
        print("Conflicts found; no changes were made:", file=sys.stderr)
        for c in e.conflicts:
            print("  - " + c, file=sys.stderr)
        return e.exit_code
    except NAEError as e:
        print("Error: %s" % e, file=sys.stderr)
        return e.exit_code
    except OSError as e:
        print("Error: %s. No changes were made by this step." % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
