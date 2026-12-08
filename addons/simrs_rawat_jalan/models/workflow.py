"""Private server helpers: no client-supplied context flag grants a bypass."""
from odoo.exceptions import AccessError
from odoo.tools import SQL


def lock_records(records, operation='write'):
    """Serialize state checks and mutations, including concurrent finalization."""
    if not records:
        return
    records.check_access(operation)
    records.flush_recordset()
    records.env.cr.execute(SQL(
        'SELECT id FROM %s WHERE id IN %s ORDER BY id FOR UPDATE',
        SQL.identifier(records._table), tuple(records.ids),
    ))
    records.invalidate_recordset(flush=False)


def check_clinician(records, doctors):
    """Enforce ownership even if another operational role broadens read rules."""
    user = records.env.user
    if records.env.su or user.has_group('simrs_rawat_jalan.group_simrs_manager'):
        return
    if not user.has_group('simrs_rawat_jalan.group_simrs_doctor') or any(
        doctor.sudo().user_id != user or not doctor.active for doctor in doctors
    ):
        raise AccessError('Hanya dokter pemilik atau SIMRS Manager yang dapat mengubah data klinis ini.')
