import json
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import batch_derive_pdfs
import fidelity_lock
import verify_pdf_fidelity
from finalize_pdf_derivative import (
    add_page_anchors,
    fidelity_content_sha_text,
    find_bilingual_translation_pdf,
    requires_bilingual_translation_pdf,
    sha256_file,
    sync_source_metadata,
    update_source_frontmatter,
    validate_fidelity_bundle,
)
from verify_pdf_fidelity import (
    has_fidelity_coverage,
    transcript_page_coverage,
    verify_target,
    write_external_projection,
)
from fidelity_lock import normalize_pdf_projection_text, verification_content


class FidelityVerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.patterns = fidelity_lock.load_patterns(
            [
                SCRIPT_DIR / "fidelity_patterns" / "academic.json",
                SCRIPT_DIR / "fidelity_patterns" / "core.json",
            ]
        )

    def make_manifest(self) -> dict:
        facts, entities, _ = fidelity_lock.facts_from_text(
            "The measured value was 43.69.", "reference.md", self.patterns
        )
        return {
            "facts": [asdict(fact) for fact in facts],
            "entities": [asdict(entity) for entity in entities],
            "unverifiable": [],
        }

    def test_unchanged_value_passes(self) -> None:
        findings = fidelity_lock.verify_text(
            "测量值为 43.69。", self.make_manifest(), self.patterns,
            "translate", set(), False, True,
        )
        self.assertEqual(findings, [])

    def test_changed_precision_is_an_error(self) -> None:
        findings = fidelity_lock.verify_text(
            "测量值为 43.7。", self.make_manifest(), self.patterns,
            "translate", set(), False, True,
        )
        self.assertTrue(any(finding.level == "error" for finding in findings))

    def test_missing_numeric_fact_can_be_reported_without_blocking(self) -> None:
        facts, entities, _ = fidelity_lock.facts_from_text(
            "The measurements were 43.69 and 17.2.", "reference.md", self.patterns
        )
        manifest = {
            "facts": [asdict(fact) for fact in facts],
            "entities": [asdict(entity) for entity in entities],
            "unverifiable": [],
        }
        findings = fidelity_lock.verify_text(
            "The first measurement was 43.69.", manifest, self.patterns,
            "translate", set(), False, True, missing_as_warning=True,
        )
        self.assertTrue(any(finding.kind == "来源数据丢失" and finding.level == "warning" for finding in findings))
        self.assertFalse(any(finding.level == "error" for finding in findings))

    def test_generic_lock_keeps_missing_numeric_facts_strict_by_default(self) -> None:
        facts, entities, _ = fidelity_lock.facts_from_text(
            "The measurements were 43.69 and 17.2.", "reference.md", self.patterns
        )
        manifest = {
            "facts": [asdict(fact) for fact in facts],
            "entities": [asdict(entity) for entity in entities],
            "unverifiable": [],
        }
        findings = fidelity_lock.verify_text(
            "The first measurement was 43.69.", manifest, self.patterns,
            "translate", set(), False, True,
        )
        self.assertTrue(any(finding.kind == "来源数据丢失" and finding.level == "error" for finding in findings))

    def test_changed_numeric_fact_still_blocks_with_missing_warning_policy(self) -> None:
        findings = fidelity_lock.verify_text(
            "测量值为 43.7。", self.make_manifest(), self.patterns,
            "translate", set(), False, True, missing_as_warning=True,
        )
        self.assertTrue(any(finding.kind == "精度被改动" and finding.level == "error" for finding in findings))

    def test_sentence_offsets_preserve_late_arxiv_identifiers(self) -> None:
        source = "arXiv:2211.15657"
        facts, entities, _ = fidelity_lock.facts_from_text(source, "reference.md", self.patterns)
        manifest = {
            "facts": [asdict(fact) for fact in facts],
            "entities": [asdict(entity) for entity in entities],
            "unverifiable": [],
        }
        candidate = "Earlier sentence. " * 20 + source
        findings = fidelity_lock.verify_text(
            candidate, manifest, self.patterns, "translate", set(), False, True,
        )
        self.assertEqual(findings, [])

    def test_empty_fact_manifest_has_no_coverage(self) -> None:
        self.assertFalse(has_fidelity_coverage({"facts": [], "entities": []}))
        self.assertTrue(has_fidelity_coverage({"facts": [{"value": "1"}], "entities": []}))

    def test_domain_profile_recognizes_doi_before_generic_numbers(self) -> None:
        hits = fidelity_lock.find_hits("https://doi.org/10.1109/TPAMI.2024.3374032", self.patterns)
        self.assertEqual([hit.category for hit in hits], ["literature-trial"])

    def test_doi_wrapped_by_pdf_layout_spaces_matches_canonical_url(self) -> None:
        wrapped = "https://doi.org/10.1055/s-0032-                                       1320041"
        normalized = normalize_pdf_projection_text(wrapped)
        source_hit = fidelity_lock.find_hits(normalized, self.patterns)[0]
        candidate_hit = fidelity_lock.find_hits("https://doi.org/10.1055/s-0032-1320041", self.patterns)[0]
        self.assertEqual(source_hit.value, "https://doi.org/10.1055/s-0032-1320041")
        self.assertEqual(
            fidelity_lock.normalize_entity(source_hit.value, self.patterns),
            fidelity_lock.normalize_entity(candidate_hit.value, self.patterns),
        )

    def test_values_before_doi_are_not_bound_to_the_later_identifier(self) -> None:
        facts, _entities, _hits = fidelity_lock.facts_from_text(
            "Brain sciences, 14(4), 383. https://doi.org/10.3390/brainsci14040383",
            "reference.md",
            self.patterns,
        )
        self.assertTrue(facts)
        self.assertTrue(all(not fact.entity for fact in facts))

    def test_body_only_excludes_frontmatter_from_matching(self) -> None:
        text = "---\ndate: 2026-11-08\n---\nThe source fact is 43.69.\n"
        self.assertEqual(verification_content(text, True), "The source fact is 43.69.\n")

    def test_html_table_tags_do_not_become_candidate_entities(self) -> None:
        candidate = verification_content(
            "<table><tr><td>P1</td><td>71%</td></tr></table>", False
        )
        _facts, entities, _hits = fidelity_lock.facts_from_text(candidate, "candidate.md", self.patterns)
        self.assertNotIn("td", {entity.value.lower() for entity in entities})
        self.assertIn("71%", candidate)

    def test_html_entities_are_decoded_in_candidate_text(self) -> None:
        self.assertEqual(verification_content("A &#x27; B", False), "A ' B")


class PdfGateTests(unittest.TestCase):
    def test_finds_title_named_bilingual_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            expected = target / "Example Paper-中英对照稿.pdf"
            expected.write_bytes(b"pdf")
            self.assertEqual(find_bilingual_translation_pdf(target), expected)

    def test_legacy_bilingual_pdf_name_remains_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            expected = target / "translation.zh-CN.pdf"
            expected.write_bytes(b"pdf")
            self.assertEqual(find_bilingual_translation_pdf(target), expected)

    def test_source_sync_uses_title_named_bilingual_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            slug = "paper"
            target = root / "wiki" / "derived" / "pdfs" / slug
            target.mkdir(parents=True)
            (target / "Example Paper-中英对照稿.pdf").write_bytes(b"pdf")
            source = root / "wiki" / "sources" / f"{slug}.md"
            source.parent.mkdir(parents=True)
            source.write_text(
                "---\ntype: source\nraw_sha256: \"ABC\"\n---\n# Paper\n",
                encoding="utf-8",
            )
            sync_source_metadata(
                root,
                target,
                {"source_slug": slug, "raw_sha256": "ABC", "quality_status": "needs-review"},
            )
            self.assertIn(
                "derived_full_translation_pdf: \"wiki/derived/pdfs/paper/Example Paper-中英对照稿.pdf\"",
                source.read_text(encoding="utf-8"),
            )

    def test_full_translation_workflow_requires_bilingual_pdf(self) -> None:
        self.assertTrue(
            requires_bilingual_translation_pdf(
                {"translation_metadata": {"prompt_version": "kb-pdf-full-zh-v1"}}
            )
        )
        self.assertFalse(
            requires_bilingual_translation_pdf(
                {"translation_metadata": {"prompt_version": "pdf-translation-v2"}}
            )
        )

    def test_content_identity_requires_frontmatter(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "without frontmatter"):
            fidelity_content_sha_text("transcript without frontmatter")

    def test_complete_page_anchors_have_no_issues(self) -> None:
        transcript = "---\ntype: derived-transcript\n---\n<!-- page: 1 -->\nAlpha\n<!-- page: 2 -->\nBeta\n"
        pages, issues, unverifiable = transcript_page_coverage(transcript, 2)
        self.assertEqual([page["page"] for page in pages], [1, 2])
        self.assertEqual(issues, [])
        self.assertEqual(unverifiable, [])

    def test_missing_anchor_fails_and_empty_page_needs_review(self) -> None:
        transcript = "<!-- page: 1 -->\nAlpha\n<!-- page: 3 -->\n"
        _pages, issues, unverifiable = transcript_page_coverage(transcript, 2)
        self.assertTrue(any("missing, duplicated, or out of order" in issue for issue in issues))
        self.assertTrue(any("no extractable text" in issue for issue in unverifiable))

    def test_quality_status_does_not_change_content_identity(self) -> None:
        before = "---\ntype: derived-transcript\nquality_status: needs-review\n---\nValue 43.69\n"
        after = before.replace("quality_status: needs-review", "quality_status: pass")
        changed = after.replace("43.69", "43.7")
        self.assertEqual(fidelity_content_sha_text(before), fidelity_content_sha_text(after))
        self.assertNotEqual(fidelity_content_sha_text(after), fidelity_content_sha_text(changed))

    def test_derived_sync_preserves_source_count_and_confidence(self) -> None:
        frontmatter = "type: source\nsource_count: 3\nconfidence: medium\nderived_status: pending"
        updated = update_source_frontmatter(
            frontmatter,
            {"derived_status": "needs-review", "derived_transcript": '"wiki/derived/pdfs/paper/transcript.md"'},
        )
        self.assertIn("source_count: 3", updated)
        self.assertIn("confidence: medium", updated)
        self.assertIn("derived_status: needs-review", updated)

    def test_pass_requires_a_fidelity_record(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "run scripts/verify_pdf_fidelity.py"):
            validate_fidelity_bundle(Path("unused"), {}, "A" * 64)

    def test_transcript_cannot_be_its_own_external_reference(self) -> None:
        with self.assertRaisesRegex(ValueError, "cannot be used as its own reference"):
            write_external_projection(
                Path(__file__), Path(__file__), Path("unused"),
                "raw/pdfs/paper.pdf", "A" * 64, 1, Path("unused-output.md"), False,
            )

    def test_verifier_rejects_missing_anchors_without_repairing_transcript(self) -> None:
        target = verify_pdf_fidelity.DERIVED_ROOT / "paper"
        manifest = {
            "source_slug": "paper",
            "raw_file": "raw/pdfs/paper.pdf",
            "raw_sha256": "A" * 64,
            "page_count": 2,
        }
        transcript = "---\ntype: derived-transcript\n---\n<!-- page: 1 -->\nText\n"
        text_by_name = {
            "manifest.json": json.dumps(manifest),
            "transcript.md": transcript,
            "fact-manifest.json": json.dumps({"facts": [{"value": "43.69"}], "entities": []}),
            "verify-report.json": json.dumps({"errors": 0, "warnings": 0, "unverifiable": []}),
        }
        hashes = {
            "paper.pdf": "A" * 64,
            "transcript.md": "B" * 64,
            "reference-projection.md": "C" * 64,
            "reference-projection.json": "D" * 64,
            "fact-manifest.json": "E" * 64,
            "verify-report.json": "F" * 64,
            "gate-report.json": "G" * 64,
        }

        def read_text(path: Path, *args: object, **kwargs: object) -> str:
            if path.name not in text_by_name:
                raise AssertionError(f"Unexpected text read: {path.name}")
            return text_by_name[path.name]

        projection = {
            "unverifiable": [],
            "projection_sha256": "C" * 64,
            "generator": "pypdf",
            "generator_version": "test",
            "page_count": 2,
        }
        with (
            patch("verify_pdf_fidelity.safe_target", return_value=target),
            patch.object(Path, "is_file", return_value=True),
            patch.object(Path, "read_text", read_text),
            patch.object(Path, "mkdir"),
            patch("verify_pdf_fidelity.write_projection", return_value=projection),
            patch("verify_pdf_fidelity.run_command", return_value=SimpleNamespace(
                returncode=0, stdout="", stderr=""
            )),
            patch("verify_pdf_fidelity.sha256_file", side_effect=lambda path: hashes[Path(path).name]),
            patch("verify_pdf_fidelity.write_json"),
        ):
            report = verify_target(target, [])

        self.assertEqual(report["status"], "failed")
        self.assertTrue(report["page_issues"])
        self.assertEqual(text_by_name["transcript.md"], transcript)

    def test_verifier_passes_with_partial_projection_coverage_and_notes(self) -> None:
        target = verify_pdf_fidelity.DERIVED_ROOT / "paper"
        manifest = {
            "source_slug": "paper",
            "raw_file": "raw/pdfs/paper.pdf",
            "raw_sha256": "A" * 64,
            "page_count": 1,
        }
        transcript = "---\ntype: derived-transcript\n---\n<!-- page: 1 -->\nThe result was 43.69.\n"
        text_by_name = {
            "manifest.json": json.dumps(manifest),
            "transcript.md": transcript,
            "fact-manifest.json": json.dumps({"facts": [{"value": "43.69"}], "entities": []}),
            "verify-report.json": json.dumps({
                "status": "unverifiable", "errors": 0, "warnings": 2,
                "unverifiable": ["one page region has no text layer"],
            }),
        }
        hashes = {
            "paper.pdf": "A" * 64,
            "transcript.md": "B" * 64,
            "reference-projection.md": "C" * 64,
            "reference-projection.json": "D" * 64,
            "fact-manifest.json": "E" * 64,
            "verify-report.json": "F" * 64,
            "gate-report.json": "G" * 64,
        }

        def read_text(path: Path, *args: object, **kwargs: object) -> str:
            return text_by_name[path.name]

        commands = [
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=3, stdout="", stderr=""),
        ]
        projection = {
            "unverifiable": ["page 1 image-only region"],
            "projection_sha256": "C" * 64,
            "generator": "pypdf",
            "generator_version": "test",
            "page_count": 1,
        }
        with (
            patch("verify_pdf_fidelity.safe_target", return_value=target),
            patch.object(Path, "is_file", return_value=True),
            patch.object(Path, "read_text", read_text),
            patch.object(Path, "mkdir"),
            patch("verify_pdf_fidelity.write_projection", return_value=projection),
            patch("verify_pdf_fidelity.run_command", side_effect=commands) as run_command,
            patch("verify_pdf_fidelity.sha256_file", side_effect=lambda path: hashes[Path(path).name]),
            patch("verify_pdf_fidelity.write_json"),
        ):
            report = verify_target(target, [])

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["content_scope"], "numbers-formulas-proper-nouns")
        self.assertTrue(report["unverifiable"])
        self.assertIn("--missing-as-warning", run_command.call_args_list[1].args[0])

    def test_finalizer_accepts_audit_warnings_and_partial_text_coverage(self) -> None:
        raw_hash = "A" * 64
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            fidelity_dir = target / "intermediate" / "fidelity"
            fidelity_dir.mkdir(parents=True)
            transcript_path = target / "transcript.md"
            transcript_path.write_text(
                "---\ntype: derived-transcript\nquality_status: needs-review\n---\nResult 43.69.\n",
                encoding="utf-8",
            )
            projection_path = fidelity_dir / "reference-projection.md"
            projection_path.write_text("Independent source value 43.69.\n", encoding="utf-8")
            projection_hash = sha256_file(projection_path)
            projection_meta_path = fidelity_dir / "reference-projection.json"
            projection_meta_path.write_text(json.dumps({
                "raw_sha256": raw_hash,
                "projection_sha256": projection_hash,
                "page_count": 1,
            }), encoding="utf-8")
            fact_path = fidelity_dir / "fact-manifest.json"
            fact_path.write_text(json.dumps({
                "facts": [{"value": "43.69"}],
                "entities": [],
                "sources": [{
                    "projection_of_sha256": raw_hash,
                    "sha256": projection_hash,
                }],
            }), encoding="utf-8")
            fact_hash = sha256_file(fact_path)
            verify_path = fidelity_dir / "verify-report.json"
            verify_path.write_text(json.dumps({
                "status": "unverifiable",
                "errors": 0,
                "warnings": 1,
                "unverifiable": ["one image-only page region"],
                "missing_policy": "warning",
                "manifest_sha256": fact_hash,
                "outputs": [{"sha256": sha256_file(transcript_path)}],
            }), encoding="utf-8")
            gate_path = fidelity_dir / "gate-report.json"
            gate_path.write_text(json.dumps({
                "schema": "pdf-fidelity-gate/2",
                "status": "pass",
                "content_scope": "numbers-formulas-proper-nouns",
                "raw_sha256": raw_hash,
                "transcript_sha256": sha256_file(transcript_path),
                "transcript_content_sha256": fidelity_content_sha_text(
                    transcript_path.read_text(encoding="utf-8")
                ),
                "errors": 0,
                "warnings": 1,
                "unverifiable": ["one image-only page region"],
                "page_issues": [],
                "projection": {
                    "path": "intermediate/fidelity/reference-projection.md",
                    "sha256": projection_hash,
                    "page_count": 1,
                },
                "projection_metadata": {
                    "path": "intermediate/fidelity/reference-projection.json",
                    "sha256": sha256_file(projection_meta_path),
                },
                "fact_manifest": {
                    "path": "intermediate/fidelity/fact-manifest.json",
                    "sha256": fact_hash,
                },
                "verification_report": {
                    "path": "intermediate/fidelity/verify-report.json",
                    "sha256": sha256_file(verify_path),
                },
            }), encoding="utf-8")
            derivative_manifest = {
                "page_count": 1,
                "fidelity_validation": {
                    "status": "pass",
                    "content_scope": "numbers-formulas-proper-nouns",
                    "raw_sha256": raw_hash,
                    "transcript_sha256": sha256_file(transcript_path),
                    "transcript_content_sha256": fidelity_content_sha_text(
                        transcript_path.read_text(encoding="utf-8")
                    ),
                    "report": "intermediate/fidelity/gate-report.json",
                    "report_sha256": sha256_file(gate_path),
                },
            }

            validate_fidelity_bundle(target, derivative_manifest, raw_hash)


class PageAnchorFinalizerTests(unittest.TestCase):
    def test_existing_ordered_anchors_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            transcript = (
                "---\ntype: derived-transcript\n---\n"
                "<!-- page: 1 -->\nFirst page body\n"
                "<!-- page: 2 -->\nSecond page body\n"
            )
            (target / "transcript.md").write_text(transcript, encoding="utf-8")

            count = add_page_anchors(target, {"page_count": 2})

            self.assertEqual(count, 2)
            self.assertEqual((target / "transcript.md").read_text(encoding="utf-8"), transcript)

    def test_missing_anchors_are_rebuilt_from_content_list(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            content_list = target / "intermediate" / "mineru" / "content-list.json"
            content_list.parent.mkdir(parents=True)
            content_list.write_text(
                json.dumps(
                    [
                        {"page_idx": 0, "type": "text", "text": "First page unique text."},
                        {"page_idx": 1, "type": "text", "text": "Second page unique text."},
                    ]
                ),
                encoding="utf-8",
            )
            transcript_path = target / "transcript.md"
            transcript_path.write_text(
                "---\ntype: derived-transcript\n---\n"
                "First page unique text.\nSecond page unique text.\n",
                encoding="utf-8",
            )

            count = add_page_anchors(target, {"page_count": 2})
            result = transcript_path.read_text(encoding="utf-8")

            self.assertEqual(count, 2)
            self.assertLess(result.index("<!-- page: 1 -->"), result.index("<!-- page: 2 -->"))
            self.assertIn("<!-- page: 1 -->\nFirst page unique text.", result)
            self.assertIn("<!-- page: 2 -->\nSecond page unique text.", result)


class BatchDerivationTests(unittest.TestCase):
    def test_finalize_leaves_new_derivative_needs_review(self) -> None:
        with patch(
            "batch_derive_pdfs.subprocess.run",
            return_value=SimpleNamespace(returncode=0),
        ) as run:
            status = batch_derive_pdfs.finalize_target(
                Path("python.exe"),
                Path("finalize_pdf_derivative.py"),
                Path("paper"),
                Path("repo"),
            )

        self.assertEqual(status, "needs-review")
        self.assertEqual(
            run.call_args.args[0][-2:],
            ["--quality-status", "needs-review"],
        )

    def test_finalize_failure_is_not_reported_as_pending_review(self) -> None:
        with patch(
            "batch_derive_pdfs.subprocess.run",
            return_value=SimpleNamespace(returncode=1),
        ):
            status = batch_derive_pdfs.finalize_target(
                Path("python.exe"),
                Path("finalize_pdf_derivative.py"),
                Path("paper"),
                Path("repo"),
            )

        self.assertEqual(status, "finalize-failed")


if __name__ == "__main__":
    unittest.main()
