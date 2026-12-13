\set ON_ERROR_STOP on
\pset tuples_only on
\pset format unaligned
BEGIN READ ONLY;
SET LOCAL search_path = pg_catalog;
DO $guard$
BEGIN
 IF current_database()<>'neurovision_auth001d1_test' OR session_user<>current_user
    OR current_user NOT IN ('neurovision_auth_api_login','neurovision_auth_worker_login','neurovision_auth_maintenance_login','neurovision_auth_migration_login') THEN
   RAISE EXCEPTION 'AUTH-001D1 ACL audit identity mismatch';
 END IF;
 IF current_user='neurovision_auth_migration_login' THEN
   IF NOT pg_has_role(current_user,'neurovision_auth_owner','SET') OR pg_has_role(current_user,'neurovision_auth_owner','USAGE') THEN
     RAISE EXCEPTION 'AUTH-001D1 migration inheritance or SET boundary mismatch';
   END IF;
 ELSIF pg_has_role(current_user,'neurovision_auth_owner','SET') OR pg_has_role(current_user,'neurovision_auth_migration','SET') THEN
   RAISE EXCEPTION 'AUTH-001D1 unexpected runtime escalation';
 END IF;
END $guard$;

WITH expected AS (
 SELECT CASE current_user WHEN 'neurovision_auth_api_login' THEN 'neurovision_auth_api'
  WHEN 'neurovision_auth_worker_login' THEN 'neurovision_auth_worker'
  WHEN 'neurovision_auth_maintenance_login' THEN 'neurovision_auth_maintenance'
  ELSE 'neurovision_auth_migration' END::name role_name,
  current_user='neurovision_auth_migration_login' set_option
), generated_types AS (
 SELECT count(*) FILTER (WHERE t.typtype='c') row_types,
        count(*) FILTER (WHERE t.typelem<>0) array_types
 FROM pg_type t WHERE t.typnamespace='public'::regnamespace AND (
  (t.typtype='c' AND EXISTS (SELECT 1 FROM pg_class c WHERE c.reltype=t.oid AND c.relkind IN ('r','p')))
  OR EXISTS (SELECT 1 FROM pg_type r JOIN pg_class c ON c.reltype=r.oid WHERE t.typelem=r.oid AND c.relkind IN ('r','p')))
), inventory AS (
 SELECT
  (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','v','m','f')) tables,
  (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','m')) maintainables,
  (SELECT count(*) FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p','v','m','f') AND a.attnum>0 AND NOT a.attisdropped) columns,
  (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='S') sequences,
  (SELECT count(*) FROM pg_proc WHERE pronamespace='public'::regnamespace) functions,
  (SELECT count(*) FROM pg_type WHERE typnamespace='public'::regnamespace) types,
  (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','S','v','m','f','i','I')) relations
), unexpected(kind,object_name,privilege_name) AS (
 SELECT 'schema','public',p FROM unnest(ARRAY['USAGE','CREATE']) p
 WHERE has_schema_privilege(current_user,'public',p)
   AND NOT (current_user<>'neurovision_auth_migration_login' AND p='USAGE')
 UNION ALL
 SELECT 'table',c.relname,p FROM pg_class c CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']) p
 WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p','v','m','f') AND has_table_privilege(current_user,c.oid,p)
 UNION ALL
 SELECT 'table',c.relname,'MAINTAIN' FROM pg_class c
 WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p','m') AND has_table_privilege(current_user,c.oid,'MAINTAIN')
 UNION ALL
 SELECT 'column',c.relname||'.'||a.attname,p FROM pg_class c JOIN pg_attribute a ON a.attrelid=c.oid
 CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','REFERENCES']) p
 WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p','v','m','f') AND a.attnum>0 AND NOT a.attisdropped AND has_column_privilege(current_user,c.oid,a.attname,p)
 UNION ALL
 SELECT 'sequence',c.relname,p FROM pg_class c CROSS JOIN unnest(ARRAY['USAGE','SELECT','UPDATE']) p
 WHERE c.relnamespace='public'::regnamespace AND c.relkind='S' AND has_sequence_privilege(current_user,c.oid,p)
 UNION ALL
 SELECT 'function',p.oid::regprocedure::text,'EXECUTE' FROM pg_proc p
 WHERE p.pronamespace='public'::regnamespace AND has_function_privilege(current_user,p.oid,'EXECUTE')
 UNION ALL
 SELECT 'type',format('%I.%I',n.nspname,t.typname),'USAGE' FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
 WHERE t.typnamespace='public'::regnamespace AND has_type_privilege(current_user,t.oid,'USAGE')
  AND NOT EXISTS (SELECT 1 FROM pg_class c WHERE c.reltype=t.oid AND c.relkind IN ('r','p'))
  AND NOT EXISTS (SELECT 1 FROM pg_type r JOIN pg_class c ON c.reltype=r.oid WHERE t.typelem=r.oid AND c.relkind IN ('r','p'))
 UNION ALL
 SELECT 'database',current_database(),p FROM unnest(ARRAY['CREATE','TEMPORARY']) p WHERE has_database_privilege(current_user,current_database(),p)
 UNION ALL SELECT 'database',current_database(),'CONNECT_MISSING' WHERE NOT has_database_privilege(current_user,current_database(),'CONNECT')
 UNION ALL
 SELECT 'role_membership',e.role_name::text,'EXPECTED_DIRECT_OPTIONS' FROM expected e WHERE NOT EXISTS (
  SELECT 1 FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid JOIN pg_roles r ON r.oid=m.member
  WHERE r.rolname=current_user AND g.rolname=e.role_name AND m.inherit_option AND m.set_option=e.set_option AND NOT m.admin_option)
 UNION ALL
 SELECT 'role_membership',g.rolname,'UNEXPECTED_DIRECT_MEMBERSHIP' FROM pg_auth_members m
 JOIN pg_roles g ON g.oid=m.roleid JOIN pg_roles r ON r.oid=m.member CROSS JOIN expected e
 WHERE r.rolname=current_user AND g.rolname<>e.role_name
 UNION ALL
 SELECT 'role_attribute',current_user,'ADMINISTRATIVE_ATTRIBUTE' FROM pg_roles WHERE rolname=current_user AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
 UNION ALL
 SELECT 'ownership',c.relname,'OWNER_NOT_NEUROVISION_AUTH_OWNER' FROM pg_class c WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p','S','v','m','f','i','I') AND c.relowner<>'neurovision_auth_owner'::regrole
 UNION ALL
 SELECT 'ownership',p.oid::regprocedure::text,'OWNER_NOT_NEUROVISION_AUTH_OWNER' FROM pg_proc p WHERE p.pronamespace='public'::regnamespace AND p.proowner<>'neurovision_auth_owner'::regrole
 UNION ALL
 SELECT 'ownership',format('%I.%I',n.nspname,t.typname),'OWNER_NOT_NEUROVISION_AUTH_OWNER' FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace WHERE t.typnamespace='public'::regnamespace AND t.typowner<>'neurovision_auth_owner'::regrole
 UNION ALL SELECT 'ownership',current_database(),'DATABASE_OWNER_MISMATCH' FROM pg_database WHERE datname=current_database() AND datdba<>'neurovision_auth_owner'::regrole
 UNION ALL SELECT 'ownership','public','SCHEMA_OWNER_MISMATCH' FROM pg_namespace WHERE nspname='public' AND nspowner<>'pg_database_owner'::regrole
 UNION ALL SELECT 'default_acl','neurovision_auth_owner','EXPECTED_TWO_GLOBAL_ROWS' WHERE (SELECT count(*) FROM pg_default_acl WHERE defaclrole='neurovision_auth_owner'::regrole)<>2
 UNION ALL
 SELECT 'default_acl',CASE d.defaclobjtype WHEN 'f' THEN 'function' ELSE 'type' END,'NOT_OWNER_ONLY_GLOBAL_DEFAULT'
 FROM pg_default_acl d WHERE d.defaclrole='neurovision_auth_owner'::regrole AND (
  d.defaclnamespace<>0 OR d.defaclobjtype NOT IN ('f','T') OR (SELECT count(*) FROM aclexplode(d.defaclacl))<>1
  OR EXISTS (SELECT 1 FROM aclexplode(d.defaclacl) a WHERE a.grantee<>d.defaclrole OR a.grantor<>d.defaclrole OR a.is_grantable OR a.privilege_type<>CASE d.defaclobjtype WHEN 'f' THEN 'EXECUTE' ELSE 'USAGE' END))
 UNION ALL
 SELECT 'inventory','generated_table_types',format('EXPECTED_19_ROW_AND_19_ARRAY_TYPES_ACTUAL_%s_AND_%s',row_types,array_types)
 FROM generated_types WHERE row_types<>19 OR array_types<>19
), totals AS (
 SELECT 17+3+2 + tables*7 + maintainables + columns*4 + sequences*3 + functions + types + relations + functions + types + 2+3+4 checks FROM inventory
), findings AS (
 SELECT count(*) AS n,
        string_agg(format('UNEXPECTED|kind=%s|object=%s|privilege=%s',
                          kind,object_name,privilege_name),
                   chr(10) ORDER BY kind,object_name,privilege_name) AS details
 FROM unexpected
)
SELECT n = 0 AND checks > 0 AND tables = 19 AND functions = 12 AS clean,
       details,
       format('RESULT|login=%s|database=%s|checks=%s|unexpected=%s|tables=%s|functions=%s|row_types=%s|array_types=%s',
              current_user,current_database(),checks,n,tables,functions,row_types,array_types) AS summary
FROM totals CROSS JOIN inventory CROSS JOIN findings CROSS JOIN generated_types
\gset acl_
COMMIT;
\echo :acl_summary
\if :acl_clean
  \echo ACL_ONLY_CLEAN
\else
  \if :{?acl_details}
    \echo :acl_details
  \endif
  DO $$ BEGIN RAISE EXCEPTION 'AUTH-001D1 unexpected privileges or inventory drift'; END $$;
\endif
