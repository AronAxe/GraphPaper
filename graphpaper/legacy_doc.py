"""Read text from Word 97–2007 binary DOC files without launching Office.

The FIB, CLX and piece-table interpretation follows Microsoft's MS-DOC
sections 2.4.1, 2.5.2–2.5.6 and 2.9.73. OLE containers are read by olefile.
Only text is imported: layout, macros, pictures and embedded objects are not
executed or interpreted.
"""
from __future__ import annotations

import io
import re
import struct
from urllib.parse import quote, urlsplit

from .ingest import MAX_BYTES, MAX_TEXT


_COMPRESSED = dict(zip(
    (0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x8C,
     0x91, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0x9B,
     0x9C, 0x9F),
    (0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021, 0x02C6, 0x2030,
     0x0160, 0x2039, 0x0152, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022,
     0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0x0178),
))


def _u16(data, offset):
    if offset < 0 or offset + 2 > len(data):
        raise ValueError("The DOC file has an incomplete document header.")
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data, offset):
    if offset < 0 or offset + 4 > len(data):
        raise ValueError("The DOC file contains an incomplete text table.")
    return struct.unpack_from("<I", data, offset)[0]


def _stream(ole, name):
    if not ole.exists(name):
        raise ValueError("The DOC file is missing its " + name + " stream.")
    size = ole.get_size(name)
    if size > MAX_BYTES:
        raise ValueError("A DOC document stream exceeds the 20 MB import limit.")
    raw = ole.openstream(name).read(MAX_BYTES + 1)
    if len(raw) != size:
        raise ValueError("The DOC file contains a truncated document stream.")
    return raw


def _field_text(raw):
    """Keep displayed field results and hyperlink destinations, never field code."""
    out, stack = [], []

    def append(value):
        if stack:
            stack[-1]["result" if stack[-1]["visible"] else "instruction"].append(value)
        else:
            out.append(value)

    for char in raw:
        if char == "\x13":
            if len(stack) >= 32:
                raise ValueError("The DOC file contains excessively nested fields.")
            stack.append({"instruction": [], "result": [], "visible": False})
        elif char == "\x14" and stack:
            stack[-1]["visible"] = True
        elif char == "\x15" and stack:
            field = stack.pop()
            result = "".join(field["result"])
            instruction = "".join(field["instruction"]).strip()
            match = re.match(r'HYPERLINK\s+(?:"([^"]+)"|(\S+))', instruction, re.I)
            if match:
                url = match[1] or match[2]
                try:
                    address = urlsplit(url)
                    public_link = address.scheme.lower() in {"http", "https"} and bool(address.hostname) and not address.username and not address.password
                except ValueError:
                    public_link = False
                if public_link and not any(ord(c) < 32 for c in url):
                    target = quote(url, safe=":/?&=#%+;,@!$'*-._~")
                    label = (result or url).replace("[", r"\[").replace("]", r"\]")
                    result = f"[{label}]({target})"
            append(result)
        else:
            append(char)
    if stack:
        raise ValueError("The DOC file contains an incomplete field. Save it as DOCX and import that copy.")
    return "".join(out)


def _visible(raw):
    text = _field_text(raw)
    text = text.replace("\r", "\n\n").replace("\x0b", "\n").replace("\x0c", "\n\n")
    text = text.replace("\x07", " | ").replace("\x02", "[Note]")
    text = text.replace("\x1e", "\u2011").replace("\x1f", "\u00ad")
    text = re.sub(r"[\x00-\x08\x0e-\x1d]", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _extract_streams(word, table):
    """Return visible main text and note/textbox subdocuments from a valid FIB."""
    if _u16(word, 0) != 0xA5EC:
        raise ValueError("This OLE file is not a Word binary document.")
    if _u16(word, 2) not in {0x00C1, 0x00D9, 0x0101, 0x010C, 0x0112}:
        raise ValueError("This older DOC format is unsupported. Save a DOCX copy in Word or LibreOffice.")
    if _u16(word, 10) & 0x0100:
        raise ValueError("This DOC is encrypted. Import an unlocked copy.")
    csw = _u16(word, 32)
    if csw < 14 or csw > 64:
        raise ValueError("The DOC file has an invalid document header.")
    lw_count_at = 34 + 2 * csw
    cslw = _u16(word, lw_count_at)
    if cslw < 22 or cslw > 128:
        raise ValueError("The DOC file has an invalid text-length table.")
    lw = lw_count_at + 2
    meaningful = _u32(word, lw)
    if meaningful > len(word) or meaningful < lw + 4 * cslw:
        raise ValueError("The DOC file contains a truncated WordDocument stream.")
    word = word[:meaningful]
    # Counts are UTF-16 code units, not Python code points. Preserve those
    # offsets until after splitting the subdocuments (including emoji).
    counts = [_u32(word, lw + 4 * index) for index in (3, 4, 5, 7, 8, 9, 10)]
    if any(n > MAX_TEXT for n in counts) or sum(counts) > MAX_TEXT:
        raise ValueError("DOC text exceeds 2 million characters. Import a smaller document.")
    pair_count_at = lw + cslw * 4
    pair_count = _u16(word, pair_count_at)
    if pair_count < 34 or pair_count > 4096 or pair_count_at + 2 + 8 * pair_count > len(word):
        raise ValueError("The DOC file has an invalid piece-table index.")
    clx_pair = pair_count_at + 2 + 33 * 8
    fc, size = _u32(word, clx_pair), _u32(word, clx_pair + 4)
    if size < 5 or size > MAX_BYTES or fc + size > len(table):
        raise ValueError("The DOC file contains a missing or truncated piece table.")
    clx = table[fc:fc + size]
    cursor = 0
    while cursor < len(clx) and clx[cursor] == 1:
        length = _u16(clx, cursor + 1)
        if cursor + 3 + length > len(clx):
            raise ValueError("The DOC file contains a malformed formatting table.")
        cursor += 3 + length
    if cursor + 5 > len(clx) or clx[cursor] != 2:
        raise ValueError("The DOC file contains no usable text piece table.")
    size = _u32(clx, cursor + 1)
    if size < 4 or (size - 4) % 12 or cursor + 5 + size > len(clx):
        raise ValueError("The DOC file contains an invalid text piece table.")
    plc = clx[cursor + 5:cursor + 5 + size]
    pieces = (size - 4) // 12
    if pieces > 100_000:
        raise ValueError("The DOC file contains too many text fragments.")
    cps = [_u32(plc, 4 * i) for i in range(pieces + 1)]
    if cps[0] != 0 or cps[-1] > MAX_TEXT + 1 or any(b < a for a, b in zip(cps, cps[1:])):
        raise ValueError("The DOC file contains invalid character offsets.")
    if cps[-1] < sum(counts):
        raise ValueError("The DOC file's text is incomplete.")
    text_parts = []
    descriptors = 4 * (pieces + 1)
    for i in range(pieces):
        count = cps[i + 1] - cps[i]
        encoded_offset = _u32(plc, descriptors + i * 8 + 2)
        compressed = bool(encoded_offset & 0x40000000)
        offset = encoded_offset & 0x3FFFFFFF
        if compressed:
            if offset % 2:
                raise ValueError("The DOC file contains an invalid compressed-text offset.")
            offset //= 2
        length = count if compressed else count * 2
        if offset + length > len(word):
            raise ValueError("The DOC file contains truncated text.")
        raw = word[offset:offset + length]
        if compressed:
            raw = raw.decode("latin1").translate(_COMPRESSED).encode("utf-16-le")
        text_parts.append(raw)
    text = b"".join(text_parts)
    sections, start = [], 0
    # Headers/comments are not part of the authored manuscript. Textboxes
    # can contain manuscript text, so retain them separately and visibly.
    labels = ("", "Footnotes", None, None, "Endnotes", "Text boxes", None)
    for count, label in zip(counts, labels):
        raw = text[start * 2:(start + count) * 2]
        start += count
        if label is None or not count:
            continue
        try:
            rendered = _visible(raw.decode("utf-16-le"))
        except UnicodeDecodeError as exc:
            raise ValueError("The DOC file contains invalid Unicode text. Save a DOCX copy before importing.") from exc
        if rendered:
            sections.append((f"## {label}\n\n" if label else "") + rendered)
    warnings = ["Legacy DOC text imported. Headings, tables, figures, comments and tracked changes need review; save as DOCX for better structure."]
    if counts[1] or counts[4]:
        warnings.append("DOC footnote/endnote text is included in separate sections. Original note numbering and [Note] positions need review.")
    if counts[5]:
        warnings.append("Text-box contents are appended in a separate section; check their reading order.")
    return "\n\n".join(sections), warnings


def extract_doc(data: bytes) -> tuple[str, list[str]]:
    import olefile

    if len(data) > MAX_BYTES:
        raise ValueError("Maximum upload size is 20 MB per file.")
    if not data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        raise ValueError("This .doc is not a Word 97–2007 binary document. Save it as DOCX and import that copy.")
    try:
        with olefile.OleFileIO(io.BytesIO(data), raise_defects=olefile.DEFECT_INCORRECT) as ole:
            word = _stream(ole, "WordDocument")
            if _u16(word, 10) & 0x0100:
                raise ValueError("This DOC is encrypted. Import an unlocked copy.")
            table_name = "1Table" if _u16(word, 10) & 0x0200 else "0Table"
            return _extract_streams(word, _stream(ole, table_name))
    except ValueError:
        raise
    except (OSError, EOFError, struct.error, IndexError, TypeError) as exc:
        raise ValueError("This DOC file is damaged or unsupported. Save a DOCX copy before importing.") from exc
