"""Extract plain text from a .docx file (standard library only).

Agents cannot read .docx files directly, so the Orchestrator runs this script
to produce a text copy of the project specification:

    .venv/Scripts/python.exe -I scripts/extract_docx_text.py \
        references/project_specification.docx \
        references/extracted/project_specification.txt

The output lives under references/, which is git-ignored, so the specification
text is never published. Paragraph text and table cells are kept in document
order. Images, equations rendered as images, headers, footers and comments are
not extracted, so check figures and equations against the original document.
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def paragraph_text(paragraph: ElementTree.Element) -> str:
    """Join the text runs, tabs and line breaks of one w:p element."""
    parts: list[str] = []
    for node in paragraph.iter():
        if node.tag == W + "t" and node.text:
            parts.append(node.text)
        elif node.tag == W + "tab":
            parts.append("\t")
        elif node.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return "".join(parts)


def extract_text(docx_path: Path) -> str:
    """Return the body text of a .docx file, one paragraph per line."""
    with zipfile.ZipFile(docx_path) as archive:
        xml = archive.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    lines = [paragraph_text(p) for p in root.iter(W + "p")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def _utf8_output() -> None:
    """Make stdout and stderr UTF-8 so a non-ASCII output path never raises UnicodeEncodeError on a
    legacy Windows code page (INT-001 review R-4). Standard library only, because this script runs
    with `python -I` (a copy of `experiments.console.use_utf8_output`)."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper) and stream.encoding.lower().replace("-", "") != "utf8":
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_output()
    summary = __doc__.splitlines()[0] if __doc__ else None  # __doc__ is None under python -OO
    parser = argparse.ArgumentParser(description=summary)
    parser.add_argument("source", type=Path, help="input .docx file")
    parser.add_argument("output", type=Path, help="output .txt file (UTF-8)")
    args = parser.parse_args(argv)
    text = extract_text(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(f"Wrote {len(text)} characters to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
