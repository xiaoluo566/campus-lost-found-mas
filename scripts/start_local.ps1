$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$node = (Get-Command node.exe -CommandType Application).Source

Push-Location -LiteralPath $backend
try {
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        python -m venv .venv
        if ($LASTEXITCODE) { throw 'Failed to create backend/.venv with Python 3.12+' }
    }
    & $python -c 'import sys; sys.exit(int(sys.version_info < (3, 12)))'
    if ($LASTEXITCODE) { throw 'Python 3.12+ required in backend/.venv' }
    & $python -m pip install --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE) { throw 'Backend dependency installation failed' }
    & $python ..\scripts\seed_demo.py
    if ($LASTEXITCODE) { throw 'Demo data initialization failed' }

    Set-Location -LiteralPath $frontend
    $vite = 'node_modules/vite/bin/vite.js'
    $installed = Get-Item -LiteralPath node_modules/.package-lock.json -Force -ErrorAction SilentlyContinue
    if (!$installed) { $installed = Get-Item -LiteralPath node_modules -ErrorAction SilentlyContinue }
    $manifests = Get-Item -LiteralPath package.json, package-lock.json -ErrorAction SilentlyContinue
    if (!(Test-Path -LiteralPath $vite -PathType Leaf) -or
        ($manifests | Where-Object { $_.LastWriteTimeUtc -gt $installed.LastWriteTimeUtc })) {
        npm.cmd install
        if ($LASTEXITCODE) { throw 'Frontend dependency installation failed' }
    }
}
finally {
    Pop-Location
}

function Start-LocalServer($executable, $arguments, $directory) {
    $info = [System.Diagnostics.ProcessStartInfo]::new($executable, $arguments)
    $info.WorkingDirectory = $directory
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    return [System.Diagnostics.Process]::Start($info)
}

$api = $ui = $null
try {
    Write-Host 'Starting http://127.0.0.1:5173 and http://127.0.0.1:8000 (Ctrl+C to stop)'
    $api = Start-LocalServer $python '-m uvicorn app.main:app --host 127.0.0.1 --port 8000' $backend
    $ui = Start-LocalServer $node "$vite --host 127.0.0.1 --port 5173 --strictPort" $frontend
    while (!$api.HasExited -and !$ui.HasExited) { Start-Sleep -Milliseconds 500 }
    if ($api.HasExited) { throw "Uvicorn exited with code $($api.ExitCode)" }
    throw "Vite exited with code $($ui.ExitCode)"
}
finally {
    # Windows venv uses a launcher, so stop its child interpreter as well.
    foreach ($server in @($api, $ui)) {
        if ($server -and !$server.HasExited) {
            taskkill.exe /PID $server.Id /T /F | Out-Null
        }
    }
}
