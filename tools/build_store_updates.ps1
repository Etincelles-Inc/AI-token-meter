param([Parameter(Mandatory)][string]$OutputDirectory)
$ErrorActionPreference = "Stop"
$output = (Resolve-Path -LiteralPath $OutputDirectory).Path
$source = Join-Path $PSScriptRoot "store_updates.cpp"
$vswhere = Join-Path ([Environment]::GetFolderPath("ProgramFilesX86")) "Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw "The Store update component requires Visual Studio C++ x64 build tools and the Windows SDK." }
& (Join-Path $vs "Common7\Tools\Launch-VsDevShell.ps1") -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location -LiteralPath $output
try {
    & cl.exe /nologo /std:c++17 /permissive- /EHsc /O2 /MT /W4 /guard:cf /LD $source /link /out:StoreUpdates.dll /guard:cf /DYNAMICBASE /NXCOMPAT /OPT:REF /OPT:ICF windowsapp.lib user32.lib
    if ($LASTEXITCODE -ne 0) { throw "Could not build the Microsoft Store update component." }
} finally {
    Pop-Location
}
