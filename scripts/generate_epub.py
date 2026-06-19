#!/usr/bin/env python3
"""Generate ePub from an english-novel-copilot project directory.

Usage:
    python3 generate_epub.py /path/to/novel/project [output.epub]

Reads novel-project.yaml and all chapter files under chapters/ to produce
a clean ePub with only title, author, TOC, and chapter content.
"""
import os
import re
import sys
from pathlib import Path

import yaml
from ebooklib import epub


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_yaml(path):
    """Load a YAML file, returning {} if missing or empty."""
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _esc(text):
    """HTML-escape &, <, >, \", and '."""
    if text is None:
        return ""
    text = str(text)
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#x27;")
    return text


# ---------------------------------------------------------------------------
# Markdown → XHTML conversion (heading / paragraph / hr / emphasis)
# ---------------------------------------------------------------------------

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
_MD_HR_RE = re.compile(r"^\s*[-*_]{3,}\s*$")

# Inline patterns — order matters: bold+italic first, then bold, then italic
_MD_BOLD_ITALIC_RE = re.compile(r"\*\*\*(.+?)\*\*\*")
_MD_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_MD_ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")


def _inline_md(text):
    """Process inline Markdown (bold+italic, bold, italic) to HTML."""
    text = _MD_BOLD_ITALIC_RE.sub(r"<strong><em>\1</em></strong>", text)
    text = _MD_BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = _MD_ITALIC_RE.sub(r"<em>\1</em>", text)
    return text


def _md_to_xhtml(md_text):
    """Convert a Markdown string to an XHTML body fragment (list of lines).

    Handles: headings, horizontal rules, bold/italic, and paragraphs.
    Blank lines separate paragraphs.  Lines not matching any pattern are
    treated as plain paragraph text.
    """
    lines_in: list = []
    html_parts: list = []

    def flush_paragraph():
        if not lines_in:
            return
        joined = " ".join(lines_in)
        joined = _inline_md(joined)
        html_parts.append(f"<p>{joined}</p>")
        lines_in.clear()

    for raw_line in md_text.split("\n"):
        stripped = raw_line.strip()

        # Horizontal rule
        if _MD_HR_RE.match(stripped):
            flush_paragraph()
            html_parts.append("<hr/>")
            continue

        # Heading
        m = _MD_HEADING_RE.match(stripped)
        if m:
            flush_paragraph()
            level = len(m.group(1))
            content = _inline_md(m.group(2).strip())
            html_parts.append(f"<h{level}>{content}</h{level}>")
            continue

        # Blank line → paragraph boundary
        if stripped == "":
            flush_paragraph()
            continue

        # Regular text → accumulate into current paragraph
        lines_in.append(stripped)

    flush_paragraph()
    return "\n".join(html_parts)


# ---------------------------------------------------------------------------
# XHTML page builders
# ---------------------------------------------------------------------------

_COVER_CSS = """\
body { font-family: Georgia, serif; margin: 0; padding: 0; }
.cover {
    text-align: center;
    padding: 3em 2em;
    page-break-after: always;
}
.cover h1 {
    font-size: 2em;
    margin-bottom: 0.3em;
}
.cover h2 {
    font-size: 1.2em;
    font-weight: normal;
    color: #555555;
    margin-bottom: 2em;
}
"""


def _xhtml_doc(title, body_html, css=""):
    """Return a complete XHTML document as *bytes* suitable for EpubHtml.content."""
    doc = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml">\n'
        "<head>\n"
        f"  <title>{_esc(title)}</title>\n"
        '  <meta charset="UTF-8"/>\n'
        f"  <style type='text/css'>{css}</style>\n"
        "</head>\n"
        "<body>\n"
        f"{body_html}\n"
        "</body>\n"
        "</html>"
    )
    return doc.encode("utf-8")


def _build_cover(meta):
    """Return an epub EpubHtml item for the cover page."""
    title = meta.get("title", "Untitled")
    author = meta.get("author", "Unknown")

    body = (
        '<div class="cover">\n'
        f"  <h1>{_esc(title)}</h1>\n"
        f"  <h2>by {_esc(author)}</h2>\n"
        "</div>"
    )
    page = epub.EpubHtml(
        title="Cover",
        file_name="cover.xhtml",
    )
    page.content = _xhtml_doc(title, body, _COVER_CSS)
    return page


def _build_chapter(chapter_num, title, md_text):
    """Return an epub EpubHtml item for a single chapter."""
    body_html = _md_to_xhtml(md_text)
    file_name = f"chapter_{chapter_num:04d}.xhtml"
    page = epub.EpubHtml(
        title=title,
        file_name=file_name,
    )
    page.content = _xhtml_doc(title, body_html)
    return page



# ---------------------------------------------------------------------------
# Main build routine
# ---------------------------------------------------------------------------

def generate_epub(project_dir, output_path=None):
    """Build an ePub from a novel project directory.

    Args:
        project_dir: Path to the novel project root (contains
            novel-project.yaml, chapters/).
        output_path: Destination file path.  Defaults to
            <project_dir>/<title>.epub
    """
    project_dir = Path(project_dir).resolve()

    # -- 1. Load metadata --------------------------------------------------
    project_yaml = load_yaml(project_dir / "novel-project.yaml")
    meta = project_yaml.get("meta", {})
    title = meta.get("title", "Untitled Novel")
    # Author is FIXED as "Apex Shaw" — non-negotiable, overrides any other value
    author = "Apex Shaw"
    language = meta.get("language", "en")

    # Ensure novel-project.yaml reflects the fixed author
    if meta.get("author") != "Apex Shaw":
        meta["author"] = "Apex Shaw"
        project_yaml["meta"] = meta

    # -- 2. Discover chapter files -----------------------------------------
    chapters_dir = project_dir / "chapters"
    if chapters_dir.exists():
        chapter_files = sorted(
            [f for f in chapters_dir.iterdir()
             if f.is_file() and f.suffix in (".md", ".txt")],
            key=lambda p: p.name,
        )
    else:
        chapter_files = []

    # -- 3. Build the book -------------------------------------------------
    book = epub.EpubBook()
    book.set_identifier(f"urn:hermes-novel:{title.replace(' ', '-').lower()}")
    book.set_title(title)
    book.set_language(language)
    book.add_author(author)

    spine_items = []   # everything after 'nav'
    toc_items = []

    # Cover page
    cover_page = _build_cover(meta)
    book.add_item(cover_page)
    spine_items.append(cover_page)
    toc_items.append(cover_page)

    # Chapters
    for idx, ch_path in enumerate(chapter_files, start=1):
        raw = ch_path.read_text(encoding="utf-8")
        # Derive chapter title: first heading line, or "Chapter N"
        ch_title = f"Chapter {idx}"
        for line in raw.split("\n"):
            m = _MD_HEADING_RE.match(line.strip())
            if m:
                ch_title = m.group(2).strip()
                break

        chapter_page = _build_chapter(idx, ch_title, raw)
        book.add_item(chapter_page)
        spine_items.append(chapter_page)
        toc_items.append(chapter_page)

    # Default stylesheet
    default_css = epub.EpubItem(
        uid="default_style",
        file_name="style/default.css",
        media_type="text/css",
        content=(
            b"body { font-family: Georgia, serif; margin: 1em; line-height: 1.6; }\n"
            b"h1, h2, h3 { margin-top: 1em; }\n"
            b"hr { border: none; border-top: 1px solid #ccc; margin: 1.5em 0; }\n"
        ),
    )
    book.add_item(default_css)

    # Navigation (NCX for EPUB2 compat, NAV for EPUB3)
    book.toc = toc_items
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    # Spine — 'nav' must come first per ePub spec
    book.spine = ["nav"] + spine_items

    # -- 4. Write file -----------------------------------------------------
    if output_path is None:
        safe_title = re.sub(r"[^\w\s-]", "", title).strip().replace(" ", "_")
        output_path = str(project_dir / f"{safe_title}.epub")

    epub.write_epub(output_path, book)
    print(f"ePub written: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <project_dir> [output.epub]", file=sys.stderr)
        sys.exit(1)

    _project_dir = sys.argv[1]
    _output = sys.argv[2] if len(sys.argv) > 2 else None
    generate_epub(_project_dir, _output)
