<img src="src/LightSeeAI/Assets/logo.png" width="220" alt="LightSeeAI">

# LightSeeAI

Catálogo y revelado de fotos para Windows, con IA local.

- Gratis y de código abierto (GPL-3.0).
- Interfaz en inglés por defecto, con selector para cambiarla al español o al sueco en la misma ventana.
- Todo local: las fotos y la IA no salen del equipo.
- Estado: fase 1 completa y el primer tramo de la fase 2 (revelado). Medido con
  50 000 fotos: lista en 0,73 s, rueda a 13 ms por fila y arranque en menos de 3 s.

## Qué hace hoy

- Abrir una carpeta e indexarla en segundo plano, con progreso y cancelación.
- Estrellas, colores y palabras clave, con filtros y búsqueda.
- Selección múltiple, marcas en lote y deshacer con Ctrl+Z.
- Copia de seguridad y revisión de integridad del catálogo, y aviso de fotos
  que faltan.
- Vista de foto con zoom, arrastre y color administrado.
- Revelado mínimo: exposición, balance de blancos, curva y saturación, con
  vista previa y exportación a JPEG. Los ajustes van en el `.xmp`.
- IA local: sugiere palabras clave con MobileNetV2 (1000 clases de ImageNet).
  Corre en el equipo y el modelo viene en el paquete.

## Instalar

Descargá `LightSeeAI-win-x64.zip` de la última versión y descomprimilo. Trae
.NET 8 y el modelo de IA (105 MB), así que no hace falta instalar nada más:
alcanza con abrir `LightSeeAI.exe`. Ese es el modo portable.

Para tener accesos directos en el menú Inicio y en el escritorio, ejecutá
desde la carpeta descomprimida:

```
powershell -ExecutionPolicy Bypass -File installer\install.ps1
```

El programa queda en `%LOCALAPPDATA%\Programs\LightSeeAI`. El catálogo y la
caché quedan en `%LOCALAPPDATA%\LightSeeAI` y no se tocan al actualizar.
Para desinstalar: `installer\uninstall.ps1`. Pregunta antes de borrar los
datos. Más detalle en `installer/README.md`.

## Compilar

```
cd src/LightSeeAI
dotnet build -c Release -p:NuGetAudit=false
```

El programa queda en
`src/LightSeeAI/bin/Release/net8.0-windows/win-x64/LightSeeAI.exe`.

## Probar

```
LightSeeAI.exe --catalogtest salida.txt
LightSeeAI.exe --foldertest  salida.txt
LightSeeAI.exe --developtest salida.txt
LightSeeAI.exe --cachetest   salida.txt
```

Cada prueba escribe su informe y sale con código 0 si todo pasa. GitHub las
corre en Windows con cada cambio.

## Documentos

- `CONCEPTO.md`: qué es, qué tomamos de cada app y plan por fases.
- `FASE0.md`: visor RAW.
- `FASE1.md`: catálogo, medidas y límites.
- `FASE2.md`: revelado mínimo, medidas y límites.
- `CONTRIBUTING.md`: cómo compilar, probar y mandar un cambio.
- `ROADMAP.md`: qué está hecho, qué viene y qué no entra.
- `SHORTCUTS.md`: atajos de teclado y accesibilidad.

## Licencia

GPL-3.0. Ver `LICENSE`.
