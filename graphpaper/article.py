"""Continue an existing manuscript, keeping original prose and citation provenance.

Import and reference lookup do not use a model. The immediate graph represents
document structure and citations; the existing graph job can subsequently extract
ideas from the manuscript and the actual retrieved source text.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml.common import DefusedXmlException

from .article_models import ArticleImport, ArticleReference
from .ingest import clean, digest, fetch_url
from .models import Angle, Edge, Evidence, Node, Project, Review, Section, Source, now, uid
from .scholarly import ScholarlyClient, doi as normalized_doi, find_record, merge_records, parse_openalex
from .science import mark_changed, record_source
from .science_models import ResearchPlan, ResearchRecord

STRUCTURE_NOTE = (
    "The imported article graph maps its sections and citations. A citation records "
    "what the author cited, not whether the work supports the claim. Build the "
    "knowledge graph to extract ideas from the available manuscript and source text."
)
SOURCE_NOTE = "Original author manuscript; retained as inspiration, not independent factual evidence."
LOOKUP_ERRORS = (ValueError, httpx.HTTPError, OSError, ParseError, DefusedXmlException)


def _source_id(p):
    return "S" + str(1 + max([int(s.id[1:]) for s in p.sources if re.fullmatch(r"S\d+", s.id)] + [0]))


def _source_room(p):
    maximum = 600 if p.mode == "science" else 100
    if len(p.sources) >= maximum:
        raise ValueError(f"This project has reached its {maximum}-source limit. Use a new project for more sources.")


def manuscript_sections(text):
    """Return bounded, exact spans. Fenced-code headings are not sections."""
    headings, offset, fence = [], 0, ""
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        marker = re.match(r"(`{3,}|~{3,})", stripped)
        if marker:
            if not fence:
                fence = marker[1][0]
            elif marker[1][0] == fence:
                fence = ""
        elif not fence:
            match = re.match(r" {0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
            if match:
                headings.append((offset, match[1][:200]))
        offset += len(line)
    if not headings:
        return [(0, len(text), "Article")]
    if headings[0][0] > 0 and text[:headings[0][0]].strip():
        headings.insert(0, (0, "Opening"))
    # The final span includes any remaining sections. No manuscript text is cut.
    headings = headings[:40]
    return [(start, headings[i + 1][0] if i + 1 < len(headings) else len(text), label)
            for i, (start, label) in enumerate(headings)]


def article_title(text, filename):
    match = re.search(r"(?m)^#\s+([^\n]+)", text)
    if match:
        return match[1].strip()[:200]
    return re.sub(r"\.(?:docx?|md|markdown|pdf)$", "", filename, flags=re.I)[:200] or "Imported article"


def _drop_import_graph(p, state):
    if not state:
        return
    owned = set(state.graph_node_ids)
    # Author edits are proposed nodes/edges and survive a citation refresh.
    remove = {n.id for n in p.graph.nodes if n.id in owned and n.status == "imported"}
    p.graph.nodes = [n for n in p.graph.nodes if n.id not in remove]
    p.graph.edges = [e for e in p.graph.edges
                     if e.source not in remove and e.target not in remove
                     and not (e.id in state.graph_edge_ids and e.status == "imported")]


def prepare_article(p: Project, text: str, filename: str, warnings=None):
    """Modify an isolated project object; routes own the atomic persistence."""
    from .article_references import detect_references

    if not text.strip():
        raise ValueError("The article contains no readable text.")
    if len(text) > 1_000_000:
        raise ValueError("The article exceeds the one-million-character editor limit. Import a shorter manuscript.")
    references, notices = detect_references(text)
    old = p.article_import
    extracted_graph = bool(p.graph.coverage.get('fingerprint') or p.graph.coverage.get('engine'))
    fingerprint = digest(text)
    source = next((s for s in p.sources if s.kind == "manuscript" and s.digest == fingerprint), None)
    if source is None:
        _source_room(p)
        source = Source(id=_source_id(p), title=article_title(text, filename), text=text,
                        kind="manuscript", role="inspiration", digest=fingerprint,
                        warnings=[SOURCE_NOTE, *(warnings or [])])
        p.sources.append(source)
    source.enabled = True
    if old and old.source_id != source.id:
        previous = next((s for s in p.sources if s.id == old.source_id and s.kind == "manuscript"), None)
        if previous:
            previous.enabled = False
    _drop_import_graph(p, old)
    p.article_import = ArticleImport(
        id=uid("article_"), filename=filename, source_id=source.id, imported_at=now(),
        original_hash=fingerprint, references=references,
        warnings=list(dict.fromkeys([*(warnings or []), *notices]))[:100],
    )
    p.draft = text
    p.review = Review()
    p.polish = None
    sections = manuscript_sections(text)
    p.outline = [Section(title=label, purpose="Continue this section of the imported article.",
                        target_words=max(50, min(5000, len(text[start:end].split()))))
                 for start, end, label in sections
                 if not re.fullmatch(r"references|bibliography|works cited|sources|literature cited", label, re.I)]
    if not p.brief.direction.strip():
        p.brief.direction = "Continue the imported article, preserving its argument, existing text and authorial voice."
    if not p.selected_angle:
        angle = Angle(title=article_title(text, filename), thesis=p.brief.thesis or p.brief.direction,
                      why="Continue the author's existing manuscript.", motif="imported manuscript")
        p.angles.append(angle)
        p.selected_angle = angle.id
    from .editorial import fingerprint as editorial_fingerprint, review_stamp
    p.angles_context_hash = editorial_fingerprint(p)
    p.outline_context_hash = review_stamp(p)
    mark_changed(p)
    refresh_article_graph(p)
    if extracted_graph:
        p.graph.warnings = list(dict.fromkeys([*p.graph.warnings,
            "Sources changed after article import. Rebuild the graph to update its extracted ideas."]))
    return source


def refresh_article_graph(p: Project):
    """Upsert a stable, inspectable structure/citation layer into any graph."""
    state = p.article_import
    if not state:
        return
    manuscript = next((s for s in p.sources if s.id == state.source_id), None)
    if manuscript is None:
        raise ValueError("The imported article's original source is missing.")
    text = manuscript.text
    prefix = state.id
    article_id = prefix + "_document"
    nodes, edges, reference_nodes = {}, {}, {}

    def anchor(start, end):
        end = min(end, start + 3000)
        return Evidence(source_id=manuscript.id, quote=text[start:end], start=start, end=end, verified=True)

    def edge(a, b, relation, description, evidence=None, source_ids=None):
        ident = "ae_" + digest("|".join((prefix, a, b, relation)))[:20]
        if ident in edges:
            previous = edges[ident]
            seen = {(v.source_id, v.start, v.end) for v in previous.evidence}
            previous.evidence.extend(v for v in evidence or [] if (v.source_id, v.start, v.end) not in seen)
            previous.evidence = previous.evidence[:20]
            previous.source_ids = list(dict.fromkeys([*previous.source_ids, *(source_ids or [])]))
            return
        edges[ident] = Edge(id=ident, source=a, target=b, relation=relation,
                           description=description[:2000], evidence=evidence or [],
                           source_ids=source_ids or [], status="imported")

    nodes[article_id] = Node(id=article_id, label=manuscript.title[:200], kind="manuscript",
                            description="The author's imported article. Original wording remains in Write and in its retained source.",
                            source_ids=[manuscript.id], evidence=[anchor(0, min(len(text), 1000))], status="imported")
    sections = manuscript_sections(text)
    section_ids = []
    for index, (start, end, label) in enumerate(sections):
        ident = prefix + "_section_" + str(index)
        section_ids.append(ident)
        nodes[ident] = Node(id=ident, label=label, kind="section", description=text[start:end][:4000],
                            source_ids=[manuscript.id], evidence=[anchor(start, end)], status="imported")
        edge(article_id, ident, "contains", "Section in the imported manuscript.", source_ids=[manuscript.id])
    for ref in state.references:
        if ref.status == "ignored":
            continue
        source = next((s for s in p.sources if s.id == ref.source_id), None)
        ident = prefix + "_source_" + source.id if source else prefix + "_reference_" + ref.id
        reference_nodes[ref.id] = ident
        scope = source.scholarly.content_scope if source and source.scholarly else "web text" if source else "unresolved"
        description = (f"Citation lookup: {ref.status}. Available content: {scope}. " + ref.reason + "\n\n" + ref.raw)[:4000]
        nodes[ident] = Node(id=ident, label=(source.title if source else ref.title or ref.raw or ref.label)[:200],
                            kind="source" if source else "unresolved_reference", description=description,
                            source_ids=[source.id] if source else [], status="imported")
        edge(article_id, ident, "cites", "Work mentioned or listed in the imported article. This does not establish support.",
             source_ids=[manuscript.id, *([source.id] if source else [])])
        grouped = defaultdict(list)
        for mention in ref.mentions:
            if mention.end > len(text) or text[mention.start:mention.end] != mention.text:
                continue
            index = next((i for i, (start, end, _) in enumerate(sections) if start <= mention.start < end), None)
            if index is not None and len(grouped[index]) < 20:
                grouped[index].append(anchor(mention.start, mention.end))
        for index, evidence in grouped.items():
            edge(section_ids[index], ident, "cites", "Citation occurs in this section of the original manuscript.",
                 evidence=evidence, source_ids=[manuscript.id, *([source.id] if source else [])])

    old_nodes, old_edges = set(state.graph_node_ids), set(state.graph_edge_ids)
    existing_nodes = {n.id: n for n in p.graph.nodes}
    existing_edges = {e.id: e for e in p.graph.edges}
    previous_layer = p.graph.coverage.get("article_import", {})
    previous_refs = previous_layer.get("reference_nodes", {}) if isinstance(previous_layer, dict) and previous_layer.get("id") == state.id else {}
    if not isinstance(previous_refs, dict):
        previous_refs = {}
    destinations = defaultdict(set)
    for ref_id, target in reference_nodes.items():
        # Older project backups predate reference_nodes. Their unresolved IDs
        # are deterministic, so those first resolutions are still migratable.
        old_id = previous_refs.get(ref_id, prefix + "_reference_" + ref_id)
        if isinstance(old_id, str) and old_id in existing_nodes and old_id not in nodes:
            destinations[old_id].add(target)
    replacements = {old_id: next(iter(targets)) for old_id, targets in destinations.items() if len(targets) == 1}

    # Preserve author-edited generated items while updating their provenance IDs.
    for ident, node in list(nodes.items()):
        prior = existing_nodes.get(ident)
        if prior and prior.status == "proposed":
            nodes[ident] = prior.model_copy(update={"source_ids": node.source_ids})
    annotations, annotation_edges = {}, []
    for old_id, target in replacements.items():
        prior = existing_nodes[old_id]
        if prior.status != "proposed":
            continue
        current = nodes[target]
        if current.status != "proposed":
            evidence = {(ev.source_id, ev.quote, ev.start, ev.end): ev for ev in [*current.evidence, *prior.evidence]}
            nodes[target] = prior.model_copy(update={
                "id": target, "kind": current.kind if prior.kind in {"source", "unresolved_reference"} else prior.kind,
                "source_ids": list(dict.fromkeys([*current.source_ids, *prior.source_ids])),
                "evidence": list(evidence.values()),
            })
        elif (prior.label, prior.description) != (current.label, current.description):
            # Several separately edited references can resolve to one paper.
            # Keep the second author's note intact instead of clipping it into
            # a 4,000-character merged description or silently discarding it.
            annotations[old_id] = prior.model_copy(update={"kind": "annotation", "source_ids": current.source_ids})
            annotation_edges.append(Edge(id="ae_note_" + digest(old_id + "|" + target)[:20],
                source=old_id, target=target, relation="annotates", status="proposed",
                description="Author's graph note retained when cited references resolved to the same source.",
                source_ids=current.source_ids))

    disappearing = old_nodes - nodes.keys()
    protected = set(p.brief.pinned_nodes) | set(p.brief.excluded_nodes)
    protected.update(n.id for n in p.graph.nodes if n.status == "proposed")
    for previous in p.graph.edges:
        if previous.status == "proposed" or previous.id not in old_edges:
            protected.update((previous.source, previous.target))
    retained = {ident for ident in disappearing if ident in protected and ident not in replacements}
    remove = disappearing - retained
    kept_nodes = [n.model_copy(update={"status": "proposed"}) if n.id in retained else n
                  for n in p.graph.nodes if n.id not in remove and n.id not in nodes and n.id not in annotations]
    kept_nodes.extend(annotations.values())
    kept_edges = []
    available = {n.id for n in kept_nodes} | nodes.keys()
    for previous in p.graph.edges:
        if previous.id in edges or (previous.id in old_edges and previous.status == "imported"):
            continue
        updated = previous.model_copy(update={
            "source": replacements.get(previous.source, previous.source),
            "target": replacements.get(previous.target, previous.target),
        })
        if updated.source in available and updated.target in available:
            kept_edges.append(updated)
    kept_edges.extend(annotation_edges)
    for ident in list(edges):
        prior = existing_edges.get(ident)
        if prior and prior.status == "proposed":
            updated = prior.model_copy(update={"source": replacements.get(prior.source, prior.source),
                                              "target": replacements.get(prior.target, prior.target)})
            if updated.source in available and updated.target in available:
                edges[ident] = updated
    if len(kept_nodes) + len(nodes) > 5000 or len(kept_edges) + len(edges) > 20000:
        raise ValueError("This import would exceed the graph limit of 5,000 nodes or 20,000 relationships. Use a new project.")
    p.graph.nodes = kept_nodes + list(nodes.values())
    p.graph.edges = kept_edges + list(edges.values())
    p.brief.pinned_nodes = list(dict.fromkeys(replacements.get(ident, ident) for ident in p.brief.pinned_nodes
                                            if replacements.get(ident, ident) in available))
    p.brief.excluded_nodes = list(dict.fromkeys(replacements.get(ident, ident) for ident in p.brief.excluded_nodes
                                              if replacements.get(ident, ident) in available))
    state.graph_node_ids, state.graph_edge_ids = list(nodes), list(edges)
    p.graph.built = now()
    if not p.graph.engine:
        p.graph.engine = "Imported article and citation structure"
    p.graph.coverage["article_import"] = {"id": state.id, "references": len(state.references),
                                        "statuses": dict(Counter(r.status for r in state.references)),
                                        "reference_nodes": reference_nodes}
    p.graph.warnings = list(dict.fromkeys([*p.graph.warnings, STRUCTURE_NOTE]))


def attach_record(p: Project, ref: ArticleReference, record: ResearchRecord, *, manual=False):
    """Reuse a canonical record/source; author screening choices remain separate."""
    prior = find_record(p.research.records, record)
    if record.metadata.retracted or (prior and prior.metadata.retracted):
        ref.status = "ambiguous"
        ref.source_id, ref.record_id = "", prior.id if prior else ""
        ref.reason = "This work is flagged as retracted. Its reference is retained for review; it was not added as supporting evidence."
        return
    if prior and prior.decision == "exclude":
        ref.status = "ambiguous"
        ref.source_id, ref.record_id = "", prior.id
        ref.reason = "This paper was previously excluded in Research. Review its screening decision before linking it."
        return
    # Uploaded evidence already bearing this identifier should be reused as well.
    source = None
    if prior and prior.source_id:
        source = next((s for s in p.sources if s.id == prior.source_id), None)
        if source and source.role != "evidence":
            ref.status, ref.source_id, ref.record_id = "ambiguous", "", prior.id
            ref.reason = "The matching paper is linked to a source that is not evidence. Review its source role before linking this citation."
            return
    if source is None:
        for candidate in p.sources:
            if candidate.role == "evidence" and candidate.scholarly:
                candidate_record = ResearchRecord(id="existing_" + candidate.id, metadata=candidate.scholarly)
                if find_record([candidate_record], record):
                    source = candidate
                    break
    if source is not None and not source.enabled:
        ref.status = "ambiguous"
        ref.source_id, ref.record_id = "", prior.id if prior else ""
        ref.reason = "The matching source is excluded in this project. Enable it before linking this citation."
        return
    if source is not None and source.scholarly and source.scholarly.retracted:
        ref.status, ref.source_id, ref.record_id = "ambiguous", "", prior.id if prior else ""
        ref.reason = "The existing source is flagged as retracted. Review it before linking this citation."
        return
    if source is None:
        _source_room(p)
    p.research.records, _ = merge_records(p.research.records, [record])
    canonical = find_record(p.research.records, record)
    if canonical is None:
        raise ValueError("Could not retain the selected bibliographic record.")
    if source:
        canonical.source_id = source.id
        if source.scholarly:
            canonical.metadata.content_scope = source.scholarly.content_scope
    else:
        source = record_source(p, canonical)
    canonical.decision = "include"
    canonical.reason = canonical.reason or "Cited in the author's imported manuscript; source identity matched, claim support not evaluated."
    ref.source_id, ref.record_id = source.id, canonical.id
    ref.status = "manual" if manual else "matched"
    if manual:
        ref.match_method, ref.reason = "author_selected", "Source selected by the author."
    mark_changed(p)
    p.review = Review()
    if p.graph.coverage.get('fingerprint') or p.graph.coverage.get('engine'):
        p.graph.warnings = list(dict.fromkeys([*p.graph.warnings,
            "Sources changed after article reference lookup. Rebuild the graph to update its extracted ideas."]))


def _attach_web(p, ref, job):
    # fetch_url performs the existing public-address, redirect and response-size checks.
    prior = next((s for s in p.sources if s.url.rstrip("/") == ref.url.rstrip("/") and s.role == "evidence"), None)
    if prior:
        if not prior.enabled:
            raise ValueError("This URL is already an excluded source. Enable it before linking it.")
        records = [r for r in p.research.records if r.source_id == prior.id]
        if (prior.scholarly and prior.scholarly.retracted) or any(r.metadata.retracted for r in records):
            raise ValueError("This cited URL belongs to a source flagged as retracted. Review it before linking it.")
        if any(r.decision == "exclude" for r in records):
            raise ValueError("This cited URL belongs to a paper excluded in Research. Review its screening decision before linking it.")
        ref.source_id, ref.status, ref.match_method = prior.id, "matched", "existing_url"
        ref.reason = "The exact cited URL is already in this project's sources."
        return
    _source_room(p)
    job.check()
    title, content, url, warnings = fetch_url(ref.url)
    job.check()
    source = Source(id=_source_id(p), title=title[:300], text=content, kind="url", role="evidence",
                    url=url, digest=digest(content), warnings=warnings)
    p.sources.append(source)
    ref.source_id, ref.status, ref.match_method = source.id, "matched", "cited_url"
    ref.reason = "Retrieved the exact web address cited in the article. Its claims have not been independently checked."


def _fulltext_location(metadata):
    return bool(metadata.pmcid or metadata.fulltext_url or metadata.arxiv_id)


def _enrich_fulltext_location(p, ref, record, source, net):
    """Try two identifier-bound access lookups without changing paper identity."""
    ident = normalized_doi(record.metadata.doi)
    if not ident:
        return False
    escaped_doi = ident.replace('"', '\\"')
    for database in ("europe_pmc", "openalex"):
        query = f'DOI:"{escaped_doi}"' if database == "europe_pmc" else "doi:https://doi.org/" + ident
        log = {"database": database, "query": query, "purpose": "article_fulltext_location",
               "reference_id": ref.id, "searched_at": now(), "status": "ok", "retrieved": 0}
        try:
            if database == "europe_pmc":
                rows, search_log = net.search(database, query, ResearchPlan(per_database=5))
                log.update(search_log)
            else:
                api_key = net.key("openalex")
                response = net.get_json(database, "https://api.openalex.org/works", {
                    "filter": query, "per_page": 5,
                    "select": "id,title,doi,ids,publication_year,authorships,primary_location,best_oa_location,open_access,type,is_retracted",
                }, {"Authorization": "Bearer " + api_key} if api_key else {})
                if not isinstance(response.get("results"), list):
                    raise ValueError("OpenAlex returned an invalid full-text location response.")
                rows = parse_openalex(response)
            log["retrieved"] = len(rows)
            for candidate in rows:
                if normalized_doi(candidate.metadata.doi) != ident or find_record([record], candidate) is None:
                    continue
                if candidate.metadata.retracted:
                    record.metadata.retracted = True
                    source.scholarly = record.metadata.model_copy(deep=True)
                    warning = "Retraction flag found during full-text lookup. Review this source before using it as evidence."
                    source.warnings = list(dict.fromkeys([*source.warnings, warning]))
                    ref.warnings = list(dict.fromkeys([*ref.warnings, warning]))[:50]
                    mark_changed(p)
                    return False
                for field in ("pmid", "pmcid", "arxiv_id", "openalex_id", "semantic_scholar_id", "fulltext_url"):
                    if not getattr(record.metadata, field):
                        setattr(record.metadata, field, getattr(candidate.metadata, field))
                record.metadata.metadata_sources = list(dict.fromkeys([
                    *record.metadata.metadata_sources, *candidate.metadata.metadata_sources]))
                if candidate.metadata.open_access is True:
                    record.metadata.open_access = True
                # This copies identifiers/access locations only. A located PDF
                # remains abstract/metadata until its contents are retrieved.
                source.scholarly = record.metadata.model_copy(deep=True)
                if _fulltext_location(record.metadata):
                    return True
        except LOOKUP_ERRORS as exc:
            error = str(exc)[:600] if isinstance(exc, ValueError) else "The full-text location provider could not be reached."
            log.update({"status": "failed", "error": error})
            ref.warnings = list(dict.fromkeys([*ref.warnings, error]))[:50]
        finally:
            if p.article_import:
                p.article_import.lookup_log = [*p.article_import.lookup_log, log][-1500:]
    return False


def _retrieve_text(p, ref, net):
    record = next((r for r in p.research.records if r.id == ref.record_id), None)
    source = next((s for s in p.sources if s.id == ref.source_id), None)
    if not record or not source:
        return
    if record.source_id != source.id or not source.enabled or source.role != "evidence" or record.decision == "exclude":
        ref.warnings = list(dict.fromkeys([*ref.warnings, "Full-text retrieval skipped: the linked evidence source is no longer active."]))[:50]
        return
    if record.metadata.retracted or (source.scholarly and source.scholarly.retracted):
        ref.warnings = list(dict.fromkeys([*ref.warnings, "Full-text retrieval skipped: this source is flagged as retracted."]))[:50]
        return
    scopes = {record.metadata.content_scope, source.scholarly.content_scope if source.scholarly else "user_supplied"}
    if scopes & {"full_text", "user_supplied"}:
        # An author's uploaded/attached text is not a disposable abstract cache.
        return
    if not _fulltext_location(record.metadata):
        found = _enrich_fulltext_location(p, ref, record, source, net)
        if not found:
            record.fulltext_error = ("Full-text retrieval skipped: this work is flagged as retracted."
                if record.metadata.retracted else
                "No accessible full-text location was found. The existing abstract or metadata was kept; you can attach a copy.")
            ref.warnings = list(dict.fromkeys([*ref.warnings, record.fulltext_error]))[:50]
            return
    try:
        content, url, truncated = net.fulltext(record)
        if truncated:
            raise ValueError("Accessible full text exceeds the source limit; the abstract or metadata was kept.")
        content = clean(content)
        source.text, source.digest = content, digest(content)
        record.metadata.content_scope = "full_text"
        record.metadata.fulltext_url = url
        source.scholarly = record.metadata.model_copy(deep=True)
        source.warnings = ["Machine-extracted full text; inspect figures, tables and layout against the original."]
        ref.warnings = [warning for warning in ref.warnings if warning != record.fulltext_error]
        record.fulltext_error = ""
        record.appraisal, record.appraisal_source_hash = {}, ""
        mark_changed(p)
        p.review = Review()
        if p.graph.nodes:
            p.graph.warnings = list(dict.fromkeys([*p.graph.warnings,
                "Sources changed after full-text retrieval. Rebuild the graph before relying on its extracted ideas."]))
    except LOOKUP_ERRORS as exc:
        # Network clients strip private keys from their messages before raising.
        record.fulltext_error = str(exc)[:600] if isinstance(exc, ValueError) else "Full text could not be retrieved. The bibliographic record was kept."
        ref.warnings = list(dict.fromkeys([*ref.warnings, record.fulltext_error]))[:50]


def resolve_article(p: Project, clients, store, job, *, fetch_fulltext=False):
    from .article_references import resolve_reference

    state = p.article_import
    if not state:
        raise ValueError("Import an article before looking up its references.")
    net = getattr(clients, "scholarly_factory", ScholarlyClient)(getattr(clients, "vault", None), job)
    targets = [(index, ref) for index, ref in enumerate(state.references)
               if ref.status in {"pending", "not_found", "unavailable"}]
    fulltext_targets = [ref for ref in state.references if ref.status in {"matched", "manual"} and ref.record_id] if fetch_fulltext else []
    if not targets and not fulltext_targets:
        job.note("No unresolved lookups remain. Review ambiguous references or continue writing.", 95)
        return
    retrieved = set()
    for completed, (index, original) in enumerate(targets, 1):
        job.note(f"Looking up reference {completed}/{len(targets)}: {(original.title or original.raw)[:100]}",
                 5 + int(85 * (completed - 1) / len(targets)))
        ref, logs = resolve_reference(original, net, store)
        state.lookup_log = [*state.lookup_log, *logs][-1500:]
        if ref.status == "matched" and ref.candidates:
            try:
                attach_record(p, ref, ref.candidates[0])
            except ValueError as exc:
                ref.status, ref.reason = "ambiguous", str(exc)[:2000]
        elif ref.match_method == "web_url" and ref.url:
            try:
                _attach_web(p, ref, job)
            except LOOKUP_ERRORS as exc:
                ref.status = "unavailable"
                ref.reason = str(exc)[:1000] if isinstance(exc, ValueError) else "The cited web page could not be retrieved. Try again or upload a copy."
        if fetch_fulltext and ref.status in {"matched", "manual"} and ref.source_id not in retrieved:
            _retrieve_text(p, ref, net)
            retrieved.add(ref.source_id)
        state.references[index] = ref
        p.review = Review()
        mark_changed(p)
        # Completed batches remain recoverable after cancellation. Optimistic saves
        # still reject any intervening editor update instead of replacing it.
        if completed % 5 == 0 or completed == len(targets):
            refresh_article_graph(p)
            store.save(p, p.version)
    for ref in fulltext_targets:
        if ref.source_id in retrieved:
            continue
        job.note(f"Retrieving available text: {(ref.title or ref.raw)[:100]}", 92)
        _retrieve_text(p, ref, net)
        retrieved.add(ref.source_id)
    if fulltext_targets:
        refresh_article_graph(p)
        store.save(p, p.version)
    state.lookup_completed_at = now()
    counts = Counter(ref.status for ref in state.references)
    job.note(f"Reference lookup complete: {counts['matched'] + counts['manual']} linked, "
             f"{counts['ambiguous']} need review, {counts['not_found']} not found, "
             f"{counts['unavailable']} temporarily unavailable. The manuscript text is unchanged.", 95)


def citation_context(p: Project):
    """Bounded linkage for editors; originals use their existing citation style."""
    if not p.article_import:
        return {}
    return {"note": "These are citations already in the author's manuscript. Source identity is separate from evidential support. Preserve the existing citation wording unless the author asks to change it. This context contains at most 100 references; the complete list remains in the project.",
            "total_references": len(p.article_import.references),
            "references": [{"citation": r.raw[:1200], "source_id": r.source_id,
                            "status": r.status, "mentions": [m.text[:300] for m in r.mentions[:3]]}
                           for r in p.article_import.references[:100] if r.status != "ignored"]}


def cited_import_references(p: Project, text: str):
    """References whose original citation text is still present in this draft."""
    if not p.article_import:
        return []
    return [ref for ref in p.article_import.references if ref.status != 'ignored'
            and ((ref.raw and ref.raw in text) or any(m.text and m.text in text for m in ref.mentions))]
