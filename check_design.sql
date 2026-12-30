-- Member 1 / Nardos / Database design. Run after the course import as postgres.
-- See Group7-Report.pdf p. 2 for the ERD, key closures and BCNF argument.
BEGIN READ ONLY;
DO $test$
BEGIN
 IF (SELECT count(*) FROM g7.observation) <> 66125 THEN
   RAISE EXCEPTION 'Load the original course snapshot first';
 END IF;
 IF EXISTS (SELECT id FROM g7.observation EXCEPT SELECT id FROM g7.prices)
    OR EXISTS (SELECT id FROM g7.prices GROUP BY id HAVING count(*) <> 1)
    OR EXISTS (SELECT id FROM g7.prices EXCEPT SELECT id FROM g7.observation) THEN
   RAISE EXCEPTION 'Reconstruction lost, duplicated or introduced observations';
 END IF;
 IF EXISTS (SELECT observed,market_id,series_id,priceflag FROM g7.observation
            GROUP BY 1,2,3,4 HAVING count(DISTINCT id)>1) THEN
   RAISE EXCEPTION 'Natural observation key does not determine id';
 END IF;
 IF EXISTS (SELECT commodity_id FROM g7.prices GROUP BY commodity_id
            HAVING count(DISTINCT commodity)>1)
    OR EXISTS (SELECT series_id FROM g7.prices GROUP BY series_id
               HAVING count(DISTINCT (commodity_id,unit,pricetype,currency))>1) THEN
   RAISE EXCEPTION 'Commodity or series dependency violation';
 END IF;
 RAISE NOTICE 'PASS source reconstruction and dependency checks';
END $test$;
ROLLBACK;
