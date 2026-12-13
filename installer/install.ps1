# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 LightSeeAI contributors

<#
.SYNOPSIS
Instala LightSeeAI en el equipo, sin instalador externo.

.DESCRIPTION
Copia la versión publicada a %LOCALAPPDATA%\Programs\LightSeeAI y crea dos
accesos directos: en el menú Inicio y en el escritorio. Si ya había una
versión instalada, la reemplaza. No toca el catálogo ni la caché.

Ejecutalo desde la carpeta descomprimida del zip:
  powershell -ExecutionPolicy Bypass -File .\installer\install.ps1

O indicá la carpeta publicada:
  .\install.ps1 -Source C:\ruta\LightSeeAI-win-x64

.PARAMETER Source
Carpeta con LightSeeAI.exe. Por defecto, la carpeta del script.

.PARAMETER Destination
Carpeta del programa. Por defecto, %LOCALAPPDATA%\Programs\LightSeeAI.

.PARAMETER NoShortcuts
No crea accesos directos.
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
    throw "No encontré LightSeeAI.exe en $Source. Ejecutá el script desde la carpeta descomprimida, o pasá -Source <carpeta>."
}

if (Get-Process -Name LightSeeAI -ErrorAction SilentlyContinue) {
    throw "LightSeeAI está abierto. Cerralo y volvé a ejecutar el instalador."
}

if (Test-Path $Destination) {
    Remove-Item $Destination -Recurse -Force
}

New-Item -ItemType Directory -Path $Destination -Force | Out-Null

# Copia la versión publicada, sin scripts ni zips.
Get-ChildItem -Path $Source -Force |
    Where-Object { $_.Name -notin @('installer', '.git', 'obj', 'bin') -and $_.Extension -ne '.zip' } |
    Copy-Item -Destination $Destination -Recurse -Force

# Quita la marca de archivo descargado, para que Windows no frene el programa.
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
        $link.Description = 'Catálogo y revelado de fotos'
        $link.Save()
    }

    New-Shortcut $StartMenuFolder 'LightSeeAI.lnk'

    if ($Desktop) {
        New-Shortcut $Desktop 'LightSeeAI.lnk'
    }
}

Write-Host "Listo. LightSeeAI quedó en $Destination"
if (-not $NoShortcuts) {
    Write-Host "Accesos directos: menú Inicio y escritorio."
}
Write-Host "El catálogo y la caché quedan en $env:LOCALAPPDATA\LightSeeAI"
