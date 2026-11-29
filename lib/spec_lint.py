"""Guard the writer's brief: provenance, removal verbs and pipeline drift in a spec.

The spec is the current state only — an edit replaces its text in place; history goes to
`<doc>.decisions.md`, pipeline mechanics to `<doc>.pipeline.md` (see «Document spec layers»
in docs/design.md). This linter reads raw lines outside fenced chunks — unlike
`lib.lint_prose` it does not strip inline code, because a `` `{python}` `` mention in the
brief is exactly the drift it exists to flag. `<!-- lint-ok: <id>[, <id>] -->` on a line
suppresses its own ids there (the `qmd_prose._LINT_OK_RE` syntax).

    python3 -m lib.spec_lint <spec.md> [--json] [--max-bytes N]

stdout carries the findings (a flat JSON array under --json, else the lint_prose line
format), stderr the per-rule summary — parsing consumers read stdout only. Exit 0 without
warn-severity findings, 1 with them, 2 on a missing file or a usage error. `*.decisions.md`
and `*.pipeline.md` are the register and the pipeline file: history and mechanics are
supposed to live there, so they are not linted (exit 0).
"""
from __future__ import annotations
import argparse, json, re, sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import Sequence

from lib.lint_prose import Finding
from lib.qmd_prose import _FENCE_RE, _LINT_OK_RE

_PROVENANCE = re.compile(
    r"\b20\d\d-\d\d-\d\d\b"                 # дата правки
    r"|issue\s*#|(?<![\w#&])#\d{2,4}\b"     # номер issue / PR
    r"|\b(?:владел|рецензент|соавтор)\w*",  # кто решил
    re.IGNORECASE)
# Код раунда или рецензента («RFA8-31») — провенанс мимо даты и issue, тот же id.
# Форма буквы-цифры-дефис-цифры: медицинские коды без цифры перед дефисом (ICD-10,
# DSM-5) и слитные (COVID-19) не задеваются; латинские диапазоны той же формы
# («PC1-3») — остаточный FP, белый список префиксов заведётся по факту.
_ROUND_CODE = re.compile(r"\b[A-Z]{2,5}\d{1,3}-\d{1,3}\b")
# «раньше/прежде» с датой, месяцем, сезоном или сравнением (чем/через) — период
# или союз, а не прошлое состояние. IGNORECASE — изъято/раньше бывают в начале строки.
_REMOVED = re.compile(
    r"\b(?:изъят\w*|покида\w*|покинул\w*|убран\w*|выведен|отмен\w*|утрач\w*|обращён\w*|"
    r"откатан\w*|реверс|снят(?:а|о|ы)?|бывш\w*|"
    r"(?:раньше|прежде)(?![\s,]*(?:чем\b|через\b|\d|январ|феврал|март|апрел|ма[йя]|июн|июл|"
    r"август|сентябр|октябр|ноябр|декабр|весн|лет|осен|зим)))\b",
    re.IGNORECASE)
_PIPELINE = re.compile(
    r"\b(?:guard|гвард\w*|чанк\w*|трипваер\w*|tripwire|рендер\w*|конвейер\w*|пайплайн\w*|"
    r"выгрузк\w*|фикс?тур\w*|fixture|not_built|ValueError|dpi)\b|\{python\}|inline-перемен\w*",
    re.IGNORECASE)

_PROVENANCE_MSG = ("провенанс правки в задании писателю (дата, номер issue, код раунда, "
                   "„кто решил“): решение — строкой в `<doc>.decisions.md`, в спеке "
                   "остаётся действующее состояние")
_ROUND_CODE_MSG = ("код раунда или рецензента в задании писателю: раунд — строкой в "
                   "`<doc>.decisions.md`, в спеке остаётся действующее состояние")
_REMOVED_MSG = ("строка описывает изъятое или прежнее состояние: замени действующим, "
                "историю — строкой в `<doc>.decisions.md`")
_PIPELINE_MSG = "механика конвейера в задании писателю: перенеси в `<doc>.pipeline.md`"
_SIZE_MSG = ("спека больше {n} байт: вынеси историю в реестр, механику — в конвейер, "
             "общие термины проекта — в `house.json`")

_RULES = (
    (_PROVENANCE, "spec-provenance", "warn", _PROVENANCE_MSG),
    (_ROUND_CODE, "spec-provenance", "warn", _ROUND_CODE_MSG),
    (_REMOVED, "spec-removed", "warn", _REMOVED_MSG),
    (_PIPELINE, "spec-pipeline", "info", _PIPELINE_MSG),
)
_SUMMARY_ORDER = ("spec-provenance", "spec-removed", "spec-pipeline", "spec-size")
_REGISTRY_SUFFIXES = (".decisions.md", ".pipeline.md")


def lint_spec(source: str, *, max_bytes: int = 60_000) -> Sequence[Finding]:
    findings: list[Finding] = []
    in_fence = False
    for lineno, raw in enumerate(source.splitlines(), 1):
        if _FENCE_RE.match(raw):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _LINT_OK_RE.search(raw)
        suppress = ({tok.strip() for tok in m.group(1).split(",") if tok.strip()}
                    if m else set())
        for rx, rid, severity, message in _RULES:
            if rid in suppress:
                continue
            for hit in rx.finditer(raw):
                findings.append(Finding("<spec>", lineno, hit.start() + 1, rid,
                                        severity, message, hit.group(0)))
    nbytes = len(source.encode("utf-8"))
    if nbytes > max_bytes:
        findings.append(Finding("<spec>", 1, 1, "spec-size", "info",
                                _SIZE_MSG.format(n=max_bytes), str(nbytes)))
    return sorted(findings, key=lambda f: (f.line, f.col, f.id))


def _format_text(findings: list[Finding]) -> str:
    if not findings:
        return "spec_lint: чисто."
    return "\n".join(
        f"{f.file}:{f.line}:{f.col} [{f.severity}] {f.id} — {f.message}  «{f.matched}»"
        for f in findings)


def _summary(path: str, nbytes: int, findings: list[Finding]) -> str:
    lines: dict[str, set[int]] = {}
    for f in findings:
        lines.setdefault(f.id, set()).add(f.line)
    parts = [f"{rid} {len(lines[rid])}" for rid in _SUMMARY_ORDER if rid in lines]
    detail = ", ".join(parts) if parts else "нет"
    return f"spec_lint: {path}: {nbytes} B; строк с находками: {detail}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Guard the writer's brief: provenance, removal verbs, pipeline drift")
    ap.add_argument("spec", help="<doc>.spec.md (a decisions/pipeline file is not linted)")
    ap.add_argument("--json", action="store_true", help="flat findings array on stdout")
    ap.add_argument("--max-bytes", type=int, default=60_000)
    args = ap.parse_args(argv)
    if args.spec.endswith(_REGISTRY_SUFFIXES):
        print(f"spec_lint: {args.spec}: реестр/конвейер: проверок нет", file=sys.stderr)
        print("[]" if args.json else "spec_lint: чисто.")
        return 0
    try:
        source = Path(args.spec).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"spec_lint: {args.spec}: вход не читается — {e}", file=sys.stderr)
        return 2
    findings = [replace(f, file=args.spec)
                for f in lint_spec(source, max_bytes=args.max_bytes)]
    if args.json:
        print(json.dumps([asdict(f) for f in findings], ensure_ascii=False, indent=2))
    else:
        print(_format_text(findings))
    print(_summary(args.spec, len(source.encode("utf-8")), findings), file=sys.stderr)
    return 1 if any(f.severity == "warn" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
