"""Compile native backend CSS and verify served assets; run via Odoo shell.

Only generated asset attachments are committed. No business records are edited.
This is an asset health check, not a substitute for browser visual UAT.
"""
import ast
import http.cookiejar
import urllib.request
from pathlib import Path


root = Path('/mnt/extra-addons/simrs_rawat_jalan')
manifest = ast.literal_eval((root / '__manifest__.py').read_text())
assert manifest['assets']['web.assets_backend'] == ['simrs_rawat_jalan/static/src/scss/simrs.scss']
bundle = env['ir.qweb']._get_asset_bundle('web.assets_backend', css=True, js=False)
attachments = bundle.css()
assert not bundle.css_errors, bundle.css_errors
assert attachments
css = '\n'.join(attachment.raw.decode() for attachment in attachments)
for selector in ('.simrs_form', '.simrs_patient_summary', '.simrs_final_badge', '.simrs_registration_kanban'):
    assert selector in css, selector
assert '## CSS error message ##' not in css
print('NATIVE_BACKEND_CSS_COMPILE PASS', len(css), 'bytes')
env.cr.commit()

opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
origin = 'http://127.0.0.1:8069'
with opener.open(origin + '/web/login?db=kelompok3_ega_yasser_farras', timeout=30) as response:
    assert response.status == 200
    print('HTTP_LOGIN', response.status)
for attachment in attachments:
    with opener.open(origin + attachment.url, timeout=30) as response:
        payload = response.read()
        assert response.status == 200 and b'.simrs_form' in payload
        print('HTTP_BACKEND_CSS', response.status, len(payload), 'bytes')
for filename, signature in [('icon.png', b'\x89PNG'), ('icon.svg', b'<svg')]:
    with opener.open(origin + '/simrs_rawat_jalan/static/description/' + filename, timeout=30) as response:
        assert response.status == 200 and response.read().startswith(signature)
        print('HTTP_ORIGINAL_ICON', filename, response.status)
env.cr.rollback()
