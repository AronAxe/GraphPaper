"""Manuscript import uses real DOCX/PDF/OLE bytes, not extension-only fixtures."""
import io
import struct
import zipfile

import pytest
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from graphpaper.article_documents import extract_article
from graphpaper.legacy_doc import _extract_streams


def _docx_bytes():
    document = Document()
    document.add_heading("My existing article", 0)
    document.add_heading("Background", 1)
    paragraph = document.add_paragraph("Evidence from Smith (2020) and ")
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to("https://example.org/paper?a=1&b=2", RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "the original article"
    run.append(text)
    link.append(run)
    paragraph._p.append(link)
    paragraph.add_run(" [1].")
    note = OxmlElement("w:r")
    ref = OxmlElement("w:footnoteReference")
    ref.set(qn("w:id"), "1")
    note.append(ref)
    paragraph._p.append(note)
    document.add_paragraph("First point", style="List Bullet")
    document.add_paragraph("First numbered point", style="List Number")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Year"
    table.cell(0, 1).text = "Result"
    table.cell(1, 0).text = "2020"
    table.cell(1, 1).text = "Preserved"
    document.add_heading("References", 1)
    document.add_paragraph("1. Smith, A. (2020). The original article. doi:10.1234/example")
    raw = io.BytesIO()
    document.save(raw)
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw.getvalue())) as archive, zipfile.ZipFile(output, "w") as result:
        for item in archive.infolist():
            data = archive.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"</Types>", b'<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/></Types>')
            if item.filename == "word/_rels/document.xml.rels":
                data = data.replace(b"</Relationships>", b'<Relationship Id="rIdNotes" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/></Relationships>')
            result.writestr(item.filename, data)
        result.writestr("word/footnotes.xml", '''<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:footnote w:id="1"><w:p><w:r><w:footnoteRef/></w:r><w:r><w:t>Smith, A. (2020). An additional reference. https://doi.org/10.5678/note</w:t></w:r></w:p></w:footnote></w:footnotes>''')
    return output.getvalue()


def _minimal_docx(body, extra=None):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>' + body + '</w:body></w:document>')
        for filename, contents in (extra or {}).items():
            archive.writestr(filename, contents)
    return output.getvalue()


def _pdf_bytes(pages):
    output = io.BytesIO()
    canvas = Canvas(output)
    for text in pages:
        if text:
            canvas.drawString(40, 750, text)
        canvas.showPage()
    canvas.save()
    return output.getvalue()


def _doc_streams(parts, *, footnote_units=0, encrypted=False, selected_table=1):
    """Build the documented Word FIB/CLX, including mixed compressed pieces."""
    word = bytearray(4096)
    struct.pack_into("<HH", word, 0, 0xA5EC, 0x00C1)
    struct.pack_into("<H", word, 10, 0x1000 | (0x0200 if selected_table else 0) | (0x0100 if encrypted else 0))
    struct.pack_into("<H", word, 32, 14)  # FibRgW: 14 words
    struct.pack_into("<H", word, 62, 22)  # FibRgLw97: 22 longs
    struct.pack_into("<I", word, 64, len(word))
    struct.pack_into("<H", word, 152, 93)  # FibRgFcLcb97
    cps, descriptors = [0], []
    for index, (text, compressed) in enumerate(parts):
        data = text.encode("cp1252" if compressed else "utf-16-le")
        units = len(text.encode("utf-16-le")) // 2
        position = 1024 + index * 512
        word[position:position + len(data)] = data
        offset = 0x40000000 | position * 2 if compressed else position
        descriptors.append(struct.pack("<HIH", 0, offset, 0))
        cps.append(cps[-1] + units)
    struct.pack_into("<II", word, 76, cps[-1] - footnote_units, footnote_units)
    plc = struct.pack("<" + "I" * len(cps), *cps) + b"".join(descriptors)
    clx = b"\x02" + struct.pack("<I", len(plc)) + plc
    struct.pack_into("<II", word, 418, 0, len(clx))
    table = clx.ljust(4096, b"\x00")
    return bytes(word), table


def _ole_doc(word, table, table_name="1Table"):
    """A genuine CFB v3 container with regular WordDocument/Table streams."""
    free, end, fat_sector = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD
    header = bytearray(512)
    header[:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    struct.pack_into("<HHHHH", header, 24, 0x003E, 3, 0xFFFE, 9, 6)
    struct.pack_into("<IIIIIIIII", header, 40, 0, 1, 1, 0, 4096, end, 0, end, 0)
    struct.pack_into("<109I", header, 76, 0, *([free] * 108))
    fat = [free] * 128
    fat[0], fat[1] = fat_sector, end
    for first in (2, 10):
        for sector in range(first, first + 8):
            fat[sector] = sector + 1 if sector < first + 7 else end

    def entry(name, typ, start, size, left=free, right=free, child=free):
        data = bytearray(128)
        encoded = (name + "\x00").encode("utf-16-le")
        data[:len(encoded)] = encoded
        struct.pack_into("<HBBIII", data, 64, len(encoded), typ, 1, left, right, child)
        struct.pack_into("<IQ", data, 116, start, size)
        return data

    directory = (entry("Root Entry", 5, end, 0, child=1)
                 + entry("WordDocument", 2, 2, 4096, left=2)
                 + entry(table_name, 2, 10, 4096)
                 + bytes(128))
    return bytes(header) + struct.pack("<128I", *fat) + bytes(directory) + word + table


def test_markdown_preserves_prose_citations_and_formatting():
    original = "# My article\n\nClaim (Smith, 2020) [1].\n\n## References\n\n[1] Smith. A study. https://doi.org/10.1000/test"
    text, warnings = extract_article(original.encode(), "ARTICLE.MD")
    assert text == original
    assert warnings == []


def test_markdown_preserves_hard_breaks_and_indented_code():
    original = "A line with a hard break.  \nAnother line.\n\n    code()\n\n"
    assert extract_article(original.encode(), "article.md")[0] == original


def test_docx_preserves_heading_lists_table_links_and_footnote_citations():
    text, warnings = extract_article(_docx_bytes(), "article.docx")
    assert text.startswith("# My existing article\n\n# Background")
    assert "Evidence from Smith (2020)" in text
    assert "[the original article](https://example.org/paper?a=1&b=2) [1].[^fn1]" in text
    assert "- First point" in text
    assert "1. First numbered point" in text
    assert "| Year | Result |\n| --- | --- |\n| 2020 | Preserved |" in text
    assert "# References" in text
    assert "[^fn1]: Smith, A. (2020). An additional reference. https://doi.org/10.5678/note" in text
    assert warnings


def test_docx_shows_final_tracked_text_and_does_not_open_nonweb_links():
    data = _minimal_docx('<w:p><w:r><w:t>Keep </w:t></w:r><w:del><w:r><w:delText>deleted</w:delText></w:r></w:del><w:ins><w:r><w:t>inserted</w:t></w:r></w:ins><w:hyperlink r:id="bad"><w:r><w:t>visible link</w:t></w:r></w:hyperlink></w:p>', {
        "word/_rels/document.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="bad" Target="javascript:alert(1)" TargetMode="External" Type="hyperlink"/></Relationships>'
    })
    text, warnings = extract_article(data, "article.docx")
    assert "Keep insertedvisible link" in text
    assert "deleted" not in text and "javascript" not in text
    assert any("Tracked" in warning for warning in warnings)
    assert any("non-web" in warning for warning in warnings)


def test_docx_rejects_embedded_document_instead_of_dropping_prose():
    with pytest.raises(ValueError, match="embedded document"):
        extract_article(_minimal_docx('<w:p><w:r><w:t>Opening</w:t></w:r></w:p><w:altChunk r:id="other"/>'), "article.docx")


def test_docx_external_xml_entities_are_rejected():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        archive.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY x SYSTEM "file:///etc/passwd">]><document><body>&x;</body></document>')
    with pytest.raises(ValueError, match="damaged or unreadable"):
        extract_article(raw.getvalue(), "article.docx")


def test_pdf_becomes_editable_text_without_synthetic_page_labels():
    text, warnings = extract_article(_pdf_bytes(["My claim (Smith, 2020).", "References: Smith. A useful article."]), "article.pdf")
    assert "My claim (Smith, 2020)." in text
    assert "References: Smith. A useful article." in text
    assert "[Page" not in text
    assert any("reading order" in warning for warning in warnings)


def test_pdf_missing_page_text_is_reported_without_claiming_ocr():
    text, warnings = extract_article(_pdf_bytes(["Readable page.", ""]), "article.pdf")
    assert text == "Readable page."
    assert any("pages 2" in warning for warning in warnings)
    with pytest.raises(ValueError, match="OCR"):
        extract_article(_pdf_bytes([""]), "scanned.pdf")


def test_encrypted_pdf_rejected_even_with_empty_password():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("")
    output = io.BytesIO()
    writer.write(output)
    with pytest.raises(ValueError, match="encrypted"):
        extract_article(output.getvalue(), "locked.pdf")


def test_real_ole_doc_reads_compressed_and_unicode_pieces():
    streams = _doc_streams([("Article\rSmith’s prior work (2020).\r", True), ("References\rMüller. Δοκιμή. 😀\r", False)])
    text, warnings = extract_article(_ole_doc(*streams), "article.doc")
    assert text == "Article\n\nSmith’s prior work (2020).\n\nReferences\n\nMüller. Δοκιμή. 😀"
    assert any("Legacy DOC" in warning for warning in warnings)


def test_doc_uses_selected_zero_table_and_keeps_footnotes():
    main, footnotes = "Body 😀 with note\x02.\r", "\x02Smith (2020). https://doi.org/10.1234/note\r"
    streams = _doc_streams([(main + footnotes, False)], footnote_units=len(footnotes.encode("utf-16-le")) // 2, selected_table=0)
    text, warnings = extract_article(_ole_doc(*streams, table_name="0Table"), "article.doc")
    assert text.startswith("Body 😀 with note[Note].")
    assert "## Footnotes\n\n[Note]Smith (2020). https://doi.org/10.1234/note" in text
    assert any("note numbering" in warning for warning in warnings)


def test_doc_field_code_is_not_manuscript_and_hyperlink_remains():
    streams = _doc_streams([('See \x13HYPERLINK "https://example.org/study"\x14the study\x15.\r\x13ADDIN ZOTERO_ITEM SECRET_METADATA\x14(Smith, 2020)\x15\r', True)])
    text, _ = extract_article(_ole_doc(*streams), "article.doc")
    assert "[the study](https://example.org/study)" in text
    assert "(Smith, 2020)" in text
    assert "SECRET_METADATA" not in text and "HYPERLINK" not in text


def test_encrypted_and_fake_doc_rejected():
    streams = _doc_streams([("An article.\r", True)], encrypted=True)
    with pytest.raises(ValueError, match="encrypted"):
        extract_article(_ole_doc(*streams), "article.doc")
    with pytest.raises(ValueError, match="not a Word"):
        extract_article(b"Ordinary text renamed to doc", "fake.doc")


@pytest.mark.parametrize("kind", ["piece_length", "piece_offset", "text_count", "clx_offset", "old_version"])
def test_doc_invalid_offsets_and_limits_fail_without_partial_import(kind):
    word, table = _doc_streams([("An article.\r", True)])
    word, table = bytearray(word), bytearray(table)
    if kind == "piece_length":
        struct.pack_into("<I", table, 1, 17)
    elif kind == "piece_offset":
        struct.pack_into("<I", table, 15, 0x40000000 | 9000)
    elif kind == "text_count":
        struct.pack_into("<I", word, 76, 2_000_001)
    elif kind == "clx_offset":
        struct.pack_into("<I", word, 418, len(table))
    elif kind == "old_version":
        struct.pack_into("<H", word, 2, 0x0065)
    with pytest.raises(ValueError):
        _extract_streams(bytes(word), bytes(table))


@pytest.mark.parametrize("filename,data", [("broken.docx", b"not a zip"), ("broken.pdf", b"not a pdf"), ("empty.md", b""), ("article.exe", b"a document")])
def test_invalid_files_give_clear_value_errors(filename, data):
    with pytest.raises(ValueError):
        extract_article(data, filename)
