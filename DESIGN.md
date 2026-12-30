# Database design

[Project overview](README.md) · [Schema and constraints](setup.sql) · [Integrity checks](design_checks.sql)

## Entity relationships

```mermaid
erDiagram
    commodity ||--o{ series : defines
    series ||--o{ observation : identifies
    markets ||--o{ observation : reports
    observation ||--o{ cases : receives
    cases ||--o| audit : records
    commodity {
        int commodity_id PK
        text commodity
        text category
    }
    series {
        int series_id PK
        int commodity_id FK
        text unit
        text pricetype
        text currency
    }
    markets {
        int market_id PK
        text market
        text admin1
        text admin2
    }
    observation {
        bigint id PK
        date observed
        int market_id FK
        int series_id FK
        text priceflag
        numeric price
        numeric usdprice
    }
    cases {
        bigint case_id PK
        bigint observation_id FK
        text priority
        text reason
        text decision
    }
    audit {
        bigint case_id PK,FK
        string reviewer
        timestamptz recorded_at
        text decision
    }
```

The diagram shows the keys and selected attributes. Each child has exactly one parent on each relationship. A directory market can have no prices. Each commodity describes a WFP product, and each series fixes its unit, price type and currency. A quote belongs to one market, series, month and flag. A case is one request to review that quote. Open cases have no audit entry. Each resolution adds one audit entry in the same transaction.

## Keys and normalization

For observation, let I be the surrogate ID, K the set (observed, market_id, series_id, priceflag), and A the two recorded amounts. The dependencies are I → K A and K → I. The closure of I is the entire relation. Starting with K adds I and then A. No proper subset of K determines I under these dependencies. Thus I and K are candidate keys, and every nontrivial determinant is a superkey. Observation satisfies BCNF.

Market details depend on market_id. Commodity details depend on commodity_id. The series tuple (commodity_id, unit, pricetype, currency) and series_id uniquely determine each other. Each decomposition is lossless because the shared key determines the extracted relation. These dependencies remain enforceable in their respective tables. The [join check](check_design.sql) checks that reconstruction preserves the set of observation IDs without duplicates.

## Comparing months

Let P be the selection of 2025 quotes for commodity 104, 100 KG, Retail, ETB and the exact source flag actual. The following projection and join describe the comparison in [app.py](app.py). Rename the two IDs and prices before joining so that only the month is common.

- E = ρ(month, i, e) π(observed, id, price) σ(market_id = 492)(P)
- G = ρ(month, j, g) π(observed, id, price) σ(market_id = 3663)(P)
- C = π(month, i, j, e − g, |e − g|)(E ⋈ G)

The recursive calendar supplies every month. EXCEPT lists months outside C. The quarterly mean uses the absolute gaps only for groups with three distinct matched months. For the changes report, LAG runs after the calendar left join so a missing month interrupts the comparison. Coverage counts distinct months per flag and across the selected flags.

## Review integrity and recovery

A partial unique index limits each observation to one open case. Filing twice returns its existing ID. At READ COMMITTED, concurrent resolutions contend for the case row. The waiting update rechecks the open predicate after the winner commits. The trigger records the reviewer and time even for a direct SQL resolution. A forced failure rolls back both writes. See the [live transcript](verify_pg.txt).

With durable commits, PostgreSQL flushes the commit record to the write-ahead log before acknowledging success. Crash recovery can replay committed updates missing from the data files. The separate [restore test](operations.py) uses pg_dump and pg_restore, then compares seven counts and ordered review history in a second database.

## Coverage and interpretation

Only five of 39 listed Amhara markets had qualifying actual prices for the selected series. The other 34 had no qualifying observations. Treating those missing prices as zero could misdirect procurement or food assistance. The two-market result cannot establish a regional price or prove that a quote is wrong. Test cases carry explicit labels, and reviewers cannot change the underlying quotes.

A star schema could simplify frequent regional rollups through market, calendar and series dimensions. The current monthly materialized view retains source IDs and avoids maintaining a second analytical store.
