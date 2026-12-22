<#
  Baut den portablen Windows-Release. Namen und Version kommen aus src\advtts\__init__.py.
  Voraussetzungen: build_env (siehe requirements-build.txt), Werkzeug-Cache (packaging\ci\prepare_tools.py).
  Aufruf:  powershell -ExecutionPolicy Bypass -File packaging\build_release.ps1 -BuildEnv <venv> -ToolCache <ordner> -Out <ordner>
  Ergebnis: <Out>\dist\<Name>\<Programm>.exe und <Out>\<Programm>-v<Version>-portable.zip
  Den Installer erzeugt danach packaging\build_installer.ps1.
#>
param(
  [string]$BuildEnv = "$PSScriptRoot\..\..\build_env",
  [string]$ToolCache = "$PSScriptRoot\..\..\toolcache",
  [string]$Out = "$PSScriptRoot\..\..\release"
)
$ErrorActionPreference = 'Continue'
$root = Resolve-Path "$PSScriptRoot\.."
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$py = Join-Path $BuildEnv 'Scripts\python.exe'
function Info($expr) { (& $py -c "import sys; sys.path.insert(0, r'$root\src'); import advtts; print($expr)").Trim() }
$version = Info 'advtts.APP_VERSION'; $appName = Info 'advtts.APP_NAME'; $slug = Info 'advtts.APP_SLUG'
$zipName = Info "advtts.EDITION['portable_name'].format(version=advtts.APP_VERSION)"
Write-Output "== $appName $version - Uebersetzungen pruefen"
& $py "$root\scripts\i18n_check.py"
if ($LASTEXITCODE -ne 0) { Write-Output "FEHLER: Uebersetzungen unvollstaendig"; exit 1 }
Write-Output "== PyInstaller"
$work = Join-Path $Out 'work'
$dist = Join-Path $Out 'dist'
Remove-Item -Recurse -Force $dist -ErrorAction SilentlyContinue
& $py -m PyInstaller --noconfirm --clean --workpath $work --distpath $dist "$root\packaging\app.spec" 2>&1 | ForEach-Object { "$_" }
if (-not (Test-Path "$dist\$slug\$slug.exe")) { Write-Output "FEHLER: EXE wurde nicht erzeugt"; exit 1 }
$app = Join-Path $dist $appName
if ($slug -ne $appName) { Rename-Item "$dist\$slug" $appName }
Write-Output "== Worker, Stimmen, Werkzeuge, Dokumentation kopieren"
robocopy "$root\worker" "$app\worker" /E /XD __pycache__ /NFL /NDL /NJH /NJS | Out-Null
robocopy "$root\assets\voices" "$app\voices" /E /NFL /NDL /NJH /NJS | Out-Null
New-Item -ItemType Directory -Force -Path "$app\tools\sdocx" | Out-Null
Copy-Item "$root\third_party_bin\sdocx-cli.exe" "$app\tools\sdocx\"
Copy-Item "$root\third_party_bin\sdocx-LICENSE.txt" "$app\tools\sdocx\LICENSE.txt"
foreach ($t in 'ffmpeg','tesseract','uv') {
  if (Test-Path "$ToolCache\$t") { robocopy "$ToolCache\$t" "$app\tools\$t" /E /NFL /NDL /NJH /NJS | Out-Null } else { Write-Output "WARNUNG: $t fehlt im Werkzeug-Cache" }
}
Copy-Item -Path (@((Get-ChildItem "$root\README*.md").FullName) + @("$root\CHANGELOG.md","$root\THIRD_PARTY_LICENSES.md","$root\LICENSE")) -Destination $app -ErrorAction SilentlyContinue
robocopy "$root\docs" "$app\docs" /E /XD images /NFL /NDL /NJH /NJS | Out-Null
Write-Output "== Pfade pruefen"
& $py "$root\packaging\ci\check_paths.py" $app
if ($LASTEXITCODE -ne 0) { Write-Output "FEHLER: persoenliche Pfade im Programmordner"; exit 1 }
Write-Output "== ZIP erstellen"
$zip = Join-Path $Out "$zipName.zip"
Remove-Item $zip -ErrorAction SilentlyContinue
Compress-Archive -Path $app -DestinationPath $zip -CompressionLevel Optimal
$size = (Get-ChildItem -Recurse $app | Measure-Object -Property Length -Sum).Sum / 1MB
Write-Output ("Release-Ordner: {0} ({1:N0} MB)" -f $app, $size)
Write-Output ("ZIP: {0} ({1:N0} MB)" -f $zip, ((Get-Item $zip).Length / 1MB))
