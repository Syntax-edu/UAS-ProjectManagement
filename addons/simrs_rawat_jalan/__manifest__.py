{
    'name': 'SIMRS Rawat Jalan',
    'summary': 'Pasien, dokter, registrasi, pemeriksaan, dan resep digital',
    'description': 'SIMRS Rawat Jalan: role-based access, workflow integrity, clinical finalization, and native audit trail.',
    'version': '19.0.1.2.0',
    'category': 'Services',
    'license': 'LGPL-3',
    'author': 'Tim SIMRS Rawat Jalan',
    'depends': ['base', 'mail', 'web'],
    'assets': {
        'web.assets_backend': ['simrs_rawat_jalan/static/src/scss/simrs.scss'],
    },
    'data': [
        'security/simrs_security.xml', 'security/ir.model.access.csv',
        'security/simrs_rules.xml', 'data/sequences.xml',
        'views/patient_views.xml', 'views/doctor_views.xml',
        'views/registration_views.xml', 'views/examination_views.xml',
        'views/prescription_views.xml', 'views/menus.xml',
    ],
    'application': True,
    'installable': True,
}
