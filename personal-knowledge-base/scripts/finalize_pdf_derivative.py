from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def fidelity_content_sha(path: Path) -> str:
    return fidelity_content_sha_text(path.read_text(encoding="utf-8-sig"))


def fidelity_content_sha_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    end = text.find("\n---\n", 4) if text.startswith("---\n") else -1
    if end < 0:
        raise RuntimeError("Cannot normalize fidelity content without frontmatter.")
    frontmatter = re.sub(
        r"(?m)^quality_status:\s*.*$",
        "quality_status: <status>",
        text[4:end],
        count=1,
    )
    return hashlib.sha256(("---\n" + frontmatter + text[end:]).encode("utf-8")).hexdigest().upper()


def contained_file(target: Path, relative: str) -> Path:
    path = (target / relative).resolve()
    try:
        path.relative_to(target.resolve())
    except ValueError as exc:
        raise RuntimeError(f"Fidelity artifact escapes derived target: {relative}") from exc
    if not path.is_file():
        raise RuntimeError(f"Fidelity artifact is missing: {relative}")
    return path


def update_source_frontmatter(frontmatter: str, values: dict[str, str]) -> str:
    protected_values = {}
    for key in ("source_count", "confidence"):
        match = re.search(rf"(?m)^{re.escape(key)}:\s*.*$", frontmatter)
        protected_values[key] = match.group(0) if match else None
    for key, value in values.items():
        frontmatter, count = re.subn(
            rf"(?m)^{re.escape(key)}:\s*.*$",
            f"{key}: {value}",
            frontmatter,
            count=1,
        )
        if count == 0:
            frontmatter += f"\n{key}: {value}"
    for key, previous in protected_values.items():
        current = re.search(rf"(?m)^{re.escape(key)}:\s*.*$", frontmatter)
        if (current.group(0) if current else None) != previous:
            raise RuntimeError(f"Derived metadata sync must not change source {key}.")
    return frontmatter


def validate_fidelity_bundle(target: Path, manifest: dict[str, object], raw_hash: str) -> None:
    record = manifest.get("fidelity_validation")
    if (
        not isinstance(record, dict)
        or record.get("status") != "pass"
        or record.get("content_scope") != "numbers-formulas-proper-nouns"
    ):
        raise RuntimeError(
            "Cannot mark derivative as pass: run scripts/verify_pdf_fidelity.py and resolve all fidelity findings first."
        )
    if str(record.get("raw_sha256", "")).upper() != raw_hash:
        raise RuntimeError("Fidelity validation raw SHA-256 does not match the current PDF.")

    transcript_path = target / "transcript.md"
    transcript_hash = sha256_file(transcript_path)
    if str(record.get("transcript_sha256", "")).upper() != transcript_hash:
        raise RuntimeError("Fidelity validation is stale: transcript.md changed after verification.")
    content_hash = fidelity_content_sha(transcript_path)
    if str(record.get("transcript_content_sha256", "")).upper() != content_hash:
        raise RuntimeError("Fidelity validation transcript content hash does not match.")
    verified_transcript_hash = str(
        record.get("verified_transcript_sha256") or record.get("transcript_sha256", "")
    ).upper()
    if not verified_transcript_hash:
        raise RuntimeError("Fidelity validation is missing the verified transcript SHA-256.")
    if record.get("verified_transcript_sha256") and str(record.get("transcript_sha256", "")).upper() != transcript_hash:
        raise RuntimeError("Fidelity validation final transcript SHA-256 is stale.")
    if not record.get("verified_transcript_sha256") and verified_transcript_hash != transcript_hash:
        raise RuntimeError("Fidelity validation transcript SHA-256 is stale.")

    gate_path = contained_file(target, str(record.get("report", "")))
    if sha256_file(gate_path) != str(record.get("report_sha256", "")).upper():
        raise RuntimeError("Fidelity gate report SHA-256 does not match manifest.")
    gate = json.loads(gate_path.read_text(encoding="utf-8-sig"))
    if (
        gate.get("schema") != "pdf-fidelity-gate/2"
        or gate.get("status") != "pass"
        or gate.get("content_scope") != "numbers-formulas-proper-nouns"
    ):
        raise RuntimeError("Fidelity gate report is not a passing scoped pdf-fidelity-gate/2 report.")
    if str(gate.get("raw_sha256", "")).upper() != raw_hash or str(gate.get("transcript_sha256", "")).upper() != verified_transcript_hash:
        raise RuntimeError("Fidelity gate report is bound to a different raw PDF or transcript.")
    if str(gate.get("transcript_content_sha256", "")).upper() != content_hash:
        raise RuntimeError("Fidelity gate report content hash does not match transcript.md.")
    if gate.get("errors") or gate.get("page_issues"):
        raise RuntimeError("Fidelity gate report contains blocking findings or page-anchor errors.")

    projection_info = gate.get("projection", {})
    projection_path = contained_file(target, str(projection_info.get("path", "")))
    projection_hash = sha256_file(projection_path)
    if projection_hash != str(projection_info.get("sha256", "")).upper():
        raise RuntimeError("Independent source projection SHA-256 does not match fidelity report.")
    projection_meta_info = gate.get("projection_metadata", {})
    projection_meta_path = contained_file(target, str(projection_meta_info.get("path", "")))
    if sha256_file(projection_meta_path) != str(projection_meta_info.get("sha256", "")).upper():
        raise RuntimeError("Projection metadata SHA-256 does not match fidelity report.")
    projection_meta = json.loads(projection_meta_path.read_text(encoding="utf-8-sig"))
    if str(projection_meta.get("raw_sha256", "")).upper() != raw_hash:
        raise RuntimeError("Independent source projection metadata is bound to a different raw PDF.")
    if str(projection_meta.get("projection_sha256", "")).upper() != projection_hash:
        raise RuntimeError("Projection metadata SHA does not match the independent text projection.")
    if int(projection_meta.get("page_count", 0)) != int(manifest.get("page_count", 0)):
        raise RuntimeError("Independent source projection page count differs from the PDF manifest.")
    if int(projection_info.get("page_count", 0)) != int(projection_meta.get("page_count", 0)):
        raise RuntimeError("Fidelity report page count differs from projection metadata.")

    fact_info = gate.get("fact_manifest", {})
    fact_path = contained_file(target, str(fact_info.get("path", "")))
    fact_hash = sha256_file(fact_path)
    if fact_hash != str(fact_info.get("sha256", "")).upper():
        raise RuntimeError("Fidelity fact manifest SHA-256 does not match fidelity report.")
    fact_manifest = json.loads(fact_path.read_text(encoding="utf-8-sig"))
    if not fact_manifest.get("facts") and not fact_manifest.get("entities"):
        raise RuntimeError("Fidelity check has no recognized facts and cannot be treated as a pass.")
    sources = fact_manifest.get("sources", [])
    if len(sources) != 1 or str(sources[0].get("projection_of_sha256", "")).upper() != raw_hash:
        raise RuntimeError("Fidelity fact manifest is not bound to the current raw PDF.")
    if str(sources[0].get("sha256", "")).upper() != projection_hash:
        raise RuntimeError("Fidelity fact manifest was not generated from the recorded independent projection.")

    verify_info = gate.get("verification_report", {})
    verify_path = contained_file(target, str(verify_info.get("path", "")))
    if sha256_file(verify_path) != str(verify_info.get("sha256", "")).upper():
        raise RuntimeError("Fidelity verification report SHA-256 does not match gate report.")
    verification = json.loads(verify_path.read_text(encoding="utf-8-sig"))
    if verification.get("status") not in {"pass", "unverifiable"} or verification.get("errors"):
        raise RuntimeError("Underlying output-fidelity-lock report contains blocking findings.")
    if verification.get("missing_policy") != "warning":
        raise RuntimeError("Underlying output-fidelity-lock report does not use the scoped missing-item policy.")
    if str(verification.get("manifest_sha256", "")).upper() != fact_hash:
        raise RuntimeError("Verifier report is bound to a different fact manifest.")
    outputs = verification.get("outputs", [])
    if len(outputs) != 1 or str(outputs[0].get("sha256", "")).upper() != verified_transcript_hash:
        raise RuntimeError("Verifier report is not bound to the current transcript.")


def replace_frontmatter_value(path: Path, key: str, value: str) -> None:
    text = path.read_text(encoding="utf-8-sig")
    updated, count = re.subn(
        rf"(?m)^{re.escape(key)}:\s*.*$",
        f"{key}: {value}",
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError(f"Missing frontmatter field {key} in {path}")
    path.write_text(updated, encoding="utf-8", newline="\n")


def find_bilingual_translation_pdf(target: Path) -> Path | None:
    named = sorted(target.glob("*-中英对照稿.pdf"))
    if len(named) > 1:
        raise RuntimeError(f"Multiple bilingual translation PDFs found in {target}")
    if named:
        return named[0]
    legacy = target / "translation.zh-CN.pdf"
    return legacy if legacy.is_file() else None


def sync_source_metadata(repo_root: Path, target: Path, manifest: dict[str, object]) -> None:
    slug = str(manifest["source_slug"])
    source_path = repo_root / "wiki" / "sources" / f"{slug}.md"
    if not source_path.is_file():
        raise RuntimeError(f"Matching source page does not exist: {source_path}")

    text = source_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise RuntimeError(f"Missing frontmatter in source page: {source_path}")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise RuntimeError(f"Missing frontmatter closing delimiter: {source_path}")

    expected_raw_hash = str(manifest["raw_sha256"]).upper()
    raw_match = re.search(r"(?m)^raw_sha256:\s*[\"']?([^\"'\n]+)", text[:end])
    if raw_match is None or raw_match.group(1).strip().upper() != expected_raw_hash:
        raise RuntimeError(f"Source raw SHA-256 does not match manifest: {source_path}")

    values = {
        "derived_manifest": f'"wiki/derived/pdfs/{slug}/manifest.json"',
        "derived_transcript": f'"wiki/derived/pdfs/{slug}/transcript.md"',
        "derived_status": str(manifest["quality_status"]),
    }
    optional_variants = {
        "derived_abstract_translation": "abstract.zh-CN.md",
        "derived_full_translation": "translation.zh-CN.md",
    }
    for key, filename in optional_variants.items():
        if (target / filename).is_file():
            values[key] = f'"wiki/derived/pdfs/{slug}/{filename}"'
    translation_pdf = find_bilingual_translation_pdf(target)
    if translation_pdf is not None:
        values["derived_full_translation_pdf"] = (
            f'"wiki/derived/pdfs/{slug}/{translation_pdf.name}"'
        )
    frontmatter = update_source_frontmatter(text[4:end], values)
    source_path.write_text(
        f"---\n{frontmatter}\n---\n{text[end + 5:]}",
        encoding="utf-8",
        newline="\n",
    )


def clean_control_characters(text: str) -> str:
    return "".join(
        character
        for character in text
        if character in "\n\t" or ord(character) >= 32
    )


def strip_trailing_whitespace(text: str) -> str:
    final_newline = text.endswith("\n")
    normalized = "\n".join(line.rstrip() for line in text.splitlines())
    return normalized + ("\n" if final_newline else "")


def add_page_anchors(target: Path, manifest: dict[str, object]) -> int:
    transcript_path = target / "transcript.md"
    transcript = strip_trailing_whitespace(
        clean_control_characters(transcript_path.read_text(encoding="utf-8-sig"))
    )
    page_count = int(manifest["page_count"])
    existing_pages = [
        int(page) for page in re.findall(r"<!-- page: (\d+) -->", transcript)
    ]
    if existing_pages == list(range(1, page_count + 1)):
        transcript_path.write_text(transcript, encoding="utf-8", newline="\n")
        return len(existing_pages)

    transcript = re.sub(r"<!-- page: \d+ -->\n?", "", transcript)

    canonical_content_lists = list((target / "intermediate").rglob("content-list.json"))
    legacy_content_lists = [
        path
        for path in (target / "intermediate").rglob("*_content_list.json")
        if not path.name.endswith("_content_list_v2.json")
    ]
    content_lists = canonical_content_lists or legacy_content_lists
    if len(content_lists) != 1:
        raise RuntimeError(f"Expected one MinerU content list, found {len(content_lists)}")

    items = json.loads(content_lists[0].read_text(encoding="utf-8-sig"))
    page_texts: dict[int, list[str]] = {}
    for item in items:
        page_index = item.get("page_idx")
        if not isinstance(page_index, int):
            continue
        if item.get("type") in {"header", "footer", "page_number"}:
            continue
        candidates: list[str] = []
        for key in ("text", "code_body", "img_path"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                candidates.append(value.strip())
        for key in ("list_items", "image_caption", "table_caption"):
            value = item.get(key)
            if isinstance(value, list):
                candidates.extend(str(entry).strip() for entry in value if str(entry).strip())
        for candidate in candidates:
            cleaned = clean_control_characters(candidate)
            variants = [cleaned]
            if "/" in cleaned or "\\" in cleaned:
                variants.append(Path(cleaned).name)
            if "\n" in cleaned:
                variants.extend(
                    line.strip()
                    for line in cleaned.splitlines()
                    if line.strip() and line.strip() != "```"
                )
            page_texts.setdefault(page_index, []).extend(
                variant for variant in variants if len(variant) >= 12
            )

    frontmatter_end = transcript.find("\n---\n", 4)
    body_start = frontmatter_end + 5 if frontmatter_end >= 0 else 0
    cursor = body_start
    inserted = 0
    for page_index in range(int(manifest["page_count"])):
        match_position = -1
        for candidate in page_texts.get(page_index, []):
            match_position = transcript.find(candidate, cursor)
            if match_position >= 0:
                break
        if match_position < 0:
            continue
        match_position = transcript.rfind("\n", 0, match_position) + 1
        anchor = f"<!-- page: {page_index + 1} -->\n"
        transcript = transcript[:match_position] + anchor + transcript[match_position:]
        cursor = match_position + len(anchor) + len(candidate)
        inserted += 1

    existing_pages = {
        int(page)
        for page in re.findall(r"<!-- page: (\d+) -->", transcript)
    }
    for page_number in range(1, page_count + 1):
        if page_number in existing_pages:
            continue
        anchor = f"<!-- page: {page_number} -->\n"
        next_positions = [
            transcript.find(f"<!-- page: {later_page} -->")
            for later_page in range(page_number + 1, page_count + 1)
        ]
        next_positions = [position for position in next_positions if position >= 0]
        if next_positions:
            position = min(next_positions)
            transcript = transcript[:position] + anchor + transcript[position:]
        elif page_number == 1:
            transcript = transcript[:body_start] + anchor + transcript[body_start:]
        else:
            transcript = transcript.rstrip() + "\n\n" + anchor
        existing_pages.add(page_number)
        inserted += 1

    transcript_path.write_text(transcript, encoding="utf-8", newline="\n")
    return inserted


def artifact_records(target: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for path in sorted(target.rglob("*")):
        if not path.is_file() or path.name == "manifest.json":
            continue
        records.append(
            {
                "path": path.relative_to(target).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    return records


def requires_bilingual_translation_pdf(manifest: dict[str, object]) -> bool:
    metadata = manifest.get("translation_metadata")
    return (
        isinstance(metadata, dict)
        and metadata.get("prompt_version") == "kb-pdf-full-zh-v1"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    parser.add_argument("--quality-status", choices=("pass", "needs-review", "failed"), default="needs-review")
    parser.add_argument("--sync-source-only", action="store_true")
    args = parser.parse_args()

    target = args.target.resolve()
    manifest_path = target / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    repo_root = Path(__file__).resolve().parent.parent
    raw_path = (repo_root / manifest["raw_file"]).resolve()
    expected_raw_hash = str(manifest["raw_sha256"]).upper()
    actual_raw_hash = sha256_file(raw_path)
    if actual_raw_hash != expected_raw_hash:
        raise RuntimeError(
            f"Raw SHA-256 mismatch: expected {expected_raw_hash}, actual {actual_raw_hash}"
        )

    if args.sync_source_only:
        sync_source_metadata(repo_root, target, manifest)
        print(json.dumps({"target": str(target), "source_synced": True}, ensure_ascii=False))
        return 0

    if args.quality_status == "pass" and not isinstance(manifest.get("fidelity_validation"), dict):
        raise RuntimeError(
            "Cannot mark derivative as pass without a fidelity report; run scripts/verify_pdf_fidelity.py first."
        )

    requires_bilingual_pdf = requires_bilingual_translation_pdf(manifest)
    translation_pdf = find_bilingual_translation_pdf(target)
    if (
        args.quality_status == "pass"
        and requires_bilingual_pdf
        and translation_pdf is None
    ):
        raise RuntimeError(
            "Cannot mark derivative as pass: a <paper-title>-中英对照稿.pdf is required by kb-pdf-full-zh-v1."
        )

    page_anchor_count = add_page_anchors(target, manifest)
    if args.quality_status == "pass" and page_anchor_count != int(manifest["page_count"]):
        raise RuntimeError(
            f"Cannot mark derivative as pass: found {page_anchor_count} page anchors "
            f"for {manifest['page_count']} PDF pages"
        )
    if args.quality_status == "pass":
        validate_fidelity_bundle(target, manifest, actual_raw_hash)

    markdown_files = [target / "transcript.md"]
    for optional in (target / "abstract.zh-CN.md", target / "translation.zh-CN.md"):
        if optional.exists():
            markdown_files.append(optional)
    for markdown in markdown_files:
        replace_frontmatter_value(markdown, "quality_status", args.quality_status)

    fidelity_record = manifest.get("fidelity_validation")
    if isinstance(fidelity_record, dict):
        if not fidelity_record.get("verified_transcript_sha256"):
            fidelity_record["verified_transcript_sha256"] = fidelity_record.get("transcript_sha256", "")
        fidelity_record["transcript_sha256"] = sha256_file(target / "transcript.md")
        fidelity_record["transcript_content_sha256"] = fidelity_content_sha(target / "transcript.md")

    manifest["quality_status"] = args.quality_status
    manifest["page_anchors"] = page_anchor_count
    full_translation_exists = (target / "translation.zh-CN.md").is_file()
    full_pdf_exists = translation_pdf is not None
    manifest["translation"] = {
        "abstract": "complete" if (target / "abstract.zh-CN.md").exists() else (
            "not-needed" if manifest.get("language") == "zh-CN" else "pending"
        ),
        "full": "complete" if full_translation_exists and (
            full_pdf_exists or not requires_bilingual_pdf
        ) else "incomplete" if full_translation_exists else (
            "not-needed" if manifest.get("language") == "zh-CN" else "not-requested"
        ),
    }
    manifest["artifacts"] = artifact_records(target)
    warnings = [
        warning
        for warning in manifest.get("warnings", [])
        if warning != "PDF page markers require manual verification."
        and not str(warning).startswith("Page anchor count")
    ]
    if page_anchor_count != int(manifest["page_count"]):
        warnings.append(
            f"Page anchor count {page_anchor_count} does not match PDF page count {manifest['page_count']}."
        )
    manifest["warnings"] = warnings
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    sync_source_metadata(repo_root, target, manifest)
    print(json.dumps({"target": str(target), "quality_status": args.quality_status}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
