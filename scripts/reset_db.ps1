# Rebuilds the local development database from db/init and checks it.
# WARNING: deletes all data in the local database volume (development only).
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\reset_db.ps1

function Step($text) { Write-Host "`n=== $text" -ForegroundColor Cyan }

Step "1. Remove old container and volume"
docker compose down -v

Step "2. Start the database"
docker compose up -d

Step "3. Wait until the init scripts have finished (max 60 s)"
$done = $false
for ($i = 0; $i -lt 30; $i++) {
    $log = docker compose logs db 2>&1 | Out-String
    if ($log -match "PostgreSQL init process complete") { $done = $true; break }
    Start-Sleep -Seconds 2
}
if ($done) { Write-Host "Init finished." } else { Write-Host "Init did not finish in 60 s - check: docker compose logs db" -ForegroundColor Yellow }
Start-Sleep -Seconds 3

Step "4. Init lines from the log"
docker compose logs db 2>&1 | Select-String "initdb.d|CREATE TABLE|INSERT|ERROR"

Step "5. Health status"
docker compose ps

Step "6. Tables"
docker compose exec -T db psql -U shopfloor -d shopfloor -c "\dt"

Step "7. Machines"
docker compose exec -T db psql -U shopfloor -d shopfloor -c "SELECT id, name, status FROM machines;"

Step "8. Test: ticket for a machine that does not exist (should FAIL)"
docker compose exec -T db psql -U shopfloor -d shopfloor -c "INSERT INTO tickets (machine_id, title, priority, created_by) VALUES ('CNC-99', 'Test', 'high', 'test_user');"

Step "9. Test: invalid priority (should FAIL)"
docker compose exec -T db psql -U shopfloor -d shopfloor -c "INSERT INTO tickets (machine_id, title, priority, created_by) VALUES ('CNC-03', 'Test', 'banana', 'test_user');"

Step "Done"
