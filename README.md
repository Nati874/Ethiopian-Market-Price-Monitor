# Ethiopian Market Price Monitor

Shaggar Institute of Technology · CS2030 Database Systems · Section A, Group 7 · Fall 2026  
Instructor: Professor Hana Goshu

This Python and PostgreSQL application compares food prices and lets reviewers investigate a quote without changing it. The assigned series is **Beans (fava), 100 KG**, sold at retail in ETB in Ebinat (492) and Ginnir (3663). All twelve months of 2025 have a price flagged `actual` in both markets.

| Quarter | Monthly absolute gaps in ETB per 100 kg | Mean gap |
|---|---|---:|
| Q1 | 1,944 · 958 · 425 | 1,109.00 |
| Q2 | 1,066 · 527 · 167 | 586.67 |
| Q3 | 1,496 · 2,999 · 3,533 | 2,676.00 |
| Q4 | 3,029 · 115 · 243 | 1,129.00 |

Only quarters with three matched calendar months qualify. The largest gap occurred in September, when Ebinat recorded 12,733 ETB and Ginnir recorded 9,200 ETB. This pair is the basis of the review test.

[Database design and ER diagram](DESIGN.md) · [SQL reports and CLI](app.py) · [PostgreSQL setup](setup.sql) · [Automated checks](https://github.com/Nati874/Ethiopian-Market-Price-Monitor/actions) · [Test evidence](evidence/)

## Quick start

From the repository root, run `python offline.py` with Python 3.10 or later. The preview reads the included course CSVs, validates their checksums and tests report logic in temporary SQLite tables. Use the PostgreSQL setup below for permissions, concurrent transactions and recovery. The written course report is supplied separately.

## Verified results

On 30 December 2026 an isolated local cluster loaded 66,125 prices. The repeat import added zero rows. Two competing sessions produced one committed resolution and one audit row. The restore matched all seven counts and the full history. See [verify_pg.txt](verify_pg.txt), [operations.txt](operations.txt) and [evidence/](evidence/) for the transcripts, JSON plans and snapshots. The live case is a marked test.

The monthly scan switched from sequential to indexed. The market/flag filter produced 531 rows before the series join in the baseline plan. The index narrowed this to 65 rows. Both executions returned the same 12 months, taking 43.683 ms and 3.396 ms in this single run.

## Run the PostgreSQL tests

The [GitHub Actions workflow](.github/workflows/postgres.yml) runs the offline and PostgreSQL checks on a disposable cluster. Download the `postgres-evidence` artifact for the transcripts, query plans and restore comparisons. The raw database dump is excluded. Use the following steps to reproduce the run on Windows.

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
& $py verify_pg.py | Tee-Object verify-local.txt
& $py operations.py | Tee-Object operations-local.txt
```

For a new terminal repeat the $py, PGHOST, PGPORT and PGDATABASE assignments. If you only need to load data, the same loader is available separately via `& $py app.py --user g7_loader --prompt load`. It prints new, existing and rejected counts. The checksum gate intentionally stops if the course CSV bytes change. Test malformed records through the in-memory fixtures in offline.py. A quoted "actual,aggregate" is one literal flag.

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


## Responsibilities and checks

All checks are available on `main`. The table maps the assigned work to the implementation and its test.

| Member | Responsibility | Implementation | Test |
|---|---|---|---|
| Nardos | Database design and normalization | [Schema](setup.sql) and [dependencies](DESIGN.md) | [Keys and joins](check_design.sql), [constraints](design_checks.sql) |
| Getnet | Data import and validation | [Snapshot loader](ingest.py) | [Invalid and duplicate rows](check_import.py), [repeat import](verify_pg.py) |
| Beamlak | SQL reports and fava bean analysis | [Report queries](app.py) and [monthly summaries](setup.sql) | [Quarterly edge cases](check_reports.py), [four reports](offline.py) |
| Guluma | Review system, triggers and transactions | [Case functions and audit trigger](setup.sql) | [Queue and decisions](check_queue.sql), [concurrency and rollback](verify_pg.py) |
| Nati | Python application and access control | [CLI](app.py) and [database roles](setup.sql) | [Role and parameter checks](check_access.py), [denied writes](verify_pg.py) |
| Miraj | Performance, backup, recovery and verification | [Plans and restore](operations.py), [WAL and limitations](DESIGN.md) | [Snapshot comparison](check_recovery.py) |

### Individual checks

Use the same PowerShell environment as above. The SQL tests and access check require a loaded test database. The access test uses the postgres administrator’s local libpq password file. Keep credentials outside the repository.

```powershell
psql -U postgres -v ON_ERROR_STOP=1 -f check_design.sql
& $py check_import.py
& $py check_reports.py
psql -U postgres -v ON_ERROR_STOP=1 -f check_queue.sql
& $py check_access.py
& $py check_recovery.py
```

The queue check rolls back its test rows. Identity numbers can still advance. The recovery check reads the saved plans and snapshots by default. Pass the timestamped folder from `operations.py` to check a new run.

## Data

World Food Programme (WFP) Price Database via [HDX](https://data.humdata.org/dataset/wfp-food-prices-for-ethiopia), [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/legalcode). See [data/Data_Source.txt](data/Data_Source.txt) for original URLs and SHA-256 values. Course files were renamed to prices.csv and markets.csv without changing their contents. Tables, derived results and plots are produced for this project.
