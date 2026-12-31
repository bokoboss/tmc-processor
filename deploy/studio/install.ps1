[CmdletBinding()]
param(
    [string]$InstallRoot = (Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'TMC Studio'),
    [string]$ShortcutDirectory = [Environment]::GetFolderPath('DesktopDirectory')
)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $PSScriptRoot).Path
if (-not (Test-Path -LiteralPath (Join-Path $source 'runtime\python.exe'))) {
    throw 'Please extract the entire Windows package and run setup from the extracted folder.'
}
$version = 'Studio-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
$destination = [System.IO.Path]::GetFullPath((Join-Path $InstallRoot $version))
if ($destination.StartsWith($source + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Install outside the extracted folder.'
}
if (Test-Path -LiteralPath $destination) { throw 'This copy already exists.' }
$shortcut = Join-Path $ShortcutDirectory 'TMC Studio.lnk'
if (Test-Path -LiteralPath $shortcut) {
    $shortcut = Join-Path $ShortcutDirectory ("TMC " + $version + ".lnk")
}
if (Test-Path -LiteralPath $shortcut) { throw 'Shortcut already exists.' }
New-Item -ItemType Directory -Path $destination -Force | Out-Null
foreach ($entry in @('runtime','assets','templates','src','studio-web','docs','pyproject.toml','LICENSE','versions.txt','studio.ico','start_tmc_studio.bat')) {
    Copy-Item -LiteralPath (Join-Path $source $entry) -Destination $destination -Recurse
}
$python = Join-Path $destination 'runtime\python.exe'
& $python -B -c 'from tmc_processor.studio.api import create_app; from tmc_processor.studio.report import build_report; create_app()'
if ($LASTEXITCODE -ne 0) { throw 'Failed to load the local runtime.' }
$wsh = New-Object -ComObject WScript.Shell
$link = $wsh.CreateShortcut($shortcut)
$link.TargetPath = Join-Path $destination 'start_tmc_studio.bat'
$link.WorkingDirectory = $destination
$link.IconLocation = (Join-Path $destination 'studio.ico') + ',0'
$link.Description = 'TMC Studio - offline'
$link.Save()
Write-Output "Installed to $destination"
Write-Output "Shortcut created at $shortcut"
