"""Hitos, entregas versionadas, revisiones, cambio de etapa y permisos por relación."""
from datetime import date, timedelta

from tests.conftest import approve_all, milestone_by


def submit(student, milestone, url='https://drive.example.com/doc', note=None):
    return student.post(f'/milestones/{milestone["id"]}/submissions', {'url': url, 'note': note})


def review(tutor, submission_id, decision, comment=None):
    return tutor.post(f'/submissions/{submission_id}/reviews', {'decision': decision, 'comment': comment})


def test_student_submits_a_link_and_the_milestone_waits_for_review(student, active_project):
    m = milestone_by(active_project, 'T1', 1)
    r = submit(student, m, note='Primera versión')
    assert r.status_code == 201
    body = r.json()
    assert body['status'] == 'submitted' and body['latest_version'] == 1
    assert body['submissions'][0]['note'] == 'Primera versión' and body['submissions'][0]['submitted_by']['email'] == student.email


def test_submission_must_be_an_http_link(student, active_project):
    m = milestone_by(active_project, 'T1', 1)
    for bad in ('ftp://x.com/doc', 'drive.google.com/doc', 'https://con espacio.com', 'x'):
        assert submit(student, m, url=bad).status_code == 422


def test_t2_milestones_are_locked_until_the_stage_changes(student, active_project):
    assert submit(student, milestone_by(active_project, 'T2', 1)).status_code == 409


def test_cannot_resubmit_while_waiting_for_review(student, active_project):
    m = milestone_by(active_project, 'T1', 1)
    assert submit(student, m).status_code == 201
    assert submit(student, m).status_code == 409


def test_only_the_student_submits_and_only_the_tutor_reviews(student, tutor, make_user, active_project):
    m = milestone_by(active_project, 'T1', 1)
    assert submit(tutor, m).status_code == 403
    assert submit(make_user('beto@example.com'), m).status_code == 403
    sub_id = submit(student, m).json()['submissions'][0]['id']
    assert review(student, sub_id, 'approved').status_code == 403
    assert review(make_user('carla@example.com'), sub_id, 'approved').status_code == 403


def test_requesting_changes_requires_a_comment(student, tutor, active_project):
    m = milestone_by(active_project, 'T1', 1)
    sub_id = submit(student, m).json()['submissions'][0]['id']
    assert review(tutor, sub_id, 'changes_requested').status_code == 422
    assert review(tutor, sub_id, 'changes_requested', '   ').status_code == 422
    assert review(tutor, sub_id, 'comment').status_code == 422


def test_changes_requested_then_new_version_then_approval(student, tutor, active_project):
    m = milestone_by(active_project, 'T1', 1)
    first = submit(student, m, url='https://drive.example.com/v1').json()['submissions'][0]['id']
    r = review(tutor, first, 'changes_requested', 'Falta la tabla de comparación')
    assert r.json()['status'] == 'changes_requested'
    assert r.json()['submissions'][0]['reviews'][0]['comment'] == 'Falta la tabla de comparación'
    second = submit(student, m, url='https://drive.example.com/v2')
    assert second.json()['latest_version'] == 2 and second.json()['status'] == 'submitted'
    sub2 = second.json()['submissions'][-1]['id']
    approved = review(tutor, sub2, 'approved').json()
    assert approved['status'] == 'approved' and approved['approved_at'] is not None
    assert len(approved['submissions']) == 2   # el historial se conserva


def test_a_comment_does_not_change_the_status(student, tutor, active_project):
    m = milestone_by(active_project, 'T1', 1)
    sub_id = submit(student, m).json()['submissions'][0]['id']
    r = review(tutor, sub_id, 'comment', 'Buen avance, sigue así')
    assert r.status_code == 201 and r.json()['status'] == 'submitted'


def test_only_the_latest_version_can_be_approved(student, tutor, active_project):
    m = milestone_by(active_project, 'T1', 1)
    first = submit(student, m, url='https://drive.example.com/v1').json()['submissions'][0]['id']
    review(tutor, first, 'changes_requested', 'Corrige')
    submit(student, m, url='https://drive.example.com/v2')
    assert review(tutor, first, 'approved').status_code == 409


def test_an_approved_milestone_is_final(student, tutor, active_project):
    m = milestone_by(active_project, 'T1', 1)
    sub_id = submit(student, m).json()['submissions'][0]['id']
    review(tutor, sub_id, 'approved')
    assert submit(student, m).status_code == 409
    assert review(tutor, sub_id, 'approved').status_code == 409


def test_progress_counts_approved_and_overdue_milestones(student, tutor, active_project):
    m1, m2 = milestone_by(active_project, 'T1', 1), milestone_by(active_project, 'T1', 2)
    sub_id = submit(student, m1).json()['submissions'][0]['id']
    review(tutor, sub_id, 'approved')
    tutor.patch(f'/milestones/{m2["id"]}', {'due_date': str(date.today() - timedelta(days=2))})
    progress = student.get(f'/projects/{active_project["id"]}').json()['progress']
    assert progress == {'total': 5, 'approved': 1, 'overdue': 1, 'pct': 20.0}


def test_tutor_manages_milestones_and_the_student_cannot(student, tutor, active_project):
    pid = active_project['id']
    assert student.post(f'/projects/{pid}/milestones', {'stage': 'T1', 'title': 'Hito extra'}).status_code == 403
    created = tutor.post(f'/projects/{pid}/milestones', {'stage': 'T1', 'title': 'Hito extra', 'due_date': '2030-01-31'})
    assert created.status_code == 201 and created.json()['position'] == 3 and created.json()['due_date'] == '2030-01-31'
    mid = created.json()['id']
    assert student.patch(f'/milestones/{mid}', {'title': 'Cambio'}).status_code == 403
    edited = tutor.patch(f'/milestones/{mid}', {'title': 'Hito renombrado', 'clear_due_date': True}).json()
    assert edited['title'] == 'Hito renombrado' and edited['due_date'] is None
    assert tutor.delete(f'/milestones/{mid}').status_code == 204
    assert tutor.get(f'/milestones/{mid}').status_code == 404


def test_milestone_with_submissions_cannot_be_deleted(student, tutor, active_project):
    m = milestone_by(active_project, 'T1', 1)
    submit(student, m)
    assert tutor.delete(f'/milestones/{m["id"]}').status_code == 409


def test_members_see_the_milestone_history_and_strangers_do_not(student, tutor, make_user, active_project):
    m = milestone_by(active_project, 'T1', 1)
    submit(student, m)
    assert student.get(f'/milestones/{m["id"]}').status_code == 200
    assert tutor.get(f'/milestones/{m["id"]}').status_code == 200
    assert make_user('beto@example.com').get(f'/milestones/{m["id"]}').status_code == 403


def test_cannot_advance_to_t2_until_all_t1_milestones_are_approved(student, tutor, active_project):
    pid = active_project['id']
    assert tutor.post(f'/projects/{pid}/advance-stage').status_code == 409
    assert student.post(f'/projects/{pid}/advance-stage').status_code == 403
    project = approve_all(student, tutor, active_project, 'T1')
    assert project['can_advance_stage'] is True
    advanced = tutor.post(f'/projects/{pid}/advance-stage')
    assert advanced.status_code == 200 and advanced.json()['current_stage'] == 'T2'
    assert tutor.post(f'/projects/{pid}/advance-stage').status_code == 409   # ya está en T2


def test_t2_unlocks_after_advancing_and_the_project_completes(student, tutor, active_project):
    pid = active_project['id']
    approve_all(student, tutor, active_project, 'T1')
    tutor.post(f'/projects/{pid}/advance-stage')
    project = student.get(f'/projects/{pid}').json()
    final = approve_all(student, tutor, project, 'T2')
    assert final['status'] == 'completed' and final['progress']['pct'] == 100.0
    assert submit(student, milestone_by(final, 'T2', 1)).status_code == 409   # completado: ya no se entrega
