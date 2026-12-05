from __future__ import annotations

import httpx
import pytest

from graphpaper.article_models import ArticleReference
from graphpaper.article_references import detect_references, resolve_reference
from graphpaper.scholarly import ScholarlyClient
from graphpaper.storage import Store


def item(title="A useful investigation of memories", identifier="10.1234/abc", author="Smith", year=2020):
    return {"title": [title], "DOI": identifier, "author": [{"family": author, "given": "J"}],
            "published": {"date-parts": [[year]]}, "URL": "https://doi.org/" + identifier}


def empty_response(request):
    host = request.url.host
    if host == "api.crossref.org":
        if request.url.path != "/works":
            return httpx.Response(404)
        return httpx.Response(200, json={"message": {"items": []}})
    if host == "api.openalex.org":
        return httpx.Response(200, json={"results": [], "meta": {"count": 0}})
    if host == "api.semanticscholar.org":
        return httpx.Response(200, json={"data": [], "total": 0})
    raise AssertionError(f"Unexpected provider: {host}")


def assert_spans(original, references):
    for ref in references:
        for mention in ref.mentions:
            assert original[mention.start:mention.end] == mention.text
            assert mention.start < mention.end


def test_doi_duplicates_keep_each_exact_occurrence_and_balanced_parentheses():
    text = "Café: https://doi.org/10.1234/ABC(a).\r\nAnd again doi:10.1234/abc(a)."
    refs, warnings = detect_references(text)
    assert not warnings
    assert len(refs) == 1
    assert refs[0].doi == "10.1234/abc(a)"
    assert len(refs[0].mentions) == 2
    assert_spans(text, refs)
    assert refs[0].mentions[0].text == "https://doi.org/10.1234/ABC(a)"


def test_apa_bibliography_links_narrative_and_parenthetical_mentions():
    text = ("Smith (2020) found it. Also (Smith, 2020).\n\n## References\n"
            "Smith, J. (2020). A useful investigation of memories. Journal of Memory, 4, 9. "
            "https://doi.org/10.1234/abc\n")
    refs, warnings = detect_references(text)
    assert not warnings
    assert len(refs) == 1
    ref = refs[0]
    assert ref.title == "A useful investigation of memories"
    assert ref.authors == ["Smith"]
    assert ref.year == 2020
    assert {m.text for m in ref.mentions} >= {"Smith (2020)", "Smith, 2020"}
    assert len(ref.mentions) == 3
    assert_spans(text, refs)


def test_numbered_citation_ranges_require_matching_bibliography():
    text = ("A claim [1] and [2–3]. An array [123].\n\nReferences\n"
            "[1] Smith J. A useful investigation of memories. Memory. 2020;3:4. doi:10.1234/abc\n"
            "[2] Doe A. Something different. Journal. 2021;9:3.\n"
            "[3] Roe A. Other work. Journal. 2019.\n")
    refs, _ = detect_references(text)
    assert len(refs) == 3
    assert all(len(ref.mentions) == 2 for ref in refs)
    assert "[2–3]" in {m.text for m in refs[1].mentions}
    assert not any("[123]" in ref.raw for ref in refs)
    assert detect_references("Ordinary brackets [123] and a set [1, 2, 3].")[0] == []
    assert_spans(text, refs)


def test_markdown_links_definitions_footnotes_and_keys():
    text = ("A [paper](https://doi.org/10.1234/abc) and [the article][study]. Note [^source].\n"
            "Missing [ @missing2020; @different2021 ]. Repeated [@missing2020].\n\n"
            '[study]: https://example.org/article "A long study title"\n'
            "[^source]: Doe, A. (2022). Another useful paper. doi:10.5555/other\n")
    refs, _ = detect_references(text)
    assert len(refs) == 5
    by_label = {r.label: r for r in refs if r.label}
    assert by_label["study"].title == "A long study title"
    assert "[the article][study]" in {m.text for m in by_label["study"].mentions}
    assert "[^source]" in {m.text for m in by_label["^source"].mentions}
    assert by_label["missing2020"].id != by_label["different2021"].id
    assert len(by_label["missing2020"].mentions) == 2
    assert by_label["missing2020"].warnings
    assert_spans(text, refs)


def test_code_spans_and_fences_are_excluded_without_changing_offsets():
    text = ("`10.1234/hidden` and ``a ` https://hidden.example/a``\n"
            "```python\nurl = 'https://secret.example/'\nSmith (2020)\n```\n"
            "~~~\n10.1111/also-hidden\n~~~\n"
            "Visible https://example.org/read and doi:10.3333/visible.\n"
            "```unclosed\nhttps://hidden.example/unclosed\n")
    refs, _ = detect_references(text)
    assert len(refs) == 2
    assert refs[0].url == "https://example.org/read"
    assert refs[1].doi == "10.3333/visible"
    assert_spans(text, refs)


def test_footnote_links_every_distinct_source_and_deduplicates_repeated_doi():
    text = ("Multiple sources support this point.[^sources]\n\n"
            "[^sources]: Smith: https://doi.org/10.1234/first; "
            "Doe: doi:10.5555/second; also https://example.org/Paper.\n"
            "    First again: https://doi.org/10.1234/FIRST.\n")
    refs, warnings = detect_references(text)
    assert not warnings and len(refs) == 3
    assert {r.doi for r in refs if r.doi} == {"10.1234/first", "10.5555/second"}
    assert all("[^sources]" in {m.text for m in r.mentions} for r in refs)
    first = next(r for r in refs if r.doi == "10.1234/first")
    assert len(first.mentions) == 3
    assert_spans(text, refs)


def test_year_suffixes_disambiguate_same_author_year():
    text = ("Smith (2020a) and Smith (2020b).\n\n# References\n"
            "Smith, J. (2020a). An early study. Journal.\n"
            "Smith, J. (2020b). A later study. Journal.\n")
    refs, _ = detect_references(text)
    assert len(refs) == 2
    assert refs[0].mentions[0].text == "Smith (2020a)"
    assert refs[1].mentions[0].text == "Smith (2020b)"


def test_unheaded_apa_reference_and_case_sensitive_url_paths():
    text = "Smith (2020) found it.\n\nSmith, J. (2020). A useful investigation of memories. Journal.\n"
    refs, _ = detect_references(text)
    assert len(refs) == 1 and len(refs[0].mentions) == 2
    assert refs[0].title == "A useful investigation of memories"
    refs, _ = detect_references("https://example.org/Paper and https://example.org/paper")
    assert len(refs) == 2


def test_duplicate_bibliography_entries_merge_by_doi_and_keep_labels():
    text = ("Repeated [1, 2].\n\n# References\n"
            "[1] Smith J. A useful investigation of memories. 2020. doi:10.1234/abc\n"
            "[2] Smith, J. (2020). A useful investigation of memories. https://doi.org/10.1234/ABC\n")
    refs, _ = detect_references(text)
    assert len(refs) == 1
    assert len(refs[0].mentions) == 3
    assert_spans(text, refs)


def test_import_limit_is_visible_and_reference_spans_are_bounded():
    text = "\n".join(f"10.1234/paper{i}" for i in range(510))
    refs, warnings = detect_references(text)
    assert len(refs) == 500
    assert any("500" in w for w in warnings)
    assert_spans(text, refs)
    long_text = "References\nSmith, J. (2020). " + "Long title " * 1000
    refs, warnings = detect_references(long_text)
    assert len(refs[0].raw) == 6000
    assert any("6,000" in w for w in warnings)
    assert_spans(long_text, refs)


def test_exact_doi_is_verified_and_does_not_mutate_input():
    requests = []
    def handler(request):
        requests.append(request)
        assert request.url.host == "api.crossref.org"
        return httpx.Response(200, json={"message": item()})
    ref = ArticleReference(id="r", raw="doi:10.1234/ABC", doi="10.1234/ABC")
    original = ref.model_dump()
    result, log = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "matched"
    assert result.match_method == "doi"
    assert result.candidates[0].metadata.doi == "10.1234/abc"
    assert ref.model_dump() == original
    result.candidates[0].metadata.title = "Edited locally"
    assert not ref.candidates
    assert len(requests) == 1 and log[0]["retrieved"] == 1


def test_exact_doi_can_fall_back_to_openalex():
    def handler(request):
        if request.url.host == "api.openalex.org":
            assert request.url.params["filter"] == "doi:10.1234/abc"
            return httpx.Response(200, json={"results": [{"id": "https://openalex.org/W123", "doi": "https://doi.org/10.1234/abc", "title": "A useful investigation of memories", "publication_year": 2020}], "meta": {"count": 1}})
        return empty_response(request)
    ref = ArticleReference(id="r", raw="10.1234/abc", doi="10.1234/abc")
    result, log = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "matched"
    assert result.candidates[0].metadata.openalex_id == "W123"
    assert [entry["status"] for entry in log] == ["not_found", "ok"]


def test_bibliographic_lookup_uses_specific_query_and_corroborating_fields():
    def handler(request):
        assert request.url.host == "api.crossref.org"
        assert "query.bibliographic" in request.url.params
        assert "query" not in request.url.params
        assert request.url.params["rows"] == "5"
        return httpx.Response(200, json={"message": {"items": [item()]}})
    ref = ArticleReference(id="r", raw="Smith, J. (2020). A useful investigation of memories.",
                           title="A useful investigation of memories", authors=["Smith"], year=2020)
    result, log = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "matched" and result.match_method == "bibliographic"
    assert len(log) == 1


def test_ambiguous_distinct_papers_are_retained_for_review():
    def handler(request):
        if request.url.host == "api.crossref.org" and request.url.path == "/works":
            return httpx.Response(200, json={"message": {"items": [item(), item(identifier="10.1234/different")]}})
        return empty_response(request)
    ref = ArticleReference(id="r", raw="Smith, J. (2020). A useful investigation of memories.",
                           title="A useful investigation of memories", authors=["Smith"], year=2020)
    result, _ = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "ambiguous"
    assert len(result.candidates) == 2
    assert result.source_id == "" and result.record_id == ""


@pytest.mark.parametrize("changed", [{"title": "A totally unrelated paper about volcanism"}, {"authors": ["Jones"]}, {"year": 2010}, {"pmid": "99999"}])
def test_identifier_does_not_override_conflicting_citation_metadata(changed):
    def handler(request):
        if request.url.host == "api.crossref.org" and request.url.path != "/works":
            return httpx.Response(200, json={"message": item()})
        if request.url.host == "eutils.ncbi.nlm.nih.gov":
            return httpx.Response(200, content=b"<PubmedArticleSet></PubmedArticleSet>")
        return empty_response(request)
    values = {"id": "r", "raw": "A cited reference", "doi": "10.1234/abc", "title": "A useful investigation of memories", "authors": ["Smith"], "year": 2020}
    values.update(changed)
    # A missing secondary identifier in provider metadata is unknown, not a conflict.
    if "pmid" in changed:
        values["doi"] = "10.1234/wrong"
    result, _ = resolve_reference(ArticleReference(**values), ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "ambiguous"
    assert len(result.candidates) >= 1


def test_author_year_only_never_autoconfirms_search_first_result():
    def handler(request):
        if request.url.host == "api.crossref.org":
            return httpx.Response(200, json={"message": {"items": [item()]}})
        return empty_response(request)
    ref = ArticleReference(id="r", raw="Smith (2020)", authors=["Smith"], year=2020)
    result, _ = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "ambiguous" and result.candidates


def test_provider_failure_differs_from_completed_no_match():
    ref = ArticleReference(id="r", raw="10.1234/missing", doi="10.1234/missing")
    missing, log = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(empty_response)))
    assert missing.status == "not_found"
    def unavailable(request):
        return httpx.Response(429, headers={"Retry-After": "100"})
    failed, log = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(unavailable)))
    assert failed.status == "unavailable"
    assert all(entry["status"] == "unavailable" for entry in log)


def test_web_url_and_unknown_key_do_not_trigger_scholarly_queries():
    def no_network(request):
        raise AssertionError("These references must not query an external provider")
    net = ScholarlyClient(transport=httpx.MockTransport(no_network))
    web, log = resolve_reference(ArticleReference(id="w", raw="A web link", url="https://example.org/article"), net)
    assert web.match_method == "web_url" and web.url == "https://example.org/article" and not log
    key, log = resolve_reference(ArticleReference(id="k", raw="@unlisted", label="unlisted"), net)
    assert key.status == "not_found" and key.match_method == "incomplete_reference" and not log


def test_successful_lookup_cache_avoids_repeated_requests(tmp_path):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"message": item()})
    store = Store(tmp_path)
    net = ScholarlyClient(transport=httpx.MockTransport(handler))
    ref = ArticleReference(id="r", raw="10.1234/abc", doi="10.1234/abc")
    first, _ = resolve_reference(ref, net, store)
    second, logs = resolve_reference(ref, net, store)
    assert first.status == second.status == "matched"
    assert len(calls) == 1 and logs[0]["cached"] is True


def test_pubmed_identifier_lookup_and_malformed_xml():
    xml = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>12345</PMID>
    <Article><ArticleTitle>Verified PubMed title</ArticleTitle></Article></MedlineCitation>
    </PubmedArticle></PubmedArticleSet>"""
    def handler(request):
        assert request.url.params["id"] == "12345"
        return httpx.Response(200, content=xml)
    ref = ArticleReference(id="r", raw="PMID: 12345", pmid="12345")
    result, _ = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(handler)))
    assert result.status == "matched" and result.match_method == "pmid"
    malformed, _ = resolve_reference(ref, ScholarlyClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"<invalid"))))
    assert malformed.status == "unavailable"


def test_invalid_identifier_and_malformed_provider_data_do_not_confirm():
    def no_network(request):
        raise AssertionError("Invalid identifiers must not be sent upstream")
    result, log = resolve_reference(ArticleReference(id="r", raw="bad", pmid="123OR456"), ScholarlyClient(transport=httpx.MockTransport(no_network)))
    assert result.status == "ambiguous" and result.match_method == "invalid_identifier" and not log
    def malformed(request):
        if request.url.host == "api.crossref.org":
            return httpx.Response(200, json={"message": []})
        return empty_response(request)
    result, _ = resolve_reference(ArticleReference(id="r", raw="Smith 2020", authors=["Smith"], year=2020), ScholarlyClient(transport=httpx.MockTransport(malformed)))
    assert result.status == "unavailable"
