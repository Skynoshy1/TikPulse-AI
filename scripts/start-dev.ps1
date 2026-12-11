# Auto-clean stray Vite process on port 5173 and start TikPulse AI Docker Compose
$ErrorActionPreference = 'Continue'

$pids = netstat -ano | Select-String '\[::1\]:5173\s+.*LISTENING\s+(\d+)' | ForEach-Object {
    $_.Matches[0].Groups[1].Value
} | Select-Object -Unique

foreach ($p in $pids) {
    Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped stray process on [::1]:5173 (PID $p)"
}

docker compose up -d
docker compose ps

try {
    $health = Invoke-RestMethod http://localhost:5173/health -TimeoutSec 5
    if ($health.status -eq 'ok') {
        Write-Host "TikPulse AI is ready at http://localhost:5173"
    }
} catch {
    Write-Warning "Containers started, but /health is still warming up. Try refreshing http://localhost:5173 in a few seconds."
}
