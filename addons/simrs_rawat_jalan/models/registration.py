from odoo import api, fields, models
from odoo.exceptions import UserError
from .workflow import lock_records


class Registration(models.Model):
    _name = 'simrs.registration'
    _inherit = ['mail.thread']
    _description = 'Registrasi Rawat Jalan'
    _order = 'visit_date desc, id desc'

    name = fields.Char('Nomor Registrasi', required=True, readonly=True, copy=False, default='/')
    patient_id = fields.Many2one('simrs.patient', string='Pasien', required=True, ondelete='restrict', index=True)
    doctor_id = fields.Many2one('simrs.doctor', string='Dokter', required=True, ondelete='restrict', index=True)
    visit_date = fields.Datetime('Tanggal Kunjungan', required=True, default=fields.Datetime.now, index=True)
    complaint = fields.Text('Keluhan', required=True)
    state = fields.Selection([
        ('draft', 'Draft'), ('registered', 'Terdaftar'), ('in_progress', 'Dalam Pemeriksaan'),
        ('done', 'Selesai'), ('cancelled', 'Batal'),
    ], string='Status Pelayanan', required=True, default='draft', copy=False, readonly=True, index=True, tracking=True)
    examination_ids = fields.One2many('simrs.examination', 'registration_id', string='Pemeriksaan')
    medical_record_number = fields.Char(related='patient_id.medical_record_number', string='Nomor RM')
    doctor_specialization = fields.Char(related='doctor_id.specialization', string='Poli / Spesialisasi')
    examination_count = fields.Integer('Jumlah Pemeriksaan', compute='_compute_examination_count', compute_sudo=False)

    @api.depends('examination_ids')
    @api.depends_context('uid')
    def _compute_examination_count(self):
        ids = [registration.id for registration in self if isinstance(registration.id, int)]
        counts = dict(self.env['simrs.examination']._read_group(
            [('registration_id', 'in', ids)], ['registration_id'], ['__count'],
        )) if ids else {}
        for registration in self:
            registration.examination_count = counts.get(registration, 0)

    def action_open_examination(self):
        """Read-only navigation: unlike action_examine, never creates a record."""
        self.ensure_one()
        self.check_access('read')
        examination = self.examination_ids
        if not examination:
            raise UserError('Belum ada pemeriksaan untuk registrasi ini.')
        examination.check_access('read')
        return {
            'type': 'ir.actions.act_window', 'name': 'Pemeriksaan',
            'res_model': 'simrs.examination', 'view_mode': 'form',
            'res_id': examination.id, 'target': 'current',
        }

    _name_unique = models.Constraint('UNIQUE(name)', 'Nomor registrasi harus unik.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('state', 'draft') != 'draft':
                raise UserError('Registrasi baru harus berstatus Draft.')
            vals['state'] = 'draft'  # Do not accept context default_state bypasses.
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('simrs.registration')
        return super().create(vals_list)

    def write(self, vals):
        lock_records(self)
        if 'state' in vals:
            raise UserError('Gunakan tombol workflow untuk mengubah status registrasi.')
        if {'patient_id', 'doctor_id', 'complaint', 'visit_date', 'name'} & vals.keys() and any(
            r.examination_ids or r.state in ('done', 'cancelled') for r in self
        ):
            raise UserError('Data kunjungan terkunci setelah pemeriksaan dibuat atau registrasi ditutup.')
        return super().write(vals)

    def _transition(self, target):
        """Private RPC-inaccessible entry for loket/manager transitions."""
        lock_records(self)
        for record in self:
            valid = (target == 'registered' and record.state == 'draft') or (
                target == 'cancelled' and record.state in ('draft', 'registered')
                and not record.examination_ids
            )
            if not valid:
                raise UserError('Transisi registrasi tidak valid.')
        return super().write({'state': target})

    def _sync_examination_state(self, target):
        """Only called by checked examination operations; never exposed by RPC.

        Narrow sudo: doctors have no general write ACL on registrations. Only
        state is written, with the current actor retained for mail tracking.
        """
        lock_records(self, 'read')
        for record in self:
            exams = record.examination_ids
            valid = (
                target == 'in_progress' and record.state == 'registered'
                and len(exams) == 1 and exams.state == 'in_progress'
            ) or (
                target == 'done' and record.state == 'in_progress'
                and len(exams) == 1 and exams.state == 'done'
            ) or (
                target == 'registered' and record.state == 'in_progress' and not exams
            )
            if not valid:
                raise UserError('Status registrasi dan pemeriksaan tidak konsisten.')
        return super(Registration, self.sudo()).write({'state': target})

    def action_register(self):
        return self._transition('registered')

    def action_examine(self):
        self.ensure_one()
        self.check_access('read')
        if self.state not in ('registered', 'in_progress', 'done'):
            raise UserError('Daftarkan pasien terlebih dahulu.')
        examination = self.examination_ids
        if not examination:
            examination = self.env['simrs.examination'].create({'registration_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': 'Pemeriksaan', 'res_model': 'simrs.examination',
                'view_mode': 'form', 'res_id': examination.id, 'target': 'current'}

    def action_cancel(self):
        return self._transition('cancelled')

    def unlink(self):
        lock_records(self, 'unlink')
        if any(r.state not in ('draft', 'cancelled') or r.examination_ids for r in self):
            raise UserError('Hanya registrasi Draft/Batal tanpa pemeriksaan yang boleh dihapus.')
        return super().unlink()
