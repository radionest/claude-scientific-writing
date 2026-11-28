# scientific-writing — plugin dev notes

Claude Code plugin (staged Russian scientific-medical writing + deterministic prose linter).
See `docs/design.md` for architecture.

## Tests
Run from repo root: `.venv/bin/pytest` — pytest `pythonpath` is set in `pyproject.toml`, no `PYTHONPATH=` prefix needed.
Morphology-dependent tests skip themselves when the optional extra is absent: `.venv/bin/pip install -e '.[morph]'`.

## Where a rule goes

| Rule is about | Put it in |
|---|---|
| a lexical calque, jargon, term canon | `canon/dictionary.json` (regex) |
| punctuation / orthography, closed list | `canon/orthography.json` (regex) |
| needs morphology, a whole sentence, or the whole document | `lib/checks/*.py` + a `kind: "check"` entry in `canon/orthography.json` |
| the review dimension set and its launch conditions | `canon/review-dimensions.json` (dispatched by `lib.review_plan`) |
| which model strength serves a dimension | lanes: `lanes.json` (roles) + `tier` in `canon/review-dimensions.json`, project override `lanes` in `house.json`; harness knowledge stays in the adapters (`.zcode/scripts/`, `hermes/`) |
| this document only (terms, abbreviations, wordlist) | project overlay `<git-root>/.claude/scientific-writing/dictionary.json` |
| shared across a project's documents (terms, abbreviations, passport, norms) | project pack `<git-root>/.claude/scientific-writing/house.json` (`lib/house.py`; feeds `doc-term-*`/`doc-abbrev-*` and the review plan) |
| a decision on the document text (what is in or out, and why) | `<doc>.decisions.md` — the register beside the spec, never the spec itself |
| pipeline mechanics of a computed document (guards, tripwires, chunk contracts) | `<doc>.pipeline.md` — never a writer input |
| what counts as trivial in this project's documents | `house.json` → `norms` (overrides `norms:relevance-policy`) or the spec's «Принципы работы» |
| judgment (когда тире законно, «;», ритм) | the prose skills — **not** the linter |

## Gotchas
- `tests/fixtures/*.qmd` **intentionally contain calques and punctuation errors** — they are the linter's oracle (`calques.qmd` lexical, `editor-review.qmd` orthography/punctuation/consistency). Never "fix" them; the hook (`hooks/text-lint.sh`) explicitly skips this path.
- `canon/dictionary.json` + `canon/orthography.json` are the **source of truth** for rules: `lib/lint_prose.py` consumes both and the prose skills reference them as the machine-readable source — inline calque tables were removed from the skills (the `skill` field marks a rule's owning skill — the linter itself does not route findings by it; on divergence canon wins; skills keep only judgment prose). Add or adjust a *cross-project* rule there, not in skill prose. A **project-local** overlay (`<git-root>/.claude/scientific-writing/dictionary.json`, `layer: doc`) is merged on top per-repo (add / override-by-id / `disabled` / `allow`); document-specific rules and the project term wordlist belong there.
- Morphology (`lib/morph.py`) is **optional and soft-imported** — the hook runs the linter under the system `python3`, which usually lacks it. Never make a check hard-fail without it: skip, or declare `severity_without_morph`. `mawo-pymorphy3` needs `dawg-python` and exposes `word_is_known()` only on `analyzer._dawg_dict`; `Parse.is_known` is always `True`.
- `lint_prose --json` prints a **flat array** of findings — `/text-review` and `/tune-draft` parse it. The degraded-morphology note goes to stderr on purpose; don't wrap stdout in an object.
- `.claude-plugin/plugin.json` is deliberately minimal — one field must **stay absent**:
  - **`hooks`** — for `commands`/`agents`/`outputStyles`/`themes` a manifest field *shadows* the default folder, but `hooks/hooks.json` is always auto-read and `manifest.hooks` only ever *adds* files. Pointing it at that same file is therefore a duplicate: it gets skipped and logged as a plugin load error ("Duplicate hooks file detected"). The hooks still register, but the plugin shows up errored in `/plugin`. `manifest.hooks` is only for *additional* hook files outside the standard path.
- `version` in `.claude-plugin/plugin.json` (currently `0.8.0`) is **bumped manually per release** — its presence pins the plugin version (without it Claude Code uses the git commit SHA and auto-updates per commit), so plugin updates follow explicit bumps.
- **Model identifiers never enter the repo** (it is public; the harness assigns models to lanes): lanes carry symbolic names only — `fast`/`strong` tiers in the registry, `sw-fast`/`sw-strong` keys in `hermes/sw_bridge.py`, and sw-review workflow models passed as launch args. The known exception, the dead ids in `.zcode/workflows/roadmap-write-review-fix.dwf.ts:96-97`, is tracked in issue #119 — do not replicate it. Pinned by `tests/test_lanes.py`.
- **The spec is a current-state brief, not a changelog** — `python3 -m lib.spec_lint <doc>.spec.md` flags provenance, removal verbs and pipeline drift; `lib.spec_slice` prints one section for the writer.
