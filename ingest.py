"""Course snapshot validation shared by PostgreSQL and the offline checks."""
import csv
import hashlib
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "data"
HASH = {"markets":"29fa06eb154939881f9e84990fbad54b15bebd75b55b36c62bcb68393e39880e",
        "prices":"22df31f0f8feeb960baff7aa8addb97c349fe20568f997e12ae660780ae4fc5f"}


def read(name):
    path = ROOT / (name+".csv")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=HASH[name]:
        raise ValueError("Course checksum mismatch: "+name)
    with path.open(encoding="utf-8-sig",newline="") as stream:
        yield from csv.DictReader(stream)


def number(value):
    x = Decimal(value)
    if not x.is_finite():
        raise ValueError("nonfinite number")
    return x


def prepare(extra=()):
    markets, commodities, series, prices = {}, {}, set(), {}
    errors = Counter()
    for row in read("markets"):
        mid=int(row["market_id"])
        if mid in markets or mid<=0 or not row["market"] or row["countryiso3"]!="ETH":
            raise ValueError("Invalid directory key or name")
        markets[mid]=tuple(row[k] or None for k in
                          ("market","countryiso3","admin1","admin2","latitude","longitude"))
    from itertools import chain
    for r in chain(read("prices"),extra):
        try:
            mid,cid=int(r["market_id"]),int(r["commodity_id"])
            d=date.fromisoformat(r["date"])
            if d.day!=15 or mid not in markets or cid<=0:
                raise ValueError("invalid date or reference")
            m=markets[mid]
            if (m[0],*m[2:])!=tuple(r[k] or None for k in ("market","admin1","admin2","latitude","longitude")):
                raise ValueError("directory mismatch")
            product=(r["commodity"],r["category"])
            if not all(product) or commodities.get(cid,product)!=product:
                raise ValueError("invalid commodity")
            s=(cid,r["unit"],r["pricetype"],r["currency"])
            flag=r["priceflag"]
            if not s[1] or s[2] not in ("Retail","Wholesale") or s[3]!="ETB" or flag not in ("actual","aggregate","actual,aggregate"):
                raise ValueError("invalid series or flag")
            price=number(r["price"])
            usd=number(r["usdprice"]) if r["usdprice"] else None
            if price<=0 or (usd is not None and usd<0):
                raise ValueError("invalid price")
            key=(d.isoformat(),mid,*s,flag)
            if key in prices:
                raise ValueError("duplicate observation")
            commodities[cid]=product
            series.add(s)
            prices[key]=(price,usd)
        except (ValueError,InvalidOperation,KeyError,TypeError) as exc:
            errors[str(exc) or "invalid field"]+=1
    print("Validated markets, commodities, series, observations:",len(markets),len(commodities),len(series),len(prices))
    print("Rejected:",sum(errors.values()),dict(errors))
    return markets,commodities,sorted(series),prices,errors


def load(db):
    markets,commodities,series,prices,errors=prepare()
    with db.transaction(),db.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(2030007)")
        c.executemany("INSERT INTO g7.markets VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                      [(k,*v) for k,v in markets.items()])
        print("New markets:",c.rowcount)
        c.executemany("INSERT INTO g7.commodity VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                      [(k,*v) for k,v in commodities.items()])
        c.executemany("""INSERT INTO g7.series(commodity_id,unit,pricetype,currency)
                      VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING""",series)
        c.execute("""CREATE TEMP TABLE stage7(observed date,market_id int,commodity_id int,
                    unit text,pricetype text,currency text,priceflag text,price numeric,usdprice numeric)
                    ON COMMIT DROP""")
        with c.copy("COPY pg_temp.stage7 FROM STDIN") as stream:
            for key,value in prices.items():
                stream.write_row((*key,*value))
        c.execute("""INSERT INTO g7.observation(observed,market_id,series_id,priceflag,price,usdprice)
            SELECT observed,market_id,series_id,priceflag,price,usdprice FROM pg_temp.stage7
            JOIN g7.series USING(commodity_id,unit,pricetype,currency)
            ORDER BY observed,market_id,series_id,priceflag ON CONFLICT DO NOTHING""")
        inserted=c.rowcount
        print("Inserted prices:",inserted,"Existing:",len(prices)-inserted)
        c.execute("SELECT g7.refresh_monthly()")
        return inserted

