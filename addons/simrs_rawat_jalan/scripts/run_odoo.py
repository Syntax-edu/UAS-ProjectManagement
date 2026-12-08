"""Run the installed CLI using the existing container database environment."""
import os
import sys

import odoo.cli

sys.argv = ['odoo', *sys.argv[1:], '--db_host', os.environ['HOST'],
            '--db_user', os.environ['USER'], '--db_password', os.environ['PASSWORD']]
odoo.cli.main()
