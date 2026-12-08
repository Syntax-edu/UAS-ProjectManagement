from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from .workflow import check_clinician, lock_records


class Examination(models.Model):
    _name = 'simrs.examination'
    _inherit = ['mail.thread']
    _description = 'Pemeriksaan Dokter'
    _rec_name = 'registration_id'
    _order = 'examination_date desc, id desc'

    registration_id = fields.Many2one('simrs.registration', string='Registrasi', required=True, ondelete='restrict', index=True)
    patient_id = fields.Many2one(related='registration_id.patient_id', string='Pasien', store=True)
    doctor_id = fields.Many2one(related='registration_id.doctor_id', string='Dokter', store=True)
    complaint = fields.Text(related='registration_id.complaint', string='Keluhan')
    examination_date = fields.Datetime('Tanggal Pemeriksaan', required=True, default=fields.Datetime.now)
    diagnosis = fields.Text('Diagnosis', tracking=True, groups='simrs_rawat_jalan.group_simrs_doctor,simrs_rawat_jalan.group_simrs_manager')
    notes = fields.Text('Catatan Pemeriksaan', tracking=True, groups='simrs_rawat_jalan.group_simrs_doctor,simrs_rawat_jalan.group_simrs_manager')
    treatment = fields.Text('Tindakan', tracking=True, groups='simrs_rawat_jalan.group_simrs_doctor,simrs_rawat_jalan.group_simrs_manager')
    state = fields.Selection([('in_progress', 'Dalam Pemeriksaan'), ('done', 'Selesai')],
                             string='Status Pemeriksaan', default='in_progress', required=True, readonly=True, copy=False, tracking=True)
    prescription_ids = fields.One2many('simrs.prescription', 'examination_id', string='Resep Digital')
    medical_record_number = fields.Char(related='patient_id.medical_record_number', string='Nomor RM')
    patient_gender = fields.Selection(related='patient_id.gender', string='Jenis Kelamin')
    patient_birth_date = fields.Date(related='patient_id.birth_date', string='Tanggal Lahir')
    doctor_specialization = fields.Char(related='doctor_id.specialization', string='Poli / Spesialisasi')
    prescription_count = fields.Integer('Jumlah Resep', compute='_compute_prescription_count', compute_sudo=False)

    @api.depends('prescription_ids', 'prescription_ids.state')
    @api.depends_context('uid')
    def _compute_prescription_count(self):
        ids = [examination.id for examination in self if isinstance(examination.id, int)]
        counts = dict(self.env['simrs.prescription']._read_group(
            [('examination_id', 'in', ids)], ['examination_id'], ['__count'],
        )) if ids else {}
        for examination in self:
            examination.prescription_count = counts.get(examination, 0)

    _registration_unique = models.Constraint('UNIQUE(registration_id)', 'Satu registrasi hanya boleh memiliki satu pemeriksaan.')

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access('create')
        if any({'patient_id', 'doctor_id', 'complaint'} & v.keys() for v in vals_list):
            raise UserError('Identitas pemeriksaan harus berasal dari registrasi.')
        if any(v.get('state', 'in_progress') != 'in_progress' for v in vals_list):
            raise UserError('Pemeriksaan baru harus berstatus Dalam Pemeriksaan.')
        for vals in vals_list:
            vals['state'] = 'in_progress'
        registrations = self.env['simrs.registration'].browse([v.get('registration_id') for v in vals_list])
        lock_records(registrations, 'read')
        check_clinician(self, registrations.doctor_id)
        if any(r.state != 'registered' for r in registrations):
            raise UserError('Pemeriksaan hanya dapat dibuat dari registrasi berstatus Terdaftar.')
        if len(registrations) != len(vals_list) or any(r.examination_ids for r in registrations):
            raise UserError('Satu registrasi hanya boleh memiliki satu pemeriksaan.')
        records = super().create(vals_list)
        registrations.invalidate_recordset(['examination_ids'])
        registrations._sync_examination_state('in_progress')
        return records

    def write(self, vals):
        lock_records(self)
        check_clinician(self, self.doctor_id)
        if {'patient_id', 'doctor_id', 'complaint'} & vals.keys():
            raise UserError('Identitas pemeriksaan harus berasal dari registrasi.')
        if 'state' in vals:
            raise UserError('Gunakan Selesaikan Pemeriksaan untuk mengubah status.')
        clinical = {'registration_id', 'patient_id', 'doctor_id', 'complaint',
                    'diagnosis', 'notes', 'treatment', 'examination_date', 'prescription_ids'}
        if clinical & vals.keys() and any(r.state == 'done' for r in self):
            raise UserError('Pemeriksaan selesai terkunci; tidak dapat mengubah data klinis.')
        if 'registration_id' in vals and any(r.registration_id.id != vals['registration_id'] for r in self):
            raise UserError('Registrasi pemeriksaan tidak dapat diganti.')
        return super().write(vals)

    @api.constrains('state', 'diagnosis')
    def _check_diagnosis(self):
        for record in self:
            if record.state == 'done' and not (record.diagnosis or '').strip():
                raise ValidationError('Isi diagnosis sebelum menyelesaikan pemeriksaan.')

    def action_finish(self):
        lock_records(self.registration_id, 'read')
        lock_records(self)
        check_clinician(self, self.doctor_id)
        if any(r.state != 'in_progress' for r in self):
            raise UserError('Pemeriksaan sudah selesai.')
        self._check_finish_diagnosis()
        super().write({'state': 'done'})
        self.registration_id._sync_examination_state('done')

    def _check_finish_diagnosis(self):
        if any(not (record.diagnosis or '').strip() for record in self):
            raise ValidationError('Isi diagnosis sebelum menyelesaikan pemeriksaan.')

    def action_prescription(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': 'Resep Digital', 'res_model': 'simrs.prescription',
                'view_mode': 'list,form', 'domain': [('examination_id', '=', self.id)],
                'context': {'default_examination_id': self.id}}

    def unlink(self):
        registrations = self.registration_id
        lock_records(registrations, 'read')
        lock_records(self, 'unlink')
        check_clinician(self, self.doctor_id)
        if any(r.state == 'done' or r.prescription_ids for r in self):
            raise UserError('Pemeriksaan selesai atau yang memiliki resep tidak boleh dihapus.')
        result = super().unlink()
        registrations.invalidate_recordset(['examination_ids'])
        registrations._sync_examination_state('registered')
        return result
