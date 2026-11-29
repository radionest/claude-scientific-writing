---
name: writing-scientific-documents
description: Use when writing or substantially revising a Russian scientific-medical document (research report, journal article, educational article, chapter of a Quarto book) in Quarto .qmd — when starting a new section, drafting from a spec, or preparing prose for a PR/editor. Routes through spec → write → review → fix and the calque linter.
---

# Writing Scientific Documents (orchestrator)

## Overview
Russian scientific writing runs as **spec → write → review → fix**, never freehand. The discipline that
keeps prose canon-clean is **placement**: each stage invokes the right sub-skill/tool, so calques and
repeats are caught before a PR, not in a later cleanup commit.

## Stages
1. **Spec.** No document without a spec. A standalone document's spec set is three files beside
   the `.qmd`, split by consumer: `<doc>.spec.md` (the writer's brief), `<doc>.decisions.md` (the
   owner's decisions register) and, for computed documents, `<doc>.pipeline.md`;
   if absent → run `/scientific-writing:init-doc-spec`. The spec is the current state only: an
   edit replaces its text in place; provenance, «before» snippets and pipeline mechanics are
   never appended to it. It fixes sections (from the genre profile) + canonical terms + doc-local
   forbidden phrasings. A chapter of a multi-chapter Quarto book carries no spec of its own: the
   chapters share a per-book spec in `<book>/specs/*.md` next to the book's `_quarto.yml`
   (in rtk_lung_segmentation: `review/final_act/specs/`) — read that, and create a spec there
   only if the book has none.
2. **Write.** Dispatch the `scientific-writer` agent (or write per the spec yourself). Hand the
   writer spec parts, not the file: the working principles, terms, abbreviations, protected
   wordings and the task's section with its neighbours; the decisions register is never a writer
   input. Obey the genre profile's style; every quantitative claim cited; never introduce a
   dictionary calque.
   Slice for the writer: `PYTHONPATH=${CLAUDE_PLUGIN_ROOT} python3 -m lib.spec_slice <doc>.spec.md --section "<section>"`.
   - **House samples.** If the project pack carries `house.samples`
     (`<git-root>/.claude/scientific-writing/house.json`), hand them to the writer as the
     owner-approved sound reference.
   - **REQUIRED SUB-SKILL:** For substantive sections (Введение/Методы/Результаты/Реферат/Заключение),
     lay out the section moves (`canon/section-moves.md`) and the paragraph contract first;
     before drafting a Results or Discussion paragraph — a one-line plan (reader question →
     finding in words → numbers), and for Methods/Results the news test
     (`scientific-writing:reader-first-academic-prose/references/relevance.md`) —
     scientific-writing:reader-first-academic-prose; cold read of the final candidate after edits.
   - **REQUIRED SUB-SKILL:** For the «Обсуждение» section, use scientific-writing:writing-discussion
     (moves × topics, the findings → comparison → meaning cycle, anti-patterns).
3. **Review.** Run `/scientific-writing:text-review` on the changed prose: the deterministic linter +
   the ensemble dispatched from the review plan —
   `PYTHONPATH=${CLAUDE_PLUGIN_ROOT} python3 -m lib.review_plan <file.qmd> [--mode diff|light|deep|full] [--before <path>] --json`
   (`canon/review-dimensions.json` declares the dimensions and their launch conditions).
   Reviewers get the same spec parts with the checkable sections plus the decisions register
   in full.
   - **REQUIRED SUB-SKILL:** Use scientific-writing:writing-russian-academic-prose for phrase-level findings.
   - **REQUIRED SUB-SKILL:** Use scientific-writing:say-it-once-academic-prose for cross-section repeats (multi-section docs).
4. **Fix.** Сначала классы раунда (`references/review-round.md`), потом правь через
   `/scientific-writing:text-edit` (light/deep): protected inventory до правки → минимальные
   правки → `lib.revision_guard` → для deep — argument- и fidelity-ревью вместе, точного
   кандидата (контракт — `references/rewrite-preservation.md`). Решение владельца — строка
   реестра (`superseded by` при откате); экземпляр класса — одна строка в спеку. Находки
   закрывай статусами (`fixed`, `blocked`, `not-applicable`; `declined-by-owner-decision` —
   со ссылкой на строку реестра `<doc>.decisions.md`; если его нет — раздел «Зафиксированные решения» спеки) —
   закрытое решением владельца повторно не поднимается.
   **Never bake a calque silently — fix or leave `<!-- TODO ред: … -->`.** Re-run the
   linter until the diff is clean. After editing the spec, re-check the brief:
   `PYTHONPATH=${CLAUDE_PLUGIN_ROOT} python3 -m lib.spec_lint <doc>.spec.md`.

## Red flags — STOP
- Drafting prose with no spec → run `/scientific-writing:init-doc-spec` first.
- "I'll clean up the calques later" → that is the churn this skill exists to kill. Fix in the fix stage.
- Applying an editor's docx review verbatim → still counts as editing; run the review/fix pass.
- A fix by a single comment without reading the paragraph after it → the isolated read of three sentences is mandatory.
- A fix by anchor without a class → it recurs in the next paragraph; classify first.
