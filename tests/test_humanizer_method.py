"""Exercise the editing transaction with controlled provider responses, not quality scores."""
import json

import httpx
import pytest

from graphpaper.models import Project, PolishCandidate, Settings
from graphpaper.pipeline import Job
from graphpaper.polish import polish_draft
from graphpaper.providers import Cancelled, ProviderError, Clients
from graphpaper.secrets import Vault


def clean_audit(request):
    return {
        'needs_revision': False,
        'summary': 'No actionable patterns remain in this controlled example.',
        'remaining_patterns': [],
        'fidelity_issues': [],
        'reviewed_sections': [s['id'] for s in request['sections']],
    }


class Editor:
    def __init__(self, *, repair=False, bad_final=False, audit_change=None, cancel=None):
        self.calls = []
        self.repair = repair
        self.bad_final = bad_final
        self.audit_change = audit_change
        self.cancel = cancel

    def complete(self, system, user, **kwargs):
        request = json.loads(user)
        self.calls.append((system, request))
        stage = request.get('humanizer_stage')
        if stage == 'audit':
            audit = clean_audit(request)
            if self.repair:
                audit.update(needs_revision=True, remaining_patterns=[{
                    'pattern_id': 2, 'excerpt': 'Let that sink in.',
                    'reason': 'This closer repeats the preceding claim.',
                }])
            if self.audit_change:
                audit.update(self.audit_change)
            if self.cancel:
                self.cancel.set()
            return audit
        if kwargs.get('json_mode'):
            return {'meaning_preserved': True, 'stance_preserved': True,
                    'voice_preserved': True, 'summary': 'Controlled fidelity response.',
                    'warnings': [], 'improvements': []}
        answer = request['draft'].replace('It is important to note that ', '')
        if stage == 'final':
            answer = answer.replace(' Let that sink in.', '')
            if self.bad_final:
                answer += ' 9999'
        return answer


@pytest.mark.parametrize('mode', ['humanize', 'both'])
def test_residual_audit_drives_one_final_rewrite_and_checks_original(mode):
    original = 'It is important to note that both assays ran together in 2026 [S1]. Let that sink in.'
    p = Project(draft=original)
    editor = Editor(repair=True)
    polish_draft(p, editor, Job(p.id, mode), mode, 'Keep simultaneity and the factual scope.')
    assert p.draft == original
    assert p.polish.draft == 'both assays ran together in 2026 [S1].'
    stages = [r.get('humanizer_stage') for _, r in editor.calls]
    assert stages[:3] == ['rewrite', 'audit', 'final']
    assert stages.count('final') == 1
    assert editor.calls[-1][1]['original'] == original
    assert editor.calls[-1][1]['candidate'] == p.polish.draft
    assert p.polish.method['final_rewrite'] is True
    assert p.polish.method['audit']['remaining_patterns'][0]['pattern_id'] == 2
    assert p.polish.method['sections_reviewed'] == 1
    assert p.polish.method['version'] == '4.0.0'


def test_clean_audit_skips_extra_rewrite_and_covers_preamble_and_all_sections():
    original = 'An introduction.\n\n# First\n\nA concrete point.\n\n## Second\n\nAnother point.'
    p = Project(draft=original)
    editor = Editor()
    polish_draft(p, editor, Job(p.id, 'humanize'), 'humanize')
    assert p.polish.draft == original
    assert not any(r.get('humanizer_stage') == 'final' for _, r in editor.calls)
    assert p.polish.method['final_rewrite'] is False
    assert p.polish.method['sections_reviewed'] == p.polish.method['total_sections'] == 3
    assert 'first_draft' not in p.polish.method


@pytest.mark.parametrize('text', ['No.', 'This is shit.', 'Perhaps.'])
def test_short_unchanged_prose_is_a_valid_proposal(text):
    p = Project(draft=text)
    polish_draft(p, Editor(), Job(p.id, 'humanize'), 'humanize')
    assert p.draft == p.polish.draft == text


@pytest.mark.parametrize('change', [
    {'needs_revision': 'false'},
    {'needs_revision': True},
    {'reviewed_sections': []},
    {'reviewed_sections': [True]},
    {'needs_revision': True, 'remaining_patterns': [{'pattern_id': 27, 'excerpt': 'A concrete point.', 'reason': 'Invalid rule.'}]},
    {'needs_revision': True, 'remaining_patterns': [{'pattern_id': 1, 'excerpt': 'Words not in the candidate', 'reason': 'Invented excerpt.'}]},
    {'fidelity_issues': 'no issues'},
])
def test_invalid_or_incomplete_audit_does_not_replace_previous_proposal(change):
    p = Project(draft='A concrete point. It contains the complete argument.')
    previous = PolishCandidate(mode='deslop', original_hash='old', draft='Existing proposal.')
    p.polish = previous
    with pytest.raises(ProviderError, match='audit'):
        polish_draft(p, Editor(audit_change=change), Job(p.id, 'humanize'), 'humanize')
    assert p.polish is previous
    assert p.draft.startswith('A concrete point.')


def test_final_rewrite_cannot_introduce_protected_facts():
    p = Project(draft='Both assays ran together in 2026 [S1]. Let that sink in.')
    with pytest.raises(ProviderError, match='protected'):
        polish_draft(p, Editor(repair=True, bad_final=True), Job(p.id, 'humanize'), 'humanize')
    assert p.polish is None
    assert 'Let that sink in.' in p.draft


def test_cancel_after_audit_stops_before_final_rewrite():
    p = Project(draft='Both assays ran together in 2026 [S1]. Let that sink in.')
    job = Job(p.id, 'humanize')
    editor = Editor(repair=True, cancel=job.cancel)
    with pytest.raises(Cancelled):
        polish_draft(p, editor, job, 'humanize')
    assert p.polish is None
    assert len(editor.calls) == 2


def test_deslop_keeps_its_single_edit_and_fidelity_flow():
    p = Project(draft='It is important to note that a concrete argument remains.')
    editor = Editor()
    polish_draft(p, editor, Job(p.id, 'deslop'), 'deslop')
    assert len(editor.calls) == 2
    assert not p.polish.method


def test_old_proposal_loads_with_no_method_receipt():
    p = PolishCandidate.model_validate({'mode': 'humanize', 'original_hash': 'old', 'draft': 'Old text.'})
    assert p.method == {}


def actual_client(tmp_path, job, *, context_chars=16000, audit_change=None):
    """Exercise real context limits, JSON parsing, usage and job budget handling."""
    editor = Editor(audit_change=audit_change)
    def transport(request):
        payload = json.loads(request.content)
        result = editor.complete(payload['messages'][0]['content'], payload['messages'][1]['content'],
                                 json_mode='response_format' in payload)
        answer = json.dumps(result) if isinstance(result, dict) else result
        return httpx.Response(200, json={'choices': [{'message': {'content': answer}, 'finish_reason': 'stop'}]})
    settings = Settings(provider='openai-compatible', model='test', base_url='http://127.0.0.1:9999/v1',
                        jev_provider='off', context_chars=context_chars, max_calls=5)
    return Clients(settings, Vault(tmp_path), job, transport=httpx.MockTransport(transport)), editor


def test_short_manuscript_fits_the_smallest_supported_provider_context(tmp_path):
    p = Project(draft='No.')
    job = Job(p.id, 'humanize')
    client, editor = actual_client(tmp_path, job)
    polish_draft(p, client, job, 'humanize')
    assert p.polish.draft == p.draft == 'No.'
    assert job.usage['calls'] == len(editor.calls) == 3
    for _, request in editor.calls[:2]:
        assert len(request['patterns']) == 26
        assert request['author_voice']


def test_impossible_whole_text_audit_fails_before_any_paid_call(tmp_path):
    p = Project(draft='A concrete claim. ' * 3334)
    job = Job(p.id, 'humanize')
    client, editor = actual_client(tmp_path, job, context_chars=90000)
    with pytest.raises(ProviderError, match='complete humanizer audit cannot fit'):
        polish_draft(p, client, job, 'humanize')
    assert not editor.calls and job.usage['calls'] == 0
    assert p.polish is None


def test_additional_audit_request_respects_existing_call_budget(tmp_path):
    p = Project(draft='A complete concrete claim remains unchanged.')
    job = Job(p.id, 'humanize')
    job.usage['calls'] = 4
    client, editor = actual_client(tmp_path, job, context_chars=90000)
    with pytest.raises(ValueError, match='request budget'):
        polish_draft(p, client, job, 'humanize')
    assert len(editor.calls) == 1 and job.usage['calls'] == 5
    assert p.polish is None


def test_protected_heading_contents_do_not_hide_sections():
    p = Project(draft='A preface.\n\n# 2026\n\nA claim.\n\n# “A quoted title”\n\nAnother claim.')
    polish_draft(p, Editor(), Job(p.id, 'humanize'), 'humanize')
    assert p.polish.method['total_sections'] == p.polish.method['sections_reviewed'] == 3


def test_quotes_citations_and_code_survive_both_rewrite_stages():
    original = ('It is important to note that both assays ran together in 2026 [S1]. Let that sink in.\n\n'
                '“It is important to note that this quote is verbatim.”\n\n'
                '```text\nIt is important to note that code is preserved.\n```')
    p = Project(draft=original)
    polish_draft(p, Editor(repair=True), Job(p.id, 'humanize'), 'humanize')
    assert p.draft == original
    assert p.polish.draft.startswith('both assays ran together in 2026 [S1].')
    assert p.polish.draft.split('\n\n', 1)[1] == original.split('\n\n', 1)[1]
