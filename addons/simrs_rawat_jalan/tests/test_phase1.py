"""Phase 1 regression tests: all fixtures roll back through TransactionCase."""
from uuid import uuid4
import unittest
from psycopg2 import IntegrityError

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestPhase1(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        token = uuid4().hex[:12]
        cls.users = {}
        for role in ('manager', 'loket', 'doctor_a', 'doctor_b', 'pharmacy', 'plain', 'base'):
            group = 'doctor' if role.startswith('doctor') else role
            groups = [cls.env.ref('base.group_user').id]
            if group != 'plain':
                groups.append(cls.env.ref('simrs_rawat_jalan.group_simrs_' + ('user' if group == 'base' else group)).id)
            cls.users[role] = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'Phase1 ' + role, 'login': 'phase1-' + role + '-' + token,
                'group_ids': [Command.set(groups)],
            })
        cls.manager = cls.env(user=cls.users['manager'], su=False)
        cls.loket = cls.env(user=cls.users['loket'], su=False)
        cls.a = cls.env(user=cls.users['doctor_a'], su=False)
        cls.b = cls.env(user=cls.users['doctor_b'], su=False)
        cls.pharmacy = cls.env(user=cls.users['pharmacy'], su=False)
        cls.patients = cls.loket['simrs.patient'].create([
            {'name': 'Phase1 Patient A', 'gender': 'male'},
            {'name': 'Phase1 Patient B', 'gender': 'female'},
        ])
        cls.doctors = cls.manager['simrs.doctor'].create([
            {'name': 'Phase1 Doctor A', 'code': 'P1A-' + token, 'specialization': 'Umum', 'user_id': cls.users['doctor_a'].id},
            {'name': 'Phase1 Doctor B', 'code': 'P1B-' + token, 'specialization': 'Umum', 'user_id': cls.users['doctor_b'].id},
        ])
        cls.regs = cls.loket['simrs.registration'].create([
            {'patient_id': p.id, 'doctor_id': d.id, 'complaint': 'Keluhan uji'}
            for p, d in zip(cls.patients, cls.doctors)
        ])

    def denied(self, exception, operation):
        assertion = unittest.TestCase.assertRaises(self, exception) if isinstance(exception, tuple) else self.assertRaises(exception)
        with assertion, self.cr.savepoint(), mute_logger('odoo.sql_db'):
            operation()
            self.env.flush_all()

    def exam(self, index=0):
        reg = self.regs[index]
        reg.action_register()
        actor = self.a if index == 0 else self.b
        action = reg.with_env(actor).action_examine()
        return actor['simrs.examination'].browse(action['res_id'])

    def prescription(self, exam=None, lines=True):
        exam = exam if exam is not None else self.exam()
        vals = {'examination_id': exam.id}
        if lines:
            vals['line_ids'] = [Command.create({
                'name': 'Obat Uji', 'dosage': '1 tablet', 'quantity': 2,
                'instructions': 'Sesudah makan',
            })]
        return exam.env['simrs.prescription'].create(vals)

    def test_01_loket(self):
        self.assertEqual(set(self.regs.mapped('state')), {'draft'})
        exam = self.exam()
        self.denied(AccessError, lambda: exam.with_env(self.loket).write({'diagnosis': 'Terlarang'}))
        self.denied(AccessError, self.patients[0].unlink)
        self.denied(AccessError, lambda: self.loket['simrs.examination'].create({'registration_id': self.regs[1].id}))

    def test_02_doctor_rules(self):
        self.assertEqual(self.a['simrs.registration'].search([('id', 'in', self.regs.ids)]).ids, [self.regs[0].id])
        self.denied(AccessError, lambda: self.regs[1].with_env(self.a).read(['name']))
        self.denied(AccessError, lambda: self.regs[1].with_env(self.a).write({'complaint': 'Terlarang'}))
        self.assertEqual(self.a['simrs.patient'].search([('id', 'in', self.patients.ids)]).ids, [self.patients[0].id])
        exam_b = self.exam(1)
        self.denied(AccessError, lambda: exam_b.with_env(self.a).write({'diagnosis': 'Terlarang'}))

    def test_03_pharmacy(self):
        rx = self.prescription()
        self.assertFalse(self.pharmacy['simrs.prescription'].search([('id', '=', rx.id)]))
        rx.action_finalize()
        self.assertEqual(rx.with_env(self.pharmacy).read(['name', 'state'])[0]['state'], 'finalized')
        self.assertTrue(rx.line_ids.with_env(self.pharmacy).read(['name', 'quantity']))
        self.assertTrue(self.patients[0].with_env(self.pharmacy).read(['name']))
        self.denied(AccessError, lambda: rx.examination_id.with_env(self.pharmacy).write({'diagnosis': 'Terlarang'}))
        self.denied(AccessError, lambda: rx.examination_id.with_env(self.pharmacy).read(['diagnosis']))
        self.denied(AccessError, lambda: rx.line_ids.with_env(self.pharmacy).write({'quantity': 3}))

    def test_04_manager(self):
        self.assertTrue(self.env.ref('base.user_admin').has_group('simrs_rawat_jalan.group_simrs_manager'))
        for model, records in [('simrs.patient', self.patients), ('simrs.doctor', self.doctors), ('simrs.registration', self.regs)]:
            self.assertEqual(self.manager[model].search_count([('id', 'in', records.ids)]), len(records))
        for index in (0, 1):
            exam = self.exam(index)
            rx = self.prescription(exam)
            for records in (exam, rx, rx.line_ids):
                self.assertTrue(records.with_env(self.manager).read(['id']))

    def test_05_register(self):
        self.regs[0].action_register()
        self.assertEqual(self.regs[0].state, 'registered')

    def test_06_registration_bypass(self):
        for state in ('registered', 'in_progress', 'done', 'cancelled'):
            self.denied(UserError, lambda state=state: self.regs[0].write({'state': state}))
        vals = {'patient_id': self.patients[0].id, 'doctor_id': self.doctors[0].id, 'complaint': 'Uji', 'state': 'done'}
        self.denied(UserError, lambda: self.loket['simrs.registration'].create(vals))
        self.denied(UserError, lambda: self.regs[0].with_context(simrs_bypass=True, skip_workflow=True).write({'state': 'done'}))

    def test_07_examine(self):
        exam = self.exam()
        self.assertEqual(exam.state, 'in_progress')
        self.assertEqual(self.regs[0].state, 'in_progress')
        self.assertEqual(self.regs[0].with_env(self.a).action_examine()['res_id'], exam.id)
        self.denied(UserError, lambda: self.a['simrs.examination'].create({'registration_id': self.regs[0].id}))

    def test_08_finish_requires_diagnosis(self):
        exam = self.exam()
        self.denied(ValidationError, exam.action_finish)
        self.assertEqual(exam.state, 'in_progress')
        self.assertEqual(exam.registration_id.state, 'in_progress')

    def test_09_10_finish_and_sync(self):
        exam = self.exam()
        exam.write({'diagnosis': 'Diagnosis uji', 'treatment': 'Tindakan uji'})
        exam.action_finish()
        self.assertEqual(exam.state, 'done')
        self.assertEqual(exam.registration_id.state, 'done')

    def test_11_final_exam_locked(self):
        exam = self.exam()
        exam.write({'diagnosis': 'Diagnosis uji'})
        exam.action_finish()
        for actor in (self.a, self.manager):
            for field, value in [('diagnosis', 'Revisi'), ('notes', 'Revisi'), ('treatment', 'Revisi'),
                                 ('examination_date', fields.Datetime.now()), ('registration_id', self.regs[1].id)]:
                self.denied(UserError, lambda field=field, value=value, actor=actor: exam.with_env(actor).write({field: value}))
        self.denied(AccessError, lambda: exam.with_env(self.loket).write({'notes': 'Revisi'}))

    def test_12_final_exam_delete_denied(self):
        exam = self.exam()
        exam.write({'diagnosis': 'Diagnosis uji'})
        exam.action_finish()
        self.denied(UserError, exam.with_env(self.manager).unlink)

    def test_13_empty_rx(self):
        rx = self.prescription(lines=False)
        self.denied(ValidationError, rx.action_finalize)

    def test_14_finalize_rx(self):
        rx = self.prescription()
        rx.action_finalize()
        self.assertEqual(rx.state, 'finalized')
        self.denied(UserError, rx.action_finalize)

    def test_15_final_rx_locked(self):
        rx = self.prescription()
        rx.action_finalize()
        for actor in (self.a, self.manager):
            self.denied(UserError, lambda actor=actor: rx.with_env(actor).write({'prescription_date': fields.Datetime.now()}))
            self.denied(UserError, lambda actor=actor: rx.with_env(actor).write({'examination_id': rx.examination_id.id}))

    def test_16_final_lines_locked(self):
        rx = self.prescription()
        rx.action_finalize()
        self.denied(UserError, lambda: rx.line_ids.write({'quantity': 3}))
        self.denied(UserError, rx.line_ids.unlink)
        self.denied(UserError, lambda: rx.env['simrs.prescription.line'].create({
            'prescription_id': rx.id, 'name': 'Baru', 'dosage': '1', 'quantity': 1, 'instructions': 'Uji',
        }))
        other = self.prescription(rx.examination_id)
        self.denied(UserError, lambda: other.line_ids.write({'prescription_id': rx.id}))
        self.denied(UserError, lambda: rx.line_ids.write({'prescription_id': other.id}))
        self.denied(UserError, lambda: rx.with_env(self.manager).write({'line_ids': [Command.clear()]}))

    def test_17_final_rx_delete_denied(self):
        rx = self.prescription()
        rx.action_finalize()
        self.denied(UserError, rx.with_env(self.manager).unlink)

    def test_18_exam_bypass(self):
        reg = self.regs[0]
        self.denied(UserError, lambda: self.a['simrs.examination'].create({'registration_id': reg.id}))
        reg.action_register()
        self.denied(UserError, lambda: self.a['simrs.examination'].create({'registration_id': reg.id, 'state': 'done', 'diagnosis': 'Bypass'}))
        exam = self.a['simrs.examination'].create({'registration_id': reg.id})
        self.denied(UserError, lambda: exam.with_context(skip_workflow=True).write({'state': 'done', 'diagnosis': 'Bypass'}))
        self.denied(UserError, lambda: exam.write({'doctor_id': self.doctors[1].id}))

    def test_19_rx_bypass(self):
        exam = self.exam()
        self.denied(UserError, lambda: self.a['simrs.prescription'].create({'examination_id': exam.id, 'state': 'finalized'}))
        rx = self.prescription(exam)
        self.denied(UserError, lambda: rx.write({'state': 'finalized'}))
        self.denied(UserError, lambda: rx.write({'patient_id': self.patients[1].id}))

    def test_20_safe_delete_and_cancel(self):
        exam = self.exam()
        exam.with_env(self.manager).unlink()
        self.assertEqual(self.regs[0].state, 'registered')
        self.regs[0].action_cancel()
        self.assertEqual(self.regs[0].state, 'cancelled')
        self.denied(UserError, self.regs[0].action_examine)
        self.denied(UserError, self.regs[0].action_register)
        rx = self.prescription(self.exam(1))
        self.denied(UserError, rx.examination_id.with_env(self.manager).unlink)
        line_ids = rx.line_ids.ids
        rx.with_env(self.manager).unlink()
        self.assertFalse(self.env['simrs.prescription.line'].browse(line_ids).exists())

    def test_21_mapping(self):
        self.denied((ValidationError, IntegrityError), lambda: self.manager['simrs.doctor'].create({
            'name': 'Duplicate doctor', 'code': 'DUP-' + uuid4().hex, 'specialization': 'Uji',
            'user_id': self.users['doctor_a'].id,
        }))
        self.doctors[0].write({'active': False})
        other = self.manager['simrs.doctor'].create({
            'name': 'Replacement', 'code': 'REP-' + uuid4().hex, 'specialization': 'Uji',
            'user_id': self.users['doctor_a'].id,
        })
        self.assertTrue(other.active)
        self.denied((ValidationError, IntegrityError), lambda: self.doctors[0].write({'active': True}))
        self.assertTrue(self.manager['simrs.doctor'].create({
            'name': 'Unmapped', 'code': 'UNM-' + uuid4().hex, 'specialization': 'Uji',
        }))

    def test_22_no_role_no_access(self):
        for role in ('plain', 'base'):
            for model in ('patient', 'doctor', 'registration', 'examination', 'prescription', 'prescription.line'):
                target = self.env['simrs.' + model].with_user(self.users[role])
                self.assertFalse(target.has_access('read'))
        for user in (self.env.ref('base.public_user'), self.env.ref('base.template_portal_user_id')):
            self.assertFalse(self.env['simrs.patient'].with_user(user).has_access('read'))

    def test_23_rx_after_done(self):
        exam = self.exam()
        exam.write({'diagnosis': 'Diagnosis uji'})
        exam.action_finish()
        rx = self.prescription(exam)
        rx.action_finalize()
        self.assertEqual(rx.state, 'finalized')
        self.assertEqual(exam.registration_id.state, 'done')

    def test_24_content(self):
        rx = self.prescription()
        for field in ('name', 'dosage', 'instructions'):
            self.denied(ValidationError, lambda field=field: rx.line_ids.write({field: '   '}))
        self.denied(ValidationError, lambda: rx.line_ids.write({'quantity': 0}))

    def test_25_mixed_role_ownership(self):
        self.users['doctor_a'].write({'group_ids': [Command.link(self.env.ref('simrs_rawat_jalan.group_simrs_loket').id)]})
        exam_b = self.exam(1)
        self.assertTrue(exam_b.with_env(self.a).read(['registration_id']))
        self.denied(AccessError, lambda: exam_b.with_env(self.a).write({'diagnosis': 'Terlarang'}))
        self.denied(AccessError, lambda: self.prescription(exam_b).with_env(self.a).action_finalize())

    def test_26_menu_visibility(self):
        prefix = 'simrs_rawat_jalan.'
        expected = {
            'loket': {'menu_registration', 'menu_patient'},
            'doctor_a': {'menu_registration', 'menu_examination', 'menu_prescription'},
            'pharmacy': {'menu_prescription'},
            'manager': {'menu_registration', 'menu_examination', 'menu_prescription', 'menu_patient', 'menu_doctor'},
            'plain': set(), 'base': set(),
        }
        leaves = {'menu_registration', 'menu_examination', 'menu_prescription', 'menu_patient', 'menu_doctor'}
        for role, wanted in expected.items():
            visible = self.env['ir.ui.menu'].with_user(self.users[role])._visible_menu_ids()
            actual = {name for name in leaves if self.env.ref(prefix + name).id in visible}
            self.assertEqual(actual, wanted, role)

    def test_27_tracking(self):
        # Native mail.thread collapses writes to newly created records within
        # one transaction. Flush creation callbacks to model separate requests.
        self.cr.precommit.run()
        exam = self.exam()
        self.cr.precommit.run()
        exam.write({'diagnosis': 'Diagnosis tracked', 'treatment': 'Tindakan tracked'})
        exam.action_finish()
        rx = self.prescription(exam)
        self.cr.precommit.run()
        rx.action_finalize()
        self.env.flush_all()
        self.cr.precommit.run()
        for records, names in ((exam, {'state', 'diagnosis', 'treatment'}),
                               (exam.registration_id, {'state'}), (rx, {'state'})):
            messages = self.env['mail.message'].search([('model', '=', records._name), ('res_id', '=', records.id)])
            tracked = set(messages.tracking_value_ids.field_id.mapped('name'))
            self.assertTrue(names <= tracked, (records._name, tracked))

    def test_28_context_default_state(self):
        registration = self.loket['simrs.registration'].with_context(default_state='done').create({
            'patient_id': self.patients[0].id, 'doctor_id': self.doctors[0].id, 'complaint': 'Uji context',
        })
        self.assertEqual(registration.state, 'draft')
        registration.action_register()
        exam = self.a['simrs.examination'].with_context(default_state='done').create({'registration_id': registration.id})
        self.assertEqual(exam.state, 'in_progress')
        rx = self.a['simrs.prescription'].with_context(default_state='finalized').create({'examination_id': exam.id})
        self.assertEqual(rx.state, 'draft')

    def test_29_patient_history_respects_ownership(self):
        self.regs[1].write({'patient_id': self.patients[0].id})
        patient = self.patients[0]
        self.assertEqual(patient.with_env(self.manager).registration_count, 2)
        self.assertEqual(patient.with_env(self.a).registration_count, 1)
        action = patient.with_env(self.a).action_visit_history()
        self.assertEqual(action['domain'], [('patient_id', '=', patient.id)])
        self.assertEqual(action['res_model'], 'simrs.registration')
        visible = self.a['simrs.registration'].search(action['domain'])
        self.assertEqual(visible.ids, [self.regs[0].id])

    def test_30_examination_navigation_is_read_only(self):
        self.denied(UserError, self.regs[0].with_env(self.a).action_open_examination)
        self.assertEqual(self.regs[0].state, 'draft')
        exam = self.exam()
        action = self.regs[0].with_env(self.a).action_open_examination()
        self.assertEqual(action['res_id'], exam.id)
        self.assertEqual(self.regs[0].with_env(self.a).examination_count, 1)
        self.assertEqual(exam.state, 'in_progress')
        self.denied(AccessError, self.regs[0].with_env(self.b).action_open_examination)

    def test_31_prescription_counter_respects_rules(self):
        exam = self.exam()
        rx = self.prescription(exam)
        self.assertEqual(exam.prescription_count, 1)
        self.assertEqual(exam.with_env(self.loket).prescription_count, 0)
        rx.action_finalize()
        exam.invalidate_recordset(['prescription_count', 'prescription_ids'])
        self.assertEqual(exam.with_env(self.loket).prescription_count, 1)
        action = exam.action_prescription()
        self.assertEqual(action['domain'], [('examination_id', '=', exam.id)])
        self.denied(AccessError, self.patients[0].with_env(self.pharmacy).action_visit_history)

    def test_32_core_views_by_role(self):
        for actor in (self.manager, self.loket, self.a):
            actor['simrs.patient'].get_views([(False, 'form'), (False, 'list'), (False, 'search')], {})
            actor['simrs.registration'].get_views([(False, 'form'), (False, 'list'), (False, 'kanban'), (False, 'search')], {})
            actor['simrs.examination'].get_views([(False, 'form'), (False, 'list'), (False, 'search')], {})
        self.pharmacy['simrs.prescription'].get_views([(False, 'form'), (False, 'list'), (False, 'search')], {})

    def test_33_kanban_cannot_drag_state(self):
        from lxml import etree
        view = self.env.ref('simrs_rawat_jalan.view_registration_kanban')
        arch = etree.fromstring(view.arch_db)
        for name in ('records_draggable', 'group_create', 'group_edit', 'group_delete', 'quick_create'):
            self.assertEqual(arch.get(name), 'false')
        self.assertTrue(arch.xpath("./templates/t[@t-name='card']"))
        self.assertEqual(self.env.ref('simrs_rawat_jalan.action_registration').view_mode, 'list,kanban,form')

    def test_34_ui_related_fields_do_not_copy_clinical_data(self):
        exam = self.exam()
        rx = self.prescription(exam)
        for record in (self.regs[0], exam, rx):
            self.assertEqual(record.medical_record_number, self.patients[0].medical_record_number)
            field = record._fields['medical_record_number']
            self.assertFalse(field.store)
            self.assertTrue(field.readonly)
        self.assertEqual(exam.patient_gender, self.patients[0].gender)
        self.assertEqual(exam.doctor_specialization, self.doctors[0].specialization)

    def test_35_today_filter_timezone_boundaries(self):
        import ast
        from datetime import timedelta
        from lxml import etree
        from odoo.tools import date_utils
        actor = self.manager(context=dict(self.manager.context, tz='Asia/Jakarta'))
        start = date_utils.parse_date('now =0H', actor)
        self.regs[0].write({'visit_date': start + timedelta(hours=1)})
        self.regs[1].write({'visit_date': start - timedelta(seconds=1)})
        view = self.env.ref('simrs_rawat_jalan.view_registration_search')
        domain = ast.literal_eval(etree.fromstring(view.arch_db).find("filter[@name='today']").get('domain'))
        visible = actor['simrs.registration'].search(domain + [('id', 'in', self.regs.ids)])
        self.assertEqual(visible.ids, [self.regs[0].id])

    def test_36_installed_view_field_consistency(self):
        from ..scripts.view_consistency import validate_architecture
        models = {
            'simrs.patient': ['list', 'form', 'search'],
            'simrs.doctor': ['list', 'form', 'search'],
            'simrs.registration': ['list', 'form', 'kanban', 'search'],
            'simrs.examination': ['list', 'form', 'search'],
            'simrs.prescription': ['list', 'form', 'search'],
        }
        for model, kinds in models.items():
            response = self.manager[model].get_views([(False, kind) for kind in kinds], {})
            for view in response['views'].values():
                self.assertGreater(validate_architecture(model, view['arch'], response['models']), 0)
