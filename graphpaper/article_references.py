"""Detect manuscript citations and resolve them without changing a project.

Every mention is an exact span in the supplied text.  A search result is a
candidate, never evidence that a cited claim is supported by that paper.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher
from urllib.parse import quote, unquote, urlsplit
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException

from .article_models import ArticleMention, ArticleReference
from .science_models import ResearchPlan, ResearchRecord
from .scholarly import (
    NAMES, ScholarlyClient, doi, merge_records, numeric_id, parse_arxiv,
    parse_crossref, parse_openalex, parse_pubmed, safe_url, stamp,
)

_YEAR = r"(?:1[4-9]\d{2}|20\d{2}|21\d{2}|2200)"
_NAME = r"[A-ZÀ-ÖØ-Þ][\w’'\-]*"
_NAMES = rf"{_NAME}(?:\s+(?:et\s+al\.?|(?:and|&)\s+{_NAME}))?"
_DOI = re.compile(r"\b10\.\d{4,9}/[^\s<>\"`]+", re.I)
_URL = re.compile(r"https?://[^\s<>\"`]+", re.I)
_NUMBER = re.compile(r"^\s*(?:\[(\d{1,4})\]|(\d{1,4})[.)])\s+")
_HEADING = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\d+[.)]?\s+)?(?:\*\*)?(?:references|bibliography|works cited|literature cited|reference list|bronnen|literatuur)(?:\*\*)?\s*:?[\s#]*$", re.I)
_DEF = re.compile(r"^ {0,3}\[([^\]\n]{1,200})\]:[ \t]*(.*)$", re.M)


def _norm(value: str) -> str:
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", value).casefold()))


def _trim_address(value: str) -> str:
    value = value.strip().rstrip(".,;:*_")
    for left, right in (("(", ")"), ("[", "]"), ("{", "}")):
        while value.endswith(right) and value.count(right) > value.count(left):
            value = value[:-1]
    return value.rstrip(".,;:")


def _mask_code(text: str) -> str:
    """Keep offsets and line breaks while removing fenced/inline code."""
    chars = list(text)
    position = 0
    fence = None
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        opening = marker is not None and fence is None
        closing = bool(fence and marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not line[marker.end():].strip())
        if opening:
            fence = (marker[1][0], len(marker[1]))
        if fence:
            for i in range(position, position + len(line)):
                if chars[i] not in "\r\n":
                    chars[i] = " "
        if closing:
            fence = None
        position += len(line)
    masked = "".join(chars)
    runs = list(re.finditer(r"(?<!`)`+(?!`)", masked))
    used_until = -1
    for i, match in enumerate(runs):
        if match.start() < used_until:
            continue
        close = next((other for other in runs[i + 1:] if len(other[0]) == len(match[0])), None)
        if close:
            used_until = close.end()
            for j in range(match.start(), close.end()):
                if chars[j] not in "\r\n":
                    chars[j] = " "
    return "".join(chars)


def _identifiers(raw: str) -> dict:
    fields = {}
    found = _DOI.search(raw)
    if found:
        value = doi(_trim_address(found[0]))
        if value and len(value) <= 300:
            fields["doi"] = value
    found = re.search(r"\bPMID\s*[:=]?\s*(\d{1,20})\b", raw, re.I)
    if found:
        fields["pmid"] = found[1]
    found = re.search(r"\bPMC\d{1,20}\b", raw, re.I)
    if found:
        fields["pmcid"] = found[0].upper()
    found = re.search(r"\barxiv\s*:\s*((?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?)", raw, re.I)
    if found and numeric_id(found[1], "arxiv"):
        fields["arxiv_id"] = found[1]
    for match in _URL.finditer(raw):
        address = safe_url(_trim_address(match[0]))
        if not address:
            continue
        fields.setdefault("url", address)
        parts = urlsplit(address)
        host = (parts.hostname or "").lower()
        if host in {"doi.org", "dx.doi.org"}:
            value = doi(unquote(parts.path.lstrip("/")))
            if value and len(value) <= 300:
                fields["doi"] = value
        elif host in {"pubmed.ncbi.nlm.nih.gov", "www.ncbi.nlm.nih.gov"}:
            value = numeric_id(address, "pmid")
            if value:
                fields["pmid"] = value
        if host in {"pmc.ncbi.nlm.nih.gov", "www.ncbi.nlm.nih.gov"}:
            value = numeric_id(address, "pmcid")
            if value:
                fields["pmcid"] = value
        if host in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
            value = re.sub(r"^/(?:abs|pdf)/", "", parts.path).removesuffix(".pdf")
            if numeric_id(value, "arxiv"):
                fields["arxiv_id"] = value
    return fields


def _authors(prefix: str) -> list[str]:
    prefix = re.sub(r"\bet\s+al\.?", "", prefix, flags=re.I).strip(" .,;:&")
    # APA family names precede initials; initials themselves must not become authors.
    names = re.findall(r"([\w’'\-]+(?:\s+(?:van|von|de|der|den|del|la|le|du|di|da|ten|ter))?\s*[\w’'\-]*),\s*(?:[A-Z]\.\s*)+", prefix)
    if names:
        return list(dict.fromkeys(n.strip() for n in names))[:100]
    out = []
    for name in re.split(r"\s+(?:and|&)\s+|\s*[,;&]\s*", prefix):
        name = name.strip(" .")
        if not name or re.fullmatch(r"(?:[A-Z]\.?\s*){1,4}", name):
            continue
        words = name.split()
        if len(words) > 1 and re.fullmatch(r"[A-Z]{1,4}\.?", words[-1]):
            name = " ".join(words[:-1])
        if len(name) <= 200:
            out.append(name)
    return list(dict.fromkeys(out))[:100]


def _fields(raw: str) -> dict:
    fields = _identifiers(raw)
    value = _NUMBER.sub("", " ".join(raw.split()))
    value = re.sub(r"^\[[^]]+\]:\s*", "", value).lstrip("*- ")
    years = list(re.finditer(rf"(?<![\w/\.])({_YEAR})([a-z]?)(?!\d)", value))
    year = years[0] if years else None
    if year:
        fields["year"] = int(year[1])
    apa = re.match(rf"^(.{{2,400}}?)\s*\(\s*({_YEAR})[a-z]?\s*\)\s*[.:]?\s*(.*)$", value)
    title = ""
    if apa:
        fields["authors"] = _authors(apa[1])
        title = apa[3]
    elif year and year.start() < 250:
        prefix = value[:year.start()].strip(" .,(;")
        if ". " not in prefix and not _URL.search(prefix):
            fields["authors"] = _authors(prefix)
            title = value[year.end():].lstrip(" .):;")
    if not title:
        # Vancouver and numbered journal references: surname/initials. Title. Journal.
        van = re.match(r"^([^\.]{2,250})\.\s+(.+)", value)
        if van and re.search(r"\b[A-Z][A-Z]?\b|\bet al\b", van[1]):
            fields["authors"] = _authors(van[1])
            title = van[2]
    if title:
        title = re.split(r"\s+https?://|\s+doi\s*:|\s+PMID\s*:", title, maxsplit=1, flags=re.I)[0]
        quoted = re.match(r'["“](.+?)["”]', title)
        if quoted:
            title = quoted[1]
        else:
            title = re.split(r"\.\s+(?=[A-ZÀ-ÖØ-Þ*])", title, maxsplit=1)[0]
        title = title.strip(" .,*_\"“”")
        if len(title) >= 8 and not _URL.match(title):
            fields["title"] = title[:2000]
    return fields


def _bibliographic(value: str) -> bool:
    if _identifiers(value):
        return True
    return bool(re.search(rf"^.{2,200}\(\s*{_YEAR}[a-z]?\s*\)", value) or
                (re.search(rf"\b{_YEAR}\b", value) and re.match(rf"^{_NAME}[,\s]+[A-Z].*\.\s+\S", value)))


def _note_sources(body: str) -> list[tuple[int, int, dict, str]]:
    """Keep separately identified works in a multi-source footnote separate."""
    patterns = (_URL, _DOI, re.compile(r"\bPMID\s*[:=]?\s*\d{1,20}\b", re.I),
                re.compile(r"\bPMC\d{1,20}\b", re.I),
                re.compile(r"\barxiv\s*:\s*(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", re.I))
    matches = sorted((match for pattern in patterns for match in pattern.finditer(body)),
                     key=lambda m: (m.start(), -m.end()))
    tokens = []
    for match in matches:
        value = _trim_address(match[0])
        start, end = match.start(), match.start() + len(value)
        if any(a <= start and end <= b for a, b, _, _ in tokens):
            continue
        fields = _identifiers(value)
        identity = next((name + ":" + fields[name] for name in ("doi", "pmid", "pmcid", "arxiv_id", "url") if fields.get(name)), "")
        if identity:
            tokens.append((start, end, fields, identity))
    return tokens


def detect_references(text: str) -> tuple[list[ArticleReference], list[str]]:
    """Find citation evidence; ignore unrelated brackets and all code spans."""
    masked = _mask_code(text)
    references: list[ArticleReference] = []
    warnings: list[str] = []
    aliases: dict[str, ArticleReference] = {}
    labels: dict[str, list[ArticleReference]] = {}
    occupied: list[tuple[int, int, ArticleReference | None]] = []

    def warning(message):
        if message not in warnings and len(warnings) < 100:
            warnings.append(message)

    def mention(ref, start, end):
        if ref is None or start >= end:
            return
        if end - start > 6000:
            end = start + 6000
            warning("A reference longer than 6,000 characters was shortened for lookup; the complete manuscript is preserved.")
        if len(ref.mentions) >= 2000:
            warning("A source has more than 2,000 citation occurrences; additional occurrences remain in the manuscript.")
        elif not any(m.start == start and m.end == end for m in ref.mentions):
            ref.mentions.append(ArticleMention(start=start, end=end, text=text[start:end]))

    def add(start, end, label="", fields=None):
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        if start >= end:
            return None
        raw = text[start:end]
        data = _fields(masked[start:end]) if fields is None else fields
        keys = []
        for name in ("doi", "pmid", "pmcid", "arxiv_id", "url"):
            if not data.get(name):
                continue
            value = str(data[name]).casefold()
            if name == "url":
                parts = urlsplit(data[name])
                value = parts._replace(scheme=parts.scheme.lower(), netloc=parts.netloc.lower(), fragment="").geturl()
            keys.append(f"{name}:{value}")
        if not keys:
            keys.append("raw:" + _norm(raw))
        ref = next((aliases[k] for k in keys if k in aliases), None)
        if ref is None:
            if len(references) >= 500:
                warning("Only the first 500 distinct references were imported. All remaining text is preserved in the manuscript.")
                return None
            ref = ArticleReference(id="ref_" + hashlib.sha256(keys[0].encode()).hexdigest()[:24], raw=raw[:6000], label=label[:200], **data)
            references.append(ref)
        else:
            for name, value in data.items():
                if value and not getattr(ref, name):
                    setattr(ref, name, value)
        for key in keys:
            aliases.setdefault(key, ref)
        if label:
            key = label.casefold().lstrip("@")
            bucket = labels.setdefault(key, [])
            if ref not in bucket:
                bucket.append(ref)
        mention(ref, start, end)
        return ref

    def covered(start, end):
        return any(a <= start and end <= b for a, b, _ in occupied)

    # Definitions and footnotes are parsed before bibliography blocks and links.
    for match in _DEF.finditer(masked):
        label, body = match[1], match[2]
        end = match.end()
        continuation = re.match(r"(?:\n(?: {4}|\t)[^\n]*)*", masked[end:])
        if continuation:
            end += continuation.end()
        raw_body = masked[match.start(2):end]
        fields = _fields(raw_body)
        is_note = label.startswith("^")
        tokens = _note_sources(raw_body) if is_note else []
        if len({token[3] for token in tokens}) > 1:
            for start_token, end_token, token_fields, _ in tokens:
                add(match.start(2) + start_token, match.start(2) + end_token, label, token_fields)
            occupied.append((match.start(), end, None))
            continue
        if fields.get("url") or _bibliographic(raw_body) or label.startswith("@"):
            optional_title = re.search(r'https?://\S+\s+["\'](.+?)["\']\s*$', body)
            if optional_title:
                fields["title"] = optional_title[1][:2000]
            ref = add(match.start(), end, label, fields)
            occupied.append((match.start(), end, ref))
        elif is_note:
            occupied.append((match.start(), end, None))

    lines = []
    position = 0
    for line in masked.splitlines(keepends=True):
        lines.append((position, position + len(line), line.rstrip("\r\n")))
        position += len(line)
    in_bibliography = False
    heading_level = 6
    pending = None

    def flush():
        nonlocal pending
        if pending:
            a, b, label = pending
            ref = add(a, b, label)
            occupied.append((a, b, ref))
            pending = None

    for start, end, line in lines:
        if _HEADING.match(line):
            flush()
            in_bibliography = True
            marks = re.match(r"^\s*(#+)", line)
            heading_level = len(marks[1]) if marks else 6
            continue
        marks = re.match(r"^\s*(#{1,6})\s+", line)
        if in_bibliography and ((marks and len(marks[1]) <= heading_level) or re.match(r"^\s*(?:Appendix|Appendices|Acknowledg(?:e)?ments|Supplementary material)\s*$", line, re.I)):
            flush()
            in_bibliography = False
        if not line.strip() or covered(start, end - (1 if end > start and text[end - 1] == "\n" else 0)):
            flush()
            continue
        number = _NUMBER.match(line)
        apa_start = bool(re.match(rf"^\s*[-*]?\s*{_NAME}.{{0,300}}\(\s*{_YEAR}[a-z]?\s*\)", line))
        if in_bibliography:
            if pending and (number or apa_start):
                flush()
            if pending:
                pending = (pending[0], end, pending[2])
            else:
                pending = (start, end, (number[1] or number[2]) if number else "")
        elif (number and _bibliographic(line[number.end():])) or re.match(rf"^\s*[-*]?\s*{_NAME},\s*[^()\n]{{1,200}}\(\s*{_YEAR}[a-z]?\s*\)\s*[.:]", line):
            flush()
            ref = add(start, end, (number[1] or number[2]) if number else "")
            occupied.append((start, end, ref))
    flush()

    # Inline Markdown links: a bounded balanced scan preserves parentheses in URLs.
    for match in re.finditer(r"(?<!!)\[([^\]\n]{1,500})\]\(", masked):
        if covered(match.start(), match.end()):
            continue
        depth, end = 1, match.end()
        while end < min(len(masked), match.end() + 4000) and depth:
            ch = masked[end]
            if ch == "\n":
                break
            if end == 0 or masked[end - 1] != "\\":
                depth += (ch == "(") - (ch == ")")
            end += 1
        if depth:
            continue
        content = masked[match.end():end - 1].strip()
        address = re.match(r"<?(https?://[^\s>]+)", content)
        if not address:
            continue
        fields = _identifiers(address[1])
        if fields.get("url"):
            ref = add(match.start(), end, fields=fields)
            occupied.append((match.start(), end, ref))

    for pattern in (_URL, _DOI, re.compile(r"\bPMID\s*[:=]?\s*\d{1,20}\b", re.I), re.compile(r"\bPMC\d{1,20}\b", re.I), re.compile(r"\barxiv\s*:\s*(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", re.I)):
        for match in pattern.finditer(masked):
            value = _trim_address(match[0])
            end = match.start() + len(value)
            if covered(match.start(), end):
                continue
            fields = _identifiers(value)
            if fields:
                ref = add(match.start(), end, fields=fields)
                occupied.append((match.start(), end, ref))

    # Bibliography-backed numbered citations, Markdown references, and citation keys.
    for match in re.finditer(r"(?<![\\!])\[([^\]\n]{1,800})\](?:\[([^\]\n]{0,200})\])?", masked):
        if covered(match.start(), match.end()):
            continue
        value = match[1].strip()
        lookup = (match[2] if match[2] is not None else value).strip() or value
        bucket = labels.get(lookup.casefold().lstrip("@"), [])
        if lookup.startswith("^") and bucket:
            for ref in bucket:
                mention(ref, match.start(), match.end())
            continue
        if len(bucket) == 1:
            mention(bucket[0], match.start(), match.end())
            continue
        if re.fullmatch(r"\d{1,4}(?:\s*(?:[,;]|[-–])\s*\d{1,4})*", value):
            for part in re.split(r"[,;]", value):
                bounds = re.split(r"[-–]", part.strip())
                numbers = range(int(bounds[0]), min(int(bounds[-1]), int(bounds[0]) + 100) + 1)
                for number in numbers:
                    found = labels.get(str(number), [])
                    if len(found) == 1:
                        mention(found[0], match.start(), match.end())
            continue
        for key in re.finditer(r"(?<!\w)@([\w:.\-]+)", match[1]):
            found = labels.get(key[1].casefold(), [])
            if len(found) == 1:
                mention(found[0], match.start(), match.end())
            else:
                ref = add(match.start(1) + key.start(), match.start(1) + key.end(), key[1], {"title": ""})
                if ref:
                    ref.warnings = ["This citation key has no matching bibliography entry; select its source manually."]

    author_index = {}
    for ref in references:
        if not ref.year or not ref.authors:
            continue
        token = re.search(rf"(?<!\w)({ref.year}[a-z]?)(?!\w)", ref.raw)
        year_token = token[1] if token else str(ref.year)
        first = _norm(ref.authors[0])
        for author in {first, first.split()[-1]}:
            author_index.setdefault((author, year_token), []).append(ref)

    def author_mention(start, end, names, year_token):
        if covered(start, end):
            return
        authors = _authors(names)
        if not authors:
            return
        first = _norm(authors[0])
        found = author_index.get((first, year_token), [])
        if not found and first.split():
            found = author_index.get((first.split()[-1], year_token), [])
        found = list({r.id: r for r in found}.values())
        if len(found) == 1:
            mention(found[0], start, end)
        else:
            ref = add(start, end, fields={"authors": authors, "year": int(year_token[:4])})
            if ref and len(found) > 1:
                ref.warnings = ["Several bibliography entries share this author and year; the citation needs review."]

    for match in re.finditer(rf"(?<!\w)({_NAMES})\s*\(\s*({_YEAR}[a-z]?)\s*\)", masked):
        author_mention(match.start(), match.end(), match[1], match[2])
    for group in re.finditer(r"\(([^()\n]{1,1000})\)", masked):
        for match in re.finditer(rf"(?<!\w)({_NAMES}),?\s+({_YEAR}[a-z]?)(?!\w)", group[1]):
            author_mention(group.start(1) + match.start(), group.start(1) + match.end(), match[1], match[2])

    for ref in references:
        ref.mentions.sort(key=lambda m: (m.start, m.end))
    return references, warnings


def _title_similarity(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    aa, bb = set(a.split()), set(b.split())
    overlap = len(aa & bb) / max(len(aa | bb), 1)
    return (SequenceMatcher(None, a, b, autojunk=False).ratio() + overlap) / 2


def _author_match(ref: ArticleReference, row: ResearchRecord) -> bool | None:
    if not ref.authors or not row.metadata.authors:
        return None
    author = _norm(ref.authors[0])
    first = row.metadata.authors[0]
    candidate = _norm(first.family or first.literal)
    return bool(author and candidate and (author == candidate or author.split()[-1] == candidate.split()[-1]))


def _conflicts(ref: ArticleReference, row: ResearchRecord) -> list[str]:
    meta = row.metadata
    out = []
    for name in ("doi", "pmid", "pmcid", "arxiv_id"):
        wanted, actual = getattr(ref, name), getattr(meta, name)
        if wanted and actual and wanted.casefold() != actual.casefold():
            if name == "arxiv_id" and not re.search(r"v\d+$", wanted) and wanted == re.sub(r"v\d+$", "", actual):
                continue
            out.append("identifier")
    if ref.title and _title_similarity(ref.title, meta.title) < .7:
        out.append("title")
    if _author_match(ref, row) is False:
        out.append("author")
    if ref.year and meta.year and abs(ref.year - meta.year) > 1:
        out.append("year")
    return list(dict.fromkeys(out))


def _exact_identifier(ref: ArticleReference, row: ResearchRecord) -> bool:
    for name in ("doi", "pmid", "pmcid", "arxiv_id"):
        a, b = getattr(ref, name), getattr(row.metadata, name)
        if name == "arxiv_id" and a and not re.search(r"v\d+$", a):
            b = re.sub(r"v\d+$", "", b)
        if a and a.casefold() == b.casefold():
            return True
    return False


def _rank(ref: ArticleReference, row: ResearchRecord) -> float:
    if _exact_identifier(ref, row):
        return 2.0 - .2 * len(_conflicts(ref, row))
    score = _title_similarity(ref.title, row.metadata.title)
    if _author_match(ref, row) is True:
        score += .08
    if ref.year and ref.year == row.metadata.year:
        score += .04
    return score - .3 * len(_conflicts(ref, row))


def _choose(ref: ArticleReference, rows: list[ResearchRecord]) -> ResearchRecord | None:
    exact = [r for r in rows if _exact_identifier(ref, r)]
    if len(exact) == 1 and not _conflicts(ref, exact[0]):
        return exact[0]
    if exact or not ref.title:
        return None
    ranked = sorted(rows, key=lambda r: _rank(ref, r), reverse=True)
    if not ranked:
        return None
    best = ranked[0]
    strong_title = _title_similarity(ref.title, best.metadata.title) >= .94
    corroborated = _author_match(ref, best) is True and ref.year and best.metadata.year and abs(ref.year - best.metadata.year) <= 1
    separated = len(ranked) == 1 or _rank(ref, best) - _rank(ref, ranked[1]) >= .08
    if strong_title and corroborated and separated and not _conflicts(ref, best):
        return best
    return None


def _combine(rows: list[ResearchRecord], incoming: list[ResearchRecord]) -> list[ResearchRecord]:
    result = [r.model_copy(deep=True) for r in rows]
    for row in incoming:
        def first_author(item):
            if not item.metadata.authors:
                return ""
            first = item.metadata.authors[0]
            return _norm(first.family or first.literal)
        duplicate = next((old for old in result if any(getattr(old.metadata, key) and getattr(old.metadata, key).casefold() == getattr(row.metadata, key).casefold() for key in ("doi", "pmid", "pmcid", "arxiv_id")) and
                          _title_similarity(old.metadata.title, row.metadata.title) >= .9 and
                          (not first_author(old) or not first_author(row) or first_author(old) == first_author(row)) and
                          not (old.metadata.year and row.metadata.year and abs(old.metadata.year - row.metadata.year) > 1)), None)
        if duplicate is None:
            result.append(row.model_copy(deep=True))
        else:
            merged, _ = merge_records([duplicate], [row])
            if len(merged) == 1:
                result[result.index(duplicate)] = merged[0]
            else:
                result.append(row.model_copy(deep=True))
    return result


def resolve_reference(ref: ArticleReference, net: ScholarlyClient, store=None) -> tuple[ArticleReference, list[dict]]:
    """Return lookup provenance and a deep copy; never fetch pages or mutate graphs."""
    result = ref.model_copy(deep=True)
    result.candidates = []
    result.source_id = result.record_id = ""
    result.status, result.match_method, result.reason = "pending", "", ""
    logs: list[dict] = []
    rows: list[ResearchRecord] = []

    for field, kind in (("doi", "doi"), ("pmid", "pmid"), ("pmcid", "pmcid"), ("arxiv_id", "arxiv")):
        value = getattr(result, field)
        normalized = doi(value) if kind == "doi" else numeric_id(value, kind)
        if value and not normalized:
            result.status, result.match_method = "ambiguous", "invalid_identifier"
            result.reason = "The citation contains an invalid source identifier. Correct it or select the source manually."
            return result, []
        setattr(result, field, normalized)

    def run(database, method, query, action):
        nonlocal rows
        net.check()
        key = "article_reference_v1:" + hashlib.sha256((database + "\n" + method + "\n" + query).encode()).hexdigest()
        log = {"database": database, "method": method, "query": query[:6000], "status": "ok", "retrieved": 0, "warnings": [], "error": "", "searched_at": stamp()}
        cached = None
        if store is not None:
            try:
                cached = store.cache_get(key)
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(cached["created"])).total_seconds() if isinstance(cached, dict) else -1
                if not 0 <= age < 7 * 86400:
                    cached = None
            except (ValueError, KeyError, TypeError):
                cached = None
        try:
            if cached:
                try:
                    found = [ResearchRecord.model_validate(v) for v in cached["records"][:5]]
                    log["cached"] = True
                except (ValueError, KeyError, TypeError):
                    cached = None
            if not cached:
                net._request_notes = []
                found, notes = action()
                log["warnings"] = list(dict.fromkeys(notes + net._request_notes))[:50]
                if store is not None and found:
                    store.cache_put(key, {"created": stamp(), "records": [r.model_dump() for r in found[:5]]})
            log["retrieved"] = len(found)
            rows = _combine(rows, found[:5])
        except ValueError as exc:
            error = str(exc)
            log["status"] = "not_found" if re.search(r"\bHTTP 404\b", error) else "unavailable"
            log["error"] = error[:1000] if error.startswith(tuple(NAMES.values())) else f"{NAMES[database]} returned invalid citation data."
        logs.append(log)
        return _choose(result, rows)

    def finish(chosen, method):
        result.status = "matched"
        result.match_method = method
        result.reason = "The source identifier was verified against retrieved metadata." if _exact_identifier(result, chosen) else "Title, first author, and publication year identify one clear bibliographic match."
        result.candidates = [chosen.model_copy(deep=True)]
        if result.year and chosen.metadata.year and result.year != chosen.metadata.year:
            result.warnings = list(dict.fromkeys(result.warnings + ["The publication year differs by one; online and print dates may differ. Verify the bibliography before publication."]))[:50]
        return result, logs

    has_identifier = any((result.doi, result.pmid, result.pmcid, result.arxiv_id))
    if result.url and not has_identifier:
        result.status, result.match_method = "not_found", "web_url"
        result.reason = "This reference has a web address ready for page import."
        return result, logs

    if result.doi:
        def crossref_exact():
            data = net.get_json("crossref", "https://api.crossref.org/works/" + quote(result.doi, safe=""))
            if not isinstance(data.get("message"), dict):
                raise ValueError("Crossref returned an invalid DOI response.")
            notes = []
            return parse_crossref({"message": {"items": [data["message"]]}}, notes), notes
        chosen = run("crossref", "doi", result.doi, crossref_exact)
        if chosen:
            return finish(chosen, "doi")
        def openalex_exact():
            headers = {"Authorization": "Bearer " + net.key("openalex")} if net.key("openalex") else {}
            data = net.get_json("openalex", "https://api.openalex.org/works", {"filter": "doi:" + result.doi, "per_page": 5}, headers)
            if not isinstance(data.get("results"), list):
                raise ValueError("OpenAlex returned an invalid DOI response.")
            notes = []
            return parse_openalex(data, notes), notes
        chosen = run("openalex", "doi", result.doi, openalex_exact)
        if chosen:
            return finish(chosen, "doi")
    if result.pmid:
        def pubmed_exact():
            extra = {"api_key": net.key("ncbi")} if net.key("ncbi") else {}
            raw = net.get("pubmed", "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi", {"db": "pubmed", "id": result.pmid, "retmode": "xml", "tool": "GraphPaper", **extra})
            notes = []
            try:
                found = parse_pubmed(raw, notes)
            except (ValueError, TypeError, ParseError, DefusedXmlException):
                raise ValueError("PubMed returned invalid citation XML.") from None
            return found, notes
        chosen = run("pubmed", "pmid", result.pmid, pubmed_exact)
        if chosen:
            return finish(chosen, "pmid")
    if result.pmcid:
        def pmc_exact():
            found, log = net.search("europe_pmc", "PMCID:" + result.pmcid, ResearchPlan(per_database=5))
            return found, log.get("warnings", [])
        chosen = run("europe_pmc", "pmcid", result.pmcid, pmc_exact)
        if chosen:
            return finish(chosen, "pmcid")
    if result.arxiv_id:
        def arxiv_exact():
            raw = net.get("arxiv", "https://export.arxiv.org/api/query", {"id_list": result.arxiv_id, "max_results": 5})
            notes = []
            try:
                found, _ = parse_arxiv(raw, notes)
            except (ValueError, TypeError, ParseError, DefusedXmlException):
                raise ValueError("arXiv returned invalid citation XML.") from None
            return found, notes
        chosen = run("arxiv", "arxiv_id", result.arxiv_id, arxiv_exact)
        if chosen:
            return finish(chosen, "arxiv_id")

    if result.title or (result.authors and result.year):
        query = " ".join(result.raw.split())[:4000]
        def bibliographic():
            data = net.get_json("crossref", "https://api.crossref.org/works", {"query.bibliographic": query, "rows": 5})
            if not isinstance(data.get("message"), dict) or not isinstance(data["message"].get("items"), list):
                raise ValueError("Crossref returned an invalid bibliography response.")
            notes = []
            return parse_crossref(data, notes), notes
        chosen = run("crossref", "bibliographic", query, bibliographic)
        if chosen:
            return finish(chosen, "bibliographic")
        for database in ("openalex", "semantic_scholar"):
            search_query = result.title or " ".join(result.authors[:2] + [str(result.year)])
            def search(db=database, term=search_query):
                found, log = net.search(db, term, ResearchPlan(per_database=5))
                return found, log.get("warnings", [])
            chosen = run(database, "bibliographic", search_query, search)
            if chosen:
                return finish(chosen, "bibliographic")

    ranked = sorted(rows, key=lambda r: _rank(result, r), reverse=True)
    plausible = [r for r in ranked if _exact_identifier(result, r) or not result.title or _title_similarity(result.title, r.metadata.title) >= .55]
    result.candidates = [r.model_copy(deep=True) for r in plausible[:5]]
    failed = any(log["status"] == "unavailable" for log in logs)
    if plausible:
        result.status = "ambiguous"
        result.match_method = "identifier_conflict" if has_identifier else "bibliographic"
        result.reason = "Candidate sources need review: the citation is incomplete, matches more than one work, or conflicts with retrieved metadata."
    elif failed:
        result.status, result.match_method = "unavailable", "lookup"
        result.reason = "One or more reference services could not complete the lookup. Retry this reference later."
    else:
        result.status, result.match_method = "not_found", "lookup" if logs else "incomplete_reference"
        result.reason = "No convincing source match was found." if logs else "This citation does not contain enough bibliographic information to identify a source."
    if failed and plausible:
        result.warnings = list(dict.fromkeys(result.warnings + ["Some reference services were unavailable; the candidate list may be incomplete."]))[:50]
    return result, logs
