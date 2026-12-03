"""Behavioral discovery checks. Fixtures are synthetic, never real scholarship."""
import copy
import json

import httpx
import pytest

from graphpaper.discovery import plan_sources, rank_sources, search_sources
from graphpaper.models import Project, Settings, Source
from graphpaper.pipeline import Job
from graphpaper.providers import Cancelled, ProviderError
from graphpaper.science import record_source
from graphpaper.science_models import ResearchPlan, ScholarlyMeta
from graphpaper.scholarly import record, stamp
from graphpaper.storage import Store
from .science_fixtures import ScienceClients
from .test_system_one_workflow import answer


def paper(index=1, **metadata):
    values = {'title': f'Synthetic discovery fixture {index}', 'year': 2024,
              'doi': f'10.9999/discovery-{index}', 'metadata_sources': ['openalex'],
              'content_scope': 'abstract', 'open_access': True}
    values.update(metadata)
    return record(ScholarlyMeta(**values), 'Synthetic fixture only. A reported memory effect was uncertain; this is not a real paper.')


class Scholar:
    calls = []
    failure = None
    rows = None

    def __init__(self, *args):
        pass

    def search(self, database, query, plan):
        self.calls.append((database, query, plan.search_mode, plan.year_from))
        if self.failure == database:
            raise httpx.ConnectError('Cannot connect to https://provider.example/search?api_key=SECRET_VALUE')
        rows = copy.deepcopy(self.rows) if self.rows is not None else [paper()]
        for row in rows:
            row.metadata.metadata_sources = [database]
        return rows, {'database': database, 'query': query, 'requested_query': query,
                      'total_hits': len(rows), 'retrieved': len(rows), 'limit': plan.per_database,
                      'truncated': False, 'searched_at': stamp(), 'status': 'ok', 'error': ''}


class Client(ScienceClients):
    scholarly_factory = Scholar

    def __init__(self, settings=None, *, judge=None):
        super().__init__(settings or Settings(model='', allow_cloud=True, jev_provider='off'))
        self.judge = judge
        self.system_one_store = None

    def decide(self, state, questions):
        self.calls.append(('decide', state, questions))
        if self.judge:
            return {key: self.judge(state, key, question) for key, question in questions.items()}
        return {key: answer(question, .1 if key.endswith('different_terms') or key.endswith('leading') else .9)
                for key, question in questions.items()}


@pytest.fixture(autouse=True)
def reset_scholar():
    Scholar.calls = []
    Scholar.failure = None
    Scholar.rows = None


def project(mode='science', **plan):
    p = Project(mode=mode)
    p.brief.direction = 'Preserve this existing writing brief.'
    p.research.plan = ResearchPlan(question='Does sleep improve memory?', databases=['openalex', 'pubmed'], **plan)
    return p


@pytest.mark.parametrize('mode', ['science', 'nonfiction', 'polemic', 'fiction'])
def test_basic_search_all_modes_has_no_model_calls_and_preserves_writing(mode):
    p = project(mode)
    p.sources = [Source(id='S1', title='Existing material', text='Keep this original.')]
    c = Client()
    search_sources(p, c, None, Job(p.id, 'source-search'))
    assert not c.calls
    assert len(Scholar.calls) == 2
    assert len(p.research.records) == 1
    assert set(p.research.records[0].metadata.metadata_sources) == {'openalex', 'pubmed'}
    assert p.research.records[0].decision == 'unscreened'
    assert len(p.sources) == 1 and p.sources[0].text == 'Keep this original.'
    assert p.brief.direction == 'Preserve this existing writing brief.'
    assert p.research.discovery['result_count'] == 1
    assert p.research.discovery['status'] == 'complete'


def test_provider_override_is_not_repeated_for_each_generic_query():
    p = project(queries=['memory sleep', 'sleep learning'], database_queries={'pubmed': 'sleep[MeSH Terms]'})
    search_sources(p, Client(), None, Job(p.id, 'source-search'))
    assert len(Scholar.calls) == 3
    assert sum(db == 'pubmed' for db, *_ in Scholar.calls) == 1


def test_provider_failure_keeps_successes_and_does_not_leak_request_keys():
    p = project()
    Scholar.failure = 'pubmed'
    search_sources(p, Client(), None, Job(p.id, 'source-search'))
    assert len(p.research.records) == 1
    assert p.research.discovery['status'] == 'partial'
    assert p.research.discovery['successful_searches'] == 1
    exported = p.model_dump_json()
    assert 'ConnectError' in exported
    assert 'SECRET_VALUE' not in exported and 'provider.example' not in exported


def test_all_provider_failures_are_explicit_and_previous_library_survives():
    p = project()
    p.research.plan.databases = ['pubmed']
    p.research.records = [paper(9)]
    Scholar.failure = 'pubmed'
    search_sources(p, Client(), None, Job(p.id, 'source-search'))
    assert p.research.discovery['status'] == 'failed'
    assert p.research.discovery['result_ids'] == []
    assert len(p.research.records) == 1


def test_exact_search_cache_avoids_api_calls_but_preserves_new_log_provenance(tmp_path):
    p = project()
    store = Store(tmp_path)
    search_sources(p, Client(), store, Job(p.id, 'source-search'))
    original_ids = set(p.research.discovery['search_ids'])
    search_sources(p, Client(), store, Job(p.id, 'source-search'))
    assert len(Scholar.calls) == 2
    assert all(log['cache_hit'] for log in p.research.searches[-2:])
    assert not original_ids.intersection(p.research.discovery['search_ids'])
    assert len(p.research.records[0].searches) == 4
    p.research.plan.year_from = 2020
    search_sources(p, Client(), store, Job(p.id, 'source-search'))
    assert len(Scholar.calls) == 4


def test_existing_included_source_text_and_screening_survive_duplicate_results():
    p = project()
    r = paper()
    r.decision = 'include'
    r.reason = 'Human reviewed'
    p.research.records = [r]
    s = record_source(p, r)
    s.text = 'User-supplied complete manuscript must stay intact.'
    s.scholarly.content_scope = r.metadata.content_scope = 'full_text'
    search_sources(p, Client(), None, Job(p.id, 'source-search'))
    assert len(p.sources) == 1
    assert p.sources[0].text == 'User-supplied complete manuscript must stay intact.'
    assert p.research.records[0].reason == 'Human reviewed'
    assert p.research.records[0].decision == 'include'
    assert p.research.records[0].source_id == s.id


def test_filters_are_deterministic_and_unknown_oa_is_not_claimed_open():
    p = project(year_from=2020, open_access_only=True, preprints=False)
    Scholar.rows = [paper(), paper(2, year=None), paper(3, open_access=None), paper(4, preprint=True)]
    search_sources(p, Client(), None, Job(p.id, 'source-search'))
    assert len(p.research.records) == 1
    assert all(log['filtered_by_plan'] == 3 for log in p.research.searches)


def test_library_capacity_keeps_new_provenance_without_losing_valid_results():
    p = project()
    p.research.records = [paper(i) for i in range(600)]
    Scholar.rows = [paper(1), paper(800)]
    search_sources(p, Client(), None, Job(p.id, 'source-search'))
    assert len(p.research.records) == 600
    assert len(p.research.discovery['result_ids']) == 1
    assert all(log['omitted_at_library_limit'] == 1 for log in p.research.searches)
    assert any('600-paper' in warning for warning in p.research.discovery['warnings'])


def test_smart_search_without_jev_keeps_raw_results_and_explains_fallback():
    p = project()
    c = Client()
    search_sources(p, c, None, Job(p.id, 'source-smart-search'), smart=True)
    assert not c.calls
    assert p.research.discovery['smart']['status'] == 'off'
    assert p.research.discovery['ranking'][p.research.records[0].id]['relevance'] is None
    assert 'JEV is not connected' in ' '.join(p.research.discovery['warnings'])


def test_smart_search_uses_typed_relevance_without_generating_or_importing_papers():
    p = project()
    Scholar.rows = [paper(1), paper(2)]
    c = Client(Settings(model='', allow_cloud=True, jev_provider='typesafe'))
    search_sources(p, c, None, Job(p.id, 'source-smart-search'), smart=True)
    assert all(call[0] == 'decide' for call in c.calls)
    assert p.research.discovery['smart']['assessed'] == 2
    assert not p.sources and all(r.decision == 'unscreened' for r in p.research.records)
    assert all(len(call[1]['candidates']) <= 80 for call in c.calls)
    assert p.system_one['decisions'][0]['stage'] == 'source discovery relevance'


def test_challenging_evidence_is_retained_and_can_rank_first():
    p = project()
    Scholar.rows = [paper(1), paper(2)]
    def judge(state, key, q):
        if key.endswith('perspective'):
            selected = 'challenges'
            return {'type': 'choice', 'choice': selected, 'confidence': 1,
                    'probabilities': {name: float(name == selected) for name in q['criteria']}}
        return answer(q, .98 if key.startswith('c1_') else .1)
    c = Client(Settings(allow_cloud=True, jev_provider='typesafe'), judge=judge)
    search_sources(p, c, None, Job(p.id, 'source-smart-search'), smart=True)
    best = p.research.discovery['ranked_ids'][0]
    assert best == paper(2).id
    assert p.research.discovery['ranking'][best]['perspective'] == 'challenges'
    assert len(p.research.discovery['result_ids']) == 2


def test_smart_followup_is_one_concrete_confident_meaning_search():
    p = project()
    c = Client(Settings(allow_cloud=True, jev_provider='typesafe'), judge=lambda s, k, q: answer(q, .95))
    search_sources(p, c, None, Job(p.id, 'source-smart-search'), smart=True)
    assert len(Scholar.calls) == 3
    assert sum(mode == 'semantic' for _, _, mode, _ in Scholar.calls) == 1
    assert p.research.discovery['smart']['followup']['status'] == 'ran'
    assert all(query == p.research.plan.question for _, query, _, _ in Scholar.calls)


@pytest.mark.parametrize('override', [{'queries': ['explicit Boolean AND plan']},
                                      {'database_queries': {'openalex': 'explicit query'}},
                                      {'search_mode': 'semantic'}])
def test_automatic_followup_respects_explicit_query_and_mode(override):
    p = project(**override)
    c = Client(Settings(allow_cloud=True, jev_provider='typesafe'), judge=lambda s, k, q: answer(q, .95))
    search_sources(p, c, None, Job(p.id, 'source-smart-search'), smart=True)
    assert len(Scholar.calls) == 2
    assert p.research.discovery['smart']['followup']['status'] == 'skipped'


def test_uncertain_choice_cannot_start_followup():
    p = project()
    def judge(state, key, q):
        if key.endswith('next_step'):
            return {'type': 'choice', 'choice': 'semantic', 'probabilities': {'semantic': .51, 'stop': .49}, 'confidence': .02}
        return answer(q, .95)
    search_sources(p, Client(Settings(allow_cloud=True, jev_provider='typesafe'), judge=judge), None,
                   Job(p.id, 'source-smart-search'), smart=True)
    assert len(Scholar.calls) == 2


def test_jev_provider_failure_never_erases_returned_records():
    class Broken(Client):
        def decide(self, *_):
            raise ProviderError('No JEV service available')
    p = project()
    search_sources(p, Broken(Settings(allow_cloud=True, jev_provider='typesafe')), None,
                   Job(p.id, 'source-smart-search'), smart=True)
    assert p.research.discovery['status'] == 'complete'
    assert p.research.discovery['smart']['status'] == 'unavailable'
    assert p.research.records and not p.sources


def test_ranking_cache_exact_context_and_no_author_preference_bias(tmp_path, monkeypatch):
    p = project()
    p.research.records = [paper()]
    c = Client(Settings(allow_cloud=True, jev_provider='typesafe'))
    c.system_one_store = Store(tmp_path)
    monkeypatch.setattr('graphpaper.s1_learning.guidance', lambda *args: (_ for _ in ()).throw(AssertionError('Writing preferences must not enter source relevance.')))
    rank_sources(p, c, Job(p.id, 'source-rank'))
    rank_sources(p, c, Job(p.id, 'source-rank'))
    assert len(c.calls) == 1
    assert p.system_one['decisions'][-1]['status'] == 'cached'
    p.research.plan.question = 'A different research question'
    rank_sources(p, c, Job(p.id, 'source-rank'))
    assert len(c.calls) == 2


def test_optional_query_planner_makes_no_database_calls_and_preserves_brief():
    p = project('polemic')
    c = Client()
    plan_sources(p, c, Job(p.id, 'source-plan'))
    assert not Scholar.calls
    assert p.research.plan.queries == ['memory AND sleep']
    assert p.brief.direction == 'Preserve this existing writing brief.'
    assert p.research.discovery['query_plan']['judgments'] == {}
    assert 'No databases' in p.research.discovery['query_plan']['note']


def test_query_planner_rejects_leading_queries_and_retains_original_topic():
    p = project()
    c = Client(Settings(allow_cloud=True, jev_provider='typesafe'), judge=lambda s, k, q: answer(q, .99))
    plan_sources(p, c, Job(p.id, 'source-plan'))
    assert p.research.plan.queries == [p.research.plan.question]
    assert not Scholar.calls


def test_cancellation_is_not_logged_as_a_database_failure():
    p = project()
    job = Job(p.id, 'source-search')
    job.cancel.set()
    with pytest.raises(Cancelled):
        search_sources(p, Client(), None, job)
    assert not Scholar.calls and not p.research.searches
