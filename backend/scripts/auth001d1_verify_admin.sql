\set ON_ERROR_STOP on
\set ECHO queries

-- Administrative, read-only verification. Restricted-login behavior must also
-- be tested by connecting as each actual login identity.

SELECT rolname,
       rolcanlogin,
       rolsuper,
       rolcreatedb,
       rolcreaterole,
       rolreplication,
       rolbypassrls
FROM pg_roles
WHERE rolname LIKE 'neurovision_auth_%'
ORDER BY rolname;

SELECT parent.rolname AS granted_role,
       member.rolname AS member_role,
       membership.admin_option,
       membership.inherit_option,
       membership.set_option
FROM pg_auth_members AS membership
JOIN pg_roles AS parent ON parent.oid = membership.roleid
JOIN pg_roles AS member ON member.oid = membership.member
WHERE parent.rolname LIKE 'neurovision_auth_%'
   OR member.rolname LIKE 'neurovision_auth_%'
ORDER BY parent.rolname, member.rolname;

SELECT datname,
       pg_get_userbyid(datdba) AS owner,
       datacl
FROM pg_database
WHERE datname IN (
    'neurovision_auth001d1_test',
    'neurovision_dev',
    'neurovision_test'
)
ORDER BY datname;

SELECT database_name,
       role_name,
       has_database_privilege(role_name, database_name, 'CONNECT') AS can_connect
FROM (VALUES
    ('neurovision_auth001d1_test', 'neurovision_auth_migration_login'),
    ('neurovision_auth001d1_test', 'neurovision_auth_api_login'),
    ('neurovision_auth001d1_test', 'neurovision_auth_worker_login'),
    ('neurovision_auth001d1_test', 'neurovision_auth_maintenance_login'),
    ('neurovision_dev', 'neurovision_auth_migration_login'),
    ('neurovision_dev', 'neurovision_auth_api_login'),
    ('neurovision_dev', 'neurovision_auth_worker_login'),
    ('neurovision_dev', 'neurovision_auth_maintenance_login'),
    ('neurovision_test', 'neurovision_auth_migration_login'),
    ('neurovision_test', 'neurovision_auth_api_login'),
    ('neurovision_test', 'neurovision_auth_worker_login'),
    ('neurovision_test', 'neurovision_auth_maintenance_login')
) AS checks(database_name, role_name)
ORDER BY database_name, role_name;

\connect neurovision_auth001d1_test

SELECT n.nspname AS schema_name,
       pg_get_userbyid(n.nspowner) AS schema_owner,
       n.nspacl
FROM pg_namespace AS n
WHERE n.nspname = 'public';

SELECT defaclrole::regrole AS object_creator,
       defaclnamespace::regnamespace AS schema_name,
       defaclobjtype AS object_type,
       defaclacl
FROM pg_default_acl
WHERE defaclrole = 'neurovision_auth_owner'::regrole
ORDER BY defaclobjtype;
