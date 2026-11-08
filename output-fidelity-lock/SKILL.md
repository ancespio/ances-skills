---
name: output-fidelity-lock
description: Use when transcribing, translating, rewriting, or transferring source facts where identifiers, names, numbers, units, dates, versions, missing values, or table cells must remain faithful. For PDF OCR, compare against an independent source projection; this is a content-fidelity check, not proof that OCR or the source is correct.
---

# Output Fidelity Lock

Use this skill when a task must preserve concrete facts from an input: PDF transcription, translation, table transfer, structured reports, configuration values, or text passed to a downstream tool. Do not apply strict full-source preservation to summaries or synthesis unless the user asks for it; validate only the facts those outputs claim to carry forward.

## Choose a Mode

- `translate`: transcription, translation, or faithful rewriting. Source facts must not be silently changed, omitted, reassigned, or invented.
- `analysis`: summaries and analysis may omit source facts or introduce derived results. Record the provenance of new results; do not treat an absent fact as an error unless the task requires complete coverage.

The checker validates recognized entities, values, bindings, and tables in decoded text. It does not prove semantic correctness, complete prose coverage, OCR accuracy, or that an extracted source is true. For binary files, first create a page/row-aware text projection and record its coverage. Never use the candidate OCR transcript itself as both the reference projection and the output being checked.

## Workflow

1. Identify what must remain invariant and what transformations the user explicitly authorized. Keep user-approved unit conversions or terminology mappings visible and traceable.
2. For PDF/DOCX/XLSX, create a separate text projection from the original file. Prefer an independent text layer/parser; use another OCR or human-verified projection when the original has no usable text layer. Record unreadable pages or cells as unverifiable.
3. Build a fact manifest from the reference projection. Paths are reduced to basenames by default; use `--include-paths` only when local path provenance is required and appropriate.
4. For translation or rewriting, protect identifiers and values before generation, restore them afterward, then verify the final saved output. For tabular or repeated data, use `render` slots instead of manually retyping values.
5. Re-read the saved artifact and run `verify` against the registered reference.
6. Do not stop at reporting a correctable finding. When editing the candidate is within the current task authorization, automatically correct it in `translate` or faithful-transfer mode whenever the reference establishes one unambiguous fix: restore the exact identifier/value/unit, repair a clear entity-field binding, or restore an omitted fact at a known location. Do not ask for confirmation for each such correction. Keep edits limited to the output; never edit raw sources, the independent reference projection, fact manifest, or report to silence a mismatch. In `analysis` mode, preserve intentional derived results when their provenance is clear and correct only copied source facts.
7. Re-read the saved output and rerun `verify` after every repair; repeat the repair-and-verify loop until it passes or no safe correction remains. Re-run the format-specific QC as well. Follow the host project's backup/audit rules when replacing output or prior reports, and summarize the corrections made.
8. If the reference itself is uncertain, multiple corrections are plausible, the fact's location/binding cannot be established, or a page/cell is unreadable, do not guess. Keep the result `needs-review`/`unverifiable`, list unresolved findings, and ask the user for the missing evidence. An unverifiable range is never a full pass. Do not change a manifest to make a failed result appear successful.

Example with the default general profile:

```bash
python scripts/fidelity_lock.py extract projection.md --projection-of source.pdf --projection-of-sha256 <raw-sha256> --output work/facts.json
python scripts/fidelity_lock.py verify transcript.md --manifest work/facts.json --mode translate --form-as-error --report work/report.json
```

Combine profiles in matching order for domain-specific identifiers:

```bash
python scripts/fidelity_lock.py --patterns references/patterns/biomedical.json --patterns references/patterns/academic.json --patterns references/patterns/core.json extract projection.md --projection-of source.pdf --output work/facts.json
```

The checker accepts UTF-8 decoded text only and uses Python's standard library. For Markdown with metadata frontmatter, `verify --body-only` ignores frontmatter during fact matching while keeping the full file hash in the report. Load domain-specific profiles before `core.json` so precise identifiers such as DOIs are recognized before generic numeric patterns. The checker does not modify inputs; output files are not overwritten unless `--overwrite` is explicitly supplied. See [the fidelity contract](references/输出保真契约.md) for matching rules and [biomedical naming](references/profiles/biomedical-naming.md) only when the content is biomedical.

## Knowledge-Base PDF Ingestion

When the host knowledge-base project defines a fidelity gate for PDF derivatives, follow that project workflow. The checker is a last-line test for recognized factual invariants, not a replacement for raw SHA verification, page anchors, image links, visual inspection, formula/table checks, translation review, or artifact hashes. If no independent reference projection is available, report `needs-review`; do not infer a pass from an empty comparison.
