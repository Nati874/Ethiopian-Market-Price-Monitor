-- Member 4 / Guluma / Review system and transactions.
-- Run on a loaded test database as postgres. Synthetic cases roll back.
BEGIN;
DO $test$
DECLARE
 obs bigint[];
 ids bigint[];
 ordered bigint[];
 n int;
 duplicate_id bigint;
 is_new boolean;
BEGIN
 SELECT array_agg(id ORDER BY id) INTO obs FROM
  (SELECT id FROM g7.observation o WHERE NOT EXISTS
   (SELECT 1 FROM g7.cases c WHERE c.observation_id=o.id AND decision IS NULL)
   ORDER BY id LIMIT 3) candidates;
 IF cardinality(obs) IS DISTINCT FROM 3 THEN RAISE EXCEPTION 'Need three free observations'; END IF;
 FOR n IN 1..3 LOOP
   SELECT case_no,created INTO duplicate_id,is_new FROM g7.file_case(obs[n],
    '[TEST] queue position '||n,CASE WHEN n=1 THEN 'normal' ELSE 'high' END);
   IF NOT is_new THEN RAISE EXCEPTION 'Expected a fresh case'; END IF;
   ids:=array_append(ids,duplicate_id);
 END LOOP;
 SELECT case_no,created INTO duplicate_id,is_new FROM g7.file_case(obs[1],'[TEST] repeat','high');
 IF is_new OR duplicate_id<>ids[1] THEN RAISE EXCEPTION 'Duplicate case'; END IF;
 SELECT array_agg(case_id ORDER BY (priority='high') DESC,opened_at,case_id)
 INTO ordered FROM g7.queue WHERE case_id=ANY(ids);
 IF ordered IS DISTINCT FROM ARRAY[ids[2],ids[3],ids[1]] THEN RAISE EXCEPTION 'Incorrect queue order'; END IF;
 FOR n IN 1..3 LOOP
   PERFORM g7.resolve_case(ids[n],(ARRAY['Keep','Follow up','Insufficient evidence'])[n],'[TEST] decision');
 END LOOP;
 IF EXISTS (SELECT 1 FROM g7.queue WHERE case_id=ANY(ids))
    OR (SELECT count(*) FROM g7.audit a JOIN g7.cases c USING(case_id)
        WHERE a.case_id=ANY(ids) AND a.decision=c.decision AND a.reviewer=session_user)<>3 THEN
   RAISE EXCEPTION 'Queue or audit mismatch';
 END IF;
 RAISE NOTICE 'PASS priority, age, duplicates, decisions and audit';
END $test$;
ROLLBACK;
