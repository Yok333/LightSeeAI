# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 LightSeeAI contributors

<#
.SYNOPSIS
Installs LightSeeAI on this computer, with no external installer.

.DESCRIPTION
Copies the published version to %LOCALAPPDATA%\Programs\LightSeeAI and creates
two shortcuts: one in the Start menu and one on the desktop. If an older
version is installed, it replaces it. It does not touch the catalog or the cache.

Run it from the unzipped folder:
  powershell -ExecutionPolicy Bypass -File .\installer\install.ps1

Or point to the published folder:
  .\install.ps1 -Source C:\path\LightSeeAI-win-x64

.PARAMETER Source
Folder with LightSeeAI.exe. Default: the folder of this script.

.PARAMETER Destination
Program folder. Default: %LOCALAPPDATA%\Programs\LightSeeAI.

.PARAMETER NoShortcuts
Do not create shortcuts.
#>
[CmdletBinding()]
param(
    [string]$Source = $PSScriptRoot,
    [string]$Destination = "$env:LOCALAPPDATA\Programs\LightSeeAI",
    [string]$StartMenuFolder = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\LightSeeAI",
    [string]$Desktop = [Environment]::GetFolderPath('Desktop'),
    [switch]$NoShortcuts
)

$ErrorActionPreference = 'Stop'

try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$exe = Join-Path $Source 'LightSeeAI.exe'
if (-not (Test-Path $exe)) {
    throw "I could not find LightSeeAI.exe in $Source. Run this script from the unzipped folder, or pass -Source <folder>."
}

if (Get-Process -Name LightSeeAI -ErrorAction SilentlyContinue) {
    throw "LightSeeAI is open. Close it and run the installer again."
}

if (Test-Path $Destination) {
    Remove-Item $Destination -Recurse -Force
}

New-Item -ItemType Directory -Path $Destination -Force | Out-Null

# Copy the published version, without scripts or zips.
Get-ChildItem -Path $Source -Force |
    Where-Object { $_.Name -notin @('installer', '.git', 'obj', 'bin') -and $_.Extension -ne '.zip' } |
    Copy-Item -Destination $Destination -Recurse -Force

# Remove the downloaded-file mark, so Windows does not slow the program down.
Get-ChildItem -Path $Destination -Recurse -File | Unblock-File -ErrorAction SilentlyContinue

if (-not $NoShortcuts) {
    $shell = New-Object -ComObject WScript.Shell
    $target = Join-Path $Destination 'LightSeeAI.exe'

    function New-Shortcut([string]$folder, [string]$name) {
        New-Item -ItemType Directory -Path $folder -Force | Out-Null

        $link = $shell.CreateShortcut((Join-Path $folder $name))
        $link.TargetPath = $target
        $link.WorkingDirectory = $Destination
        $link.IconLocation = "$target,0"
        $link.Description = 'Photo catalog and develop'
        $link.Save()
    }

    New-Shortcut $StartMenuFolder 'LightSeeAI.lnk'

    if ($Desktop) {
        New-Shortcut $Desktop 'LightSeeAI.lnk'
    }
}

Write-Host "Done. LightSeeAI is in $Destination"
if (-not $NoShortcuts) {
    Write-Host "Shortcuts: Start menu and desktop."
}
Write-Host "The catalog and the cache stay in $env:LOCALAPPDATA\LightSeeAI"
