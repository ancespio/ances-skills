from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader, __version__ as PYPDF_VERSION


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def write_projection(raw_path: Path, raw_relative: str, output: Path, overwrite: bool = False) -> dict:
    metadata_path = output.with_suffix(".json")
    for path in (output, metadata_path):
        if path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing fidelity input: {path}")

    raw_hash = sha256_file(raw_path)
    reader = PdfReader(str(raw_path), strict=False)
    pages: list[dict[str, object]] = []
    chunks: list[str] = []
    unverifiable: list[str] = []
    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text(extraction_mode="layout") or "").strip()
        chunks.extend([f"<!-- page: {index} -->", text, ""])
        has_text = bool(text)
        pages.append({"page": index, "characters": len(text), "has_text": has_text})
        if not has_text:
            unverifiable.append(f"PDF 第 {index} 页没有可提取文本层；需独立 OCR 或视觉核对。")

    projection = "\n".join(chunks).rstrip() + "\n"
    projection_bytes = projection.encode("utf-8")
    projection_hash = hashlib.sha256(projection_bytes).hexdigest().upper()
    metadata = {
        "schema": "pdf-native-text-projection/1",
        "generator": "pypdf",
        "generator_version": PYPDF_VERSION,
        "raw_file": raw_relative.replace("\\", "/"),
        "raw_sha256": raw_hash,
        "page_count": len(reader.pages),
        "pages": pages,
        "unverifiable": unverifiable,
        "projection_sha256": projection_hash,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(projection_bytes)
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an independent native-text projection from a read-only PDF.")
    parser.add_argument("raw_pdf", type=Path)
    parser.add_argument("--raw-relative", required=True, help="Repository-relative raw path; never an absolute path")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    metadata = write_projection(args.raw_pdf.resolve(), args.raw_relative, args.output, args.overwrite)
    print(json.dumps(metadata, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
