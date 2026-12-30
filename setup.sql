-- Run once in a new project database as a trusted administrator.
BEGIN;
CREATE ROLE g7_analyst NOLOGIN;
CREATE ROLE g7_reviewer NOLOGIN;
CREATE ROLE g7_importer NOLOGIN;
CREATE ROLE g7_reader LOGIN IN ROLE g7_analyst;
CREATE ROLE g7_checker LOGIN IN ROLE g7_reviewer;
CREATE ROLE g7_loader LOGIN IN ROLE g7_importer;
CREATE ROLE g7_owner NOLOGIN;
CREATE SCHEMA g7 AUTHORIZATION g7_owner;
SET LOCAL ROLE g7_owner;
REVOKE ALL ON SCHEMA g7 FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

CREATE TABLE g7.markets(
 market_id integer PRIMARY KEY CHECK(market_id>0), market text NOT NULL CHECK(trim(market)<>''),
 countryiso3 text NOT NULL CHECK(countryiso3='ETH'), admin1 text, admin2 text,
 latitude numeric CHECK(latitude BETWEEN -90 AND 90),
 longitude numeric CHECK(longitude BETWEEN -180 AND 180)
);
CREATE TABLE g7.commodity(
 commodity_id integer PRIMARY KEY CHECK(commodity_id>0),
 commodity text NOT NULL CHECK(trim(commodity)<>''), category text NOT NULL CHECK(trim(category)<>'')
);
CREATE TABLE g7.series(
 series_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 commodity_id integer NOT NULL REFERENCES g7.commodity,
 unit text NOT NULL CHECK(trim(unit)<>''), pricetype text NOT NULL CHECK(pricetype IN ('Retail','Wholesale')),
 currency text NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
 UNIQUE(commodity_id,unit,pricetype,currency)
);
CREATE TABLE g7.observation(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 observed date NOT NULL CHECK(extract(day from observed)=15),
 market_id integer NOT NULL REFERENCES g7.markets,
 series_id integer NOT NULL REFERENCES g7.series,
 priceflag text NOT NULL CHECK(priceflag IN ('actual','aggregate','actual,aggregate')),
 price numeric NOT NULL CHECK(price>0 AND price<'Infinity'::numeric),
 usdprice numeric CHECK(usdprice>=0 AND usdprice<'Infinity'::numeric),
 UNIQUE(observed,market_id,series_id,priceflag)
);
CREATE VIEW g7.prices AS
 SELECT o.*,extract(year from observed)::int yr,extract(month from observed)::int mo,
 m.market,m.admin1,s.commodity_id,c.commodity,s.unit,s.pricetype,s.currency
 FROM g7.observation o JOIN g7.markets m USING(market_id)
 JOIN g7.series s USING(series_id) JOIN g7.commodity c USING(commodity_id);
-- One row per market/series/flag/month, retaining the source link.
CREATE MATERIALIZED VIEW g7.monthly AS
 SELECT series_id,market_id,yr,mo,priceflag,min(id) id,avg(price) price,count(*) observations
 FROM g7.prices GROUP BY series_id,market_id,yr,mo,priceflag;
CREATE VIEW g7.report_prices AS
 SELECT v.*,s.commodity_id,s.unit,s.pricetype,s.currency,m.market,m.admin1
 FROM g7.monthly v JOIN g7.series s USING(series_id) JOIN g7.markets m USING(market_id);
CREATE FUNCTION g7.refresh_monthly() RETURNS void LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 BEGIN REFRESH MATERIALIZED VIEW g7.monthly; END $$;

CREATE TABLE g7.cases (
  case_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  observation_id bigint NOT NULL REFERENCES g7.observation(id),
  priority text NOT NULL CHECK(priority IN ('normal','high')),
  reason text NOT NULL CHECK(reason ~ '[^[:space:]]'),
  opened_by name NOT NULL DEFAULT session_user,
  opened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  decision text CHECK(decision IN ('Keep','Follow up','Insufficient evidence')),
  resolution text, resolved_by name, resolved_at timestamptz,
  CHECK ((decision IS NULL AND resolution IS NULL AND resolved_by IS NULL AND resolved_at IS NULL)
      OR (decision IS NOT NULL AND resolution IS NOT NULL AND resolution ~ '[^[:space:]]'
          AND resolved_by IS NOT NULL AND resolved_at IS NOT NULL))
);
CREATE UNIQUE INDEX one_open ON g7.cases(observation_id) WHERE decision IS NULL;
CREATE TABLE g7.audit (
  case_id bigint PRIMARY KEY REFERENCES g7.cases,
  reviewer name NOT NULL, recorded_at timestamptz NOT NULL,
  decision text NOT NULL, resolution text NOT NULL
);
CREATE VIEW g7.status AS
 SELECT case_id,observation_id,priority,reason,opened_at,
        CASE WHEN decision IS NULL THEN 'Open' ELSE 'Resolved' END AS status,
        decision,resolution,resolved_at FROM g7.cases;
CREATE VIEW g7.queue AS
 SELECT s.case_id,s.priority,s.opened_at,s.observation_id,p.observed,p.market_id,
        p.market,p.commodity,p.price,p.currency,p.unit,p.priceflag,s.reason
 FROM g7.status s JOIN g7.prices p ON p.id=s.observation_id WHERE s.status='Open';

CREATE FUNCTION g7.file_case(obs bigint, why text, level_name text)
RETURNS TABLE(case_no bigint, created boolean)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE found_id bigint;
BEGIN
  -- Serialize filings for this observation, including the first filing.
  PERFORM 1 FROM g7.observation WHERE id=obs FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Unknown observation'; END IF;
  SELECT case_id INTO found_id FROM g7.cases
    WHERE observation_id=obs AND decision IS NULL FOR UPDATE;
  IF FOUND THEN RETURN QUERY SELECT found_id,false; RETURN; END IF;
  INSERT INTO g7.cases(observation_id,reason,priority) VALUES(obs,why,level_name)
    RETURNING case_id INTO found_id;
  RETURN QUERY SELECT found_id,true;
END $$;

CREATE FUNCTION g7.resolve_case(cid bigint, choice text, why text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
  IF choice IS NULL THEN RAISE EXCEPTION 'Decision required'; END IF;
  UPDATE g7.cases SET decision=choice,resolution=why,
    resolved_by=session_user,resolved_at=clock_timestamp()
    WHERE case_id=cid AND decision IS NULL;
  IF NOT FOUND THEN RAISE EXCEPTION 'Case missing or already resolved'; END IF;
  RETURN cid;
END $$;
CREATE FUNCTION g7.log_resolution() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
  INSERT INTO g7.audit VALUES(NEW.case_id,session_user,clock_timestamp(),NEW.decision,NEW.resolution);
  RETURN NEW;
END $$;
CREATE TRIGGER record_resolution AFTER UPDATE ON g7.cases
 FOR EACH ROW WHEN (OLD.decision IS NULL AND NEW.decision IS NOT NULL)
 EXECUTE FUNCTION g7.log_resolution();

REVOKE ALL ON ALL TABLES IN SCHEMA g7 FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA g7 FROM PUBLIC;
GRANT USAGE ON SCHEMA g7 TO g7_analyst,g7_reviewer,g7_importer;
GRANT SELECT ON g7.markets,g7.prices,g7.report_prices,g7.status TO g7_analyst,g7_reviewer;
GRANT SELECT ON g7.queue TO g7_reviewer;
GRANT EXECUTE ON FUNCTION g7.file_case(bigint,text,text),
  g7.resolve_case(bigint,text,text) TO g7_reviewer;
GRANT SELECT,INSERT ON g7.markets,g7.commodity,g7.series,g7.observation TO g7_importer;
GRANT EXECUTE ON FUNCTION g7.refresh_monthly() TO g7_importer;
COMMIT;
