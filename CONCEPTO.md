# LightSeeAI — concepto y plan por fases

Programa de escritorio para Windows que reúne lo mejor de ACDSee, Lightroom,
Topaz Photo AI y Exposure X7: catálogo rápido, revelado RAW no destructivo,
mejora con IA local y looks de película. Es gratis y de código abierto
(GPL-3.0). La IA corre en el equipo: las fotos no salen del disco.

Estado: concepto. Fecha: diciembre 2026.

---

## 1. Resumen

Un solo programa para ordenar, revelar, mejorar y exportar fotos. Todo corre
en la máquina del usuario. Es gratis y su código es abierto. El catálogo es un
archivo SQLite normal, sin nube obligatoria.

Nombre: **LightSeeAI**. No usar marcas de las apps de referencia en el nombre
ni en la publicidad.

---

## 2. Qué tomamos de cada app

| App | Lo mejor | Lo que duele | Lo que hacemos |
|---|---|---|---|
| ACDSee | Abre carpetas al instante, vista de contactos, metadatos, teclado | Interfaz antigua, catálogo frágil | Indexado en segundo plano, miniaturas en caché, navegación con una mano |
| Lightroom | Revelado por módulos, historial, copias virtuales, no destructivo | Suscripción, nube, catálogo pesado | Mismo flujo, pero local y con el historial siempre visible |
| Topaz Photo AI | Quita ruido, enfoca, amplía, quita objetos con IA | Caro, otra app aparte, pasos manuales | Un solo panel de IA, aplicado antes de exportar o como capa |
| Exposure X7 | Looks de película, grano, viñeta, bordes | Poco ágil con catálogos grandes | Looks como capa separada, con vista previa en tiempo real |

Regla: si una función no hace la foto mejor ni más rápido de encontrar,
no entra en la v1.

---

## 3. Principios

1. **Gratis y abierto.** Sin suscripción, sin cuentas y sin servidor nuestro.
   El código se publica con licencia GPL-3.0.
2. **Todo local.** Las fotos no salen del disco, salvo que el usuario lo pida.
3. **Nada destructivo.** El original nunca se modifica. Los ajustes van en
   el catálogo y en un archivo `.xmp` al lado de la foto.
4. **Datos legibles.** El catálogo es SQLite. Un usuario avanzado puede
   abrirlo con cualquier herramienta y hacer copia de seguridad.
5. **Rápido o no vale.** Abrir la app con 100 000 fotos debe tardar segundos,
   no minutos. Se mide en cada fase.
6. **Sin IA que mienta.** La IA se aplica en local y el usuario ve antes y
   después con un clic.

---

## 4. Usuario y casos de uso

Usuario principal: fotógrafo aficionado avanzado o profesional pequeño.
Tiene entre 10 000 y 200 000 fotos en discos externos. Quiere dejar Lightroom
por la suscripción y Topaz por las dos apps.

Casos de uso de la v1:

- Importar una carpeta de una boda o de un viaje y ver todo en menos de un minuto.
- Marcar, descartar y filtrar por estrellas, color y palabra clave.
- Revelar un RAW: exposición, contraste, curvas, color, detalle, máscaras.
- Pasar una foto por IA: quitar ruido, enfocar y ampliar x2.
- Aplicar un look de película con grano.
- Exportar a JPEG o TIFF con tamaño, perfil de color y marca de agua.

---

## 5. Módulos

### 5.1 Catálogo

- Indexado en segundo plano de carpetas y discos. Muchos hilos, poca memoria.
- Lee EXIF, IPTC y XMP. Muestra datos de cámara, objetivo, ISO, fecha, lugar.
- Miniaturas en caché en disco (formato propio, 256 px y 1024 px).
- Búsqueda por texto, fecha, cámara, objetivo, ISO, estrella, color, palabra clave.
- Colecciones manuales y colecciones inteligentes (reglas guardadas).
- Detecta fotos movidas o borradas de disco sin perder los ajustes.

### 5.2 Revelado

Orden fijo de pasos, igual que un laboratorio:

1. Corrección de lente (perfil del objetivo, distorsión, viñeta óptica).
2. Balance de blancos y exposición.
3. Contraste, luces, sombras, blancos, negros.
4. Curva tonal y curvas por canal.
5. Color: saturación, vibración, mezclador por canal y HSL.
6. Detalle: nitidez, reducción de ruido, máscara de enfoque.
7. Máscaras: pincel, degradado lineal, degradado radial, máscara de sujeto (IA).
8. Capa de look (sección 5.4).

- Historial de pasos editable, con copia y pegado de ajustes entre fotos.
- Copias virtuales: muchos revelados para un mismo RAW.
- Vista antes y después con tecla mantenida.

### 5.3 IA local

Un solo panel con estas funciones:

- **Quitar ruido:** modelos de restauración de imagen (tipo NAFNet o SCUNet).
- **Enfocar:** recuperar detalle sin halos.
- **Ampliar:** x2 y x4 (tipo Real-ESRGAN, con variante de rostro opcional).
- **Quitar objetos:** pincel que borra y rellena (tipo LaMa).
- **Máscara de sujeto y de cielo:** para seleccionar sin pintar (tipo SAM).

Cada función tiene su propia casilla de activar y un control de cantidad.
Todas trabajan sobre una copia en memoria, nunca sobre el original.

El primer uso de cada modelo descarga el modelo. Después funciona sin internet.
Se avisa de la licencia de cada modelo en la pantalla de descarga.

### 5.4 Looks

- Presets de película con curva, mezcla de canales, saturación selectiva.
- Grano realista por tamaño de foto.
- Viñeta, desenfoque de bordes, halación suave.
- Capa separada con opacidad, para mezclar con el revelado base.
- Presets propios y carpeta de presets compartida.

### 5.5 Exportar

- Destinos: carpeta, subcarpetas por fecha o por colección.
- Formatos: JPEG, TIFF 8/16 bits, PNG, AVIF, DNG lineal.
- Tamaño, resolución, espacio de color (sRGB, Display P3, Adobe RGB), perfil incrustado.
- Marca de agua de texto o imagen.
- Cola de exportación con progreso y posibilidad de cancelar.

---

## 6. Arquitectura

### 6.1 Capas

```
UI (Tauri 2 + web: React o Svelte)
  |
  | IPC (comandos y eventos)
  v
Núcleo en Rust
  - catálogo (SQLite)
  - decodificación RAW (LibRaw)
  - pipeline de revelado (CPU + GPU)
  - IA (ONNX Runtime con DirectML o CUDA)
  - exportación
  |
  +--> Vista previa en GPU (wgpu) con gestión de color
  +--> Caché de miniaturas en disco
```

Motivo de Rust + Tauri: un solo instalador pequeño, buen rendimiento, y el
mismo núcleo sirve para Windows y más adelante para Linux o Mac. La UI web
permite iterar rápido en las pantallas.

Alternativa si el equipo es de C#: .NET 8 + WinUI 3 + ONNX Runtime + LibRaw.
Se pierde algo de rendimiento en la vista previa y se gana velocidad de
desarrollo en Windows. Decidir en la fase 0.

### 6.2 Pipeline de imagen

- Se trabaja siempre en coma flotante y en espacio de color lineal.
- Vista previa a resolución de pantalla; el export usa la resolución completa
  en varias pasadas por mosaicos (tiles) para no llenar la memoria.
- Caché de la etapa RAW decodificada en disco (formato DNG lineal o propio),
  para no volver a decodificar en cada ajuste.
- Gestión de color con Little CMS: perfil de pantalla, perfil de entrada y
  perfil de salida.

### 6.3 Esquema del catálogo (mínimo)

```
carpeta(id, ruta, disco, fecha_vista)
foto(id, carpeta_id, nombre, ruta, hash, tipo, ancho, alto,
     fecha_captura, camara, objetivo, iso, apertura, velocidad,
     estrella, color, estado)
ajuste(foto_id, copia, version, json, fecha)      -- revelado por copia
palabra_clave(id, nombre, padre_id)
foto_palabra(foto_id, palabra_id)
coleccion(id, nombre, tipo, reglas_json)
coleccion_foto(coleccion_id, foto_id)
capa(id, foto_id, copia, tipo, mascara_ruta, params_json)
```

Los ajustes también se escriben en un `.xmp` al lado de la foto si el usuario
activa esa opción. Así el trabajo sobrevive aunque se pierda el catálogo.

---

## 7. Plan por fases

Cada fase termina con algo que se puede abrir y usar. Las duraciones son para
una persona a tiempo completo, con experiencia en escritorio y en imagen.

### Fase 0 — Esqueleto (2 a 3 semanas)

Entregables:
- Proyecto Tauri con ventana, menú y pantalla vacía.
- Decide el lenguaje del núcleo (Rust o C#).
- Decodifica un RAW y pinta la foto en pantalla con zoom y arrastre.
- Perfil de color aplicado a la vista previa.

Criterio de salida: abrir un NEF/CR3/ARW y verlo correcto en un monitor
calibrado, sin invertir colores ni recortar el histograma.

### Fase 1 — Catálogo (5 a 6 semanas)

Entregables:
- Indexado de carpetas con progreso y cancelación.
- Caché de miniaturas; vista de contactos fluida.
- Metadatos, estrellas, colores, palabras clave.
- Filtros y búsqueda. Colecciones.

Criterio de salida: 50 000 fotos indexadas y la vista de contactos se mueve
sin tirones. Arranque en menos de 3 segundos con catálogo caliente.

Estado: catálogo en SQLite hecho (la lista sobrevive al cierre), con estrellas,
colores, palabras clave, filtros y búsqueda por texto. La ventana carga solo las
filas visibles. Medido en Release con 50 000 fotos: lista en 0,73 s y 13 ms por
fila de desplazamiento. Faltan las colecciones. Ver `FASE1.md`.

### Fase 2 — Revelado RAW (7 a 9 semanas)

Estado: primer tramo hecho (exposición, balance de blancos, curva, saturación,
vista previa y exportar JPEG, con los ajustes en `.xmp`). Faltan historial,
copias virtuales, exportación en lote y el resto del pipeline. Ver `FASE2.md`.

Entregables:
- Pipeline completo de la sección 5.2 (sin máscara de sujeto).
- Historial, copias virtuales, copiar y pegar ajustes.
- Exportación JPEG y TIFF con perfil de color.
- Guardado en `.xmp`.

Criterio de salida: revelar una foto de principio a fin y exportarla con
resultado comparable a Lightroom en color y detalle.

### Fase 3 — IA local (5 a 6 semanas)

Entregables:
- ONNX Runtime con DirectML. Detecta GPU y cae a CPU si no hay.
- Quitar ruido, enfocar y ampliar x2.
- Descarga de modelos y pantalla de licencias.
- Comparación antes y después, y cola de procesado por lotes.

Criterio de salida: una foto a ISO 12800 queda limpia y se procesa en menos
de 15 segundos en una GPU de gama media.

### Fase 4 — Looks y exportación completa (3 a 4 semanas)

Entregables:
- Capa de look con presets, grano, viñeta y bordes.
- Máscaras de pincel y degradados.
- Cola de exportación con marca de agua y reglas de carpeta.

Criterio de salida: aplicar un preset, ajustar su opacidad y exportar un lote
de 100 fotos sin errores.

### Fase 5 — Rendimiento y estabilidad (4 semanas)

Entregables:
- Exportación por mosaicos para fotos de 60 MP o más.
- Caché de RAW en disco y limpieza automática.
- Copia de seguridad y reparación del catálogo.
- Avisos de disco desconectado, archivos movidos y fotos corruptas.

Criterio de salida: 200 000 fotos en el catálogo, sin fugas de memoria en
una sesión de 4 horas.

### Fase 6 — Beta y entrega (3 semanas)

Entregables:
- Instalador MSI firmado, con actualización automática opcional.
- Guía rápida y atajos de teclado.
- Beta cerrada con 20 a 50 fotógrafos. Recogida de fallos.
- Publicación del código y del instalador, con la licencia GPL-3.0.

Criterio de salida: la beta completa un trabajo real sin perder un solo ajuste.

Total: entre 7 y 9 meses. El punto de riesgo está en la fase 2, no en la IA.

---

## 8. Riesgos

| Riesgo | Impacto | Cómo lo bajamos |
|---|---|---|
| Demasiados formatos RAW | Alto | Empezar con los 8 más usados (Canon, Nikon, Sony, Fuji, Panasonic, Olympus, Leica, DNG). LibRaw cubre casi todo. |
| Color mal calibrado | Alto | Little CMS desde la fase 0. Probar con fotos de referencia y monitor calibrado. |
| IA lenta o pide GPU | Medio | Modelos pequeños por defecto, opción de calidad alta. Cola por lotes. |
| Licencias de modelos y de LibRaw | Alto | Revisar que cada licencia sea compatible con GPL-3.0. LibRaw se enlaza de forma dinámica (LGPL). Los modelos de IA se descargan aparte, con su licencia a la vista. |
| Catálogo corrupto | Alto | SQLite en modo WAL, copia antes de migrar, registro de escritura y herramienta de reparación. Los `.xmp` son la red de seguridad. |
| Alcance que crece | Alto | Lista cerrada de la v1. Lo demás va a la lista de la v2. |
| Competir con Lightroom en marketing | Medio | Nicho: fotógrafos que quieren algo gratis, local y sin nube. Boca a boca en foros y en repositorios de código abierto. |

---

## 9. Fuera de alcance en la v1

- Nube, sincronización entre equipos y galerías web.
- Edición por capas con composición libre (solo capa de look y máscaras).
- Vídeo, HDR por fusión, panorámicas, apilado de enfoque.
- Móvil, Mac y Linux (el núcleo se prepara, pero no se entrega).
- Impresión con gestión de color.
- Plugins de terceros.

---

## 10. Licencia del producto

- Gratis, sin prueba, sin clave y sin cuenta.
- Código abierto con licencia GPL-3.0 (`LICENSE`).
- Sin conexión obligatoria y sin telemetría.
- Los modelos de IA se descargan aparte y traen su propia licencia. La app la
  muestra antes de descargarlos.

---

## 11. Decisiones abiertas

1. ~~Núcleo en Rust o en C#.~~ Decidido en la fase 0: C#. La prueba de la vista
   previa está en `FASE0.md`.
2. ¿La IA se empaqueta con la app o se descarga aparte? Pesa el instalador.
3. ¿Se ofrece un modo "solo revelado" sin catálogo, para abrir una foto suelta?
4. ¿Se aceptan RAW de móvil (DNG de iPhone y Android) en la v1?

---

## 12. Primer paso concreto

Fase 0, tarea 1: una ventana que abre un CR3 y lo pinta con color correcto,
con zoom y arrastre. Si eso sale bien y rápido, el resto del plan se sostiene.
