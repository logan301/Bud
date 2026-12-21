# Bud control: start | stop | restart | status | login   (the .bat files in the main folder run this)
param([Parameter(Mandatory = $true)][ValidateSet('start', 'stop', 'restart', 'status', 'login')][string]$Action)

$BotDir = $PSScriptRoot                               # the app folder
$MainDir = Split-Path $BotDir -Parent
$PidFile = Join-Path $BotDir 'bot.pid'
$Python = Join-Path $BotDir '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) {                       # installs from before the app folder have .venv in the main folder
    $OldPython = Join-Path $MainDir '.venv\Scripts\python.exe'
    if (Test-Path $OldPython) { $Python = $OldPython }
}

function Get-BotProcess {
    # bot.pid is in app; a bot started before the app folder existed wrote it in the main folder
    foreach ($f in @($PidFile, (Join-Path $MainDir 'bot.pid'))) {
        if (-not (Test-Path $f)) { continue }
        $botPid = (Get-Content $f -ErrorAction SilentlyContinue | Select-Object -First 1)
        if (-not $botPid) { continue }
        $p = Get-Process -Id ([int]$botPid) -ErrorAction SilentlyContinue
        if ($p -and $p.ProcessName -like 'python*') { return $p }
        Remove-Item $f -ErrorAction SilentlyContinue      # stale file from a crash
    }
    return $null
}

function Start-Bot {
    if (Get-BotProcess) {
        Write-Host 'The bot is already running. (Use Restart Bot to restart it.)' -ForegroundColor Yellow
        return
    }
    # Own window so you can see the log. Closing that window also stops the bot.
    Start-Process -FilePath 'cmd.exe' -WorkingDirectory $BotDir `
        -ArgumentList '/k', "title Bud (close this window to stop the bot) && `"$Python`" watchdog.py"
    for ($i = 0; $i -lt 20 -and -not (Get-BotProcess); $i++) { Start-Sleep -Milliseconds 500 }
    if (Get-BotProcess) { Write-Host 'Bot started. Its log is in the "Bud" window.' -ForegroundColor Green }
    else { Write-Host 'Bot did not start - check the "Bud" window for an error.' -ForegroundColor Red }
}

function Stop-Bot {
    $p = Get-BotProcess
    if (-not $p) { Write-Host 'The bot is not running.' -ForegroundColor Yellow; return }
    # Also close the "Bud" window (cmd.exe; "Rust Bot" before the rename) and the venv launcher that started it.
    $procs = Get-CimInstance Win32_Process
    $chain = @($p.Id)
    $cur = $procs | Where-Object ProcessId -eq $p.Id
    while ($cur -and $cur.ParentProcessId) {
        $parent = $procs | Where-Object ProcessId -eq $cur.ParentProcessId
        if (-not $parent -or $parent.Name -notin @('python.exe', 'cmd.exe')) { break }
        if ($parent.Name -eq 'cmd.exe' -and $parent.CommandLine -notlike '*Rust Bot*' -and $parent.CommandLine -notlike '*title Bud (close*') { break }
        $chain += $parent.ProcessId
        $cur = $parent
    }
    foreach ($id in $chain) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
    Remove-Item $PidFile, (Join-Path $MainDir 'bot.pid') -ErrorAction SilentlyContinue
    Write-Host 'Bot stopped.' -ForegroundColor Green
}

if (-not (Test-Path $Python)) {
    Write-Host 'The bot is not installed yet - double-click install.bat first.' -ForegroundColor Red
    exit 1
}

switch ($Action) {
    'start'   { Start-Bot }
    'stop'    { Stop-Bot }
    'restart' { Stop-Bot; Start-Sleep -Seconds 2; Start-Bot }
    'status'  {
        $p = Get-BotProcess
        if ($p) { Write-Host "The bot is RUNNING (since $($p.StartTime))." -ForegroundColor Green }
        else { Write-Host 'The bot is NOT running.' -ForegroundColor Yellow }
    }
    'login'   {
        $wasRunning = [bool](Get-BotProcess)
        Stop-Bot
        Push-Location $BotDir
        & $Python setup_pairing.py
        Pop-Location
        if ($LASTEXITCODE -eq 0) { Write-Host ''; Start-Bot }
        elseif ($wasRunning) { Write-Host 'Login failed - bot left stopped.' -ForegroundColor Red }
    }
}
