"""Read-only HTTP checks against the running web process, not a fresh shell.

Passwords are prompted or supplied via environment; never stored in this file.
This checks Owl's input architecture/field metadata, not browser rendering.
"""
import argparse
import getpass
import http.cookiejar
import json
import os
import urllib.request

from view_consistency import validate_architecture


VIEWS = {
    'simrs.patient': ['list', 'form', 'search'],
    'simrs.doctor': ['list', 'form', 'search'],
    'simrs.registration': ['list', 'form', 'kanban', 'search'],
    'simrs.examination': ['list', 'form', 'search'],
    'simrs.prescription': ['list', 'form', 'search'],
}
EXPECTED_FIELDS = {
    'simrs.patient': ['patient_status', 'registration_count'],
    'simrs.registration': ['medical_record_number', 'doctor_specialization', 'examination_count'],
    'simrs.examination': ['medical_record_number', 'patient_gender', 'patient_birth_date', 'doctor_specialization', 'prescription_count'],
    'simrs.prescription': ['medical_record_number'],
}
ROLE_MODELS = {
    'manager': list(VIEWS),
    'loket': list(VIEWS),
    'dokter': list(VIEWS),
    'farmasi': ['simrs.prescription'],
}


def verify(origin, database, login, password, role):
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )

    def rpc(path, params):
        request = urllib.request.Request(
            origin.rstrip('/') + path,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params, 'id': 1}).encode(),
            headers={'Content-Type': 'application/json'},
        )
        with opener.open(request, timeout=45) as response:
            assert response.status == 200
            payload = json.load(response)
        if 'error' in payload:
            raise AssertionError(payload['error'].get('data', {}).get('message', 'HTTP RPC failed'))
        # Session destroy may legitimately return an empty JSON object.
        return payload.get('result')

    session = rpc('/web/session/authenticate', {
        'db': database, 'login': login, 'password': password,
    })
    assert session and session.get('uid'), 'Authentication failed; no password was changed'

    def call(model, method, args=None, kwargs=None):
        return rpc('/web/dataset/call_kw/' + model + '/' + method, {
            'model': model, 'method': method, 'args': args or [], 'kwargs': kwargs or {},
        })

    view_count = field_count = 0
    for model in ROLE_MODELS[role]:
        fields = call(model, 'fields_get', kwargs={'attributes': ['type', 'readonly']})
        for name in EXPECTED_FIELDS.get(model, []):
            assert name in fields, f'Live web process is stale: {model}.{name} missing; reload Odoo Python process'
        result = call(model, 'get_views', kwargs={
            'views': [[False, kind] for kind in VIEWS[model]], 'options': {},
        })
        display_fields = set()
        for kind, view in result['views'].items():
            field_count += validate_architecture(model, view['arch'], result['models'])
            view_count += 1
        # Exercise actual data loading, including the new summary/counter fields.
        for name, field in fields.items():
            if name in EXPECTED_FIELDS.get(model, []) or name in ('id', 'name', 'state'):
                display_fields.add(name)
        rows = call(model, 'search_read', kwargs={'domain': [], 'fields': sorted(display_fields), 'limit': 1})
        print('LIVE_VIEW_MODEL_DATA PASS', role, model, len(result['views']), 'views', len(rows), 'sample rows')
    print('LIVE_ROLE PASS', role, view_count, 'views', field_count, 'field nodes')
    rpc('/web/session/destroy', {})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--origin', default='http://127.0.0.1:8069')
    parser.add_argument('--database', default='kelompok3_ega_yasser_farras')
    parser.add_argument('--all-roles', action='store_true')
    args = parser.parse_args()
    password = os.environ.get('SIMRS_UAT_PASSWORD') or getpass.getpass('Temporary UAT password: ')
    for role in ROLE_MODELS if args.all_roles else ['manager']:
        verify(args.origin, args.database, f'uat.{role}@simrs.local', password, role)
    print('LIVE_CORE_UI_FIELD_CONSISTENCY PASS (server HTTP; visual browser UAT not performed)')
