# Cómo contribuir a LightSeeAI

Gracias por mirar el proyecto. Es software libre con licencia GPL-3.0 (ver
`LICENSE`). Cualquier aporte entra con la misma licencia.

## Qué es el proyecto

Un programa de escritorio para Windows (WPF, .NET 8, C#) que ordena, revela y
mejora fotos. Todo corre en la máquina del usuario: sin nube y sin enviar fotos
a ningún servidor. La IA también es local.

Reglas que no se rompen:

1. **Nada destructivo.** El original nunca se modifica. Las marcas y los ajustes
   van al catálogo SQLite y a un archivo `.xmp` al lado de la foto.
2. **Todo local.** Si algo necesita un servidor, no entra en la versión 1.
3. **Sin marcas de otras apps** en el nombre, la interfaz ni la publicidad.
4. **Medido o no vale.** Si un cambio toca el rendimiento, hay que medirlo.

## Preparar el equipo

- Windows 10 u 11.
- SDK de .NET 8.
- Opcional: un RAW de prueba en `%TEMP%\sample40d.CR2` para las pruebas que lo
  usan (si no está, esas pruebas se saltean esa parte).

## Compilar

```
cd src/LightSeeAI
dotnet build -c Debug -p:NuGetAudit=false
```

El programa queda en
`src/LightSeeAI/bin/Debug/net8.0-windows/win-x64/LightSeeAI.exe`.

## Probar

Cada prueba corre sin ventana visible y escribe un informe de texto:

```
LightSeeAI.exe --catalogtest  salida.txt
LightSeeAI.exe --foldertest   salida.txt
LightSeeAI.exe --developtest  salida.txt
LightSeeAI.exe --cachetest    salida.txt
```

- `--catalogtest`: catálogo, marcas, filtros, selección múltiple y deshacer.
- `--foldertest`: abrir dos carpetas seguidas, aviso de fotos faltantes.
- `--developtest`: revelado, `.xmp` y exportación.
- `--cachetest`: caché de miniaturas.

La integración continua corre esas cuatro en Windows. `--viewtest` y
`--startuptest` necesitan un RAW y una carpeta grande, así que se corren a mano.
Una prueba pasa cuando el informe dice `resultado   todo pasa` y el programa
sale con código 0.

## Estilo

- C# con nombres en inglés; textos de la interfaz y comentarios en español.
- Frases cortas. Comentar el porqué, no el qué.
- Cada archivo lleva el encabezado:

  ```
  // SPDX-License-Identifier: GPL-3.0-or-later
  // Copyright (C) 2026 LightSeeAI contributors
  ```

- No agregar dependencias sin explicar para qué y qué licencia tienen.
- No romper el arranque: con 50 000 fotos tiene que seguir en menos de 3 s.

## Cómo mandar un cambio

1. Abrí un issue que diga qué falla o qué falta, con una foto o un paso a paso.
2. Hacé una rama corta: `arreglo-nombre`, `funcion-nombre`.
3. Un cambio por rama. Mensajes de commit que digan el porqué.
4. Corré las cuatro pruebas antes de abrir el pull request.
5. En el pull request: qué cambia, por qué, y qué probaste. Si no pudiste
   probar algo, decilo.

Los cambios chicos y bien explicados entran más rápido.

## Qué no entra en la versión 1

Nube y sincronización, Mac y Linux, plugins, video, HDR, panorámicas, impresión
con gestión de color. Están en la lista de la versión 2.

## Trato

Respeto. Críticas al código, no a las personas. No se aceptan aportes que
borren datos del usuario sin aviso.
