from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Doctor(models.Model):
    _name = 'simrs.doctor'
    _description = 'Dokter Rawat Jalan'
    _order = 'name, id'
    _rec_names_search = ['name', 'code', 'specialization']

    name = fields.Char('Nama Dokter', required=True, index=True)
    code = fields.Char('Kode Dokter', required=True, copy=False, index=True)
    specialization = fields.Char('Spesialisasi / Poli', required=True)
    phone = fields.Char('Nomor Telepon')
    active = fields.Boolean('Aktif', default=True)
    user_id = fields.Many2one(
        'res.users', string='User Odoo', ondelete='restrict', index=True, copy=False,
        domain=[('share', '=', False)], groups='simrs_rawat_jalan.group_simrs_manager',
        help='Opsional. Hanya satu dokter aktif boleh memakai user yang sama.',
    )

    _code_unique = models.Constraint('UNIQUE(code)', 'Kode dokter harus unik.')
    _active_user_unique = models.UniqueIndex(
        '(user_id) WHERE active AND user_id IS NOT NULL',
        'User Odoo sudah digunakan dokter aktif lain.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        # Archiving a previous doctor may still be buffered by the ORM. Flush
        # before INSERT so the partial index sees the current active mapping.
        self.flush_model(['active', 'user_id'])
        return super().create(vals_list)

    @api.constrains('user_id', 'active')
    def _check_user_mapping(self):
        for doctor in self.sudo():
            if doctor.user_id and doctor.user_id.share:
                raise ValidationError('Dokter hanya dapat dihubungkan ke user internal.')
            if doctor.active and doctor.user_id and self.sudo().search_count([
                ('id', '!=', doctor.id), ('active', '=', True),
                ('user_id', '=', doctor.user_id.id),
            ]):
                raise ValidationError('User Odoo sudah digunakan dokter aktif lain.')
