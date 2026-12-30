"""CS2030 A7. Run python app.py --help for commands."""
import argparse
import ingest
import getpass
import sys
from datetime import date
from decimal import Decimal


def month(value):
    d = date.fromisoformat(value + "-01")
    return d.year * 12 + d.month - 1


def label(n):
    return f"{n//12:04d}-{n%12+1:02d}"


def show(cursor):
    print(" | ".join(col[0] for col in cursor.description))
    count = 0
    for row in cursor:
        print(" | ".join("-" if v is None else str(v) for v in row))
        count += 1
    if not count:
        print("(no rows)")


def reports(db, a):
    # Only fixed SQL fragments are composed. All filter values are bound.
    flags = list(dict.fromkeys(a.flags))
    placeholders = ",".join(["(%s)"] * len(flags))
    base = f"""WITH RECURSIVE calendar(n) AS (
        SELECT CAST(%s AS integer) UNION ALL SELECT n+1 FROM calendar WHERE n<%s
    ), flags(flag) AS (VALUES {placeholders}), selected AS (
        SELECT p.*,c.n FROM g7.report_prices p JOIN calendar c ON p.yr*12+p.mo-1=c.n
        JOIN flags f ON f.flag=p.priceflag
        WHERE commodity_id=%s AND unit=%s AND pricetype=%s AND currency=%s
    ) """
    args = [a.start,a.end,*flags,a.commodity,a.unit,a.kind,a.currency]
    print(label(a.start), "to", label(a.end), "| commodity", a.commodity,
          a.unit,a.kind,a.currency,"| flags", ", ".join(flags))
    if a.command == "coverage":
        show(db.execute(base + """
        SELECT m.market_id,m.market,f.flag,count(DISTINCT s.n) AS months,
          (SELECT count(DISTINCT t.n) FROM selected t WHERE t.market_id=m.market_id) AS any_selected_flag
        FROM g7.markets m CROSS JOIN flags f LEFT JOIN selected s
          ON s.market_id=m.market_id AND s.priceflag=f.flag
        WHERE m.admin1=%s GROUP BY m.market_id,m.market,f.flag ORDER BY 1,3""",
                        args+[a.area]))
        return
    if a.command in ("history","changes"):
        print("Market ID",a.first)
        series = base + """, series AS (
          SELECT c.n,p.id,p.market,p.price FROM calendar c LEFT JOIN selected p
          ON p.n=c.n AND p.market_id=%s
        ) """
        if a.command == "history":
            sql = "SELECT n/12 AS year,n%12+1 AS month,id,market,price FROM series ORDER BY n"
            params = args+[a.first]
        else:
            print("Absolute change >=",a.threshold,a.currency)
            sql = """, diff AS (SELECT *,lag(price) OVER(ORDER BY n) AS prev,
                lag(id) OVER(ORDER BY n) AS prev_id FROM series)
                SELECT market,(n-1)/12 AS prev_year,(n-1)%12+1 AS prev_month,prev_id,prev,
                n/12 AS year,n%12+1 AS month,id,price,price-prev AS change
                FROM diff WHERE abs(price-prev)>=%s ORDER BY n"""
            params = args+[a.first,a.threshold]
        show(db.execute(series+sql.replace("%12","%%12"),params))
        return
    pair = base + """, pairs AS (
        SELECT x.n,x.market AS first_market,x.id AS first_id,x.price AS first_price,
        y.market AS second_market,y.id AS second_id,y.price AS second_price,
        x.price-y.price AS difference,abs(x.price-y.price) AS gap
        FROM selected x JOIN selected y ON y.n=x.n
        WHERE x.market_id=%s AND y.market_id=%s
    ) """
    params = args+[a.first,a.second]
    print("First",a.first,"minus second",a.second,"| absolute gap used for quarters")
    rows = db.execute(pair+"SELECT * FROM pairs ORDER BY n",params).fetchall()
    for n,m1,i1,p1,m2,i2,p2,d,gap in rows:
        print(f"{label(n)} | {m1} #{i1} {p1} | {m2} #{i2} {p2} | difference {d} | gap {gap}")
    excluded = db.execute(pair+"SELECT n FROM calendar EXCEPT SELECT n FROM pairs ORDER BY 1",params)
    print("Matched",len(rows),"| excluded",", ".join(label(r[0]) for r in excluded) or "none")
    result = db.execute(pair+"""
        SELECT n/3 AS q, sum(gap) FROM pairs GROUP BY n/3
        HAVING count(DISTINCT n)=3 ORDER BY q""",params)
    means = {f"{q//4} Q{q%4+1}":Decimal(str(total))/3 for q,total in result}
    print("Complete quarters | mean absolute gap")
    for key,value in means.items():
        print(f"{key} | {value:.2f} {a.currency} per {a.unit}")
    if not means:
        print("(no complete quarters)")
    return means


def parse(argv=None):
    p = argparse.ArgumentParser(description="Ethiopian Market Price Monitor | A7")
    p.add_argument("--user",help="PostgreSQL login, defaults to PGUSER")
    p.add_argument("--prompt",action="store_true",help="prompt for database password")
    sub = p.add_subparsers(dest="command",required=True)
    sub.add_parser("load")
    sub.add_parser("source").add_argument("obs",type=int)
    sub.add_parser("queue")
    sub.add_parser("status").add_argument("obs",type=int,nargs="?")
    filing = sub.add_parser("file")
    filing.add_argument("obs",type=int)
    filing.add_argument("reason")
    filing.add_argument("--priority",choices=["normal","high"],default="normal")
    close = sub.add_parser("resolve")
    close.add_argument("case",type=int)
    close.add_argument("decision",choices=["Keep","Follow up","Insufficient evidence"])
    close.add_argument("reason")
    for name in ("compare","history","changes","coverage"):
        s = sub.add_parser(name)
        s.add_argument("--start",type=month,default="2025-01")
        s.add_argument("--end",type=month,default="2025-12")
        s.add_argument("--commodity",type=int,default=104)
        s.add_argument("--unit",default="100 KG")
        s.add_argument("--kind",default="Retail")
        s.add_argument("--currency",default="ETB")
        s.add_argument("--flags",nargs="+",default=["actual"])
        s.add_argument("--first",type=int,default=492)
        if name=="compare":
            s.add_argument("--second",type=int,default=3663)
        if name=="changes":
            s.add_argument("--threshold",type=int,default=1000)
        if name=="coverage":
            s.add_argument("--area",default="Amhara")
    a = p.parse_args(argv)
    if hasattr(a,"start"):
        if a.start>a.end or a.end-a.start>998:
            p.error("Choose an ordered range of at most 999 months")
        if a.command!="coverage" and len(a.flags)!=1:
            p.error("Choose one flag for comparable prices. Coverage allows multiple flags.")
        if getattr(a,"threshold",1)<=0 or getattr(a,"second",None)==a.first:
            p.error("Use different markets and a positive threshold")
    return a


def run(db,a):
    if a.command=="load":
        ingest.load(db)
    elif a.command=="source":
        show(db.execute("SELECT * FROM g7.prices WHERE id=%s",(a.obs,)))
    elif a.command=="queue":
        show(db.execute("SELECT * FROM g7.queue ORDER BY (priority='high') DESC,opened_at,case_id"))
    elif a.command=="status":
        sql = "SELECT * FROM g7.status"
        if a.obs is None:
            show(db.execute(sql+" ORDER BY case_id"))
        else:
            show(db.execute(sql+" WHERE observation_id=%s ORDER BY case_id",(a.obs,)))
    elif a.command=="file":
        cid,new = db.execute("SELECT * FROM g7.file_case(%s,%s,%s)",
                             (a.obs,a.reason,a.priority)).fetchone()
        print("Opened case" if new else "Existing open case",cid)
    elif a.command=="resolve":
        show(db.execute("SELECT g7.resolve_case(%s,%s,%s) AS resolved_case",
                        (a.case,a.decision,a.reason)))
    else:
        return reports(db,a)


if __name__=="__main__":
    options = parse()
    try:
        import psycopg
    except ImportError:
        sys.exit("Install dependencies with python -m pip install -r requirements.txt")
    try:
        with psycopg.connect(user=options.user,
                             password=getpass.getpass() if options.prompt else None) as connection:
            run(connection,options)
    except (psycopg.Error,OSError,KeyError,ValueError) as exc:
        sys.exit("Command failed: "+str(exc))
