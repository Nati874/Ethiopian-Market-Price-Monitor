"""Live tests. Use a dedicated sample database after load. Keeps one marked case."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from getpass import getpass
import os

def secret(name):
    return os.environ.get("G7_CI_"+name) or getpass(name+" password: ")
import time
import psycopg
import app
import ingest
from operations import snapshot


def denied(conn,sql,params=()):
    try:
        with conn.transaction():
            conn.execute(sql,params)
            raise AssertionError("Unexpected permission: "+sql)
    except psycopg.errors.InsufficientPrivilege as e:
        print("PASS",conn.info.user,e.sqlstate,sql)


def main():
    with ExitStack() as stack:
        def login(name,password=None):
            credential = password if password is not None else secret(name)
            conn = stack.enter_context(psycopg.connect(user=name,password=credential,autocommit=True))
            conn.execute("SET statement_timeout='15s'")
            print("Connected",conn.info.dbname,conn.info.user)
            return conn

        reader = login("g7_reader")
        pw = secret("g7_checker")
        reviewer = login("g7_checker",pw)
        rival = login("g7_checker",pw)
        loader = login("g7_loader")
        admin = login("postgres")
        assert reader.info.dbname==admin.info.dbname==reviewer.info.dbname==loader.info.dbname
        with loader.transaction():
            ingest.load(loader)
        assert snapshot(admin)[0]["observation"]==66125
        assert snapshot(admin)[0]["monthly"]==66125
        from pathlib import Path
        admin.execute(Path(__file__).with_name("design_checks.sql").read_text(encoding="utf8"))
        print("PASS duplicate keys, orphan and invalid priority blocked")
        means=app.run(reader,app.parse(["compare"]))
        assert [f"{v:.2f}" for v in means.values()]==["1109.00","586.67","2676.00","1129.00"]
        for cmd in ("history","changes","coverage"):
            app.run(reader,app.parse([cmd]))
        obs=reader.execute("""SELECT id FROM g7.prices WHERE market_id=492 AND commodity_id=104
            AND yr=2025 AND mo=9 AND unit='100 KG' AND pricetype='Retail'
            AND priceflag='actual' AND currency='ETB'""").fetchone()[0]
        file_sql="SELECT * FROM g7.file_case(%s,%s,%s)"
        resolve="SELECT g7.resolve_case(%s,%s,%s)"
        filing=(obs,"[TEST] Verify September Ebinat price behind Q3 mean 2676, monthly gap 3533","high")
        denied(reader,file_sql,filing)
        denied(reader,"UPDATE g7.cases SET reason='x' WHERE false")
        denied(reader,"SELECT * FROM g7.queue")
        denied(loader,file_sql,filing)
        denied(loader,"DELETE FROM g7.cases WHERE false")
        denied(reviewer,"UPDATE g7.observation SET price=1 WHERE false")
        assert not reviewer.execute("SELECT has_table_privilege(current_user, 'g7.prices', 'UPDATE') OR has_any_column_privilege(current_user, 'g7.prices', 'UPDATE')").fetchone()[0]
        denied(reviewer,"UPDATE g7.audit SET decision='Keep' WHERE false")
        denied(reviewer,"DELETE FROM g7.audit WHERE false")
        denied(reviewer,"UPDATE g7.cases SET decision='Keep' WHERE false")
        if reader.execute("SELECT 1 FROM g7.status WHERE observation_id=%s AND status='Open'",
                          (obs,)).fetchone():
            raise RuntimeError("Use a sample database with no open September Ebinat case.")
        cid,new=reviewer.execute(file_sql,filing).fetchone()
        assert new and reviewer.execute(file_sql,filing).fetchone()==(cid,False)
        assert reviewer.execute("SELECT 1 FROM g7.queue WHERE case_id=%s",(cid,)).fetchone()
        print("PASS duplicate returns existing open case",cid)
        decision=(cid,"Follow up","[TEST] Confirm September price with market reporter")
        denied(reader,resolve,decision)
        def state():
            return admin.execute("""SELECT decision,(SELECT count(*) FROM g7.audit WHERE case_id=%s)
                FROM g7.cases WHERE case_id=%s""",(cid,cid)).fetchone()
        try:
            with reviewer.transaction():
                reviewer.execute(resolve,decision)
                reviewer.execute("SELECT 1/0")
        except psycopg.errors.DivisionByZero:
            pass
        assert state()==(None,0)
        print("PASS forced failure rolled back case and audit")
        def compete():
            try:
                rival.execute(resolve,(cid,"Keep","[TEST] Second attempt"))
            except psycopg.errors.RaiseException as e:
                assert "already resolved" in str(e)
                return "blocked then rejected"
            raise AssertionError("Second resolution succeeded")
        with ThreadPoolExecutor(max_workers=1) as pool:
            with reviewer.transaction():
                reviewer.execute(resolve,decision)
                second=pool.submit(compete)
                for _ in range(100):
                    if admin.execute("SELECT %s=ANY(pg_blocking_pids(%s))",
                                     (reviewer.info.backend_pid,rival.info.backend_pid)).fetchone()[0]:
                        break
                    time.sleep(.05)
                else:
                    raise AssertionError("No lock wait observed")
            print("Second writer",second.result())
        assert state()==("Follow up",1)
        assert admin.execute("SELECT reviewer FROM g7.audit WHERE case_id=%s",(cid,)).fetchone()[0]=="g7_checker"
        assert reader.execute("SELECT status,decision FROM g7.status WHERE case_id=%s",
                              (cid,)).fetchone()==("Resolved","Follow up")
        # A rolled-back direct SQL resolution tests the trigger outside the CLI.
        with admin.transaction(force_rollback=True):
            direct=admin.execute(file_sql,filing).fetchone()[0]
            admin.execute("""UPDATE g7.cases SET decision='Keep',resolution='[TEST] trigger',
                resolved_at=clock_timestamp(),resolved_by=session_user WHERE case_id=%s""",(direct,))
            assert admin.execute("SELECT count(*) FROM g7.audit WHERE case_id=%s",(direct,)).fetchone()[0]==1
        print("PASS direct SQL resolution audited, temporary test rolled back")
        before=snapshot(admin)
        with loader.transaction():
            assert ingest.load(loader)==0
        assert before==snapshot(admin)
        print("PASS repeat import preserves counts and history")
        print("PASS one committed resolution, one audit row and visible analyst status",cid)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    main()
