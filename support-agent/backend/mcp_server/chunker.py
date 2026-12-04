"""Splits a markdown document into chunks, one per section.

Why by section: a section like "Return window" holds one complete idea. A chunk
that cuts a sentence in half, or mixes two topics, retrieves badly.
Each chunk remembers where it came from as a heading path, for example
"Returns and refunds > Return window", which is also what we show as the citation.
"""
import re

MAX_CHARS = 1100  # long sections are split at paragraph boundaries


def _pack(paragraphs, max_chars):
    """Group paragraphs into pieces of at most max_chars (a paragraph is never cut)."""
    pieces, current = [], ""
    for para in paragraphs:
        if current and len(current) + len(para) + 2 > max_chars:
            pieces.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        pieces.append(current)
    return pieces


def chunk_markdown(text, max_chars=MAX_CHARS):
    """Return a list of {'heading': str, 'content': str} in document order."""
    chunks = []
    headings = {}          # level -> heading text
    paragraphs, para_lines = [], []

    def end_paragraph():
        if para_lines:
            paragraphs.append("\n".join(para_lines).strip())
            para_lines.clear()

    def flush_section():
        end_paragraph()
        if paragraphs:
            path = " > ".join(headings[level] for level in sorted(headings))
            for piece in _pack(paragraphs, max_chars):
                chunks.append({"heading": path, "content": piece})
        paragraphs.clear()

    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.*\S)\s*$", line)
        if match:
            flush_section()
            level = len(match.group(1))
            headings = {lv: h for lv, h in headings.items() if lv < level}
            headings[level] = match.group(2).strip()
        elif not line.strip():
            end_paragraph()
        else:
            para_lines.append(line.rstrip())
    flush_section()
    return chunks
