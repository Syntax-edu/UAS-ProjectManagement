"""Read-only fingerprints; never prints patient values or database credentials.

Run in the existing Odoo container with --save/--compare paths in this addon.
Comparison projects original columns so additive schema changes are supported.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

import psycopg2
from psycopg2 import sql


def snapshot(baseline=None):
    connection = psycopg2.connect(
        host=os.environ['HOST'], user=os.environ['USER'],
        password=os.environ['PASSWORD'], dbname='kelompok3_ega_yasser_farras',
    )
    connection.set_session(readonly=True, isolation_level='REPEATABLE READ')
    tables = [
        'simrs_patient', 'simrs_doctor', 'simrs_registration', 'simrs_examination',
        'simrs_prescription', 'simrs_prescription_line', 'project_project',
        'project_task', 'project_milestone', 'account_analytic_line',
        'task_dependencies_rel', 'project_task_user_rel',
    ]
    result = {}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM project_project WHERE name->>'en_US'=%s",
                           ('SIMRS Rawat Jalan - Agile Scrum',))
            ids = [row[0] for row in cursor.fetchall()]
            assert len(ids) == 1, 'Expected exactly one existing SIMRS project'
            project_id = ids[0]
            for table in tables:
                condition, params = '', ()
                if table == 'project_project':
                    condition, params = ' WHERE id=%s', (project_id,)
                elif table in ('project_task', 'project_milestone', 'account_analytic_line'):
                    condition, params = ' WHERE project_id=%s', (project_id,)
                elif table in ('task_dependencies_rel', 'project_task_user_rel'):
                    condition = ' WHERE task_id IN (SELECT id FROM project_task WHERE project_id=%s)'
                    params = (project_id,)
                columns = baseline[table]['columns'] if baseline else None
                projection = sql.SQL(',').join(map(sql.Identifier, columns)) if columns else sql.SQL('*')
                cursor.execute(sql.SQL('SELECT {} FROM {}' + condition + ' ORDER BY 1,2').format(
                    projection, sql.Identifier(table)), params)
                rows = cursor.fetchall()
                columns = [item.name for item in cursor.description]
                result[table] = {
                    'columns': columns, 'count': len(rows),
                    'sha256': hashlib.sha256(json.dumps(rows, default=str, sort_keys=True).encode()).hexdigest(),
                }
            cursor.execute('SELECT count(*) FILTER (WHERE parent_id IS NULL), '
                           'count(*) FILTER (WHERE parent_id IS NOT NULL) '
                           'FROM project_task WHERE project_id=%s', (project_id,))
            print('PROJECT', project_id, 'TASKS_SUBTASKS', cursor.fetchone())
    finally:
        connection.rollback()
        connection.close()
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--save')
    parser.add_argument('--compare')
    args = parser.parse_args()
    baseline = json.loads(Path(args.compare).read_text()) if args.compare else None
    actual = snapshot(baseline)
    if args.save:
        destination = Path(args.save)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(actual, indent=2))
    print(json.dumps(actual, indent=2))
    if baseline is not None:
        assert actual == baseline, 'Stored existing data changed; inspect before proceeding'
        print('EXISTING_DATA_AND_PROJECT_UNCHANGED PASS')
