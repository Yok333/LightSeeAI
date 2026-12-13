# Instalar LightSeeAI

Hay dos formas. Las dos usan el zip `LightSeeAI-win-x64.zip`, que trae el
runtime de .NET 8: no hace falta instalar .NET aparte.

## Portable

1. Descomprimí el zip.
2. Abrí `LightSeeAI.exe`.

Listo. No crea accesos directos ni toca el registro. Para actualizar,
descomprimí la versión nueva encima. El catálogo y la caché viven en
`%LOCALAPPDATA%\LightSeeAI`, así que el programa conserva sus datos al moverse
de carpeta.

## Instalado

Desde la carpeta descomprimida:

```
powershell -ExecutionPolicy Bypass -File installer\install.ps1
```

El script copia el programa a `%LOCALAPPDATA%\Programs\LightSeeAI` y crea dos
accesos directos: en el menú Inicio y en el escritorio. Si ya había una
versión, la reemplaza; el catálogo no se toca.

Opciones:

```
install.ps1 -Source C:\ruta\LightSeeAI-win-x64   # otra carpeta publicada
install.ps1 -Destination D:\Apps\LightSeeAI      # otra carpeta de destino
install.ps1 -NoShortcuts                         # sin accesos directos
```

Cerrá LightSeeAI antes de instalar o actualizar. El script no puede
reemplazar un programa en uso.

## Desinstalar

```
powershell -ExecutionPolicy Bypass -File installer\uninstall.ps1
```

Borra el programa y los accesos directos. Después pregunta si borrar también
el catálogo y la caché. Para no preguntar:

```
uninstall.ps1 -KeepData    # conserva los datos
uninstall.ps1 -PurgeData   # borra los datos
```

Sin confirmación, los datos se conservan.

## Qué no hace

- No pide derechos de administrador: todo va a la carpeta del usuario.
- No escribe en el registro, salvo lo que Windows guarda de un acceso directo.
- No descarga nada: el zip ya trae todo.
