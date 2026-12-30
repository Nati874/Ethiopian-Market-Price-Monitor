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

