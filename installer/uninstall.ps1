# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 LightSeeAI contributors

<#
.SYNOPSIS
Uninstalls LightSeeAI.

.DESCRIPTION
Deletes the program and the shortcuts. Then it asks whether to delete the
catalog and the cache too. With -KeepData it does not ask and keeps them.
With -PurgeData it deletes them without asking.

.PARAMETER KeepData
Keeps the catalog, the keywords and the cache.

.PARAMETER PurgeData
Deletes the catalog and the cache without asking.
#>
[CmdletBinding()]
param(
    [string]$Destination = "$env:LOCALAPPDATA\Programs\LightSeeAI",
    [string]$StartMenuFolder = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\LightSeeAI",
    [string]$Desktop = [Environment]::GetFolderPath('Desktop'),
    [string]$DataDir = "$env:LOCALAPPDATA\LightSeeAI",
    [switch]$KeepData,
    [switch]$PurgeData
)

$ErrorActionPreference = 'Stop'

try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

if ($KeepData -and $PurgeData) {
    throw "Choose one: -KeepData or -PurgeData."
}

if (Get-Process -Name LightSeeAI -ErrorAction SilentlyContinue) {
    throw "LightSeeAI is open. Close it and run the uninstaller again."
}

foreach ($path in @($Destination, $StartMenuFolder)) {
    if (Test-Path $path) {
        Remove-Item $path -Recurse -Force
        Write-Host "Deleted: $path"
    }
}

if ($Desktop) {
    $link = Join-Path $Desktop 'LightSeeAI.lnk'
    if (Test-Path $link) {
        Remove-Item $link -Force
        Write-Host "Deleted: $link"
    }
}

if (Test-Path $DataDir) {
    $remove = $false

    if ($PurgeData) {
        $remove = $true
    }
    elseif (-not $KeepData) {
        $answer = Read-Host "Delete the catalog and the cache in $DataDir too? (y/N)"
        $remove = $answer -match '^(s|si|sí|y|yes)$'
    }

    if ($remove) {
        Remove-Item $DataDir -Recurse -Force
        Write-Host "Deleted: $DataDir"
    }
    else {
        Write-Host "Data kept in $DataDir"
    }
}

Write-Host "LightSeeAI is uninstalled."
