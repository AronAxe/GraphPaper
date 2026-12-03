"""Provider contracts, truthful evidence scope, and safe cross-provider identity."""
import json

import httpx
import pytest

from graphpaper import __version__
from graphpaper.science_models import ResearchAuthor, ResearchPlan, ScholarlyMeta
from graphpaper.scholarly import (
    ScholarlyClient, find_record, inverted_abstract, merge_records, numeric_id,
    parse_crossref, parse_europe, parse_openalex, parse_semantic, plain_query, record,
)
from .test_scholarly_research import PUBMED


def openalex_work(**changes):
    work = {
        'id': 'https://openalex.org/W1234567890',
        'title': 'A synthetic study of sleep and memory consolidation',
        'doi': 'https://doi.org/10.9999/EXAMPLE',
        'ids': {'pmid': 'https://pubmed.ncbi.nlm.nih.gov/123/',
                'pmcid': 'https://www.ncbi.nlm.nih.gov/pmc/articles/PMC456/'},
        'publication_year': 2024,
        'authorships': [{'author': {'display_name': 'Alex Example'}}],
        'primary_location': {'source': {'display_name': 'Synthetic Journal'},
                             'landing_page_url': 'https://example.org/article'},
        'best_oa_location': {'is_oa': True, 'pdf_url': 'https://example.org/paper.pdf'},
        'open_access': {'is_oa': True, 'oa_url': 'https://example.org/article'},
        'biblio': {'volume': '2', 'issue': '3', 'first_page': '5', 'last_page': '9'},
        'abstract_inverted_index': {'Memory': [0, 3], 'is': [1], 'uncertain.': [2, 4]},
        'keywords': [{'display_name': 'memory'}],
        'cited_by_count': 17,
        'type': 'article', 'is_retracted': False,
    }
    work.update(changes)
    return work


class Vault:
    def get(self, name):
        return {'openalex': 'private-openalex-key', 'ncbi': 'private-ncbi-key',
                'semantic_scholar': 'private-semantic-key'}.get(name, '')


def test_openalex_search_uses_bearer_and_real_bibliography_without_fulltext_claim():
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'meta': {'count': 12}, 'results': [openalex_work()]})
    rows, log = ScholarlyClient(Vault(), transport=httpx.MockTransport(handler)).search(
        'openalex', 'sleep AND memory', ResearchPlan(year_from=2020, year_to=2026, open_access_only=True))
    request = requests[0]
    assert request.headers['Authorization'] == 'Bearer private-openalex-key'
    assert 'api_key' not in request.url.params
    assert request.url.params['search'] == 'sleep AND memory'
    assert request.url.params['filter'] == 'publication_year:2020-2026,open_access.is_oa:true'
    assert request.headers['User-Agent'].startswith('GraphPaper/' + __version__)
    row = rows[0]
    assert row.metadata.doi == '10.9999/example'
    assert (row.metadata.openalex_id, row.metadata.pmid, row.metadata.pmcid) == ('W1234567890', '123', 'PMC456')
    assert row.metadata.authors[0].family == 'Example'
    assert row.abstract == 'Memory is uncertain. Memory uncertain.'
    assert row.metadata.content_scope == 'abstract'
    assert row.metadata.fulltext_url == 'https://example.org/paper.pdf'
    assert row.metadata.open_access and row.metadata.citations == 17
    assert log['truncated'] and log['total_hits'] == 12
    assert 'private-' not in json.dumps(log)


def test_openalex_semantic_contract_is_bounded_and_logs_transformations():
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'meta': {'count': 1}, 'results': [openalex_work()]})
    _, log = ScholarlyClient(transport=httpx.MockTransport(handler)).search(
        'openalex', 'a' * 2500, ResearchPlan(search_mode='semantic', per_database=100, year_from=2020))
    params = requests[0].url.params
    assert len(params['search.semantic']) == 2000
    assert params['per_page'] == '50' and 'search' not in params
    assert log['limit'] == 50 and log['requested_limit'] == 100
    assert log['search_mode'] == 'semantic' and len(log['query_transformations']) == 2
    assert 'Authorization' not in requests[0].headers


def test_openalex_http_200_timeout_is_explicitly_incomplete():
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={
        'meta': {'count': 1, 'timed_out': True}, 'results': [openalex_work()]}))
    rows, log = ScholarlyClient(transport=transport).search('openalex', 'memory', ResearchPlan())
    assert len(rows) == 1 and log['incomplete'] and log['truncated']
    assert any('incomplete' in warning for warning in log['warnings'])


@pytest.mark.parametrize('bad', [
    {'word': [10**12]}, {'word': [-1]}, {'word': [True]}, {'word': ['0']},
    {'word': [0, 2]}, {'first': [0], 'other': [0]}, {'word': {}}, ['not-an-index'],
])
def test_invalid_abstract_index_never_allocates_by_position_or_invents_text(bad):
    warnings = []
    rows = parse_openalex({'results': [openalex_work(abstract_inverted_index=bad)]}, warnings)
    assert len(rows) == 1
    assert rows[0].abstract == '' and rows[0].metadata.content_scope == 'metadata'
    assert warnings


def test_oversized_abstract_is_omitted_as_a_whole():
    warnings = []
    assert inverted_abstract({'x' * 2000: list(range(100))}, warnings) == ''
    assert warnings


def test_openalex_oa_landing_page_is_not_claimed_as_a_fulltext_download():
    row = parse_openalex({'results': [openalex_work(best_oa_location={
        'is_oa': True, 'landing_page_url': 'https://example.org/landing'})]})[0]
    assert row.metadata.open_access
    assert row.metadata.fulltext_url == ''
    assert row.metadata.content_scope == 'abstract'


@pytest.mark.parametrize('value,kind,expected', [
    ('W1234567890', 'openalex', 'W1234567890'),
    ('https://openalex.org/W1234567890', 'openalex', 'W1234567890'),
    ('https://evil.example/W1234567890', 'openalex', ''),
    ('https://pubmed.ncbi.nlm.nih.gov/123/', 'pmid', '123'),
    ('https://evil.example/123', 'pmid', ''),
    ('https://pmc.ncbi.nlm.nih.gov/articles/PMC123/', 'pmcid', 'PMC123'),
    ('123', 'pmcid', 'PMC123'),
    ('../../private', 'arxiv', ''),
    ('hep-th/9901001v2', 'arxiv', 'hep-th/9901001v2'),
    ('a' * 40, 'semantic_scholar', 'a' * 40),
    ('../../123', 'semantic_scholar', ''),
])
def test_provider_identifiers_accept_only_known_forms(value, kind, expected):
    assert numeric_id(value, kind) == expected


@pytest.mark.parametrize('parse,body', [
    (parse_openalex, {'results': [None, 42, {'title': {}}, openalex_work()]}),
    (parse_semantic, {'data': [None, 42, {'title': {}}, {'title': 'Valid result'}]}),
    (parse_crossref, {'message': {'items': [None, 42, {'title': []}, {'title': ['Valid result']}]}}),
    (parse_europe, {'resultList': {'result': [None, 42, {'title': {}}, {'title': 'Valid result'}]}}),
])
def test_one_malformed_record_does_not_discard_usable_results(parse, body):
    warnings = []
    assert len(parse(body, warnings)) == 1
    assert any('Skipped 3' in warning for warning in warnings)


def test_semantic_scholar_uses_documented_year_range_and_plain_query():
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'total': 1, 'data': [{
            'paperId': 'a' * 40, 'title': 'Paper', 'year': 2024,
            'isOpenAccess': True, 'citationCount': 3,
            'openAccessPdf': {'url': 'https://example.org/paper.pdf'}}]})
    rows, log = ScholarlyClient(Vault(), transport=httpx.MockTransport(handler)).search(
        'semantic_scholar', '(sleep-dependent AND memory) NOT (cancer OR mice)',
        ResearchPlan(year_from=2020, year_to=2026, open_access_only=True))
    params = requests[0].url.params
    assert params['year'] == '2020-2026'
    assert params['query'] == 'sleep dependent memory'
    assert 'openAccessPdf' in params and params['openAccessPdf'] == ''
    assert rows[0].metadata.semantic_scholar_id == 'a' * 40
    assert requests[0].headers['x-api-key'] == 'private-semantic-key'
    assert log['query_transformations'] and 'private-' not in json.dumps(log)


@pytest.mark.parametrize('query,expected', [
    ('memory AND sleep NOT cancer', 'memory sleep'),
    ('memory NOT (cancer OR (mice AND surgery)) AND sleep', 'memory sleep'),
    ('"memory formation"[Title/Abstract] OR sleep-dependent', 'memory formation sleep dependent'),
    ('all:memory AND ti:sleep', 'memory sleep'),
])
def test_plain_relevance_query_never_promotes_negated_terms(query, expected):
    assert plain_query(query) == expected


def test_pubmed_query_grouping_translation_and_access_filter():
    requests = []
    def handler(request):
        requests.append(request)
        if request.url.path.endswith('esearch.fcgi'):
            return httpx.Response(200, json={'esearchresult': {'count': '1', 'idlist': ['123'],
                'querytranslation': '("memory"[MeSH Terms] OR "sleep"[MeSH Terms])',
                'warninglist': {'phrasesnotfound': ['unmatched phrase']}}})
        return httpx.Response(200, content=PUBMED)
    rows, log = ScholarlyClient(Vault(), transport=httpx.MockTransport(handler)).search(
        'pubmed', 'memory OR sleep', ResearchPlan(year_from=2020, open_access_only=True))
    actual = requests[0].url.params['term']
    assert actual.startswith('((memory OR sleep) AND (')
    assert actual.endswith(') AND free full text[sb]')
    assert requests[0].url.params['api_key'] == 'private-ncbi-key'
    assert rows[0].metadata.open_access
    assert 'MeSH' in log['translated_query']
    assert any('unmatched phrase' in warning for warning in log['warnings'])
    assert 'private-ncbi-key' not in json.dumps(log)


def test_europe_pmc_groups_query_and_applies_open_access_filter():
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={'hitCount': 1, 'resultList': {'result': [{
            'title': 'Paper', 'id': '123', 'source': 'MED', 'isOpenAccess': 'Y'}]}})
    rows, log = ScholarlyClient(transport=httpx.MockTransport(handler)).search(
        'europe_pmc', 'memory OR sleep', ResearchPlan(year_to=2026, open_access_only=True))
    assert requests[0].url.params['query'].startswith('((memory OR sleep) AND FIRST_PDATE:')
    assert requests[0].url.params['query'].endswith(') AND OPEN_ACCESS:Y')
    assert rows[0].metadata.open_access and rows[0].metadata.pmid == '123'
    assert log['filters']['open_access_only']


def test_crossref_unknown_access_is_not_treated_as_open():
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={'message': {
        'total-results': 1, 'items': [{'title': ['Paper'], 'DOI': '10.9999/paper',
            'license': [{'URL': 'https://example.org/some-license'}]}]}}))
    rows, log = ScholarlyClient(transport=transport).search('crossref', 'memory', ResearchPlan(open_access_only=True))
    assert not rows and log['filtered_open_access'] == 1
    assert any('does not reliably establish' in warning for warning in log['warnings'])


def test_crossref_public_search_is_paced_to_one_request_per_second(monkeypatch):
    import graphpaper.scholarly as scholarly
    monkeypatch.setitem(scholarly._LAST, 'crossref', 100.0)
    monkeypatch.setattr(scholarly.time, 'monotonic', lambda: 100.1)
    client = ScholarlyClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b'ok')))
    pauses = []
    monkeypatch.setattr(client, 'pause', pauses.append)
    assert client.get('crossref', 'https://api.crossref.org/works') == b'ok'
    assert 0.9 <= pauses[0] <= 1.1


def test_throttle_retries_once_and_records_partial_service_event():
    requests = []
    def handler(request):
        requests.append(request)
        if len(requests) == 1:return httpx.Response(429, headers={'Retry-After': '1'})
        return httpx.Response(200, json={'meta': {'count': 1}, 'results': [openalex_work()]})
    rows, log = ScholarlyClient(transport=httpx.MockTransport(handler)).search('openalex', 'memory', ResearchPlan())
    assert len(requests) == 2 and len(rows) == 1
    assert any('retry after HTTP 429' in warning for warning in log['warnings'])


def test_long_retry_after_does_not_retry_early_or_block_the_search():
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(429, headers={'Retry-After': '3600'})
    with pytest.raises(ValueError, match='rate-limited'):
        ScholarlyClient(transport=httpx.MockTransport(handler)).search('openalex', 'memory', ResearchPlan())
    assert len(requests) == 1


@pytest.mark.parametrize('exception', [httpx.ConnectError, httpx.ReadTimeout])
def test_transport_errors_never_expose_secret_request_urls(exception):
    def handler(request):
        raise exception('Failed URL ' + str(request.url), request=request)
    with pytest.raises(ValueError) as failure:
        ScholarlyClient(Vault(), transport=httpx.MockTransport(handler)).search('pubmed', 'memory', ResearchPlan())
    assert 'private-ncbi-key' not in str(failure.value)
    assert 'api_key' not in str(failure.value) and 'https://' not in str(failure.value)


@pytest.mark.parametrize('payload', [b'not json', b'[]', b'{}', b'{"meta":{},"results":{}}'])
def test_invalid_responses_are_not_reported_as_successful_zero_hits(payload):
    client = ScholarlyClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=payload)))
    with pytest.raises(ValueError):client.search('openalex', 'memory', ResearchPlan())


def make_record(**changes):
    data = {'title': 'A sufficiently distinctive title about memory and sleep', 'year': 2024,
            'authors': [ResearchAuthor(family='Example', given='Alex')], 'doi': '10.9999/first'}
    data.update(changes)
    return record(ScholarlyMeta(**data), 'Original abstract.')


def test_crossprovider_merge_preserves_imported_reviewed_text_and_maps_canonical_id():
    prior = make_record(metadata_sources=['pubmed'], pmid='123')
    prior.source_id = 'S4';prior.decision = 'include';prior.reason = 'Reviewed by author'
    prior.metadata.content_scope = 'full_text';prior.metadata.journal = 'Reviewed Journal'
    incoming = make_record(metadata_sources=['openalex'], openalex_id='W1234', pmid='123',
                           journal='Different provider journal', retracted=True, open_access=True)
    incoming.abstract = 'A much longer alternative abstract that must not overwrite reviewed text.'
    merged, duplicates = merge_records([prior], [incoming])
    assert duplicates == 1 and len(merged) == 1
    canonical = merged[0]
    assert canonical.id == prior.id and canonical.source_id == 'S4'
    assert canonical.decision == 'include' and canonical.reason == 'Reviewed by author'
    assert canonical.abstract == 'Original abstract.' and canonical.metadata.content_scope == 'full_text'
    assert canonical.metadata.journal == 'Reviewed Journal'
    assert canonical.metadata.retracted and canonical.metadata.openalex_id == 'W1234'
    assert find_record(merged, incoming) is canonical
    assert prior.metadata.openalex_id == '' and not prior.metadata.retracted


def test_identical_title_and_year_do_not_merge_conflicting_dois():
    first, second = make_record(), make_record(doi='10.9999/second')
    rows, count = merge_records([first], [second])
    assert len(rows) == 2 and count == 0
    assert find_record(rows, second).metadata.doi == '10.9999/second'


def test_ambiguous_titles_without_identifiers_do_not_merge_different_authors():
    first = make_record(doi='')
    second = make_record(doi='', authors=[ResearchAuthor(family='Other', given='Bea')])
    rows, count = merge_records([first], [second])
    assert len(rows) == 2 and count == 0 and rows[0].id != rows[1].id
    assert find_record(rows, second).metadata.authors[0].family == 'Other'


def test_conflicting_secondary_ids_keep_unique_stable_record_ids():
    first, second = make_record(pmid='123'), make_record(pmid='456')
    rows, count = merge_records([first], [second])
    assert len(rows) == 2 and count == 0
    assert len({row.id for row in rows}) == 2
    assert find_record(rows, second).metadata.pmid == '456'
    again, duplicates = merge_records(rows, [second])
    assert len(again) == 2 and duplicates == 1
    assert [row.id for row in again] == [row.id for row in rows]


def test_no_input_records_are_mutated_and_new_provider_ids_deduplicate():
    first = make_record(doi='', openalex_id='W1234')
    incoming = make_record(doi='', openalex_id='W1234', semantic_scholar_id='a' * 40)
    rows, count = merge_records([first], [incoming])
    assert len(rows) == 1 and count == 1
    assert rows[0].metadata.semantic_scholar_id == 'a' * 40
    assert first.metadata.semantic_scholar_id == ''
    rows[0].abstract = 'Changed locally'
    assert incoming.abstract == 'Original abstract.'


@pytest.mark.parametrize('relations,expected', [
    ({'update-to': [{'DOI': '10.9999/original', 'type': 'retraction'}]}, False),
    ({'updated-by': [{'DOI': '10.9999/notice', 'type': 'retraction'}]}, True),
    ({'update-to': [{'DOI': '10.9999/this-paper', 'type': 'retraction'}]}, True),
    ({'updated-by': [{'DOI': '10.9999/correction', 'type': 'correction'}]}, False),
    ({'updated-by': [{'DOI': '10.9999/concern', 'type': 'expression-of-concern'}]}, False),
    ({}, False),
])
def test_crossref_retraction_direction_flags_original_not_its_notice(relations, expected):
    item = {'DOI': '10.9999/this-paper', 'title': ['Synthetic paper'], **relations}
    row = parse_crossref({'message': {'items': [item]}})[0]
    assert row.metadata.retracted is expected


def test_live_smoke_runs_bounded_keyword_and_semantic_cases_without_keys(tmp_path, monkeypatch):
    import scripts.check_scholarly as live
    cases = []
    class FakeClient:
        def __init__(self, *args, **kwargs):
            assert not args and not kwargs  # No vault, key, or model client.
        def search(self, db, query, plan):
            cases.append((db, query, plan.search_mode, plan.per_database))
            return [make_record()], {'query': query, 'total_hits': 12, 'truncated': True}
    monkeypatch.setattr(live, 'ScholarlyClient', FakeClient)
    out = tmp_path / 'live.json'
    monkeypatch.setattr(live.sys, 'argv', ['check_scholarly.py', '--semantic', '--out', str(out)])
    live.main()
    report = json.loads(out.read_text())
    assert report['ok'] and report['successful_checks'] == 7
    assert not report['api_keys_used'] and not report['live_models']
    assert len(cases) == 7 and all(case[3] == 2 for case in cases)
    assert {case[0] for case in cases if case[2] == 'keywords'} == set(live.NAMES)
    assert [(db, mode) for db, _, mode, _ in cases if mode == 'semantic'] == [('openalex', 'semantic')]


def test_live_smoke_does_not_count_http_success_with_zero_records(tmp_path, monkeypatch):
    import scripts.check_scholarly as live
    class EmptyClient:
        def search(self, db, query, plan):
            return [], {'query': query, 'total_hits': 0, 'truncated': False}
    monkeypatch.setattr(live, 'ScholarlyClient', EmptyClient)
    out = tmp_path / 'empty.json'
    monkeypatch.setattr(live.sys, 'argv', ['check_scholarly.py', '--out', str(out)])
    with pytest.raises(SystemExit) as failure:
        live.main()
    report = json.loads(out.read_text())
    assert failure.value.code == 1 and not report['ok']
    assert report['successful_checks'] == 0
    assert all(not case['ok'] for case in report['checks'])


def test_live_smoke_error_output_redacts_urls_tokens_and_api_keys():
    from scripts.check_scholarly import sanitized_error
    error = ValueError('Failed https://example.org/?api_key=SECRET1 api_key=SECRET2 Authorization: Bearer SECRET3')
    result = sanitized_error(error)
    assert 'SECRET' not in result and 'https://' not in result
