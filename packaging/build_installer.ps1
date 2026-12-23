<#
  Erzeugt den Installer mit Inno Setup 6 aus dem Ergebnis von build_release.ps1.
  Aufruf:  powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1 -BuildEnv <venv> -Out <ordner> [-Iscc <ISCC.exe>]
#>
param(
  [string]$BuildEnv = "$PSScriptRoot\..\..\build_env",
  [string]$Out = "$PSScriptRoot\..\..\release",
  [string]$Iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$root = Resolve-Path "$PSScriptRoot\.."
$Out = (Resolve-Path $Out).Path   # Inno Setup bezieht relative Pfade auf den Ordner des Skripts
$py = Join-Path $BuildEnv 'Scripts\python.exe'
function Info($expr) { (& $py -c "import sys; sys.path.insert(0, r'$root\src'); import advtts; print($expr)").Trim() }
$name = Info 'advtts.APP_NAME'
$defs = @(
  "/DAppName=$name", "/DAppShort=$(Info 'advtts.APP_SHORT')", "/DAppVersion=$(Info 'advtts.APP_VERSION')", "/DAppExe=$(Info 'advtts.APP_EXE')",
  "/DAppPublisher=$(Info 'advtts.APP_PUBLISHER')", "/DAppUserModel=$(Info 'advtts.APP_ID')", "/DAppUrl=$(Info "advtts.EDITION['source_url']")",
  "/DAppGuid=$(Info "advtts.EDITION['installer_id']")", "/DSetupName=$(Info "advtts.EDITION['installer_name'].format(version=advtts.APP_VERSION)")",
  "/DReplacesId=$(Info "advtts.EDITION['replaces_id']")", "/DReplacesWindow=$(Info "advtts.EDITION['replaces_window']")",
  "/DSourceDir=$(Join-Path $Out "dist\$name")", "/DOutDir=$Out"
)
& $Iscc /Q @defs "$root\packaging\installer.iss" 2>&1 | ForEach-Object { "$_" }
exit $LASTEXITCODE
