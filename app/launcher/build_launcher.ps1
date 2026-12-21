# Builds "Start Bud.exe" into the Bud folder using the C# compiler that ships with Windows (.NET Framework 4).
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe' }
$out = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'Start Bud.exe'   # app\launcher -> Bud folder
& $csc /nologo /target:winexe /r:System.Windows.Forms.dll "/out:$out" (Join-Path $PSScriptRoot 'StartRustBot.cs')
if ($LASTEXITCODE -eq 0) { Write-Host "Built $out" -ForegroundColor Green }
