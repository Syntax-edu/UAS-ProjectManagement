from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from .workflow import check_clinician, lock_records


class Prescription(models.Model):
    _name = 'simrs.prescription'
    _inherit = ['mail.thread']
    _description = 'Resep Digital'
    _order = 'prescription_date desc, id desc'

    name = fields.Char('Nomor Resep', required=True, readonly=True, copy=False, default='/')
    examination_id = fields.Many2one(
        'simrs.examination', string='Pemeriksaan', required=True, ondelete='restrict', index=True,
        groups='simrs_rawat_jalan.group_simrs_loket,simrs_rawat_jalan.group_simrs_doctor,simrs_rawat_jalan.group_simrs_manager',
    )
    patient_id = fields.Many2one(related='examination_id.patient_id', string='Pasien', store=True)
    doctor_id = fields.Many2one(related='examination_id.doctor_id', string='Dokter', store=True)
    medical_record_number = fields.Char(related='patient_id.medical_record_number', string='Nomor RM')
    prescription_date = fields.Datetime('Tanggal Resep', required=True, default=fields.Datetime.now)
    line_ids = fields.One2many('simrs.prescription.line', 'prescription_id', string='Detail Resep', copy=True)
    state = fields.Selection([
        ('draft', 'Draft'), ('finalized', 'Final'),
    ], default='draft', required=True, readonly=True, copy=False, index=True, tracking=True)

    _name_unique = models.Constraint('UNIQUE(name)', 'Nomor resep harus unik.')

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access('create')
        if any({'patient_id', 'doctor_id'} & v.keys() for v in vals_list):
            raise UserError('Identitas resep harus berasal dari pemeriksaan.')
        for vals in vals_list:
            if vals.get('state', 'draft') != 'draft':
                raise UserError('Resep baru harus berstatus Draft.')
            vals['state'] = 'draft'
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('simrs.prescription')
        examinations = self.env['simrs.examination'].browse([v.get('examination_id') for v in vals_list])
        examinations.check_access('read')
        check_clinician(self, examinations.doctor_id)
        # Existing demo behavior is preserved: prescriptions may follow a done exam.
        return super().create(vals_list)

    def write(self, vals):
        lock_records(self)
        check_clinician(self, self.doctor_id)
        if {'patient_id', 'doctor_id'} & vals.keys():
            raise UserError('Identitas resep harus berasal dari pemeriksaan.')
        if 'state' in vals:
            raise UserError('Gunakan Finalisasi Resep untuk mengubah status.')
        protected = {'name', 'examination_id', 'patient_id', 'doctor_id', 'prescription_date', 'line_ids'}
        if protected & vals.keys() and any(r.state == 'finalized' for r in self):
            raise UserError('Resep final terkunci dan tidak dapat diubah.')
        if 'examination_id' in vals:
            examination = self.env['simrs.examination'].browse(vals['examination_id'])
            examination.check_access('read')
            check_clinician(self, examination.doctor_id)
        return super().write(vals)

    def action_finalize(self):
        lock_records(self)
        check_clinician(self, self.doctor_id)
        if any(r.state != 'draft' for r in self):
            raise UserError('Hanya resep Draft yang dapat difinalisasi.')
        for record in self:
            record.invalidate_recordset(['line_ids'])
            if not record.line_ids:
                raise ValidationError('Tambahkan minimal satu obat sebelum finalisasi resep.')
            record.line_ids._check_content()
        return super().write({'state': 'finalized'})

    def unlink(self):
        lock_records(self, 'unlink')
        check_clinician(self, self.doctor_id)
        if any(r.state == 'finalized' for r in self):
            raise UserError('Resep final tidak boleh dihapus.')
        return super().unlink()


class PrescriptionLine(models.Model):
    _name = 'simrs.prescription.line'
    _description = 'Detail Resep Digital'
    _order = 'id'

    prescription_id = fields.Many2one('simrs.prescription', string='Resep', required=True, ondelete='cascade', index=True)
    name = fields.Char('Nama Obat', required=True)
    dosage = fields.Char('Dosis', required=True)
    quantity = fields.Float('Jumlah', required=True, default=1.0)
    instructions = fields.Char('Aturan Pakai', required=True)
    notes = fields.Text('Catatan')

    _quantity_positive = models.Constraint('CHECK(quantity > 0)', 'Jumlah obat harus lebih besar dari nol.')

    def _check_draft_headers(self, headers):
        lock_records(headers)
        check_clinician(self, headers.doctor_id)
        if any(header.state != 'draft' for header in headers):
            raise UserError('Detail resep final tidak dapat ditambah, diubah, atau dihapus.')

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access('create')
        headers = self.env['simrs.prescription'].browse([v.get('prescription_id') for v in vals_list])
        self._check_draft_headers(headers)
        records = super().create(vals_list)
        headers.write({'write_date': fields.Datetime.now()})
        return records

    def write(self, vals):
        self.check_access('write')
        headers = self.prescription_id
        if 'prescription_id' in vals:
            headers |= self.env['simrs.prescription'].browse(vals['prescription_id'])
        self._check_draft_headers(headers)
        result = super().write(vals)
        # Touch the parent tuple: PostgreSQL repeatable-read transactions which
        # started before a concurrent line change must retry finalization.
        headers.write({'write_date': fields.Datetime.now()})
        return result

    def unlink(self):
        self.check_access('unlink')
        headers = self.prescription_id
        self._check_draft_headers(headers)
        result = super().unlink()
        headers.write({'write_date': fields.Datetime.now()})
        return result

    @api.constrains('name', 'dosage', 'instructions', 'quantity')
    def _check_content(self):
        for record in self:
            if any(not (record[field] or '').strip() for field in ('name', 'dosage', 'instructions')):
                raise ValidationError('Nama obat, dosis, dan aturan pakai tidak boleh kosong.')
            if record.quantity <= 0:
                raise ValidationError('Jumlah obat harus lebih besar dari nol.')
