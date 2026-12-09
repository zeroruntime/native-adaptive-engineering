"""Edit only the marked NAE block in CLAUDE.md; all other bytes are preserved."""
from __future__ import annotations

from .errors import ConflictError

BEGIN = "# BEGIN native-engineering"
END = "# END native-engineering"


def build_block(imports) -> str:
    return "\n".join([BEGIN] + ["@" + i for i in imports] + [END])


def _lines(text: str):
    return text.splitlines(keepends=True)


BOM = "\ufeff"


def _bare(line: str) -> str:
    return line.rstrip("\r\n").lstrip(BOM).strip()


def newline_of(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def find_block(text: str):
    """Return (begin_index, end_index) of marker lines, None, or raise on malformed."""
    lines = _lines(text)
    begins = [i for i, l in enumerate(lines) if _bare(l) == BEGIN]
    ends = [i for i, l in enumerate(lines) if _bare(l) == END]
    if not begins and not ends:
        return None
    if len(begins) != 1 or len(ends) != 1 or begins[0] > ends[0]:
        raise ConflictError([
            "CLAUDE.md: native-engineering markers are missing, duplicated or out of "
            "order; fix them manually before running NAE"])
    return begins[0], ends[0]


def block_text(text: str):
    span = find_block(text)
    if span is None:
        return None
    lines = _lines(text)[span[0]:span[1] + 1]
    return "\n".join(_bare(l) for l in lines)


def block_imports(text: str):
    blk = block_text(text)
    if blk is None:
        return []
    return [l[1:] for l in blk.split("\n") if l.startswith("@")]


def with_block(text: str, block: str) -> str:
    nl = newline_of(text) if text else "\n"
    blk = block.replace("\n", nl)
    span = find_block(text)
    if span is None:
        if not text:
            return blk + nl
        sep = "" if text.endswith("\n") else nl
        return text + sep + nl + blk + nl
    lines = _lines(text)
    s, e = span
    end_line = lines[e]
    trailing = end_line[len(end_line.rstrip("\r\n")):]
    bom = BOM if s == 0 and text.startswith(BOM) else ""
    return "".join(lines[:s]) + bom + blk + trailing + "".join(lines[e + 1:])


def without_block(text: str) -> str:
    span = find_block(text)
    if span is None:
        return text
    lines = _lines(text)
    s, e = span
    before, after = lines[:s], lines[e + 1:]
    if not after and before and _bare(before[-1]) == "":
        before = before[:-1]  # separator line NAE adds when appending
    elif not before and after and _bare(after[0]) == "":
        after = after[1:]
    bom = BOM if s == 0 and text.startswith(BOM) else ""
    return bom + "".join(before + after)


def rtk_import_present(text: str) -> bool:
    """True if CLAUDE.md imports RTK.md outside the NAE block."""
    span = None
    try:
        span = find_block(text)
    except ConflictError:
        pass
    for i, line in enumerate(_lines(text)):
        if span and span[0] <= i <= span[1]:
            continue
        bare = _bare(line)
        if bare.startswith("@") and bare[1:].replace("\\", "/").rsplit("/", 1)[-1] == "RTK.md":
            return True
    return False
