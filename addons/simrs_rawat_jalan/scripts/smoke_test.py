"""Phase 1 server Form/view smoke; all fixtures are rolled back."""
from uuid import uuid4
from odoo import Command
from odoo.tests import Form

try:
    user = env['res.users'].with_context(no_reset_password=True).create({
        'name': 'SIMRS Phase1 smoke', 'login': 'simrs-smoke-' + uuid4().hex,
        'group_ids': [Command.set([env.ref('simrs_rawat_jalan.group_simrs_manager').id])],
    })
    manager = env(user=user, su=False)
    with Form(manager['simrs.patient']) as form:
        form.name = 'Pasien Smoke Rollback'
        form.gender = 'female'
    patient = form.record
    with Form(manager['simrs.doctor']) as form:
        form.name = 'Dokter Smoke Rollback'
        form.code = 'SMOKE-' + uuid4().hex
        form.specialization = 'Umum'
    doctor = form.record
    with Form(manager['simrs.registration']) as form:
        form.patient_id = patient
        form.doctor_id = doctor
        form.complaint = 'Keluhan uji'
    registration = form.record
    registration.action_register()
    examination = manager['simrs.examination'].browse(registration.action_examine()['res_id'])
    with Form(examination) as form:
        form.diagnosis = 'Diagnosis uji'
        form.treatment = 'Tindakan uji'
    with Form(manager['simrs.prescription'].with_context(default_examination_id=examination.id)) as form:
        with form.line_ids.new() as line:
            line.name = 'Obat uji'
            line.dosage = '1 tablet'
            line.quantity = 2
            line.instructions = 'Setelah makan'
    prescription = form.record
    prescription.action_finalize()
    examination.action_finish()
    assert registration.state == examination.state == 'done'
    assert prescription.state == 'finalized'
    assert patient.medical_record_number.startswith('RM/')
    assert registration.name.startswith('RJ/') and prescription.name.startswith('RSP/')
    for name in ('patient', 'doctor', 'registration', 'examination', 'prescription'):
        result = manager['simrs.' + name].get_views([(False, 'list'), (False, 'form'), (False, 'search')], {})
        assert set(result['views']) == {'list', 'form', 'search'}
    assert patient.action_visit_history()['domain'] == [('patient_id', '=', patient.id)]
    assert registration.action_open_examination()['res_id'] == examination.id
    assert examination.prescription_count == 1
    assert manager['simrs.registration'].get_views([(False, 'kanban')], {})['views']['kanban']
    for role in ('loket', 'doctor', 'pharmacy'):
        role_user = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Smoke ' + role, 'login': 'smoke-' + role + '-' + uuid4().hex,
            'group_ids': [Command.set([env.ref('simrs_rawat_jalan.group_simrs_' + role).id])],
        })
        scoped = env(user=role_user, su=False)
        names = ('prescription',) if role == 'pharmacy' else ('registration', 'examination')
        for name in names:
            scoped['simrs.' + name].get_views([(False, 'list'), (False, 'form'), (False, 'search')], {})
    print('SIMRS_PHASE1_SMOKE PASS: Form, views, role views, sequences, finalization, synchronized states')
finally:
    env.cr.rollback()
    print('SIMRS_PHASE1_SMOKE ROLLBACK: no fixtures committed; standard sequences may have gaps')
