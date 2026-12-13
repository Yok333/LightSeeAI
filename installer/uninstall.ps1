# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 LightSeeAI contributors

<#
.SYNOPSIS
Desinstala LightSeeAI.

.DESCRIPTION
Borra el programa y los accesos directos. Después pregunta si borrar también
el catálogo y la caché. Con -KeepData no pregunta y los conserva. Con
-PurgeData los borra sin preguntar.

.PARAMETER KeepData
Conserva el catálogo, las palabras clave y la caché.

.PARAMETER PurgeData
Borra el catálogo y la caché sin preguntar.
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
    throw "Elegí uno: -KeepData o -PurgeData."
}

if (Get-Process -Name LightSeeAI -ErrorAction SilentlyContinue) {
    throw "LightSeeAI está abierto. Cerralo y volvé a ejecutar el desinstalador."
}

foreach ($path in @($Destination, $StartMenuFolder)) {
    if (Test-Path $path) {
        Remove-Item $path -Recurse -Force
        Write-Host "Borrado: $path"
    }
}

if ($Desktop) {
    $link = Join-Path $Desktop 'LightSeeAI.lnk'
    if (Test-Path $link) {
        Remove-Item $link -Force
        Write-Host "Borrado: $link"
    }
}

if (Test-Path $DataDir) {
    $borrar = $false

    if ($PurgeData) {
        $borrar = $true
    }
    elseif (-not $KeepData) {
        $answer = Read-Host "¿Borrar también el catálogo y la caché en $DataDir? (s/N)"
        $borrar = $answer -match '^(s|si|sí|y|yes)$'
    }

    if ($borrar) {
        Remove-Item $DataDir -Recurse -Force
        Write-Host "Borrado: $DataDir"
    }
    else {
        Write-Host "Se conservan los datos en $DataDir"
    }
}

Write-Host "LightSeeAI quedó desinstalado."
