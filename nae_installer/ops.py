"""Install / upgrade / uninstall / rollback planning and transactional execution.

Every operation is computed as a Plan first. Conflicts abort before any write.
Execution backs up each affected path, applies atomic writes, and on any
failure restores the backup automatically.
"""
from __future__ import annotations

import datetime
import json
import shutil
from pathlib import Path

from . import backup as backup_mod
from . import claude_md, fsops, manifest as manifest_mod
from .errors import ConflictError, NAEError
from .frontmatter import validate as validate_frontmatter
from .paths import check_safe, to_native, validate_relpath

CLAUDE_MD = "CLAUDE.md"
NAE_DIR = "native-engineering"


class Action:
    def __init__(self, rel, kind, data=None, mode=None):
        self.rel = rel
        self.kind = kind  # create | replace | remove | restore
        self.data = data
        self.mode = mode


class Plan:
    def __init__(self, operation):
        self.operation = operation
        self.actions = []
        self.conflicts = []
        self.notes = []
        self.created_dirs = []   # dirs to create before writing (relative)
        self.cleanup_dirs = []   # dirs to remove after, if empty

    @property
    def noop(self):
        return not self.actions


def _decode(data, rel, conflicts):
    if data is None:
        return ""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        conflicts.append("%s is not valid UTF-8; NAE will not edit it" % rel)
        return None


def _preflight(root: Path, payload):
    if root.exists():
        check_safe(root)
    for rel in payload.targets() + [CLAUDE_MD, manifest_mod.MANIFEST_REL]:
        check_safe(root, rel, kind="file")
    for rel in (NAE_DIR, "agents", backup_mod.BACKUP_DIR):
        check_safe(root, rel, kind="dir")


def _allowed_files(payload):
    out = set(payload.targets())
    for c in payload.compat:
        out.update(c["files"])
    return out


ALLOWED_DIRS = {NAE_DIR, "agents"}


def _load_manifest(root: Path, payload):
    """Load the manifest and refuse any entry outside NAE's managed paths."""
    man = manifest_mod.load(root)
    if man is None:
        return None
    allowed = _allowed_files(payload)
    bad = sorted(set(man["files"]) - allowed) + \
        sorted(set(man.get("created_dirs", [])) - ALLOWED_DIRS)
    if bad:
        raise ConflictError(["%s names paths NAE does not manage (%s); it may have been "
                             "edited or tampered with. Restore it from nae-backups after "
                             "review." % (manifest_mod.MANIFEST_REL, ", ".join(bad))])
    return man


def _dirs_to_create(root: Path, rels):
    out = []
    for rel in rels:
        parts = validate_relpath(rel).parts[:-1]
        for i in range(1, len(parts) + 1):
            sub = "/".join(parts[:i])
            if not to_native(root, sub).exists() and sub not in out:
                out.append(sub)
    return out


def plan_install(root: Path, payload, rtk_mode="auto", replace=(), keep_mine=False):
    plan = Plan("install")
    _preflight(root, payload)
    replace = set(replace)
    unknown = replace - set(payload.targets()) - {CLAUDE_MD}
    if unknown:
        raise NAEError("--replace accepts only NAE-managed paths: %s"
                       % ", ".join(sorted(unknown)))

    man = _load_manifest(root, payload)
    claude_raw = fsops.read_or_none(to_native(root, CLAUDE_MD))
    text = _decode(claude_raw, CLAUDE_MD, plan.conflicts)
    if text is None:
        raise ConflictError(plan.conflicts)
    claude_md.find_block(text)  # raises on malformed markers

    if rtk_mode == "on":
        rtk = True
    elif rtk_mode == "off":
        rtk = False
    elif man is not None and "rtk" in man:
        rtk = bool(man["rtk"])
    else:
        rtk = claude_md.rtk_import_present(text)
    plan.notes.append("RTK integration: %s (%s)" % (
        "enabled" if rtk else "disabled",
        rtk_mode if rtk_mode != "auto" else
        ("kept from previous install" if man and "rtk" in man else "auto-detected")))

    baseline = dict(man["files"]) if man else {}
    if man is None:
        legacy = [r for r in payload.targets()
                  if any(c["files"].get(r) == fsops.sha256_file(to_native(root, r))
                         for c in payload.compat)]
        if legacy:
            plan.notes.append("Existing NAE installation without a manifest detected "
                              "(v1.1); upgrading it.")
    else:
        plan.notes.append("Installed NAE version: %s" % man.get("nae_version"))

    files = {}
    desired = payload.desired(rtk)
    desired_targets = {f.target for f in desired}
    for f in desired:
        path = to_native(root, f.target)
        cur = fsops.sha256_file(path)
        known = payload.known_hashes(f.target)
        if baseline.get(f.target):
            known.add(baseline[f.target])
        user_kept = f.target in baseline and baseline[f.target] is None
        if cur is None:
            plan.actions.append(Action(f.target, "create", f.data))
            files[f.target] = f.sha256
        elif user_kept and f.target not in replace:
            files[f.target] = None  # stays the user's own version (--keep-mine earlier)
        elif cur == f.sha256:
            files[f.target] = f.sha256
        elif cur in known or f.target in replace:
            plan.actions.append(Action(f.target, "replace", f.data, fsops.file_mode(path)))
            files[f.target] = f.sha256
            if cur not in known:
                plan.notes.append("Replacing locally modified %s (--replace)" % f.target)
        elif keep_mine:
            files[f.target] = None
            plan.notes.append("Keeping your version of %s (--keep-mine); it is now "
                              "unmanaged" % f.target)
        else:
            plan.conflicts.append(
                "%s differs from NAE %s and from every known NAE release (modified or "
                "not created by NAE). Use --replace %s or --keep-mine after review."
                % (f.target, payload.version, f.target))

    # Managed files no longer desired (e.g. RTK disabled).
    for rel in payload.targets():
        if rel in desired_targets:
            continue
        path = to_native(root, rel)
        cur = fsops.sha256_file(path)
        if cur is None:
            continue
        managed = rel in baseline
        pristine = cur in payload.known_hashes(rel) or (managed and cur == baseline[rel])
        if pristine or (managed and rel in replace):
            plan.actions.append(Action(rel, "remove"))
        elif managed and baseline[rel] is not None:
            plan.conflicts.append("%s was modified and would be removed; use --replace %s "
                                  "after review" % (rel, rel))
        else:
            plan.notes.append("Leaving unmanaged %s in place (not imported)" % rel)

    block = payload.block(rtk)
    current_block = claude_md.block_text(text)
    if current_block is not None and current_block != block:
        man_block_ok = man and man.get("claude_md_block_sha") == \
            fsops.sha256_bytes(current_block.encode())
        if not (current_block in payload.known_blocks() or man_block_ok
                or CLAUDE_MD in replace):
            plan.conflicts.append("CLAUDE.md: the native-engineering block was edited. "
                                  "Use --replace CLAUDE.md after review.")
    new_text = claude_md.with_block(text, block)
    if new_text != text:
        path = to_native(root, CLAUDE_MD)
        plan.actions.append(Action(CLAUDE_MD, "replace" if claude_raw is not None else "create",
                                   new_text.encode("utf-8"), fsops.file_mode(path)))

    if plan.conflicts:
        raise ConflictError(plan.conflicts)

    plan.created_dirs = _dirs_to_create(
        root, [a.rel for a in plan.actions] + [manifest_mod.MANIFEST_REL])
    new_man = {
        "schema": manifest_mod.SCHEMA,
        "nae_version": payload.version,
        "rtk": rtk,
        "files": files,
        "claude_md_block_sha": fsops.sha256_bytes(block.encode()),
        "claude_md_created": man["claude_md_created"] if man else claude_raw is None,
        "created_dirs": sorted(set((man or {}).get("created_dirs", [])) |
                               set(plan.created_dirs)),
    }
    if plan.actions or manifest_mod.semantic(new_man) != manifest_mod.semantic(man):
        new_man["installed_at"] = datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec="seconds")
        path = to_native(root, manifest_mod.MANIFEST_REL)
        plan.actions.append(Action(manifest_mod.MANIFEST_REL,
                                   "replace" if man else "create",
                                   manifest_mod.dump(new_man), fsops.file_mode(path)))
    return plan


def plan_uninstall(root: Path, payload, force=False):
    plan = Plan("uninstall")
    _preflight(root, payload)
    man = _load_manifest(root, payload)
    if man is not None:
        baseline = man["files"]
    else:
        baseline = {}
        for rel in payload.targets():
            cur = fsops.sha256_file(to_native(root, rel))
            if cur is not None and any(c["files"].get(rel) == cur for c in payload.compat):
                baseline[rel] = cur
        if baseline:
            plan.notes.append("Uninstalling NAE v1.1 (no manifest found)")

    for rel, sha in sorted(baseline.items()):
        path = to_native(root, rel)
        cur = fsops.sha256_file(path)
        if cur is None:
            continue
        if sha is None:
            plan.notes.append("Leaving %s (kept as your own version)" % rel)
        elif cur == sha:
            plan.actions.append(Action(rel, "remove"))
        elif force:
            plan.actions.append(Action(rel, "remove"))
            plan.notes.append("Removing modified %s (--force; a backup is kept)" % rel)
        else:
            plan.notes.append("Keeping modified %s (use --force to remove it)" % rel)

    claude_raw = fsops.read_or_none(to_native(root, CLAUDE_MD))
    conflicts = []
    text = _decode(claude_raw, CLAUDE_MD, conflicts)
    if text is None:
        raise ConflictError(conflicts)
    current_block = claude_md.block_text(text)
    if current_block is not None:
        man_ok = man and man.get("claude_md_block_sha") == \
            fsops.sha256_bytes(current_block.encode())
        if current_block in payload.known_blocks() or man_ok or force:
            new_text = claude_md.without_block(text)
            if man and man.get("claude_md_created") and not new_text.strip():
                plan.actions.append(Action(CLAUDE_MD, "remove"))
            else:
                plan.actions.append(Action(CLAUDE_MD, "replace", new_text.encode("utf-8"),
                                           fsops.file_mode(to_native(root, CLAUDE_MD))))
        else:
            raise ConflictError(["CLAUDE.md: the native-engineering block was edited. "
                                 "Removing NAE files would leave its imports dangling; "
                                 "restore the block or use --force after review."])

    if fsops.read_or_none(to_native(root, manifest_mod.MANIFEST_REL)) is not None:
        plan.actions.append(Action(manifest_mod.MANIFEST_REL, "remove"))
    plan.cleanup_dirs = sorted(set([NAE_DIR]) | set((man or {}).get("created_dirs", [])))
    if not plan.actions:
        plan.notes.append("NAE is not installed in this configuration directory.")
    return plan


def plan_rollback(root: Path, payload, bid=None, force=False):
    plan = Plan("rollback")
    _preflight(root, payload)
    backups = [b for b in backup_mod.list_backups(root) if "error" not in b.data]
    if bid is None:
        complete = [b for b in backups if b.data.get("complete")]
        if not complete:
            raise NAEError("no complete backups found in %s" % backup_mod.BACKUP_DIR)
        bid = complete[-1].id
    b = backup_mod.load(root, bid, allowed_files=_allowed_files(payload) |
                        {CLAUDE_MD, manifest_mod.MANIFEST_REL}, allowed_dirs=ALLOWED_DIRS)
    if not b.data.get("complete") and not force:
        raise NAEError("backup %s is incomplete (its operation failed and was reverted, "
                       "or could not be finalized); use --force to restore it anyway"
                       % b.id)
    plan.notes.append("Restoring backup %s (%s by NAE %s, %s)" % (
        b.id, b.data.get("operation"), b.data.get("nae_version"), b.data.get("created_at")))
    for entry in b.data["entries"]:
        rel = entry["path"]
        check_safe(root, rel)
        cur = fsops.sha256_file(to_native(root, rel))
        if "after_sha256" in entry and cur != entry["after_sha256"] and not force:
            plan.conflicts.append("%s changed after backup %s was taken; use --force to "
                                  "overwrite it" % (rel, b.id))
            continue
        if entry["existed"]:
            data = b.stored(entry)
            if cur != entry["sha256"]:
                plan.actions.append(Action(rel, "restore", data, entry.get("mode")))
        elif cur is not None:
            plan.actions.append(Action(rel, "remove"))
    if plan.conflicts:
        raise ConflictError(plan.conflicts)
    plan.created_dirs = _dirs_to_create(root, [a.rel for a in plan.actions if a.data is not None])
    plan.cleanup_dirs = list(b.data.get("created_dirs", []))
    return plan


def execute(root: Path, plan: Plan, version: str):
    """Apply a plan transactionally. Returns the Backup, or None for a no-op."""
    if plan.noop:
        return None
    if not root.exists():
        root.mkdir(parents=True)
    check_safe(root)
    try:
        b = backup_mod.create(root, version, plan.operation,
                              [a.rel for a in plan.actions], plan.created_dirs)
    except OSError as exc:
        raise NAEError("could not create a backup (%s); no configuration files were "
                       "changed" % exc)
    try:
        for rel in plan.created_dirs:
            check_safe(root, rel, kind="dir")
            to_native(root, rel).mkdir(exist_ok=True)
        for a in plan.actions:
            check_safe(root, a.rel)  # re-check right before writing
            path = to_native(root, a.rel)
            if a.data is None:
                fsops.remove_file(path)
            else:
                fsops.atomic_write(path, a.data,
                                   a.mode if a.mode is not None else fsops.default_file_mode())
        backup_mod.remove_empty_dirs(root, plan.cleanup_dirs)
    except BaseException as exc:
        try:
            backup_mod.restore_all(b)
            b.data["failed"] = True
            b.save()
        except BaseException as exc2:
            raise NAEError("%s failed (%s) AND automatic recovery failed (%s). Restore "
                           "manually from %s" % (plan.operation, exc, exc2, b.dir))
        if isinstance(exc, KeyboardInterrupt):
            raise
        raise NAEError("%s failed: %s. All changes were reverted from backup %s."
                       % (plan.operation, exc, b.id))
    try:
        backup_mod.finalize(b)
    except OSError as exc:
        raise NAEError("changes were applied, but backup %s could not be finalized (%s). "
                       "It still holds the original files; use `rollback --to %s --force` "
                       "to restore them." % (b.id, exc, b.id))
    return b


def verify(root: Path, payload):
    """Return (problems, info) for the installation in root."""
    problems, info = [], []
    _preflight(root, payload)
    man = _load_manifest(root, payload)
    if man is None:
        return ["NAE manifest not found (not installed by NAE >= 1.2)"], info
    info.append("Installed version %s; this package is %s"
                % (man.get("nae_version"), payload.version))
    for rel, sha in sorted(man["files"].items()):
        cur = fsops.sha256_file(to_native(root, rel))
        if sha is None:
            info.append("%s is user-kept (unmanaged)" % rel)
        elif cur is None:
            problems.append("%s is missing" % rel)
        elif cur != sha:
            problems.append("%s was modified since installation" % rel)
    raw = fsops.read_or_none(to_native(root, CLAUDE_MD))
    text = (raw or b"").decode("utf-8", "replace")
    try:
        blk = claude_md.block_text(text)
    except ConflictError as e:
        problems.extend(e.conflicts)
        blk = None
    if blk is None:
        problems.append("CLAUDE.md has no native-engineering block")
    else:
        if fsops.sha256_bytes(blk.encode()) != man.get("claude_md_block_sha"):
            problems.append("CLAUDE.md native-engineering block differs from the manifest")
        for imp in claude_md.block_imports(text):
            try:
                target = to_native(root, imp)
            except NAEError:
                problems.append("CLAUDE.md block has an invalid import %r" % imp)
                continue
            if not target.is_file():
                problems.append("CLAUDE.md imports missing file %s" % imp)
    for rel, sha in man["files"].items():
        if sha is not None and rel.startswith("agents/") and rel.endswith(".md"):
            data = fsops.read_or_none(to_native(root, rel))
            if data is not None:
                stem = validate_relpath(rel).stem
                for p in validate_frontmatter(data.decode("utf-8", "replace"), stem):
                    problems.append("%s: %s" % (rel, p))
    return problems, info


def _rtk_hooks(settings_path: Path):
    data = fsops.read_or_none(settings_path)
    if data is None:
        return None
    try:
        settings = json.loads(data.decode("utf-8"))
    except ValueError:
        return "unreadable"
    if not isinstance(settings, dict) or not isinstance(settings.get("hooks") or {}, dict):
        return "unreadable"
    found = []
    for event, groups in (settings.get("hooks") or {}).items():
        for group in groups if isinstance(groups, list) else []:
            if not isinstance(group, dict):
                continue
            for hook in group.get("hooks") if isinstance(group.get("hooks"), list) else []:
                if not isinstance(hook, dict):
                    continue
                cmd = str(hook.get("command", ""))
                if "rtk" in cmd.split() or cmd.strip().startswith("rtk "):
                    found.append("%s[%s]: %s" % (event, group.get("matcher", "*"), cmd))
    return found


def status(root: Path, payload, source: str):
    lines = ["Config directory: %s (from %s)" % (root, source)]
    if not root.exists():
        lines.append("Config directory does not exist.")
        return lines
    _preflight(root, payload)
    man = _load_manifest(root, payload)
    if man:
        lines.append("NAE installed: %s (RTK integration %s)" % (
            man.get("nae_version"), "enabled" if man.get("rtk") else "disabled"))
    else:
        lines.append("NAE manifest: none")
    text = (fsops.read_or_none(to_native(root, CLAUDE_MD)) or b"").decode("utf-8", "replace")
    exe = shutil.which("rtk")
    lines.append("RTK executable: %s" % (exe or "not found on PATH"))
    lines.append("RTK import in CLAUDE.md (@RTK.md): %s"
                 % ("yes" if claude_md.rtk_import_present(text) else "no"))
    lines.append("RTK.md present: %s" % ("yes" if (root / "RTK.md").is_file() else "no"))
    hooks = _rtk_hooks(root / "settings.json")
    if hooks is None:
        lines.append("settings.json: not present")
    elif hooks == "unreadable":
        lines.append("settings.json: unreadable JSON (not inspected further)")
    else:
        lines.append("RTK hooks in settings.json: %d" % len(hooks))
        lines.extend("  " + h for h in hooks)
        if len(hooks) > 1:
            lines.append("WARNING: more than one RTK hook found; check for duplicates "
                         "(NAE never edits hooks)")
    backups = backup_mod.list_backups(root)
    lines.append("NAE backups: %d%s" % (len(backups),
                                        (" (latest %s)" % backups[-1].id) if backups else ""))
    return lines
