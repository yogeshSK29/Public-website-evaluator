$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$backupDir = "backups\checkpoint_phase4"

if (Test-Path $backupDir) {
    Remove-Item $backupDir -Recurse -Force
}
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

# Copy Backend (exclude venv, __pycache__, .pytest_cache, *.pyc)
$backendTarget = Join-Path $backupDir "backend"
New-Item -ItemType Directory -Path $backendTarget -Force | Out-Null
& robocopy backend $backendTarget /E /XD venv __pycache__ .pytest_cache /XF *.pyc
if ($LASTEXITCODE -ge 8) {
    Write-Error "Robocopy backend failed with code $LASTEXITCODE"
}

# Copy Frontend (exclude node_modules, dist)
$frontendTarget = Join-Path $backupDir "frontend"
New-Item -ItemType Directory -Path $frontendTarget -Force | Out-Null
& robocopy frontend $frontendTarget /E /XD node_modules dist /XF *.log
if ($LASTEXITCODE -ge 8) {
    Write-Error "Robocopy frontend failed with code $LASTEXITCODE"
}

# Copy Root items
Copy-Item README.md $backupDir -Force
Copy-Item .gitignore $backupDir -Force
if (Test-Path "accessibility_evaluator.db") {
    Copy-Item "accessibility_evaluator.db" $backupDir -Force
}

# Create compressed ZIP archive
$zipPath = "backups\AccessPulse_Phase4_Checkpoint.zip"
if (Test-Path $zipPath) {
    Remove-Item $zipPath -Force
}
Compress-Archive -Path "$backupDir\*" -DestinationPath $zipPath -CompressionLevel Optimal

Write-Output "BACKUP_COMPLETED"
Get-Item $zipPath | Select-Object Name, Length, LastWriteTime | Format-List

