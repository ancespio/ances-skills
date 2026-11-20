from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from pdf_native_text_projection import write_projection
from finalize_pdf_derivative import fidelity_content_sha, sha256_file


ROOT = Path(__file__).resolve().parents[1]
DERIVED_ROOT = (ROOT / "wiki" / "derived" / "pdfs").resolve()
LOCK_SCRIPT = Path(__file__).with_name("fidelity_lock.py")
PATTERN_ROOT = Path(__file__).with_name("fidelity_patterns")
ARTIFACTS = (
    "reference-projection.md",
    "reference-projection.json",
    "fact-manifest.json",
    "verify-report.json",
    "gate-report.json",
)


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def safe_target(path: Path) -> Path:
    target = path.resolve()
    try:
        target.relative_to(DERIVED_ROOT)
    except ValueError as exc:
        raise ValueError("Target must stay under wiki/derived/pdfs/." ) from exc
    if not target.is_dir():
        raise FileNotFoundError(f"Derived target not found: {target}")
    return target


def transcript_page_coverage(
    transcript: str, page_count: int
) -> tuple[list[dict[str, object]], list[str], list[str]]:
    matches = list(re.finditer(r"(?m)^<!-- page: (\d+) -->\s*$", transcript))
    anchors = [int(match.group(1)) for match in matches]
    issues: list[str] = []
    unverifiable: list[str] = []
    if anchors != list(range(1, page_count + 1)):
        issues.append("Transcript page anchors are missing, duplicated, or out of order.")
    pages: list[dict[str, object]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(transcript)
        body = transcript[match.end():end]
        body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
        body = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", body)
        characters = len(re.sub(r"\s", "", body))
        pages.append({"page": anchors[index], "transcript_characters": characters})
        if characters == 0:
            unverifiable.append(
                f"Transcript page {anchors[index]} has no extractable text outside image links; visually verify it."
            )
    return pages, issues, unverifiable


def has_fidelity_coverage(fact_manifest: dict) -> bool:
    return bool(fact_manifest.get("facts") or fact_manifest.get("entities"))


def write_external_projection(
    external_path: Path,
    transcript_path: Path,
    target: Path,
    raw_relative: str,
    raw_hash: str,
    page_count: int,
    output: Path,
    overwrite: bool,
) -> dict:
    source = external_path.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Independent reference projection not found: {source.name}")
    if source == transcript_path.resolve():
        raise ValueError("transcript.md cannot be used as its own reference projection.")
    try:
        source.relative_to(DERIVED_ROOT)
    except ValueError:
        pass
    else:
        raise ValueError("Reference projection must not be read from wiki/derived/.")

    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest().upper() == sha256_file(transcript_path):
        raise ValueError("Reference projection must not be byte-identical to transcript.md.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Independent reference projection must be UTF-8 text with page anchors.") from exc
    pages, page_issues, page_unverifiable = transcript_page_coverage(text, page_count)
    output.write_bytes(data)
    metadata = {
        "schema": "pdf-reference-projection/1",
        "generator": "external-independent-reference",
        "generator_version": "user-supplied",
        "source_file": source.name,
        "raw_file": raw_relative.replace("\\", "/"),
        "raw_sha256": raw_hash,
        "page_count": page_count,
        "pages": pages,
        "unverifiable": [*page_issues, *page_unverifiable],
        "projection_sha256": sha256_file(output),
    }
    write_json(output.with_suffix(".json"), metadata)
    return metadata


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8", errors="replace", capture_output=True)
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    return result


def verify_target(
    target: Path,
    profiles: list[str],
    overwrite: bool = False,
    reference_projection: Path | None = None,
) -> dict:
    target = safe_target(target)
    manifest_path = target / "manifest.json"
    transcript_path = target / "transcript.md"
    if not manifest_path.is_file() or not transcript_path.is_file():
        raise FileNotFoundError("Target must contain manifest.json and transcript.md.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    slug = str(manifest.get("source_slug", ""))
    if not slug or target.name != slug:
        raise ValueError("Derived target folder must match manifest source_slug.")
    raw_relative = str(manifest.get("raw_file", "")).replace("\\", "/")
    raw_path = (ROOT / raw_relative).resolve()
    try:
        raw_path.relative_to((ROOT / "raw").resolve())
    except ValueError as exc:
        raise ValueError("manifest raw_file must stay under raw/.") from exc
    if not raw_path.is_file():
        raise FileNotFoundError(f"Raw PDF not found: {raw_relative}")
    raw_hash = sha256_file(raw_path)
    if raw_hash != str(manifest.get("raw_sha256", "")).upper():
        raise ValueError("Raw PDF SHA-256 differs from the derivative manifest.")

    fidelity_dir = target / "intermediate" / "fidelity"
    fidelity_dir.mkdir(parents=True, exist_ok=True)
    paths = {name: fidelity_dir / name for name in ARTIFACTS}
    existing = [path for path in paths.values() if path.exists()]
    if existing and not overwrite:
        raise FileExistsError("Fidelity artifacts already exist; inspect them and pass --overwrite only when authorized.")

    if reference_projection is None:
        projection_metadata = write_projection(
            raw_path,
            raw_relative,
            paths["reference-projection.md"],
            overwrite=overwrite,
        )
    else:
        projection_metadata = write_external_projection(
            reference_projection,
            transcript_path,
            target,
            raw_relative,
            raw_hash,
            int(manifest["page_count"]),
            paths["reference-projection.md"],
            overwrite,
        )
    pattern_paths = [PATTERN_ROOT / "academic.json", PATTERN_ROOT / "core.json"]
    if "biomedical" in profiles:
        pattern_paths.insert(0, PATTERN_ROOT / "biomedical.json")
    for pattern_path in pattern_paths:
        if not pattern_path.is_file():
            raise FileNotFoundError(f"Fidelity pattern profile missing: {pattern_path}")
    prefix = [sys.executable, str(LOCK_SCRIPT)]
    for pattern_path in pattern_paths:
        prefix.extend(["--patterns", str(pattern_path)])
    extract = prefix + [
        "extract", str(paths["reference-projection.md"]),
        "--projection-of", Path(raw_relative).name,
        "--projection-of-sha256", raw_hash,
        "--output", str(paths["fact-manifest.json"]),
    ]
    for item in projection_metadata["unverifiable"]:
        extract.extend(["--unverifiable", item])
    if overwrite:
        extract.append("--overwrite")
    result = run_command(extract)
    if result.returncode != 0:
        raise RuntimeError(f"Could not extract fidelity facts (exit {result.returncode}).")

    verify = prefix + [
        "verify", str(transcript_path),
        "--manifest", str(paths["fact-manifest.json"]),
        "--mode", "translate",
        "--body-only",
        "--missing-as-warning",
        "--form-as-error",
        "--report", str(paths["verify-report.json"]),
    ]
    if overwrite:
        verify.append("--overwrite")
    verify_result = run_command(verify)
    if verify_result.returncode not in (0, 1, 3):
        raise RuntimeError(f"Fidelity verifier failed to run (exit {verify_result.returncode}).")

    facts_manifest = json.loads(paths["fact-manifest.json"].read_text(encoding="utf-8"))
    verification = json.loads(paths["verify-report.json"].read_text(encoding="utf-8"))
    transcript_text = transcript_path.read_text(encoding="utf-8-sig")
    page_coverage, page_issues, page_unverifiable = transcript_page_coverage(
        transcript_text, int(manifest["page_count"])
    )
    no_invariants = not has_fidelity_coverage(facts_manifest)
    errors = int(verification.get("errors", 0)) + len(page_issues)
    warnings = int(verification.get("warnings", 0))
    unverifiable = list(verification.get("unverifiable", [])) + page_unverifiable
    if reference_projection is not None:
        unverifiable.extend(
            f"Independent reference projection: {item}"
            for item in projection_metadata.get("unverifiable", [])
        )
    if no_invariants:
        unverifiable.append("Independent projection contained no recognized invariants; fidelity comparison has no coverage.")
    status = "failed" if errors else ("needs-review" if no_invariants else "pass")
    profile_names = ["academic", "core"]
    if "biomedical" in profiles:
        profile_names.insert(0, "biomedical")
    report = {
        "schema": "pdf-fidelity-gate/2",
        "status": status,
        "content_scope": "numbers-formulas-proper-nouns",
        "automated_scope": [
            "recognizable numeric values, units, and bindings",
            "recognized technical names and identifiers",
        ],
        "manual_scope": [
            "formula symbols and structure against the original PDF",
            "important proper nouns and aliases not covered by pattern profiles",
        ],
        "excluded_scope": [
            "general prose wording and completeness",
            "OCR/layout differences that do not alter checked invariants",
        ],
        "validator": "output-fidelity-lock",
        "validator_version": verification.get("validator_version"),
        "profiles": profile_names,
        "raw_sha256": raw_hash,
        "transcript_sha256": sha256_file(transcript_path),
        "transcript_content_sha256": fidelity_content_sha(transcript_path),
        "projection": {
            "path": "intermediate/fidelity/reference-projection.md",
            "sha256": projection_metadata["projection_sha256"],
            "generator": projection_metadata["generator"],
            "generator_version": projection_metadata["generator_version"],
            "page_count": projection_metadata["page_count"],
        },
        "projection_metadata": {
            "path": "intermediate/fidelity/reference-projection.json",
            "sha256": sha256_file(paths["reference-projection.json"]),
        },
        "fact_manifest": {
            "path": "intermediate/fidelity/fact-manifest.json",
            "sha256": sha256_file(paths["fact-manifest.json"]),
            "facts": len(facts_manifest.get("facts", [])),
            "entities": len(facts_manifest.get("entities", [])),
        },
        "verification_report": {
            "path": "intermediate/fidelity/verify-report.json",
            "sha256": sha256_file(paths["verify-report.json"]),
            "errors": int(verification.get("errors", 0)),
            "warnings": warnings,
        },
        "page_coverage": page_coverage,
        "page_issues": page_issues,
        "unverifiable": unverifiable,
        "errors": errors,
        "warnings": warnings,
    }
    write_json(paths["gate-report.json"], report)
    manifest["fidelity_validation"] = {
        "required": True,
        "status": status,
        "content_scope": report["content_scope"],
        "validator": report["validator"],
        "validator_version": report["validator_version"],
        "report": "intermediate/fidelity/gate-report.json",
        "report_sha256": sha256_file(paths["gate-report.json"]),
        "raw_sha256": raw_hash,
        "transcript_sha256": report["transcript_sha256"],
        "transcript_content_sha256": report["transcript_content_sha256"],
        "profiles": report["profiles"],
    }
    manifest["schema_version"] = 3
    write_json(manifest_path, manifest)
    print(json.dumps({"target": str(target), "fidelity_status": status}, ensure_ascii=False))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the final source-fidelity check for a PDF derivative.")
    parser.add_argument("target", type=Path, help="wiki/derived/pdfs/<source-slug>")
    parser.add_argument("--profile", choices=("biomedical",), action="append", default=[])
    parser.add_argument("--reference-projection", type=Path,
                        help="independent UTF-8 OCR/human-verified Markdown with ordered page anchors")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    report = verify_target(args.target, args.profile, args.overwrite, args.reference_projection)
    return 0 if report["status"] == "pass" else 1 if report["status"] == "failed" else 3


if __name__ == "__main__":
    raise SystemExit(main())
