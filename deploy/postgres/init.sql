-- Run once on first start of an empty data volume (see deploy/postgres/00-init.sh).
-- The app's own database is made by the image, from POSTGRES_DB. Idempotent. psql variable: kc_password (from KC_DB_PASSWORD).
SELECT format('CREATE ROLE keycloak LOGIN PASSWORD %L', :'kc_password')
 WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'keycloak') \gexec

SELECT 'CREATE DATABASE keycloak OWNER keycloak'
 WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'keycloak') \gexec
