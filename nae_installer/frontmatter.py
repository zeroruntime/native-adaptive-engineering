"""Minimal parser/validator for flat YAML frontmatter in subagent files.

Only `key: value` lines are supported (no nesting, lists or multi-line values),
which is sufficient for the NAE payload.
"""
from __future__ import annotations

MODELS = {"haiku", "sonnet", "opus", "fable", "inherit"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
PERMISSION_MODES = {"default", "manual", "acceptEdits", "auto", "dontAsk",
                    "bypassPermissions", "plan"}


class FrontmatterError(ValueError):
    pass


def parse(text: str):
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0] != "---":
        raise FrontmatterError("file must start with '---'")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise FrontmatterError("closing '---' not found")
    meta = {}
    for n, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace() or ":" not in line:
            raise FrontmatterError("line %d: unsupported frontmatter syntax" % n)
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key in meta:
            raise FrontmatterError("line %d: duplicate key %r" % (n, key))
        meta[key] = value
    return meta, "\n".join(lines[end + 1:])


def validate(text: str, stem: str):
    """Return a list of problems (empty if valid)."""
    try:
        meta, body = parse(text)
    except FrontmatterError as e:
        return [str(e)]
    problems = []
    for key in ("name", "description"):
        if not meta.get(key):
            problems.append("missing required field %r" % key)
    if meta.get("name") and meta["name"] != stem:
        problems.append("name %r does not match file name %r" % (meta["name"], stem))
    model = meta.get("model")
    if model and model not in MODELS and not model.startswith("claude-"):
        problems.append("unknown model %r" % model)
    if meta.get("effort") and meta["effort"] not in EFFORTS:
        problems.append("unknown effort %r" % meta["effort"])
    if meta.get("permissionMode") and meta["permissionMode"] not in PERMISSION_MODES:
        problems.append("unknown permissionMode %r" % meta["permissionMode"])
    if "tools" in meta and not [t for t in meta["tools"].split(",") if t.strip()]:
        problems.append("empty tools list")
    if not body.strip():
        problems.append("empty agent prompt")
    return problems
