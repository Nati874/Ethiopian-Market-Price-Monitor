# Ethiopian Market Price Monitor
Shaggar Institute of Technology · CS2030 · Fall 2026 · Section A · Group 7

Start in the extracted project root. Python 3.10+ is required. `python offline.py` runs the full snapshot and SQL report checks without PostgreSQL or pip. Its SQLite copy is temporary and IDs are local. See offline-results.txt for the executed output. PostgreSQL is the operational database. Group7-Report.pdf is the five-page report, including the ER diagram on page 2.

## Verified PostgreSQL 19 run

On 30 December 2026 an isolated local cluster loaded 66,125 prices. The repeat import added zero rows. Two competing sessions produced one committed resolution and one audit row. The restore matched all seven counts and the full history. See verify_pg.txt, operations.txt and evidence/ for the transcripts, JSON plans and snapshots. The live case is a marked test.

The monthly scan switched from sequential to indexed. The market/flag filter produced 531 rows before the series join in the baseline plan. The index narrowed this to 65 rows. Both executions returned the same 12 months, taking 43.683 ms and 3.396 ms in this single run. For the measured report use python report_source.py evidence with matplotlib installed.

## Live verification options

**GitHub Actions.** Push the contents of this folder to the root of the team repository, including .github/workflows/postgres.yml and .gitattributes. The workflow uses a fresh runner, creates temporary credentials, runs the scripts and uploads postgres-evidence. Check Actions for the result. A manual run is available on the default branch. Do not run ci.py against a personal database.

**Local Windows setup.** Use a fresh PostgreSQL 15+ cluster with a postgres administrator, password authentication and the PostgreSQL bin folder on PATH. Use the same or newer pg_dump client major version as the server. These roles are cluster-wide. Run setup once with unused role names. Use a dedicated database with no other writers. Commands below use PowerShell.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
$env:PGHOST = "localhost"
$env:PGPORT = "5432"
$env:PGDATABASE = "g7_project"
createdb -U postgres g7_project
psql -U postgres -v ON_ERROR_STOP=1 -f setup.sql
psql -U postgres
```

Set distinct passwords at the psql prompt. Never commit passwords or connection strings.

```text
\password g7_loader
\password g7_reader
\password g7_checker
\q
```

Run the following in the same terminal. The first script imports both course files, tests reports and permissions, leaves a resolved [TEST] case for September Ebinat and repeats the import. It prompts for reader, checker, loader and postgres passwords. The second script needs the postgres password and creates a timestamped archive and separate restored database. It leaves the original database intact. The operations test requires at least one audited case. Inspect failures before continuing. Use Python without -O so assertions are enabled.

```powershell
& $py verify_pg.py | Tee-Object verify_pg.txt
& $py operations.py | Tee-Object operations.txt
```

For a new terminal repeat the $py, PGHOST, PGPORT and PGDATABASE assignments. The same loader is available separately via `& $py app.py --user g7_loader --prompt load`. It prints new, existing and rejected counts. The checksum gate intentionally stops if the course CSV bytes change. Test malformed records through the in-memory fixtures in offline.py. A quoted "actual,aggregate" is one literal flag.

## Analyst walkthrough

```powershell
& $py app.py --user g7_reader --prompt compare
& $py app.py --user g7_reader --prompt history --first 3663 --start 2025-01 --end 2025-12
& $py app.py --user g7_reader --prompt changes --threshold 1000
& $py app.py --user g7_reader --prompt coverage --area Amhara --flags actual aggregate "actual,aggregate"
& $py app.py --user g7_reader --prompt status
```

Defaults are commodity 104, Beans (fava), 100 KG, Retail, ETB, actual, January–December 2025. Ebinat 492 is first and Ginnir 3663 second. Use compare --help for filters. SQL in app.py uses bound parameters. Calendar months are encoded as year × 12 + month − 1. Integer division by three aligns quarter groups with January. An absolute threshold of 1,000 ETB includes changes equal to 1,000. Coverage reports per-flag and combined distinct months. The materialized view refreshes inside the import transaction.

## Reviewer walkthrough

Use the September **Ebinat** observation ID printed after # by the live compare command. Check the source before filing. Repeating file before resolution should return the same case number. The server determines permissions from the authenticated account.

```powershell
$obs = Read-Host "Ebinat September observation number"
& $py app.py --user g7_reader --prompt source $obs
& $py app.py --user g7_checker --prompt file $obs "[DEMO] September gap 3533 ETB contributes to Q3 mean 2676. Check Ebinat against source." --priority high
& $py app.py --user g7_checker --prompt queue
$caseId = Read-Host "Case number"
& $py app.py --user g7_checker --prompt resolve $caseId Keep "[DEMO] WFP course CSV records Ebinat 12733 ETB per 100 KG."
& $py app.py --user g7_reader --prompt status $obs
& $py app.py --user g7_reader --prompt source $obs
```

Other decisions are "Follow up" and "Insufficient evidence". Use personal logins with one group role per person if deploying beyond the demonstration. Never use an administrator account as the application login.

## Assignment and test map

The table lists each member’s assignment and the shared project files to review. The branch checks were added centrally and run together on main in GitHub Actions. Each member should record their own changes, test results and explanation in a pull request.

| Member | Role | Main responsibility | Implementation and evidence | Branch check |
|---|---|---|---|---|
| 1. Nardos | Database design | ERD, tables, relationships, keys, constraints, dependencies and normalization | Report p. 2, setup.sql and design_checks.sql | [check_design.sql](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/blob/database-design/check_design.sql) |
| 2. Getnet | Data import and validation | CSV processing, repeatable import, validation, NULL handling, rejected rows and duplicate-import test | ingest.py and the reimport check in verify_pg.py | [check_import.py](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/blob/data-import/check_import.py) |
| 3. Beamlak | SQL reports and fava analysis | Four reports, assigned quarterly rule, SQL techniques and report tests | app.py reports(), monthly view and offline.py | [check_reports.py](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/blob/sql-reports/check_reports.py) |
| 4. Guluma | Review system and transactions | Cases, queue, decisions, triggers, audit logs, concurrency and rollback | setup.sql and two-session tests in verify_pg.py | [check_queue.sql](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/blob/review-system/check_queue.sql) |
| 5. Nati | Python application and access | CLI, PostgreSQL connection, bound parameters and database roles | app.py, grants in setup.sql and permission checks in verify_pg.py | [check_access.py](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/blob/python-app/check_access.py) |
| 6. Miraj | Performance and recovery | Indexes, EXPLAIN ANALYZE, backup, restore, WAL, ethics and integration tests | operations.py, evidence/ and report p. 5 | [check_recovery.py](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/blob/performance-recovery/check_recovery.py) |

### Running the additional checks

Fetch the branches with `git fetch origin`, then switch to the assigned branch in a clean checkout. Run the command on the same line from the project root. The SQL checks and the CLI access check require the loaded project database. Configure PGHOST, PGPORT and PGDATABASE as above. For the Python access test use a local PostgreSQL password file for the administrator. Keep credentials outside Git.

| Branch | Command |
|---|---|
| `database-design` | `psql -U postgres -v ON_ERROR_STOP=1 -f check_design.sql` |
| `data-import` | `python check_import.py` |
| `sql-reports` | `python check_reports.py` |
| `review-system` | `psql -U postgres -v ON_ERROR_STOP=1 -f check_queue.sql` |
| `python-app` | `python check_access.py` |
| `performance-recovery` | `python check_recovery.py` |

The queue check rolls back its test rows. Identity numbers can still advance. The recovery check compares the saved execution plans and snapshots. Use operations.py for a fresh backup and restore.

## Submission checklist

1. Run the live checks. Keep verify_pg.txt, operations.txt, before.json, after.json, original.json and restored.json. Inspect for sensitive information before sharing. Do not publish the dump. The offline transcript is separate.
2. The GitHub workflow rebuilds the report after a successful live run. Locally, install matplotlib and run `python report_source.py runs/YYYYMMDD_HHMMSS` with the actual timestamp folder to regenerate it. Review the resulting plan discussion against the measured nodes. See report_source.py for the editable source (optional matplotlib dependency). A sequential scan can remain cheaper when a table is small or the predicate returns many rows. Compare actual rows and buffer reads before interpreting a timing difference.
3. Review the six contribution entries together and ensure they reflect each person's actual work. Rehearse the six demonstrations in Presentation.md. Supply the GitHub link and report once per group and grant teaching staff repository access.

## Data

World Food Programme (WFP) Price Database via [HDX](https://data.humdata.org/dataset/wfp-food-prices-for-ethiopia), [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/legalcode). See data/Data_Source.txt for original URLs and SHA-256 values. Course files were renamed to prices.csv and markets.csv without changing their contents. Tables, derived results and plots are produced for this project.

