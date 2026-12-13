\set ON_ERROR_STOP on
\set ECHO queries

-- Standalone read-only audit. Connect as migration_login to the isolated DB.
BEGIN READ ONLY;

DO $identity$
BEGIN
    IF current_database() <> 'neurovision_auth001d1_test'
       OR session_user <> 'neurovision_auth_migration_login'
       OR current_user <> 'neurovision_auth_migration_login' THEN
        RAISE EXCEPTION 'AUTH-001D1 postcommit target identity mismatch';
    END IF;
END
$identity$;

SET LOCAL ROLE neurovision_auth_owner;

DO $audit$
DECLARE revision text;
BEGIN
    IF current_database() <> 'neurovision_auth001d1_test'
       OR session_user <> 'neurovision_auth_migration_login'
       OR current_user <> 'neurovision_auth_owner' THEN
        RAISE EXCEPTION 'AUTH-001D1 postcommit owner transition failed';
    END IF;

    SELECT version_num INTO revision FROM public.alembic_version;
    IF revision IS DISTINCT FROM '0007_authentication_foundation' THEN
        RAISE EXCEPTION 'AUTH-001D1 committed revision mismatch: %', revision;
    END IF;

    IF (SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace
        AND relkind IN ('r', 'p')) <> 19
       OR (SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace) <> 12
       OR (SELECT count(*) FROM pg_trigger AS t
           JOIN pg_class AS c ON c.oid = t.tgrelid
           WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal) <> 20
       OR EXISTS (SELECT 1 FROM pg_class WHERE relnamespace = 'public'::regnamespace
                  AND relkind IN ('r', 'p', 'S', 'v', 'm', 'f')
                  AND relowner <> 'neurovision_auth_owner'::regrole)
       OR EXISTS (SELECT 1 FROM pg_proc WHERE pronamespace = 'public'::regnamespace
                  AND proowner <> 'neurovision_auth_owner'::regrole)
       OR EXISTS (SELECT 1 FROM pg_constraint AS con
                  JOIN pg_class AS c ON c.oid = con.conrelid
                  WHERE c.relnamespace = 'public'::regnamespace
                    AND NOT con.convalidated)
       OR EXISTS (SELECT 1 FROM pg_trigger AS t
                  JOIN pg_class AS c ON c.oid = t.tgrelid
                  WHERE c.relnamespace = 'public'::regnamespace
                    AND NOT t.tgisinternal AND t.tgenabled <> 'O') THEN
        RAISE EXCEPTION 'AUTH-001D1 object inventory, ownership or integrity mismatch';
    END IF;

    IF (SELECT count(*) FROM pg_default_acl
        WHERE defaclrole = 'neurovision_auth_owner'::regrole
          AND defaclnamespace = 0 AND defaclobjtype IN ('f', 'T')) <> 2
       OR EXISTS (SELECT 1 FROM pg_default_acl AS d,
                 LATERAL aclexplode(d.defaclacl) AS a
                 WHERE d.defaclrole = 'neurovision_auth_owner'::regrole
                   AND d.defaclobjtype IN ('f', 'T') AND a.grantee = 0)
       OR EXISTS (SELECT 1 FROM pg_proc AS p,
                 LATERAL aclexplode(p.proacl) AS a
                 WHERE p.pronamespace = 'public'::regnamespace AND a.grantee = 0)
       OR EXISTS (SELECT 1 FROM pg_type AS t,
                 LATERAL aclexplode(t.typacl) AS a
                 WHERE t.typnamespace = 'public'::regnamespace AND a.grantee = 0) THEN
        RAISE EXCEPTION 'AUTH-001D1 PUBLIC default or object privileges remain';
    END IF;
END
$audit$;

SELECT current_database() AS database_name,
       session_user,
       current_user,
       (SELECT version_num FROM public.alembic_version) AS revision,
       (SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace
        AND relkind IN ('r', 'p')) AS application_tables,
       (SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace)
           AS application_functions,
       (SELECT count(*) FROM pg_trigger AS t JOIN pg_class AS c ON c.oid = t.tgrelid
        WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal)
           AS application_triggers;

SELECT defaclrole::regrole AS creator,
       defaclnamespace,
       defaclobjtype,
       defaclacl
FROM pg_default_acl
WHERE defaclrole = 'neurovision_auth_owner'::regrole
ORDER BY defaclnamespace, defaclobjtype;

SELECT c.relname AS object_name, c.relkind AS object_kind,
       pg_get_userbyid(c.relowner) AS owner
FROM pg_class AS c
WHERE c.relnamespace = 'public'::regnamespace
  AND c.relkind IN ('r', 'p', 'S', 'v', 'm', 'f')
ORDER BY c.relkind, c.relname;

SELECT p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS arguments,
       pg_get_userbyid(p.proowner) AS owner,
       p.proacl
FROM pg_proc AS p
WHERE p.pronamespace = 'public'::regnamespace
ORDER BY p.proname, arguments;

SELECT c.relname AS table_name, con.conname AS constraint_name,
       con.contype AS constraint_type, con.convalidated
FROM pg_constraint AS con
JOIN pg_class AS c ON c.oid = con.conrelid
WHERE c.relnamespace = 'public'::regnamespace
ORDER BY c.relname, con.conname;

SELECT c.relname AS table_name, t.tgname AS trigger_name,
       t.tgenabled, t.tgdeferrable, t.tginitdeferred
FROM pg_trigger AS t
JOIN pg_class AS c ON c.oid = t.tgrelid
WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal
ORDER BY c.relname, t.tgname;

SELECT n.nspname AS schema_name, pg_get_userbyid(n.nspowner) AS owner, n.nspacl
FROM pg_namespace AS n WHERE n.nspname = 'public';

COMMIT;
