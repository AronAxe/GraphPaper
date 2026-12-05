"""Local conversion of an author's existing article into editable Markdown."""
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from urllib.parse import quote, urlsplit

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from .ingest import MAX_BYTES, MAX_TEXT, clean


def _name(element):
    return element.tag.rsplit("}", 1)[-1]


def _attr(element, key, default=""):
    return next((value for name, value in element.attrib.items() if name.rsplit("}", 1)[-1] == key), default)


def _child(element, name):
    return next((node for node in element if _name(node) == name), None)


def _link(value):
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return ""
        if any(ord(c) < 32 for c in value):
            return ""
        return quote(value, safe=":/?&=#%+;,@!$'*-._~")
    except ValueError:
        return ""


class _Docx:
    def __init__(self, data):
        self.archive = zipfile.ZipFile(io.BytesIO(data))
        entries = self.archive.infolist()
        if len(entries) > 10_000 or sum(item.file_size for item in entries) > 80 * 1024 * 1024:
            self.archive.close()
            raise ValueError("Expanded DOCX is too large.")
        if len({item.filename for item in entries}) != len(entries):
            self.archive.close()
            raise ValueError("The DOCX contains duplicate document parts.")
        self.warnings = []
        self.used_notes = []
        self.rels = {}
        self.styles = {}
        self.numbering = {}
        self.counters = {}
        self.characters = 0

    def xml(self, name):
        if name not in self.archive.namelist():
            return None
        item = self.archive.getinfo(name)
        if item.file_size > 16 * 1024 * 1024:
            raise ValueError("A DOCX text part is too large. Import a smaller document.")
        return ET.fromstring(self.archive.read(name))

    def warn(self, text):
        if text not in self.warnings:
            self.warnings.append(text)

    def relationships(self, name):
        root = self.xml(name)
        if root is None:
            return {}
        return {_attr(node, "Id"): _attr(node, "Target") for node in root if _attr(node, "TargetMode").lower() == "external"}

    def inline(self, node):
        name = _name(node)
        if name in {"del", "moveFrom", "instrText", "delText", "pPr", "rPr", "commentRangeStart", "commentRangeEnd", "commentReference"}:
            if name in {"del", "moveFrom"}:
                self.warn("Tracked deletions are omitted and insertions included. Review unresolved tracked changes in the original file.")
            return ""
        if name in {"ins", "moveTo"}:
            self.warn("Tracked deletions are omitted and insertions included. Review unresolved tracked changes in the original file.")
        if name == "t":
            value = node.text or ""
            self.characters += len(value)
            if self.characters > MAX_TEXT:
                raise ValueError("DOCX text exceeds 2 million characters. Import a smaller document.")
            return value
        if name == "tab":
            return "\t"
        if name in {"br", "cr"}:
            return "\n"
        if name == "noBreakHyphen":
            return "\u2011"
        if name == "softHyphen":
            return "\u00ad"
        if name in {"footnoteReference", "endnoteReference"}:
            kind = "fn" if name == "footnoteReference" else "en"
            ident = _attr(node, "id")
            if re.fullmatch(r"\d{1,10}", ident):
                key = (kind, ident)
                if key not in self.used_notes:
                    self.used_notes.append(key)
                return f"[^{kind}{ident}]"
            self.warn("A note reference could not be read; check notes in the original document.")
            return ""
        if name in {"drawing", "pict", "object", "oMath", "oMathPara"}:
            self.warn("Images, embedded objects and equations are not converted to editable text. Check them against the original file.")
            return ""
        if name in {"footnoteRef", "endnoteRef"}:
            return ""
        value = "".join(self.inline(child) for child in node)
        if name == "hyperlink":
            raw = self.rels.get(_attr(node, "id"), "")
            target = _link(raw)
            if target:
                label = (value or raw).replace("[", r"\[").replace("]", r"\]")
                return f"[{label}]({target})"
            if raw:
                self.warn("A non-web hyperlink was kept as text; its target was not opened.")
        if name == "fldSimple":
            match = re.match(r'\s*HYPERLINK\s+(?:"([^"]+)"|(\S+))', _attr(node, "instr"), re.I)
            target = _link(match[1] or match[2]) if match else ""
            if target:
                label = (value or target).replace("[", r"\[").replace("]", r"\]")
                return f"[{label}]({target})"
        if name == "r":
            properties = _child(node, "rPr")
            if properties is not None and value.strip():
                def active(prop):
                    item = _child(properties, prop)
                    return item is not None and _attr(item, "val").lower() not in {"0", "false", "off"}
                marker = ("**" if active("b") else "") + ("*" if active("i") else "")
                if marker:
                    leading = value[:len(value) - len(value.lstrip())]
                    trailing = value[len(value.rstrip()):]
                    value = leading + marker + value.strip() + marker + trailing
        return value

    def setup(self):
        self.rels = self.relationships("word/_rels/document.xml.rels")
        styles = self.xml("word/styles.xml")
        if styles is not None:
            for style in styles:
                name = _child(style, "name")
                props = _child(style, "pPr")
                outline = _child(props, "outlineLvl") if props is not None else None
                self.styles[_attr(style, "styleId")] = (_attr(name, "val") if name is not None else "", _attr(outline, "val") if outline is not None else "")
        numbering = self.xml("word/numbering.xml")
        if numbering is None:
            return
        abstracts = {}
        for node in numbering:
            if _name(node) == "abstractNum":
                levels = {}
                for level in node:
                    if _name(level) != "lvl":
                        continue
                    fmt, start = _child(level, "numFmt"), _child(level, "start")
                    levels[_attr(level, "ilvl")] = (_attr(fmt, "val") if fmt is not None else "decimal", _attr(start, "val", "1") if start is not None else "1")
                abstracts[_attr(node, "abstractNumId")] = levels
        for node in numbering:
            if _name(node) == "num":
                ident = _child(node, "abstractNumId")
                levels = dict(abstracts.get(_attr(ident, "val") if ident is not None else "", {}))
                for override in node:
                    if _name(override) != "lvlOverride":
                        continue
                    start = _child(override, "startOverride")
                    if start is not None:
                        depth = _attr(override, "ilvl")
                        levels[depth] = (levels.get(depth, ("decimal", "1"))[0], _attr(start, "val", "1"))
                self.numbering[_attr(node, "numId")] = levels

    def paragraph(self, node):
        value = self.inline(node).strip()
        if not value:
            return ""
        props = _child(node, "pPr")
        style = _child(props, "pStyle") if props is not None else None
        style_id = _attr(style, "val") if style is not None else ""
        style_name, style_outline = self.styles.get(style_id, (style_id, ""))
        outline = _child(props, "outlineLvl") if props is not None else None
        level = _attr(outline, "val") if outline is not None else style_outline
        heading = re.fullmatch(r"heading\s*([1-9])", style_name, re.I)
        if level.isdigit() and int(level) < 9:
            return "#" * min(int(level) + 1, 6) + " " + value
        if heading:
            return "#" * min(int(heading[1]), 6) + " " + value
        if style_name.lower() == "title":
            return "# " + value
        num = _child(props, "numPr") if props is not None else None
        num_id = _child(num, "numId") if num is not None else None
        depth_node = _child(num, "ilvl") if num is not None else None
        if num_id is not None and _attr(num_id, "val") != "0":
            ident = _attr(num_id, "val")
            depth = _attr(depth_node, "val", "0") if depth_node is not None else "0"
            depth = min(int(depth), 8) if depth.isdigit() else 0
            fmt, start = self.numbering.get(ident, {}).get(str(depth), ("decimal", "1"))
            key = (ident, depth)
            number = self.counters.get(key, int(start) if start.isdigit() else 1)
            self.counters[key] = number + 1
            for counter in list(self.counters):
                if counter[0] == ident and counter[1] > depth:
                    del self.counters[counter]
            return "  " * depth + ("- " if fmt == "bullet" else f"{number}. ") + value
        if "list bullet" in style_name.lower() or style_id.lower().startswith("listbullet"):
            return "- " + value
        if "list number" in style_name.lower() or style_id.lower().startswith("listnumber"):
            key = (style_id, 0)
            number = self.counters.get(key, 1)
            self.counters[key] = number + 1
            return f"{number}. " + value
        return value

    def blocks(self, parent):
        result = []
        for node in parent:
            name = _name(node)
            if name == "p":
                value = self.paragraph(node)
                if value:
                    result.append(value)
            elif name == "tbl":
                rows = []
                for row in node:
                    if _name(row) != "tr":
                        continue
                    cells = [" / ".join(self.blocks(cell)).replace("|", r"\|").replace("\n", " ") for cell in row if _name(cell) == "tc"]
                    if cells:
                        rows.append(cells)
                if rows:
                    columns = max(map(len, rows))
                    lines = ["| " + " | ".join(row + [""] * (columns - len(row))) + " |" for row in rows]
                    lines.insert(1, "| " + " | ".join(["---"] * columns) + " |")
                    result.append("\n".join(lines))
                    self.warn("Table text is preserved in reading order. Review merged cells, alignment and table headers.")
            elif name in {"sdt", "sdtContent", "customXml", "ins", "moveTo"}:
                result.extend(self.blocks(node))
            elif name in {"del", "moveFrom"}:
                self.warn("Tracked deletions are omitted and insertions included. Review unresolved tracked changes in the original file.")
            elif name == "altChunk":
                raise ValueError("This DOCX includes an embedded document that cannot be read safely. Save a standard DOCX copy in Word or LibreOffice.")
        return result

    def convert(self):
        try:
            self.setup()
            root = self.xml("word/document.xml")
            if root is None:
                raise ValueError("This is not a readable DOCX file: the main document is missing.")
            body = _child(root, "body")
            if body is None:
                raise ValueError("The DOCX has no document body.")
            parts = self.blocks(body)
            notes = {}
            for kind, filename, tag in (("fn", "footnotes", "footnote"), ("en", "endnotes", "endnote")):
                note_root = self.xml(f"word/{filename}.xml")
                if note_root is not None:
                    note_rels = self.relationships(f"word/_rels/{filename}.xml.rels")
                    for node in note_root:
                        ident = _attr(node, "id")
                        if _name(node) == tag and re.fullmatch(r"\d{1,10}", ident) and _attr(node, "type") not in {"separator", "continuationSeparator", "continuationNotice"}:
                            notes[(kind, ident)] = (node, note_rels)
            # Notes may themselves mention endnotes. The bounded document text
            # and deduplicated keys keep this loop finite.
            index = 0
            while index < len(self.used_notes):
                key = self.used_notes[index]
                index += 1
                if key not in notes:
                    self.warn("A referenced footnote/endnote is missing from this DOCX; check the original document.")
                    continue
                node, self.rels = notes[key]
                content = "\n\n".join(self.blocks(node))
                if content:
                    parts.append(f"[^{key[0]}{key[1]}]: " + content.replace("\n", "\n    "))
            self.warn("Word text and structure imported. Page layout, comments and revision history remain in the original file.")
            return "\n\n".join(parts), self.warnings
        finally:
            self.archive.close()


def _pdf(data):
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("This PDF is encrypted. Import an unlocked copy.")
        if len(reader.pages) > 1000:
            raise ValueError("PDF exceeds 1,000 pages. Import selected chapters.")
        pages, empty, count = [], [], 0
        for index, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            count += len(text)
            if count > MAX_TEXT:
                raise ValueError("PDF text exceeds 2 million characters. Import a smaller document.")
            if text.strip():
                pages.append(text.strip())
            else:
                empty.append(index)
        if not pages:
            raise ValueError("This PDF has no readable text. Run OCR on an image-only PDF before importing it.")
        warnings = ["PDF text imported as an editable draft. Review headings, reading order, tables and line breaks; images and scanned text were not read."]
        if empty:
            warnings.append("No readable text on PDF pages " + ", ".join(map(str, empty[:25])) + (f" and {len(empty) - 25} more" if len(empty) > 25 else "") + ".")
        return "\n\n".join(pages), warnings
    except (PdfReadError, OSError, EOFError, KeyError, TypeError) as exc:
        raise ValueError("This PDF is damaged or unreadable. Export a fresh copy and try again.") from exc


def extract_article(data: bytes, filename: str) -> tuple[str, list[str]]:
    """Import an article locally; no conversion service, shell or model is used."""
    if len(data) > MAX_BYTES:
        raise ValueError("Maximum upload size is 20 MB per file.")
    if not data:
        raise ValueError("This file is empty. Choose an article containing readable text.")
    extension = Path(filename).suffix.lower()
    warnings = []
    if extension in {".md", ".markdown"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = data.decode("cp1252", errors="strict")
            except UnicodeDecodeError as exc:
                raise ValueError("This Markdown file has an unsupported text encoding. Save it as UTF-8 before importing.") from exc
            warnings.append("Decoded Markdown as Windows-1252; check special characters.")
        # Trailing double spaces and indentation carry meaning in Markdown.
        # Source ingestion's clean() deliberately trims them, so do not use
        # that normalizer for an author's existing Markdown manuscript.
        if "\x00" in text:
            raise ValueError("This Markdown file contains binary data. Save it as UTF-8 text before importing.")
        if len(text) > MAX_TEXT:
            raise ValueError("Markdown text exceeds 2 million characters. Import a smaller document.")
        if not text.strip():
            raise ValueError("This file contains no readable article text.")
        return text, warnings
    elif extension == ".docx":
        try:
            text, warnings = _Docx(data).convert()
        except DefusedXmlException as exc:
            raise ValueError("This DOCX is damaged or unreadable. Save a fresh DOCX copy and try again.") from exc
        except ValueError:
            raise
        except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError, EOFError, RuntimeError, RecursionError) as exc:
            raise ValueError("This DOCX is damaged or unreadable. Save a fresh DOCX copy and try again.") from exc
    elif extension == ".doc":
        from .legacy_doc import extract_doc
        text, warnings = extract_doc(data)
    elif extension == ".pdf":
        text, warnings = _pdf(data)
    else:
        raise ValueError("Import an article as Word (.doc or .docx), Markdown (.md or .markdown), or PDF.")
    return clean(text), warnings
