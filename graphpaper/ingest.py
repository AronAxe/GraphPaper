from __future__ import annotations

import hashlib
import http.client
import io
import ipaddress
import re
import socket
import ssl
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

MAX_BYTES = 20 * 1024 * 1024
MAX_TEXT = 2_000_000


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def clean(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    if len(text) > MAX_TEXT:
        raise ValueError("Extracted text exceeds 2 million characters. Split this source into smaller files.")
    if not text.strip():
        raise ValueError("No readable text found. Scanned PDFs need OCR before import; GraphPaper does not silently guess their contents.")
    return text.strip()


def html_article(raw: str) -> tuple[str, str, str]:
    """Keep prose blocks distinct and identify a description published with the page."""
    soup = BeautifulSoup(raw, "html.parser")
    main = soup.find("article") or soup.find("main") or soup.body or soup
    heading = main.find("h1") or soup.title
    title = heading.get_text(" ", strip=True) if heading else "Web source"
    deck = main.select_one('[itemprop="description"]:not(meta), p.standfirst, p.deck, p.dek, p.article-subtitle, p.post-subtitle')
    if deck is None:
        # Many articles put the standfirst immediately after the title without a class.
        header_lead = main.select_one("header > h1 + p")
        if header_lead:
            lead = header_lead.get_text(strip=False).strip()
            byline = re.match(r"^(?:by|written by|door|geschreven door)\s", lead, re.I)
            if (not byline and not header_lead.select_one('time, [rel~="author"]')
                    and len(lead.split()) >= 8 and re.search(r'[.!?…][”’"\)]?$', lead)):
                deck = header_lead

    description = re.sub(r"\s+", " ", deck.get_text()).strip() if deck else ""
    if not 30 <= len(description) <= 1000:
        description = ""
        for attrs in ({"itemprop": "description"}, {"property": "og:description"}, {"name": "description"}):
            meta = soup.find("meta", attrs=attrs)
            candidate = re.sub(r"\s+", " ", meta.get("content", "")).strip() if meta else ""
            if 30 <= len(candidate) <= 1000:
                description = candidate
                break

    for tag in main.select(
        'script, style, noscript, nav, [role="navigation"], footer, svg, form, iframe, '
        'figure, [aria-label="Table of contents" i], [aria-label="In this article" i], '
        '#toc, .toc, .table-of-contents, .article-toc, .post-toc, [data-toc], [hidden], [aria-hidden="true"]'
    ):
        if tag.parent is not None:
            tag.decompose()
    # A contents sidebar can be ordinary prose and a list of fragment links.
    # Remove just that navigation, so other paragraphs inside the same aside survive.
    for contents in main.find_all(["ol", "ul"]):
        label = contents.find_previous_sibling()
        if not label or not re.fullmatch(r"(?:in this article|on this page|(?:table of )?contents|inhoudsopgave)\s*:?",
                                         label.get_text(" ", strip=True), re.I):
            continue
        links = contents.find_all("a", href=True)
        if links and all(link["href"].startswith("#") for link in links):
            label.decompose()
            contents.decompose()
    # Keep headings and actual list items in the full stored article. Inline
    # emphasis/citations are not new paragraphs and must not tear a sentence apart.
    for tag in main.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre", "div", "section", "header"]):
        tag.insert_before("\n\n")
        tag.append("\n\n")
    for tag in main.find_all("br"):
        tag.replace_with("\n")
    paragraphs = [re.sub(r"\s+", " ", part).strip() for part in re.split(r"\n\s*\n", main.get_text())]
    return title, clean("\n\n".join(part for part in paragraphs if part)), description


def html_text(raw: str) -> tuple[str, str]:
    title, text, _ = html_article(raw)
    return title, text


def extract(data: bytes, filename: str) -> tuple[str, list[str]]:
    if len(data) > MAX_BYTES:
        raise ValueError("Maximum upload size is 20 MB per file.")
    ext = Path(filename).suffix.lower()
    warnings = []
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("This PDF is encrypted. Import an unlocked copy.")
        if len(reader.pages) > 1000:
            raise ValueError("PDF exceeds 1,000 pages. Import selected chapters.")
        pages, empty = [], []
        count = 0
        for i, page in enumerate(reader.pages, 1):
            t = page.extract_text() or ""
            count += len(t)
            if count > MAX_TEXT:
                raise ValueError("PDF contains too much text for a single source. Split it into chapters.")
            if not t.strip():
                empty.append(i)
            pages.append(f"[Page {i}]\n{t}")
        if len(empty) == len(pages):
            raise ValueError("This is an image-only PDF. Run OCR before importing it.")
        if empty:
            warnings.append(f"No text on pages {', '.join(map(str, empty[:25]))}. Image content was not read.")
        warnings.append("PDF text extracted; figures, scanned text and complex table layouts require manual review.")
        text = "\n\n".join(pages)
    elif ext == ".docx":
        from docx import Document
        from docx.table import Table
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 80 * 1024 * 1024:
                raise ValueError("Expanded DOCX is too large.")
        doc = Document(io.BytesIO(data))
        chunks = []
        for item in doc.iter_inner_content():
            if isinstance(item, Table):
                chunks.append("\n".join(" | ".join(c.text for c in r.cells) for r in item.rows))
            else:
                chunks.append(item.text)
        text = "\n\n".join(chunks)
        warnings.append("Paragraphs and tables imported; images, comments and tracked-change history are not included.")
    elif ext in {".html", ".htm"}:
        _, text = html_text(data.decode("utf-8-sig", errors="replace"))
    elif ext in {".txt", ".md", ".markdown", ".csv"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252")
            warnings.append("Decoded as Windows-1252. Check special characters in the source viewer.")
    else:
        raise ValueError("Supported sources: PDF, DOCX, TXT, Markdown, CSV and HTML. Use Import graph for JSON.")
    return clean(text), warnings


def chunks(text: str, size: int = 14000, overlap: int = 500):
    """Character offsets retained; cover every character, never silently truncate."""
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = text.rfind("\n\n", start + size // 2, end)
            if boundary > start:
                end = boundary + 2
        yield start, end, text[start:end]
        if end == len(text):
            break
        start = max(start + 1, end - overlap)


def resolve_public(url: str):
    p = urlsplit(url)
    if p.scheme not in {"http", "https"} or not p.hostname or p.username or p.password:
        raise ValueError("Use a public HTTP or HTTPS URL, without credentials.")
    host = p.hostname.encode("idna").decode("ascii")
    port = p.port or (443 if p.scheme == "https" else 80)
    if port not in {80, 443}:
        raise ValueError("Source URLs must use standard HTTP/HTTPS ports.")
    addresses = sorted({i[4][0] for i in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("Private, loopback, link-local and reserved network addresses cannot be imported.")
    return p, host, port, addresses[0]


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, port):
        super().__init__(host, port, timeout=25, context=ssl.create_default_context())
        self.ip = ip

    def connect(self):
        self.sock = socket.create_connection((self.ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


@dataclass(frozen=True)
class WebDocument:
    title: str
    text: str
    url: str
    warnings: list[str]
    description: str = ""


def fetch_web_document(url: str) -> WebDocument:
    """DNS pinned after validation; redirects revalidated; no cookies, JS, or proxy."""
    for _ in range(5):
        p, host, port, ip = resolve_public(url)
        conn = PinnedHTTPS(host, ip, port) if p.scheme == "https" else http.client.HTTPConnection(ip, port, timeout=25)
        try:
            path = p.path or "/"
            if p.query:
                path += "?" + p.query
            conn.request("GET", path, headers={"Host": host, "User-Agent": "GraphPaper/0.1 source-reader", "Accept-Encoding": "identity"})
            res = conn.getresponse()
            if res.status in {301, 302, 303, 307, 308}:
                target = res.getheader("Location")
                if not target:
                    raise ValueError("Redirect has no destination.")
                url = urljoin(url, target)
                continue
            if res.status != 200:
                raise ValueError(f"Source returned HTTP {res.status}. Paste the text or upload a saved copy instead.")
            if res.getheader("Content-Encoding", "identity") not in {"", "identity"}:
                raise ValueError("Source sent compressed content despite requesting uncompressed data. Upload a saved copy.")
            content_type = res.getheader("Content-Type", "").split(";")[0].lower()
            data = res.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("Web source exceeds 20 MB.")
            if content_type == "application/pdf" or data.startswith(b"%PDF"):
                text, warnings = extract(data, "source.pdf")
                return WebDocument(Path(p.path).name or "Web PDF", text, url, warnings)
            if content_type not in {"text/html", "application/xhtml+xml", "text/plain", "text/markdown", ""}:
                raise ValueError("URL did not return an article or PDF.")
            raw = data.decode("utf-8-sig", errors="replace")
            if content_type in {"text/plain", "text/markdown"}:
                return WebDocument(Path(p.path).name or host, clean(raw), url, [])
            title, text, description = html_article(raw)
            return WebDocument(title, text, url, ["Web text only. Check the imported text for paywalls, missing sections or navigation."], description)
        finally:
            conn.close()
    raise ValueError("Too many source redirects.")


def fetch_url(url: str) -> tuple[str, str, str, list[str]]:
    document = fetch_web_document(url)
    return document.title, document.text, document.url, document.warnings
