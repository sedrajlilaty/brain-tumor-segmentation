Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Inspect the instructions as text. Never invoke the commands under test.
$state = Get-Content (Join-Path $PSScriptRoot '../../CURRENT_STATE.md')
$commands = @($state | Where-Object { $_.StartsWith('& $psql ') })
$sql = Get-Content (Join-Path $PSScriptRoot 'auth001d1_acl_audit.sql') -Raw

function Test-AuditPlan([string[]]$Lines, [string]$Query) {
    if ($Lines.Count -ne 13 -or $Query -match '(?i)\b(ALTER|DROP|GRANT|REVOKE|COPY|CALL|TRUNCATE TABLE)\b') { return $false }
    foreach ($marker in @('\set ON_ERROR_STOP on','BEGIN READ ONLY;', 'session_user<>current_user',
        'pg_has_role','has_schema_privilege','has_table_privilege','MAINTAIN','has_column_privilege',
        'has_sequence_privilege','has_function_privilege','has_type_privilege','has_database_privilege',
        'pg_auth_members','rolbypassrls','ownership','pg_default_acl','generated_types',
        'n = 0 AND checks > 0','\gset acl_', 'RAISE EXCEPTION ''AUTH-001D1 unexpected privileges')) {
        if (!$Query.Contains($marker)) { return $false }
    }
    if ($Query -notmatch 'COMMIT;\s+\\echo :acl_summary\s+\\if :acl_clean\s+\\echo ACL_ONLY_CLEAN\s+\\else') { return $false }
    foreach ($role in 'api','worker','maintenance','migration') {
        $prefix = '& $psql -X -W -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5432 -U neurovision_auth_' + $role + '_login -d neurovision_'
        foreach ($step in 'auth001d1_test -f .\backend\scripts\auth001d1_acl_audit.sql', "dev -c 'SELECT 1;'", "test -c 'SELECT 1;'") {
            if ($Lines -cnotcontains ($prefix + $step + '; $LASTEXITCODE')) { return $false }
        }
    }
    return $Lines -ccontains ($prefix + 'auth001d1_test -c ''BEGIN READ ONLY; SET LOCAL ROLE neurovision_auth_owner; SELECT session_user,current_user,current_database(); COMMIT;''; $LASTEXITCODE')
}

if (!(Test-AuditPlan $commands $sql)) { throw 'Invalid audit plan' }
foreach ($bad in '-W','neurovision_dev','SET LOCAL ROLE') {
    if (Test-AuditPlan ($commands -creplace $bad,'') $sql) { throw "Accepted missing $bad" }
}
if (Test-AuditPlan $commands[0..11] $sql) { throw 'Accepted incomplete plan' }
foreach ($bad in 'BEGIN READ ONLY','n = 0','ON_ERROR_STOP','has_column_privilege') {
    if (Test-AuditPlan $commands ($sql.Replace($bad,''))) { throw "Accepted missing $bad" }
}
'Offline audit plan validated (13 commands, 8 negative cases).'
