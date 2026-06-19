#!/usr/bin/env python3
"""
ePub builder using ebooklib — produces well-formatted output with
proper chapter navigation, TOC, and metadata.

Unlike the zipfile-based make_epub.py (which is the fallback for
environments where ebooklib/lxml fails), this script produces richer
XHTML output with heading styling and genre tags.

Usage:
    python build_epub_ebooklib.py PROJECT_DIR [OUTPUT_PATH]

Example:
    python build_epub_ebooklib.py "C:\\Users\\Admin\\novels\\MyNovel" "C:\\Users\\Admin\\novels\\MyNovel\\MyNovel.epub"

Author is always "Apex Shaw". Reads chapter files from PROJECT_DIR/chapters/ch*.md.

FALLBACK: If this script fails with lxml ParserError, fall back to
templates/make_epub.py (Pitfall #78/80 in the skill).
"""

import os, re, glob, sys
from ebooklib import epub
import markdown

def sort_key(path):
    m = re.search(r'ch(\d+)', os.path.basename(path))
    return int(m.group(1)) if m else 0

def build_epub(project_dir, output_path):
    chapters_dir = os.path.join(project_dir, "chapters")
    chapter_files = sorted(glob.glob(os.path.join(chapters_dir, "ch*.md")), key=sort_key)
    print(f"Found {len(chapter_files)} chapters")

    # Extract novel name from directory
    novel_name = os.path.basename(os.path.normpath(project_dir))
    # Convert kebab-case to title
    title = novel_name.replace("-", " ").title()

    book = epub.EpubBook()
    book.set_identifier(f"{novel_name}-2026")
    book.set_title(title)
    book.set_language("en")
    book.add_author("Apex Shaw")
    book.add_metadata("DC", "description",
        f"A novel by Apex Shaw — {title}.")
    book.add_metadata("DC", "subject", "Fiction")

    # Cover page
    cover = epub.EpubHtml(title="Cover", file_name="cover.xhtml", lang="en")
    cover.content = f"""<html><body style="background:#0a0a1a;color:#e0e0e0;text-align:center;padding-top:40%">
<h1 style="color:#00ffaa;font-size:3em">{title}</h1>
<p style="color:#888;font-size:1.2em">Apex Shaw</p>
</body></html>"""
    book.add_item(cover)

    spine = ["nav", cover]
    toc = []

    for fpath in chapter_files:
        ch_num = sort_key(fpath)
        with open(fpath, "r", encoding="utf-8") as f:
            raw = f.read()

        # Extract title from first heading
        title_match = re.match(r'^#\s+(.+)', raw)
        ch_title = title_match.group(1).strip() if title_match else f"Chapter {ch_num}"
        # Remove markdown heading from content
        content_md = re.sub(r'^#\s+.+\n*', '', raw).strip()

        html_body = markdown.markdown(content_md, extensions=["extra", "smarty"])
        full_html = f"""<html><body>
<h2 style="color:#00ffaa;border-bottom:1px solid #00ffaa;padding-bottom:4px">{ch_title}</h2>
{html_body}
</body></html>"""

        chapter = epub.EpubHtml(
            title=ch_title,
            file_name=f"ch{ch_num:03d}.xhtml",
            lang="en"
        )
        chapter.content = full_html
        book.add_item(chapter)
        spine.append(chapter)
        toc.append(chapter)

    book.toc = toc
    book.spine = spine

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    epub.write_epub(output_path, book, {})
    print(f"ePub written to {output_path}")

    # Word count
    total = 0
    for fpath in chapter_files:
        with open(fpath, encoding="utf-8") as f:
            total += len(f.read().split())
    print(f"Total word count: {total}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python build_epub_ebooklib.py PROJECT_DIR [OUTPUT_PATH]")
        sys.exit(1)
    project_dir = sys.argv[1]
    if len(sys.argv) >= 3:
        output_path = sys.argv[2]
    else:
        output_path = os.path.join(project_dir, os.path.basename(os.path.normpath(project_dir)) + ".epub")
    build_epub(project_dir, output_path)
