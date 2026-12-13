\set ON_ERROR_STOP on
\set ECHO queries

-- AUTH-001D1 isolated role bootstrap. Run exactly once as a PostgreSQL
-- administrator after reviewing the collision report. This script never drops,
-- replaces, or alters a pre-existing role or database.

SELECT current_user AS bootstrap_user,
       rolsuper AS bootstrap_is_superuser
FROM pg_roles
WHERE rolname = current_user;

DO $administrator_check$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = current_user AND rolsuper
    ) THEN
        RAISE EXCEPTION 'AUTH-001D1 bootstrap requires a PostgreSQL superuser';
    END IF;
END
$administrator_check$;

DO $collision_check$
DECLARE
    colliding_roles text;
BEGIN
    SELECT string_agg(rolname, ', ' ORDER BY rolname)
    INTO colliding_roles
    FROM pg_roles
    WHERE rolname IN (
        'neurovision_auth_owner',
        'neurovision_auth_migration',
        'neurovision_auth_migration_login',
        'neurovision_auth_api',
        'neurovision_auth_api_login',
        'neurovision_auth_worker',
        'neurovision_auth_worker_login',
        'neurovision_auth_maintenance',
        'neurovision_auth_maintenance_login'
    );

    IF colliding_roles IS NOT NULL THEN
        RAISE EXCEPTION 'AUTH-001D1 role collision(s): %', colliding_roles;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_database WHERE datname = 'neurovision_auth001d1_test'
    ) THEN
        RAISE EXCEPTION
            'AUTH-001D1 database collision: neurovision_auth001d1_test';
    END IF;
END
$collision_check$;

BEGIN;

CREATE ROLE neurovision_auth_owner
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_migration
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_api
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_worker
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_maintenance
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE neurovision_auth_migration_login
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_api_login
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_worker_login
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE neurovision_auth_maintenance_login
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

GRANT neurovision_auth_owner
TO neurovision_auth_migration
WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;

GRANT neurovision_auth_migration
TO neurovision_auth_migration_login
WITH ADMIN FALSE, INHERIT TRUE, SET TRUE;

GRANT neurovision_auth_api
TO neurovision_auth_api_login
WITH ADMIN FALSE, INHERIT TRUE, SET FALSE;
GRANT neurovision_auth_worker
TO neurovision_auth_worker_login
WITH ADMIN FALSE, INHERIT TRUE, SET FALSE;
GRANT neurovision_auth_maintenance
TO neurovision_auth_maintenance_login
WITH ADMIN FALSE, INHERIT TRUE, SET FALSE;

-- psql hashes each password before sending it. Do not paste passwords into the
-- SQL file, a command line, an environment variable, or the conversation.
\set ECHO none
\password neurovision_auth_migration_login
\password neurovision_auth_api_login
\password neurovision_auth_worker_login
\password neurovision_auth_maintenance_login
\set ECHO queries

COMMIT;

CREATE DATABASE neurovision_auth001d1_test OWNER neurovision_auth_owner;

REVOKE ALL ON DATABASE neurovision_auth001d1_test FROM PUBLIC;
GRANT CONNECT ON DATABASE neurovision_auth001d1_test
TO neurovision_auth_migration,
   neurovision_auth_api,
   neurovision_auth_worker,
   neurovision_auth_maintenance;

\connect neurovision_auth001d1_test

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public
TO neurovision_auth_api,
   neurovision_auth_worker,
   neurovision_auth_maintenance;

-- Establish fail-closed defaults for objects created after SET ROLE to the
-- non-login owner. Object-specific grants remain an AUTH-001D implementation
-- concern and are intentionally not broadened by this bootstrap.
ALTER DEFAULT PRIVILEGES FOR ROLE neurovision_auth_owner IN SCHEMA public
    REVOKE ALL ON TABLES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE neurovision_auth_owner IN SCHEMA public
    REVOKE ALL ON SEQUENCES FROM PUBLIC;
-- Function EXECUTE and type USAGE are granted to PUBLIC by PostgreSQL's
-- factory global defaults. Per-schema REVOKE cannot remove those grants.
-- Global default privileges here are local to this database and this creator.
ALTER DEFAULT PRIVILEGES FOR ROLE neurovision_auth_owner
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE neurovision_auth_owner
    REVOKE USAGE ON TYPES FROM PUBLIC;

SELECT 'AUTH-001D1 bootstrap completed; run verification before application use.'
       AS status;
