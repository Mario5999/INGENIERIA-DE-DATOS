$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $repoRoot

$envPath = Join-Path $repoRoot 'Implementacion/.env'
if (-not (Test-Path -LiteralPath $envPath)) {
    $envPath = Join-Path $repoRoot 'Implementacion/.env.example'
}
$composeArgs = @('--env-file', $envPath, '-f', 'docker-compose.yml')
$envValues = @{}
Get-Content -Encoding utf8 $envPath | ForEach-Object {
    if ($_ -match '^([^#=]+)=(.*)$') { $envValues[$matches[1]] = $matches[2] }
}

$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss K'
$psqlOutput = & docker compose @composeArgs exec -T postgres psql `
    -U $envValues['MIRAI_POSTGRES_USER'] `
    -d $envValues['MIRAI_POSTGRES_DB'] `
    -P pager=off `
    -c '\dt miraiacademy.*' `
    -c '\d+ miraiacademy.calificacion' 2>&1
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL evidence command failed.' }
@("Captured: $stamp", 'Command: \dt miraiacademy.*; \d+ miraiacademy.calificacion', '', $psqlOutput) |
    Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'postgresql.txt')

$mongoOutput = & docker compose @composeArgs exec -T mongo mongosh `
    --quiet `
    --username $envValues['MIRAI_MONGO_ROOT_USERNAME'] `
    --password $envValues['MIRAI_MONGO_ROOT_PASSWORD'] `
    --authenticationDatabase admin `
    miraiacademy `
    --file /scripts/mongodb_check.js 2>&1
if ($LASTEXITCODE -ne 0) { throw 'MongoDB evidence command failed.' }
@("Captured: $stamp", 'Command: db.getCollectionInfos() for project collections', '', $mongoOutput) |
    Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'mongodb.txt')

$neoPassword = $envValues['MIRAI_NEO4J_PASSWORD']
$constraintApply = & docker compose @composeArgs exec -T neo4j cypher-shell `
    -u neo4j -p $neoPassword -f /scripts/001_constraints.cypher 2>&1
if ($LASTEXITCODE -ne 0) { throw 'Neo4j constraint creation failed.' }

$constraintQuery = 'SHOW CONSTRAINTS YIELD name, type, entityType, labelsOrTypes, properties RETURN name, type, entityType, labelsOrTypes, properties ORDER BY name'
$constraintOutput = & docker compose @composeArgs exec -T neo4j cypher-shell `
    -u neo4j -p $neoPassword $constraintQuery 2>&1
if ($LASTEXITCODE -ne 0) { throw 'Neo4j constraints evidence command failed.' }
@("Captured: $stamp", 'Command: SHOW CONSTRAINTS', '', $constraintOutput) |
    Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'neo4j_constraints.txt')

$indexQuery = 'SHOW INDEXES YIELD name, state, labelsOrTypes, properties, owningConstraint WHERE owningConstraint IS NOT NULL RETURN name, state, labelsOrTypes, properties, owningConstraint ORDER BY name'
$indexOutput = & docker compose @composeArgs exec -T neo4j cypher-shell `
    -u neo4j -p $neoPassword $indexQuery 2>&1
if ($LASTEXITCODE -ne 0) { throw 'Neo4j index state evidence command failed.' }
@("Captured: $stamp", 'Command: SHOW INDEXES for constraint-backed indexes', '', $indexOutput) |
    Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'neo4j_indexes.txt')

$composeOutput = & docker compose @composeArgs ps --all 2>&1
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose status command failed.' }
@("Captured: $stamp", 'Command: docker compose ps --all', '', $composeOutput) |
    Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'compose_status.txt')

Write-Output "Phase 3 evidence saved to $PSScriptRoot"
