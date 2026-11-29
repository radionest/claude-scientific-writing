"""Slice the writer's brief: one task section with its bridges, not the whole spec.

The writer reads only the task's section and its neighbours (agents/scientific-writer.md,
«Вход») — the dispatcher cuts that slice with this module. A section is the extent from
its heading to the next heading of level <= its own; neighbours contribute their heading
and the first paragraph only (bridges, not full text) — the paragraph also stops at a new
top-level list item, so a dense-list section does not become the bridge. The preamble is
everything before
`## Разделы` (else before the first `## `) and travels whole; the other level-2 sections
travel whole, except «Разделы» itself and the pipeline-named ones — mechanics never reach
the writer. Every part keeps its label comment, so the writer sees what each block is.

    python3 -m lib.spec_slice <spec.md> (--section <substring> | --outline)

`--outline` prints `<level> <title> — N B` per heading; `--section` prints the slice on
stdout and `раздел «…» — N B` on stderr — N is the byte size of the assembled slice.
`*.decisions.md`/`*.pipeline.md` are not sliced (exit 2, a stderr note in the spec_lint
style). Exit 0 on success, 2 on a missing file, a usage
error, or a section substring that matches not exactly one heading (candidates on stderr).
"""
from __future__ import annotations
import argparse, re, sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from lib.qmd_prose import _FENCE_RE, _HEADING_RE


@dataclass(frozen=True)
class Heading:
    lineno: int  # 1-based
    level: int
    title: str


# Level-2 sections whose name speaks pipeline mechanics stay out of every slice: the
# writer gets brief text, not the computed-document machinery (docs/design.md, «Spec
# layers»: the pipeline file is never a writer input).
_PIPELINE_SECTION = re.compile(r"конвейер|гвард|pipeline|пайплайн", re.IGNORECASE)
# A new top-level list item ends the neighbour's first paragraph: item lines sit at
# column 0, an item's own continuation lines are indented and do not match.
_LIST_ITEM = re.compile(r"^(?:- |\d+[.)] )")
_SECTIONS_TITLE = "Разделы"
# The register and the pipeline file are not briefs — there is nothing to slice
# (the spec_lint convention: they get a stderr note and exit 2 here).
_REGISTRY_SUFFIXES = (".decisions.md", ".pipeline.md")

_PREAMBLE_MARK = "<!-- преамбула -->"
_GLOBAL_MARK = "<!-- глобальный раздел -->"
_ABOVE_MARK = "<!-- сосед сверху: только для моста -->"
_BELOW_MARK = "<!-- сосед снизу: только для моста -->"
_TASK_MARK = "<!-- раздел задачи -->"


def _headings(source: str) -> list[Heading]:
    out: list[Heading] = []
    in_fence = False
    for lineno, raw in enumerate(source.splitlines(), 1):
        if _FENCE_RE.match(raw):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _HEADING_RE.match(raw)
        if m:
            out.append(Heading(lineno, len(m.group(1)), m.group(2).strip()))
    return out


def _extent(hs: list[Heading], i: int, n_lines: int) -> tuple[int, int]:
    """1-based inclusive bounds: the heading through the line before the next heading of
    level <= its own; the last section runs to the end of the file."""
    for h in hs[i + 1:]:
        if h.level <= hs[i].level:
            return hs[i].lineno, h.lineno - 1
    return hs[i].lineno, n_lines


def _bytes(lines: list[str], start: int, end: int) -> int:
    return len("\n".join(lines[start - 1:end]).encode("utf-8"))


def outline(source: str) -> Sequence[tuple[int, str, int]]:
    lines = source.splitlines()
    hs = _headings(source)
    return [(h.level, h.title, _bytes(lines, *_extent(hs, i, len(lines))))
            for i, h in enumerate(hs)]


def _match_headings(hs: list[Heading], section: str) -> list[Heading]:
    needle = section.lower()
    return [h for h in hs if needle in h.title.lower()]


def candidates(source: str, section: str) -> Sequence[str]:
    return [h.title for h in _match_headings(_headings(source), section)]


def _first_paragraph_end(lines: list[str], start: int, end: int) -> int:
    """Last line of the first paragraph after the heading — the heading itself when the
    section opens with another heading or a blank run to its end. The paragraph stops at
    the first blank line, the next heading, or a new top-level list item: article specs
    are dense lists almost everywhere, and the neighbour is a bridge, not the section."""
    last = start
    for ln in range(start + 1, end + 1):
        text = lines[ln - 1]
        if not text.strip():
            if last > start:
                break
            continue
        if _HEADING_RE.match(text):
            break
        if last > start and _LIST_ITEM.match(text):
            break
        last = ln
    return last


def slice_spec(source: str, section: str) -> str | None:
    hs = _headings(source)
    matches = _match_headings(hs, section)
    if len(matches) != 1:
        return None
    lines = source.splitlines()
    n = len(lines)
    task_i = hs.index(matches[0])
    task = hs[task_i]
    task_start, task_end = _extent(hs, task_i, n)

    razdel = next((h for h in hs if h.level == 2 and h.title == _SECTIONS_TITLE), None)
    first2 = next((h for h in hs if h.level == 2), None)
    preamble_end = (razdel.lineno if razdel is not None
                    else first2.lineno if first2 is not None else n + 1) - 1
    # Neighbours live outside the preamble: «Разделы», preamble-internal and
    # pipeline-named headings never travel, and a task inside the preamble is not
    # repeated as a task part — the preamble already carries it whole.
    same = [k for k, h in enumerate(hs)
            if h.level == task.level and h.title != _SECTIONS_TITLE
            and h.lineno > preamble_end and not _PIPELINE_SECTION.search(h.title)]
    if task_i in same:
        pos = same.index(task_i)
        above_k = same[pos - 1] if pos > 0 else None
        below_k = same[pos + 1] if pos + 1 < len(same) else None
    else:
        above_k = None  # the task rides in the preamble: its peers start after it
        below_k = same[0] if same else None
    named = {task.lineno,
             hs[above_k].lineno if above_k is not None else None,
             hs[below_k].lineno if below_k is not None else None}
    globals_: list[tuple[int, int]] = []
    for k, h in enumerate(hs):
        if h.level != 2 or h.title == _SECTIONS_TITLE or h.lineno in named:
            continue
        if h.lineno <= preamble_end or _PIPELINE_SECTION.search(h.title):
            continue  # already inside the preamble, or pipeline mechanics
        globals_.append(_extent(hs, k, n))

    parts: list[str] = []

    def emit(mark: str, start: int, end: int) -> None:
        text = "\n".join(lines[start - 1:end]).strip("\n")
        if text:
            parts.append(f"{mark}\n{text}")

    emit(_PREAMBLE_MARK, 1, preamble_end)
    for s, e in globals_:
        emit(_GLOBAL_MARK, s, e)
    if above_k is not None:
        s, e = _extent(hs, above_k, n)
        emit(_ABOVE_MARK, hs[above_k].lineno, _first_paragraph_end(lines, s, e))
    if task.lineno > preamble_end:
        emit(_TASK_MARK, task_start, task_end)
    if below_k is not None:
        s, e = _extent(hs, below_k, n)
        emit(_BELOW_MARK, hs[below_k].lineno, _first_paragraph_end(lines, s, e))
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Slice the writer's brief: one section with its bridges")
    ap.add_argument("spec", help="<doc>.spec.md")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--section", help="case-insensitive substring of the section heading")
    group.add_argument("--outline", action="store_true",
                       help="print every heading with its section size")
    args = ap.parse_args(argv)
    if args.spec.endswith(_REGISTRY_SUFFIXES):
        print(f"spec_slice: {args.spec}: реестр/конвейер: срез не выполняется",
              file=sys.stderr)
        return 2
    try:
        source = Path(args.spec).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"spec_slice: {args.spec}: вход не читается — {e}", file=sys.stderr)
        return 2
    if args.outline:
        for level, title, size in outline(source):
            print(f"{level} {title} — {size} B")
        return 0
    matches = _match_headings(_headings(source), args.section)
    if len(matches) != 1:
        cands = [h.title for h in matches]
        if cands:
            print(f"spec_slice: «{args.section}» — не ровно один заголовок, кандидаты: "
                  + " | ".join(cands), file=sys.stderr)
        else:
            print(f"spec_slice: «{args.section}» — не найден", file=sys.stderr)
        return 2
    sliced = slice_spec(source, args.section)
    sys.stdout.write(sliced if sliced is not None else "")
    size = len(sliced.encode("utf-8")) if sliced is not None else 0
    print(f"spec_slice: раздел «{matches[0].title}» — {size} B", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
