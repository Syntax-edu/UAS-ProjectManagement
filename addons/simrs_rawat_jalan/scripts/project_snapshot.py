"""Read-only fingerprint of the existing development project and its records."""
import hashlib
import json

projects = env['project.project'].search([('name', '=', 'SIMRS Rawat Jalan - Agile Scrum')])
assert projects, 'Existing SIMRS project was not found'
records = [('project.project', projects),
           ('project.task', env['project.task'].search([('project_id', 'in', projects.ids)]))]
for model in ('project.milestone', 'account.analytic.line'):
    if model in env:
        records.append((model, env[model].search([('project_id', 'in', projects.ids)])))
result = {}
for model, rows in records:
    # Exclude runtime metrics such as duration_tracking that change with time.
    data = rows.read([name for name, field in rows._fields.items() if field.store])
    result[model] = {'ids': rows.ids, 'sha256': hashlib.sha256(
        json.dumps(data, default=str, sort_keys=True).encode()).hexdigest(),
        'latest_write': str(max(rows.mapped('write_date'), default=False))}
print('PROJECT_SNAPSHOT', json.dumps(result, sort_keys=True))
