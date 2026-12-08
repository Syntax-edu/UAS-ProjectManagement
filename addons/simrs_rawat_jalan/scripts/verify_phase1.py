"""Read-only assertions through Odoo shell, without printing clinical values."""
import json
import ast
from pathlib import Path
import xml.etree.ElementTree as ET


root = Path('/mnt/extra-addons/simrs_rawat_jalan')
baseline_name = env.context.get('simrs_validation_baseline', 'core-ui-before.json')
baseline = json.loads((root / '.validation' / baseline_name).read_text())
manager = env(user=env.ref('base.user_admin'), su=False)
assert manager.user.has_group('simrs_rawat_jalan.group_simrs_manager')
for table, old in baseline.items():
    if not table.startswith('simrs_'):
        continue
    model = table.replace('simrs_', 'simrs.', 1)
    if model == 'simrs.prescription_line':
        model = 'simrs.prescription.line'
    rows = manager[model].with_context(active_test=False).search([])
    assert len(rows) == old['count'], model
    assert len(rows.read(old['columns'])) == old['count'], model
    print('EXISTING_READABLE', model, len(rows))
    assert not env[model].with_user(env.ref('base.public_user')).has_access('read')

registrations = manager['simrs.registration'].search([])
for registration in registrations:
    if registration.examination_ids:
        assert len(registration.examination_ids) == 1
        examination = registration.examination_ids
        assert registration.state == examination.state
        for prescription in examination.prescription_ids:
            assert prescription.patient_id == registration.patient_id
            assert prescription.doctor_id == registration.doctor_id
            assert prescription.state in ('draft', 'finalized')
            assert all(line.quantity > 0 for line in prescription.line_ids)
print('EXISTING_END_TO_END PASS')

acl = env['ir.model.access'].search([('model_id.model', 'like', 'simrs.%'), ('active', '=', True)])
assert len(acl) == 22
assert not acl.filtered(lambda row: row.group_id == env.ref('base.group_user'))
rules = env['ir.rule'].search([('model_id.model', 'like', 'simrs.%'), ('active', '=', True)])
assert len(rules) == 22
print('SECURITY', len(acl), 'ACL', len(rules), 'RULES')
module = env['ir.module.module'].search([('name', '=', 'simrs_rawat_jalan')])
manifest = ast.literal_eval((root / '__manifest__.py').read_text())
assert module.state == 'installed' and module.latest_version == manifest['version']
assert not env['res.users'].with_context(active_test=False).search_count([
    '|', '|', ('login', '=like', 'phase1-%'), ('login', '=like', 'simrs-smoke-%'),
    ('login', '=like', 'smoke-%'),
])


def normalize(element):
    return (element.tag, tuple(sorted(element.attrib.items())),
            (element.text or '').strip(), tuple(normalize(child) for child in element))


checked = 0
for path in sorted((root / 'views').glob('*_views.xml')):
    for record in ET.parse(path).getroot().findall('record'):
        if record.get('model') != 'ir.ui.view':
            continue
        view = env.ref('simrs_rawat_jalan.' + record.get('id'))
        assert view.active
        assert normalize(ET.fromstring(view.arch_db)) == normalize(record.find("field[@name='arch']")[0])
        checked += 1
assert checked == 16
print('VIEWS_SOURCE_MATCH', checked, 'PASS')
print('MODULE_VERSION', module.latest_version, 'PASS')
env.cr.rollback()
