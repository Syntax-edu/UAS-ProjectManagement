from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Patient(models.Model):
    _name = 'simrs.patient'
    _description = 'Pasien Rawat Jalan'
    _order = 'name, id'
    _rec_names_search = ['name', 'medical_record_number', 'nik']

    name = fields.Char('Nama Pasien', required=True, index=True)
    medical_record_number = fields.Char('Nomor Rekam Medis', required=True, readonly=True, copy=False, default='/')
    nik = fields.Char('NIK', copy=False, index=True)
    birth_date = fields.Date('Tanggal Lahir')
    gender = fields.Selection([('male', 'Laki-laki'), ('female', 'Perempuan')], string='Jenis Kelamin', required=True)
    phone = fields.Char('Nomor Telepon')
    address = fields.Text('Alamat')
    blood_type = fields.Selection([(x, x) for x in ('A', 'B', 'AB', 'O')], string='Golongan Darah')
    active = fields.Boolean('Aktif', default=True)
    registration_ids = fields.One2many('simrs.registration', 'patient_id', string='Kunjungan')
    registration_count = fields.Integer(
        'Riwayat Kunjungan', compute='_compute_registration_count', compute_sudo=False,
        groups='simrs_rawat_jalan.group_simrs_loket,simrs_rawat_jalan.group_simrs_doctor,simrs_rawat_jalan.group_simrs_manager',
    )
    patient_status = fields.Selection([
        ('active', 'Aktif'), ('archived', 'Diarsipkan'),
    ], string='Status Pasien', compute='_compute_patient_status')

    @api.depends('active')
    def _compute_patient_status(self):
        for patient in self:
            patient.patient_status = 'active' if patient.active else 'archived'

    @api.depends('registration_ids')
    @api.depends_context('uid')
    def _compute_registration_count(self):
        ids = [patient.id for patient in self if isinstance(patient.id, int)]
        counts = dict(self.env['simrs.registration']._read_group(
            [('patient_id', 'in', ids)], ['patient_id'], ['__count'],
        )) if ids else {}
        for patient in self:
            patient.registration_count = counts.get(patient, 0)

    def action_visit_history(self):
        self.ensure_one()
        self.check_access('read')
        self.env['simrs.registration'].check_access('read')
        action = self.env['ir.actions.actions']._for_xml_id('simrs_rawat_jalan.action_registration')
        action.update({
            'name': 'Riwayat Kunjungan', 'domain': [('patient_id', '=', self.id)],
            'context': {'default_patient_id': self.id},
        })
        return action

    _medical_record_unique = models.Constraint('UNIQUE(medical_record_number)', 'Nomor rekam medis harus unik.')
    _nik_unique = models.Constraint('UNIQUE(nik)', 'NIK sudah digunakan pasien lain.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('medical_record_number', '/') == '/':
                vals['medical_record_number'] = self.env['ir.sequence'].next_by_code('simrs.patient')
            if 'nik' in vals:
                vals['nik'] = (vals['nik'] or '').strip() or False
        return super().create(vals_list)

    def write(self, vals):
        if 'nik' in vals:
            vals['nik'] = (vals['nik'] or '').strip() or False
        return super().write(vals)

    @api.constrains('nik', 'birth_date')
    def _check_identity(self):
        for record in self:
            if record.nik and (len(record.nik) != 16 or not record.nik.isascii() or not record.nik.isdigit()):
                raise ValidationError('NIK harus terdiri dari 16 digit angka.')
            if record.birth_date and record.birth_date > fields.Date.context_today(record):
                raise ValidationError('Tanggal lahir tidak boleh di masa depan.')
