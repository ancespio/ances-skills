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
    fidelity_content_sha_text,
    find_bilingual_translation_pdf,
    requires_bilingual_translation_pdf,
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
