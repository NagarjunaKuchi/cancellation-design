-- Run as a DBA after the service has migrated the schema. Creates the login Superset uses.
-- Replace the password from your secret store; never commit it.
CREATE ROLE superset_ro LOGIN PASSWORD :'superset_password' IN ROLE cs_reporting;
ALTER ROLE superset_ro SET statement_timeout = '60s';
ALTER ROLE superset_ro CONNECTION LIMIT 10;
-- Verify: this must fail.   SET ROLE superset_ro; SELECT count(*) FROM cs_case;
