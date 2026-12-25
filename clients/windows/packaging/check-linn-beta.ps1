<# Install/check/uninstall a LINN MSI on a disposable Windows runner only. #>
param(
  [Parameter(Mandatory = $true)] [string] $Msi,
  [string] $Version = "0.5.0"
)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Msi = (Resolve-Path -LiteralPath $Msi).Path
$Logs = Split-Path -Parent $Msi
$InstallDir = Join-Path $env:ProgramFiles "LINN AI Assistant"
$Shortcut = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\LINN AI Assistant Beta.lnk"
$Keys = @("HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
          "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*")
function Get-LinnEntry {
  @(Get-ItemProperty -Path $Keys -ErrorAction SilentlyContinue |
    Where-Object { $_.PSObject.Properties["DisplayName"] -and $_.DisplayName -ceq "LINN AI Assistant Beta" })
}
function Invoke-Msi([string[]] $Arguments) {
  $p = Start-Process -FilePath "msiexec.exe" -ArgumentList $Arguments -Wait -PassThru
  if ($p.ExitCode -notin @(0, 3010)) { throw "LINN MSI exited with $($p.ExitCode)" }
}
if ((Get-LinnEntry) -or (Test-Path -LiteralPath $InstallDir) -or (Test-Path -LiteralPath $Shortcut)) {
  throw "This destructive install/uninstall smoke check requires a clean disposable runner."
}
$PathBefore = [Environment]::GetEnvironmentVariable("Path", "Machine")
$DidInstall = $false
try {
  Invoke-Msi @("/i", "`"$Msi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'linn-install.log')`"")
  $DidInstall = $true
  $Entries = @(Get-LinnEntry)
  if ($Entries.Count -ne 1) { throw "Expected one LINN Beta Apps and features entry" }
  if ($Entries[0].DisplayVersion -ne $Version -or $Entries[0].Publisher -ne "LINN AI Assistant") {
    throw "Unexpected product version or publisher"
  }
  foreach ($File in @("linn-assistant.cmd", "LICENSE.txt", "bin\freefall-windows.exe", "brain\python\python.exe",
      "gui\linn_bootstrap.py", "gui\desktop_gui.py", "gui\windows_shell.py", "gui\voice_control.py", "gui\command_audio.py", "gui\talk_panel.py", "brain\python\pythonw.exe", "gui\brain_settings.py",
      "gui\voice_dialog.py", "gui\voice_input.py", "gui\DESKTOP_GUI.md")) {
    if (-not (Test-Path -LiteralPath (Join-Path $InstallDir $File) -PathType Leaf)) { throw "Missing after install: $File" }
  }
  if (-not (Test-Path -LiteralPath $Shortcut)) { throw "LINN Start menu entry missing" }
  $Link = (New-Object -ComObject WScript.Shell).CreateShortcut($Shortcut)
  if ($Link.TargetPath -ne (Join-Path $InstallDir "linn-assistant.cmd")) { throw "LINN shortcut has an incorrect target" }
  if ([Environment]::GetEnvironmentVariable("Path", "Machine") -cne $PathBefore) { throw "LINN Beta changed machine PATH" }
  $Launcher = [IO.File]::ReadAllText((Join-Path $InstallDir "linn-assistant.cmd"))
  if ($Launcher -match "[^`r]`n") { throw "LINN launcher must have CRLF line ends" }
  # Exercise the exact Start menu launcher without Python on PATH.
  # Poison inherited Tcl and Python settings to catch host dependencies.
  $SavedEnv = @{}
  foreach ($Name in @("Path", "TCL_LIBRARY", "TK_LIBRARY", "TCLLIBPATH", "PYTHONHOME", "PYTHONPATH")) {
    $SavedEnv[$Name] = [Environment]::GetEnvironmentVariable($Name, "Process")
  }
  try {
    $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:TCL_LIBRARY = $env:TK_LIBRARY = $env:TCLLIBPATH = "Z:\missing-for-test"
    $env:PYTHONHOME = $env:PYTHONPATH = "Z:\missing-for-test"
    & $Link.TargetPath --self-test
    if ($LASTEXITCODE -ne 0) { throw "Installed standalone LINN smoke check failed" }
  } finally {
    foreach ($Name in $SavedEnv.Keys) {
      [Environment]::SetEnvironmentVariable($Name, $SavedEnv[$Name], "Process")
    }
  }
} finally {
  if ($DidInstall -or (Get-LinnEntry)) {
    Invoke-Msi @("/x", "`"$Msi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'linn-uninstall.log')`"")
  }
}
if ((Get-LinnEntry) -or (Test-Path -LiteralPath $Shortcut) -or (Test-Path -LiteralPath $InstallDir)) {
  throw "LINN Beta artifacts remain after uninstall"
}
if ([Environment]::GetEnvironmentVariable("Path", "Machine") -cne $PathBefore) { throw "Machine PATH changed after uninstall" }
Write-Host "LINN Beta install / offline smoke / uninstall: PASS"
