"""Author actions must reach learning without a separate rating ceremony."""
import json
from types import SimpleNamespace

from graphpaper.models import Angle, Project, Settings
from graphpaper import s1_learning
from graphpaper.s1_routing import prepare_call


def project(app, *, voice='', count=2):
    p = Project(mode='polemic')
    p.voice_profile.library_id = voice
    p.angles = [Angle(id=f'a{i}', title=f'Angle {i}', thesis=f'Argument {i}',
                      scores={'craft':float(i % 2), 'novelty':.5, 'stance_fidelity':.95,
                              'reasoning_preserved':.95, 'voice_fidelity':.9, 'grounded':.9})
                for i in range(count)]
    app.state.store.create(p)
    return p


def status(client, p):
    response = client.get(f'/api/projects/{p.id}/system-one')
    assert response.status_code == 200, response.text
    return response.json()


def test_normal_angle_selection_records_one_preference_without_inventing_rejections(client, app):
    p = project(app)
    path = f'/api/projects/{p.id}'
    response = client.patch(path, json={'version':p.version, 'selected_angle':'a1'})
    assert response.status_code == 200, response.text
    rows = status(client, p)['feedback']
    assert [(r['candidate_id'], r['label']) for r in rows] == [('a1', 1)]
    assert rows[0]['features']['craft'] == 1
    repeated = client.patch(path, json={'version':response.json()['version'], 'selected_angle':'a1'})
    assert repeated.status_code == 200
    assert len(status(client, p)['feedback']) == 1


def test_stale_selection_and_ordinary_draft_save_are_not_feedback(client, app):
    p = project(app)
    path = f'/api/projects/{p.id}'
    assert client.patch(path, json={'version':999, 'selected_angle':'a1'}).status_code == 409
    assert client.patch(path, json={'version':p.version, 'draft':'An article exists; that is not approval.'}).status_code == 200
    assert status(client, p)['feedback'] == []


def test_edited_angle_choice_does_not_train_on_pre_edit_scores(client, app):
    p = project(app)
    angles = [a.model_dump() for a in p.angles]
    angles[0]['thesis'] = 'The author changed the substance.'
    response = client.patch(f'/api/projects/{p.id}', json={'version':p.version, 'angles':angles, 'selected_angle':'a0'})
    assert response.status_code == 200
    row = status(client, p)['feedback'][0]
    assert row['label'] == 1 and row['features'] == {}


def test_legacy_selections_from_three_shared_voice_articles_are_recovered_once(client, app):
    projects = [project(app, voice='v_aaaaaaaaaaaa') for _ in range(3)]
    for p in projects:
        p.feedback = [{'angle_id':'a1', 'decision':'selected', 'at':'2026-12-01T10:00:00Z'}]
        p.draft = 'The author manuscript must remain untouched.'
        app.state.store.save(p, p.version)
    data = status(client, projects[-1])
    assert len(data['feedback']) == 3
    assert {row['project_id'] for row in data['feedback']} == {p.id for p in projects}
    assert all(row['features'] == {} for row in data['feedback'])
    assert len(status(client, projects[-1])['feedback']) == 3
    assert data['learning']['choices'] == 3
    assert data['learning']['qualified_labels'] == 0
    assert data['learning']['shared_voice'] is True
    for p in projects:
        saved = app.state.store.get(p.id)
        assert saved.draft == 'The author manuscript must remain untouched.'
        assert saved.version == p.version


def test_recovery_preserves_explicit_rejection_and_removed_feedback(client, app):
    p = project(app)
    p.feedback = [{'angle_id':'a1', 'decision':'selected'}]
    p = app.state.store.save(p, p.version)
    path = f'/api/projects/{p.id}/system-one'
    response = client.post(path+'/feedback', json={'version':p.version, 'angle_id':'a1', 'label':0, 'correction':'Keep the concrete opening.'})
    assert response.status_code == 200
    data = status(client, p)
    assert len(data['feedback']) == 1 and data['feedback'][0]['label'] == 0
    assert client.delete(path+'/feedback/'+response.json()['id']).status_code == 200
    assert status(client, p)['feedback'] == []


def test_feedback_automatically_evaluates_only_a_qualified_shared_voice_dataset(client, app):
    projects = [project(app, voice='v_bbbbbbbbbbbb', count=10) for _ in range(4)]
    for index, p in enumerate(projects):
        for i in range(10):
            response = client.post(f'/api/projects/{p.id}/system-one/feedback', json={'version':p.version, 'angle_id':f'a{i}', 'label':i % 2})
            assert response.status_code == 200
        if index < 3:
            assert s1_learning.model(app.state.store, p)['status'] == 'not_trained'
    data = status(client, projects[-1])
    assert data['preference_model']['status'] in {'promoted', 'not_better_than_baseline'}
    assert data['preference_model']['holdout_count'] == 10
    assert not set(data['preference_model']['train_projects']) & set(data['preference_model']['holdout_projects'])
    assert data['learning']['qualified_labels'] == 40
    assert data['learning']['qualified_projects'] == 4


def test_correction_is_used_in_next_article_before_ranker_training(client, app):
    p = project(app, voice='v_cccccccccccc')
    q = project(app, voice=p.voice_profile.library_id)
    response = client.post(f'/api/projects/{p.id}/system-one/feedback', json={'version':p.version, 'angle_id':'a0', 'label':0, 'correction':'Keep the concrete opening.'})
    assert response.status_code == 200
    clients = SimpleNamespace(settings=Settings(jev_provider='off'), system_one_project=q,
                              system_one_store=app.state.store, jev_route=lambda:'off')
    _, prompt, _ = prepare_call(clients, 'Write.', json.dumps({'task':'Write this article.'}), 'writer')
    assert json.loads(prompt)['author_corrections']['corrections'] == ['Keep the concrete opening.']
    data = status(client, q)
    assert data['learning']['corrections'] == 1
    assert data['preference_model']['active'] is False


def test_normal_choices_supply_actual_examples_to_the_next_article(client, app):
    p = project(app, voice='v_dddddddddddd')
    q = project(app, voice=p.voice_profile.library_id)
    response = client.patch(f'/api/projects/{p.id}', json={'version':p.version, 'selected_angle':'a1'})
    assert response.status_code == 200
    clients = SimpleNamespace(settings=Settings(jev_provider='off'), system_one_project=q,
                              system_one_store=app.state.store, jev_route=lambda:'off')
    _, prompt, _ = prepare_call(clients, 'Write.', json.dumps({'task':'Write this article.'}), 'writer')
    learned = json.loads(prompt)['author_corrections']
    assert learned['examples'][0]['choice'] == 'preferred'
    assert learned['examples'][0]['title'] == 'Angle 1'
    assert learned['examples'][0]['thesis'] == 'Argument 1'
    assert 'not factual evidence' in learned['precedence']
    assert s1_learning.model(app.state.store, q)['active'] is False
    assert not s1_learning.guidance(Project(mode='polemic'), app.state.store)


def test_progress_distinguishes_project_scope_from_cross_article_training(client, app):
    p = project(app)
    data = status(client, p)
    assert data['learning']['shared_voice'] is False
    assert data['learning']['required_labels'] == 40
    assert data['learning']['required_projects'] == 4
    assert data['learning']['ready'] is False


def test_legacy_choices_are_ready_for_writing_immediately_after_startup(app):
    from graphpaper.server import create_app
    p = project(app, voice='v_eeeeeeeeeeee')
    p.feedback = [{'angle_id':'a1', 'decision':'selected'}]
    app.state.store.save(p, p.version)
    restarted = create_app(app.state.store.root)
    try:
        q = Project(mode='polemic')
        q.voice_profile.library_id = p.voice_profile.library_id
        learned = s1_learning.guidance(q, restarted.state.store)
        assert learned['examples'][0]['thesis'] == 'Argument 1'
    finally:
        restarted.state.runner.pool.shutdown(wait=True, cancel_futures=True)


def test_writing_preferences_do_not_enter_research_query_planning(client, app):
    p = project(app, voice='v_ffffffffffff')
    response = client.post(f'/api/projects/{p.id}/system-one/feedback', json={'version':p.version, 'angle_id':'a1', 'label':1, 'correction':'Keep the forceful conclusion.'})
    assert response.status_code == 200
    clients = SimpleNamespace(settings=Settings(jev_provider='off'), system_one_project=p,
                              system_one_store=app.state.store, jev_route=lambda:'off')
    _, prompt, _ = prepare_call(clients, 'Plan.', json.dumps({'task':'Propose a literature search.'}), 'extraction')
    assert 'author_corrections' not in json.loads(prompt)
