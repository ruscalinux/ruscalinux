# SPDX-License-Identifier: GPL-3.0-or-later
"""Local document reader for RuscaLinux."""

import hashlib
import re

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from ebooklib import epub
from markdown_it import MarkdownIt


@dataclass
class Section:
    identifier: str
    title: str
    content: str


@dataclass
class Document:
    sha256: str
    filename: str
    title: str
    author: str
    language: str
    sections: list


class TextExtractor(HTMLParser):

    BLOCKS = {
        "p", "div", "section", "article",
        "h1", "h2", "h3", "h4", "h5", "h6",
        "li", "blockquote", "br", "tr",
        "pre", "hr",
    }

    IGNORE = {"head", "script", "style"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORE:
            self.hidden += 1
        elif not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n\n")

    def handle_endtag(self, tag):
        if tag in self.IGNORE:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

    def text(self):
        text = "".join(self.parts)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n[ \t]*\n", "\n\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def html_to_text(html):
    parser = TextExtractor()
    parser.feed(html)
    parser.close()
    return parser.text()


def metadata(book, name, default=""):
    values = book.get_metadata("DC", name)

    if not values:
        return default

    return "; ".join(
        str(value).strip()
        for value, _ in values
        if value
    ) or default


def read_epub(path):
    book = epub.read_epub(
        str(path),
        options={"ignore_ncx": True},
    )

    sections = []

    for identifier, linear in book.spine:
        if linear == "no":
            continue

        item = book.get_item_with_id(identifier)

        if item is None:
            continue

        html = item.get_content().decode(
            "utf-8", errors="strict"
        )

        content = html_to_text(html)

        if not content:
            continue

        sections.append(Section(
            identifier=item.get_name(),
            title=f"Sezione {len(sections) + 1}",
            content=content,
        ))

    return (
        metadata(book, "title", path.stem),
        metadata(book, "creator"),
        metadata(book, "language"),
        sections,
    )


def read_document(filename):
    path = Path(filename)

    with path.open("rb") as stream:
        digest = hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()

    extension = path.suffix.lower()

    if extension == ".epub":
        title, author, language, sections = (
            read_epub(path)
        )

    elif extension in {".md", ".markdown", ".txt"}:
        content = path.read_text(
            encoding="utf-8-sig"
        )

        if extension != ".txt":
            parser = MarkdownIt(
                "commonmark", {"html": False}
            )
            content = html_to_text(
                parser.render(content)
            )

        title = path.stem
        author = ""
        language = ""

        sections = [
            Section("text", title, content)
        ] if content.strip() else []

    else:
        raise ValueError(
            f"Unsupported document format: {extension}"
        )

    if not sections:
        raise ValueError("No readable content")

    return Document(
        sha256=digest,
        filename=path.name,
        title=title,
        author=author,
        language=language,
        sections=sections,
    )


def reading_units(document, size=300, overlap=40):
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("Invalid unit size or overlap")

    for section_number, section in enumerate(
        document.sections, 1
    ):
        words = section.content.split()
        start = 0
        number = 0

        while start < len(words):
            end = min(start + size, len(words))
            number += 1

            yield {
                "uid": (
                    f"{document.sha256}:"
                    f"{section_number}:{size}:"
                    f"{overlap}:{number}"
                ),
                "document_sha256": document.sha256,
                "author": document.author,
                "title": document.title,
                "language": document.language,
                "section": section.title,
                "source": section.identifier,
                "word_start": start,
                "word_end": end,
                "content": " ".join(words[start:end]),
            }

            if end == len(words):
                break

            start = end - overlap
