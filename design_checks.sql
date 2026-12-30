-- Administrator test. Each deliberately invalid write runs in an exception subtransaction.
DO $test$
BEGIN
 BEGIN
  INSERT INTO g7.series(commodity_id,unit,pricetype,currency)
    SELECT commodity_id,unit,pricetype,currency FROM g7.series LIMIT 1;
  RAISE EXCEPTION 'Duplicate series was not blocked';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'PASS series key'; END;
 BEGIN
  INSERT INTO g7.observation(observed,market_id,series_id,priceflag,price)
    SELECT observed,market_id,series_id,priceflag,price FROM g7.observation LIMIT 1;
  RAISE EXCEPTION 'Duplicate observation was not blocked';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'PASS observation key'; END;
 BEGIN
  INSERT INTO g7.cases(observation_id,priority,reason) VALUES (-1,'normal','[TEST] orphan');
  RAISE EXCEPTION 'Orphan was not blocked';
 EXCEPTION WHEN foreign_key_violation THEN RAISE NOTICE 'PASS foreign key'; END;
 BEGIN
  INSERT INTO g7.cases(observation_id,priority,reason)
   SELECT id,'urgent','[TEST] invalid priority' FROM g7.observation LIMIT 1;
  RAISE EXCEPTION 'Priority was not checked';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'PASS priority'; END;
END $test$;
