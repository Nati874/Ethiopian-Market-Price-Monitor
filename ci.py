"""Only for the temporary local PostgreSQL cluster in GitHub Actions."""
import os
import secrets
import subprocess
import sys
import psycopg
from psycopg import sql

if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PGDATABASE")!="g7_ci" or os.getenv("PGHOST")!="127.0.0.1":
    sys.exit("This script is for the disposable CI database only")
env=dict(os.environ)
with psycopg.connect(user="postgres",password=env["G7_CI_postgres"]) as db:
    for role in ("g7_loader","g7_checker","g7_reader"):
        pw=secrets.token_hex(24)
        env["G7_CI_"+role]=pw
        db.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role),sql.Literal(pw)))
for task in ("verify_pg","operations"):
    with open(task+".txt","w",encoding="utf8") as log:
        subprocess.run([sys.executable,task+".py"],env=env,stdout=log,check=True)
    print(open(task+".txt",encoding="utf8").read())


# Test all six role assignments on the same disposable cluster.
from pathlib import Path
admin_env = dict(env, PGPASSWORD=env["G7_CI_postgres"])
for filename in ("check_design.sql", "check_queue.sql"):
    subprocess.run(["psql", "-U", "postgres", "-v", "ON_ERROR_STOP=1", "-f", filename],
                   env=admin_env, check=True)
for filename in ("check_import.py", "check_reports.py", "check_access.py"):
    subprocess.run([sys.executable, filename], env=admin_env, check=True)
latest = max(path for path in Path("runs").iterdir() if path.is_dir())
subprocess.run([sys.executable, "check_recovery.py", str(latest)], env=env, check=True)
