"""Read-only preview and regression checks. No database server required."""
import contextlib
import csv
import io
import sqlite3
from pathlib import Path
import app

ROOT = Path(__file__).parent


class Preview:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
        ATTACH DATABASE ':memory:' AS g7;
        CREATE TABLE g7.markets(market_id INTEGER PRIMARY KEY,market,admin1);
        CREATE TABLE g7.prices(id INTEGER PRIMARY KEY,yr INTEGER,mo INTEGER,
          market_id INTEGER,market,admin1,commodity_id INTEGER,commodity,unit,
          pricetype,currency,priceflag,price NUMERIC);
        """)
        import ingest
        markets,products,series,prices,errors=ingest.prepare()
        assert (len(markets),len(products),len(series),len(prices),sum(errors.values()))==(327,96,119,66125,0)
        self.db.executemany("INSERT INTO g7.markets VALUES (?,?,?)",
                            [(k,v[0],v[2]) for k,v in markets.items()])
        self.db.executemany("INSERT INTO g7.prices VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?)",
            ((int(d[:4]),int(d[5:7]),mid,markets[mid][0],markets[mid][2],cid,products[cid][0],
              unit,kind,currency,flag,str(v[0])) for (d,mid,cid,unit,kind,currency,flag),v in prices.items()))
        self.db.execute("CREATE VIEW g7.report_prices AS SELECT * FROM prices")
        self.db.commit()
        first=next(ingest.read("prices"))
        rejected=ingest.prepare([first,dict(first,price="-1")])[-1]
        assert rejected=={"duplicate observation":1,"invalid price":1}
        print("PASS  Test-only duplicate and negative price rejected")

    def execute(self,sql,params):
        return self.db.execute(sql.replace("%%","%").replace("%s","?"),params)


def check():
    db = Preview()
    print("Offline SQL check | full WFP snapshot | local IDs only")
    means = app.run(db,app.parse(["compare"]))
    assert [f"{x:.2f}" for x in means.values()] == ["1109.00","586.67","2676.00","1129.00"]
    print("PASS  Four quarterly means")
    def output(*cmd):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = app.run(db,app.parse(cmd))
        return stream.getvalue(),result
    assert "2025 | 9 |" in output("history")[0]
    assert "2025 | 2 |" in output("changes")[0]
    coverage = output("coverage","--flags","actual","aggregate")[0]
    assert "492 | Ebinat | actual | 12" in coverage
    assert "492 | Ebinat | aggregate | 0" in coverage
    assert coverage.count(" | actual | ")==db.db.execute(
        "SELECT count(*) FROM g7.markets WHERE admin1='Amhara'").fetchone()[0]
    print("PASS  History, changes, per-flag coverage and directory markets")
    db.db.execute("DELETE FROM g7.prices WHERE market_id=492 AND mo=2 AND yr=2025 AND commodity_id=104 AND priceflag='actual'")
    report,partial = output("compare")
    assert "2025 Q1" not in partial and len(partial)==3 and "excluded 2025-02" in report
    assert "2025 | 2 | - | - | -" in output("history")[0]
    assert "2025 | 1 |" not in output("changes","--threshold","1")[0]
    print("PASS  Missing February excludes Q1 and prevents a January-March comparison")
    assert not output("compare","--unit","100 KG' OR 1=1 --")[1]
    print("PASS  SQL-like filter treated as data")
    db.db.rollback()
    for name,args in [("history",[]),("changes",[]),("coverage",["--flags","actual","aggregate","actual,aggregate"])]:
        print(name,output(name,*args)[0])
    db.db.close()


if __name__=="__main__":
    check()
