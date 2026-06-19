#!/usr/bin/env python
"""Build ePub for The Crown of Black Mold by Apex Shaw."""

import os
import re
from ebooklib import epub

NOVEL_DIR = r"C:\Users\Administrator\novels\TheCrownOfBlackMold"
CHAPTERS_DIR = os.path.join(NOVEL_DIR, "chapters")
OUTPUT = os.path.join(NOVEL_DIR, "TheCrownOfBlackMold.epub")

TITLE = "The Crown of Black Mold"
AUTHOR = "Apex Shaw"
NUM_CHAPTERS = 40


def md_to_html(text):
    """Convert basic Markdown to HTML (paragraphs, bold, italic, headers)."""
    lines = text.split("\n")
    html_parts = []
    in_paragraph = False

    for line in lines:
        stripped = line.strip()

        # Blank line ends current paragraph
        if not stripped:
            if in_paragraph:
                html_parts.append("</p>")
                in_paragraph = False
            continue

        # Horizontal rule
        if stripped in ("---", "***", "___"):
            if in_paragraph:
                html_parts.append("</p>")
                in_paragraph = False
            html_parts.append("<hr/>")
            continue

        # Headers
        header_match = re.match(r'^(#{1,6})\s+(.+)$', stripped)
        if header_match:
            if in_paragraph:
                html_parts.append("</p>")
                in_paragraph = False
            level = len(header_match.group(1))
            content = inline_format(header_match.group(2))
            html_parts.append(f"<h{level}>{content}</h{level}>")
            continue

        # Regular line — inline formatting
        formatted = inline_format(stripped)

        if not in_paragraph:
            html_parts.append(f"<p>{formatted}")
            in_paragraph = True
        else:
            # Continuation within same paragraph — join with <br/>
            html_parts.append(f"<br/>{formatted}")

    if in_paragraph:
        html_parts.append("</p>")

    return "\n".join(html_parts)


def inline_format(text):
    """Apply inline Markdown formatting: bold, italic, bold+italic, code."""
    # Bold+italic ***text***
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<em><strong>\1</strong></em>', text)
    # Bold **text**
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    # Italic *text*
    text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
    # Inline code `text`
    text = re.sub(r'`(.+?)`', r'<code>\1</code>', text)
    return text


def get_chapter_title(text, index):
    """Extract chapter title from the markdown, or generate one."""
    first_line = text.strip().split("\n")[0].strip()
    header_match = re.match(r'^#{1,6}\s+(.+)$', first_line)
    if header_match:
        return header_match.group(1).strip()
    # Try to find a chapter heading in the first few lines
    for line in text.strip().split("\n")[:3]:
        line = line.strip()
        if re.match(r'^(Chapter|CHAPTER)\s+', line, re.IGNORECASE):
            return line
    return f"Chapter {index}"


def main():
    book = epub.EpubBook()
    book.set_identifier("crown-of-black-mold-apex-shaw")
    book.set_title(TITLE)
    book.set_language("en")
    book.add_author(AUTHOR)
    book.add_metadata("DC", "description",
        "A dark academia novel by Apex Shaw. Avery Corbin arrives at Usher Manor "
        "for a structural assessment — but the house has other plans.")

    # CSS with dark academia feel
    css = epub.EpubItem(
        uid="style",
        file_name="style/default.css",
        media_type="text/css",
        content="""
@namespace epub "http://www.idpf.org/2007/ops";

body {
    font-family: "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif;
    line-height: 1.7;
    margin: 1em;
    color: #2c2c2c;
}

h1, h2, h3, h4, h5, h6 {
    font-family: "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif;
    color: #1a3c2a;
    text-align: center;
    margin-top: 1.5em;
    margin-bottom: 0.8em;
    font-weight: bold;
    letter-spacing: 0.03em;
}

h1 {
    font-size: 1.6em;
    border-bottom: 2px solid #2d5a3d;
    padding-bottom: 0.4em;
    margin-top: 2em;
}

h2 {
    font-size: 1.3em;
    color: #2d5a3d;
}

p {
    text-indent: 1.2em;
    margin: 0;
    padding: 0;
    text-align: justify;
}

p:first-child {
    text-indent: 0;
}

/* First paragraph after heading — no indent */
h1 + p, h2 + p, h3 + p {
    text-indent: 0;
}

hr {
    border: none;
    border-top: 1px solid #2d5a3d;
    margin: 2em auto;
    width: 40%;
}

strong {
    color: #1a3c2a;
}

em {
    font-style: italic;
}

code {
    font-family: "Courier New", monospace;
    font-size: 0.9em;
    background-color: #f0efe8;
    padding: 0.1em 0.3em;
}

/* Title page styling */
.title-page {
    text-align: center;
    margin-top: 30%;
}

.title-page h1 {
    font-size: 2em;
    border-bottom: none;
    margin-bottom: 0.2em;
}

.title-page p {
    text-indent: 0;
    text-align: center;
    font-style: italic;
    color: #2d5a3d;
    font-size: 1.1em;
}
""".encode("utf-8")
    )
    book.add_item(css)

    # Title page
    title_html = f"""<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>{TITLE}</title>
<link rel="stylesheet" type="text/css" href="style/default.css"/>
</head>
<body>
<div class="title-page">
<h1>{TITLE}</h1>
<p>by {AUTHOR}</p>
</div>
</body></html>"""

    title_chapter = epub.EpubHtml(
        title="Title Page",
        file_name="title.xhtml",
        lang="en"
    )
    title_chapter.content = title_html.encode("utf-8")
    title_chapter.add_item(css)
    book.add_item(title_chapter)

    # Process chapters
    toc = []
    spine = ["nav", title_chapter]

    for i in range(1, NUM_CHAPTERS + 1):
        ch_file = os.path.join(CHAPTERS_DIR, f"ch{i:03d}.md")
        with open(ch_file, "r", encoding="utf-8") as f:
            md_text = f.read()

        ch_title = get_chapter_title(md_text, i)
        ch_html_body = md_to_html(md_text)

        ch_xhtml = f"""<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>{ch_title}</title>
<link rel="stylesheet" type="text/css" href="style/default.css"/>
</head>
<body>
{ch_html_body}
</body></html>"""

        epub_ch = epub.EpubHtml(
            title=ch_title,
            file_name=f"ch{i:03d}.xhtml",
            lang="en"
        )
        epub_ch.content = ch_xhtml.encode("utf-8")
        epub_ch.add_item(css)
        book.add_item(epub_ch)

        toc.append(epub_ch)
        spine.append(epub_ch)

    # Table of contents
    book.toc = tuple(toc)

    # Spine
    book.spine = spine

    # Add navigation files (NCX and nav)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    # Write
    epub.write_epub(OUTPUT, book)
    size = os.path.getsize(OUTPUT)
    print(f"ePub created: {OUTPUT}")
    print(f"File size: {size:,} bytes ({size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
