"""Turn the light document markup into blocks for DOCX and PDF output."""

from typing import Iterator


def blocks(content: str) -> Iterator[tuple[str, str]]:
    """Yield (kind, text) where kind is heading1, heading2, bullet or para."""
    for raw in content.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("## "):
            yield "heading2", line[3:].strip()
        elif line.startswith("# "):
            yield "heading1", line[2:].strip()
        elif line.lstrip().startswith("- "):
            text = line.lstrip()[2:].strip()
            if text:
                yield "bullet", text
        else:
            yield "para", line.strip()


def to_markup_from_docx(document) -> str:
    """Convert a python-docx Document into the light markup, keeping headings and bullets."""
    out: list[str] = []
    for p in document.paragraphs:
        text = p.text.strip()
        if not text:
            out.append("")
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        if style.startswith("title") or style == "heading 1":
            out.append(f"# {text}")
        elif style.startswith("heading"):
            out.append(f"## {text}")
        elif "list" in style:
            out.append(f"- {text}")
        else:
            out.append(text)
    for table in document.tables:
        for row in table.rows:
            out.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(out).strip()
