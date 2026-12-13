\set ON_ERROR_STOP on
\set ECHO queries

-- Execute only after separate developer approval, authenticated as
-- neurovision_auth_migration_login against neurovision_auth001d1_test.
BEGIN;

DO $preflight$
BEGIN
    IF current_database() <> 'neurovision_auth001d1_test'
       OR session_user <> 'neurovision_auth_migration_login'
       OR current_user <> 'neurovision_auth_migration_login' THEN
        RAISE EXCEPTION 'AUTH-001D1 default-privilege target identity mismatch';
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_class
        WHERE relnamespace = 'public'::regnamespace
          AND relkind IN ('r', 'p', 'S', 'v', 'm', 'f')
    ) OR EXISTS (
        SELECT 1 FROM pg_proc WHERE pronamespace = 'public'::regnamespace
    ) OR EXISTS (
        SELECT 1 FROM pg_default_acl
        WHERE defaclrole = 'neurovision_auth_owner'::regrole
    ) THEN
        RAISE EXCEPTION 'AUTH-001D1 isolated schema/default ACL state changed; stop for review';
    END IF;
END
$preflight$;

SET LOCAL ROLE neurovision_auth_owner;

-- Global means all schemas in this one database for objects created by this
-- owner. A schema-scoped REVOKE cannot remove PostgreSQL's factory PUBLIC ACL.
ALTER DEFAULT PRIVILEGES FOR ROLE neurovision_auth_owner
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE neurovision_auth_owner
    REVOKE USAGE ON TYPES FROM PUBLIC;

DO $postflight$
BEGIN
    IF current_database() <> 'neurovision_auth001d1_test'
       OR session_user <> 'neurovision_auth_migration_login'
       OR current_user <> 'neurovision_auth_owner' THEN
        RAISE EXCEPTION 'AUTH-001D1 default-privilege postflight identity mismatch';
    END IF;
    IF (SELECT count(*) FROM pg_default_acl
        WHERE defaclrole = 'neurovision_auth_owner'::regrole
          AND defaclnamespace = 0
          AND defaclobjtype IN ('f', 'T')) <> 2 OR EXISTS (
        SELECT 1 FROM pg_default_acl AS d,
             LATERAL aclexplode(d.defaclacl) AS a
        WHERE d.defaclrole = 'neurovision_auth_owner'::regrole
          AND d.defaclnamespace = 0 AND d.defaclobjtype IN ('f', 'T')
          AND a.grantee = 0
    ) THEN
        RAISE EXCEPTION 'AUTH-001D1 global default ACL correction incomplete';
    END IF;
END
$postflight$;

COMMIT;

SELECT defaclrole::regrole AS creator, defaclnamespace,
       defaclobjtype, defaclacl
FROM pg_default_acl
WHERE defaclrole = 'neurovision_auth_owner'::regrole
ORDER BY defaclobjtype;
