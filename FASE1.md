# Fase 1 — catálogo, estrellas, colores y palabras clave

Leer una carpeta, indexarla en segundo plano, guardar la lista en SQLite y
marcar cada foto con estrellas, un color y palabras clave, con filtros.

## Qué hace

- **Abrir carpeta…** elige una carpeta y la indexa. También se puede arrastrar
  una carpeta a la ventana, o pasar la ruta como argumento.
- **Vista de contactos** con tarjetas de 168 px: miniatura, nombre, fecha y
  tamaño. Seis por fila a 1240 px de ancho; el número sale del ancho de la
  ventana.
- **Indexado en segundo plano** con 2 a 4 hilos. La cuadrícula aparece al
  instante con marcadores «…» y cada miniatura se llena cuando está lista.
  Hay barra de progreso y botón **Cancelar**.
- **Metadatos** de cámara, objetivo, velocidad, apertura, ISO, distancia focal,
  fecha y tamaño en píxeles, en la barra de estado.
- **Navegación**: clic para seleccionar, doble clic o `Enter` para abrir la foto
  en el visor, flechas y `Inicio`/`Fin` para moverse, `Esc` para volver a la
  cuadrícula.
- **Catálogo en SQLite.** La lista sobrevive al cierre. Al abrir la app se
  reabre la última carpeta con sus marcas; no hay que volver a indexar lo que no
  cambió.
- **Estrellas.** Clic en una de las cinco estrellas de la ficha, o teclas `1` a
  `5` con una foto seleccionada. `0` las borra. Clic en la misma estrella también
  las borra.
- **Colores.** Clic en la franja de color de la ficha: pasa por rojo, amarillo,
  verde, azul, violeta y ninguno.
- **Palabras clave.** El campo «Palabras clave» guarda las de la foto
  seleccionada, separadas por comas. `Enter` guarda.
- **Filtros.** Tres combos en la barra: estrellas («Todas», «1 o más»… «5»),
  color y palabra clave. Se combinan entre sí. «Quitar filtros» los limpia. Al
  filtrar, la barra de estado muestra «N de M fotos».
- **Solo se lee lo visible.** La ventana guarda las rutas de la carpeta, no una
  ficha por foto. Cada fila arma sus fichas al entrar en pantalla y las suelta
  al salir. Con 50 000 fotos la memoria no depende del total.
- **Búsqueda mientras se escribe.** El campo «Buscar» filtra por nombre de
  archivo y por palabra clave, sin distinguir mayúsculas. Espera 200 ms desde la
  última tecla. Se combina con los otros filtros, y «Quitar filtros» también
  borra el texto.
- La vista de foto de la fase 0 sigue igual (zoom, arrastre, `F`, `1`, `+`, `-`).

## Cómo funciona

1. **Metadatos sin paquetes extra.** `Catalog/MetadataReader.cs` recorre las IFD
   del bloque EXIF, para RAW con estructura TIFF (CR2, NEF, ARW, DNG, PEF…) y
   para JPEG. Antes los EXIF de un RAW no llegaban; ahora sí.
   Cuando falta la etiqueta estándar del objetivo (`0xA434`), que es lo normal
   en Canon de esa época, se lee la nota del fabricante (etiqueta `0x0095`).
2. **Miniatura barata.** `Catalog/EmbeddedPreview.cs` busca el JPEG más grande
   incrustado en el RAW: es la vista previa que ya generó la cámara. Se decodifica
   a 320 px y se aplica la orientación EXIF.
   Solo si no hay vista previa se revela el RAW completo (1,1 s).
3. **Caché en disco.** `Catalog/ThumbnailCache.cs` guarda el JPEG de 320 px en
   `%LOCALAPPDATA%\LightSeeAI\thumbs`. La clave incluye ruta, tamaño y fecha de
   modificación, así que una foto editada genera una miniatura nueva.
4. **Cuadrícula fluida y liviana.** La lista virtualiza por filas, no por fotos:
   solo se dibujan las filas visibles, con 6 imágenes cada una. Además, las
   miniaturas se leen de la caché de disco **solo para las filas visibles**
   (con una fila de margen) y se sueltan al salir de pantalla. La memoria
   depende del tamaño de la ventana, no de la cantidad de fotos.

### Selección múltiple y deshacer

- Clic: una foto. Ctrl+clic: suma o quita. Mayúsculas+clic: tramo. Ctrl+A: todas
  las visibles. Escape: vuelve a una.
- Con varias fotos, las teclas 1 a 5 y 0 marcan todas; los botones de color de la
  barra de estado pintan todas; la caja de palabras **suma** las palabras a cada
  foto. Con una sola foto, la caja **reemplaza**, como antes.
- La selección guarda rutas, no fichas. Así se pueden marcar 50 000 fotos sin
  llenar la memoria.
- Ctrl+Z deshace el último cambio de marcas, también en lote. Se guardan los
  últimos 20 cambios. Deshacer no toca el indexado.
- Hasta 200 fotos se escriben en el acto; más, en un hilo de trabajo, y la
  ventana sigue respondiendo.

## Catálogo en SQLite

Archivo: `%LOCALAPPDATA%\LightSeeAI\catalog.db`. Un archivo normal, sin servidor
(`Microsoft.Data.Sqlite`, modo WAL).

Tablas:

- `photo`: una fila por foto, con ruta única, carpeta, nombre, tamaño y fecha de
  modificación, metadatos de cámara y objetivo, y las marcas (`rating`, `color`).
  Un solo índice, por carpeta y nombre sin distinguir mayúsculas: sirve el filtro
  y el orden de la cuadrícula.
- `keyword` y `photo_keyword`: palabras clave sin repetir (sin distinguir
  mayúsculas) y su relación con cada foto, con borrado en cascada.
- `meta`: pares clave/valor; guarda la última carpeta abierta.

Cómo se usa:

1. Al abrir una carpeta se leen sus filas guardadas y las fichas aparecen al
   instante con estrellas, color y palabras. Después se indexa solo lo que falta:
   foto desconocida, tamaño o fecha distintos, o miniatura ausente.
2. Al terminar de indexar se escribe en tandas de 256 filas dentro de una
   transacción, no fila por fila.
3. Al abrir una carpeta se borran las filas de fotos que ya no existen
   (`PruneMissing`), y las palabras clave que quedan sin uso.
4. Los filtros se resuelven en SQL. Sin filtros se usa la lista completa, para
   que las fotos todavía sin indexar también se vean. Las estrellas y el color
   se guardan en una sola escritura.
5. Una marca sobre una foto todavía sin indexar crea su fila en el momento. La
   marca no se pierde si el usuario es más rápido que el indexado.
6. La búsqueda de texto usa `LIKE '%texto%'` sobre el nombre y sobre las
   palabras clave. Los signos `%` y `_` se toman como texto, no como comodines.

### Archivo `.xmp` al lado de la foto

Cada vez que se marca una foto, las estrellas, el color y las palabras clave se
copian a `<nombre de la foto>.xmp`, en la misma carpeta. Si el archivo no se
puede escribir, la marca queda solo en el catálogo; la app no se detiene.

Al abrir una carpeta se leen esos archivos, y lo que dice el archivo se copia al
catálogo si difiere. Así el trabajo no se pierde si falla la base: basta con
volver a abrir la carpeta. El formato es el normal de Adobe (`xmp:Rating`,
`xmp:Label`, `dc:subject`), para que otro programa pueda leerlo.

### Copia de seguridad y salud del catálogo

- Al abrir la app se revisa el catálogo (`PRAGMA quick_check`) y se guarda una
  copia si la última tiene más de un día. Se conservan las 10 más nuevas.
- Las copias van a `%LOCALAPPDATA%\LightSeeAI\backups\catalog-<fecha>.db`. Se
  hacen con `VACUUM INTO`, así que incluyen lo que todavía está en el diario.
- Los botones «Copia» y «Revisar» de la barra lo hacen a pedido. «Revisar» corre
  `integrity_check` completo.
- Si una foto que estaba en el catálogo ya no está en la carpeta, se quita del
  catálogo y aparece un aviso arriba de la cuadrícula. El tooltip lista hasta
  30 nombres.
- Restaurar una copia todavía es a mano: cerrar la app y copiar el archivo sobre
  `catalog.db`.

Comandos:

```
LightSeeAI.exe --catalogtest [salida.txt]                  (prueba con 6 JPEG y el CR2, sin tocar el catálogo real)
LightSeeAI.exe --scaletest 50000 [salida.txt]              (50 000 fotos vacías en una carpeta temporal)
LightSeeAI.exe --startuptest <carpeta> [base.db | -] [salida.txt]   (arranque y desplazamiento)
LightSeeAI.exe --foldertest [salida.txt]                   (abre dos carpetas por el camino de «Abrir carpeta…»)
```

Resultados medidos:

| Prueba | Resultado |
|---|---|
| 6 fotos escritas en tandas | 6 filas |
| Cerrar y abrir la base | estrellas, color, palabras, metadatos y carpeta siguen |
| RAW de prueba releído | `3888×2592` · `Canon EOS 40D` |
| Dos carpetas seguidas (300 y 120 fotos) | la lista queda con 120, no con 420 |
| Abrir una y enseguida otra | la lista queda con la última, no con las dos |
| Lectura lenta que llega después | se descarta: no se suma |
| Copia del catálogo | archivo nuevo que se abre con las mismas fotos |
| Revisión de integridad | `ok` |
| Foto borrada al abrir la carpeta | aviso visible y una foto menos |
| Marcar en la ventana | se escribe `IMG_0.jpg.xmp` al lado de la foto |
| Abrir la carpeta con otra base vacía | vuelven estrellas, color y palabras desde el `.xmp` |
| Cambiar el `.xmp` por fuera | al abrir la carpeta gana el archivo |
| Dos fotos: 3 estrellas, azul, «mar, sol» | las dos quedan igual |
| Ctrl+Z tres veces | vuelven las palabras, el color y las estrellas de antes |
| Filtro «4 o más» / «3 o más» | 1 / 2 fotos |
| Filtro color rojo / verde / violeta | 1 / 1 / 0 fotos |
| Filtro palabra «playa» | 2 fotos |
| Palabra «playa» + 5 estrellas | 1 foto |
| Palabras repetidas (`playa`, `PLaya`) | una sola |
| Borrar una foto del disco y revisar | 1 fila borrada, quedan 5; sigue fuera al reabrir |
| Ventana: marcar 4 estrellas y color, cerrar, abrir otra | las dos marcas vuelven |
| Ventana: filtro de 4 estrellas, después quitarlo | 1 foto, después 5 |
| Marcar una foto antes de indexarla | se crea la fila y la marca queda |
| Abrir otra carpeta | la lista se reemplaza (1 foto), no se suma |
| Buscar por nombre / palabra parcial | 1 / 2 fotos |
| Buscar «PLAYA» / comodín «%» / texto vacío | 2 / 0 / 6 fotos |
| Buscar con palabra clave y con 5 estrellas | 1 / 1 fotos |
| Ventana: buscar «img_0», «IMG», «zzz», vacío | 1, 5, 0 y 5 fotos |
| Sello de tamaño y fecha por foto | presente, 5664 bytes |

## Carga por filas: 50 000 fotos

Antes la ventana tenía una ficha por foto, con sus metadatos en texto. Con
50 000 fotos eran unos 200 MB y una lista que se recorría entera al filtrar.

Ahora:

1. Al abrir la carpeta se guarda **solo la lista de rutas** (texto). Los filtros
   devuelven solo rutas (`SearchPaths`), sin metadatos.
2. La cuadrícula virtualiza por filas. Cada fila sabe su posición, no sus fotos.
3. Cuando una fila entra en pantalla, arma sus fichas con **una consulta al
   catálogo por esas rutas** (`LoadPhotos`) y carga sus miniaturas.
4. Cuando sale, suelta la miniatura y los metadatos. Solo viven las filas
   visibles (con una de margen) y la foto seleccionada.

Medición con `--scaletest 50000` (50 000 archivos vacíos, ventana fuera de
pantalla, compilación Debug):

| Momento | Resultado |
|---|---|
| ventana vacía | 72 MB |
| 50 000 fotos abiertas | 109 MB |
| pico al recorrer 20 saltos | 117 MB |
| memoria que sube al recorrer | 8 MB |
| fichas vivas | 30 al inicio, 37 en el pico (límite 60) |
| salto de fila | 58 ms (Debug) |
| abrir (incluye indexar los 50 000 archivos) | 11 s |
| filas y columnas | 8334 filas de 6 |

Los archivos de esta prueba están vacíos: mide la lista, las filas y la
memoria, no el decodificado de fotos reales. Con la carpeta de 300 JPEG el
recorrido fue de 20 ms por salto, 30 miniaturas al inicio y 37 en el pico.

## Arranque y desplazamiento en Release: 50 000 fotos

Carpeta de 50 000 JPEG de 1148 bytes (320×240), catálogo caliente: todas las
filas guardadas y todas las miniaturas en caché. Tres vueltas con
`--startuptest`, compilación Release, ventana fuera de pantalla.

| Momento | Valor |
|---|---|
| ventana creada | 441 ms desde que nace el proceso |
| cuadrícula con 30 miniaturas | 720 a 740 ms |
| revisión del catálogo terminada | 3,5 s |
| memoria | 128 MB |
| una fila más (rueda) | 13 ms de media; 21 a 33 ms el peor |
| salto grande, 30 saltos | 86 ms de media; 130 a 134 ms el peor |

Criterio de salida: con catálogo caliente, la lista se ve en 0,73 s (límite
3 s). La rueda cuesta 13 ms por fila, menos que un cuadro a 60 Hz (16 ms).

La revisión del catálogo pregunta por 50 000 miniaturas en disco. Corre en
segundo plano y termina a los 3,5 s. No frena la ventana: el desplazamiento se
midió con la ventana abierta y el trabajo pesado está fuera del hilo de la
interfaz.

Primera apertura de la carpeta, sin catálogo: 35 s, casi todo indexar los
50 000 archivos. Después no se repite.

### Lo que se corrigió al medir

1. **La revisión de 50 000 fotos corría en el hilo de la ventana.** Por eso el
   arranque tardaba 6,2 s y el desplazamiento competía con ella. Ahora va en
   segundo plano: el arranque bajó a 0,73 s.
2. **Se preguntaba al disco por cada archivo, dos veces.** Una por tamaño y
   fecha, otra para borrar los que faltan. Ahora se usa el listado de la
   carpeta, que ya trae esos datos, y el borrado compara contra esa lista.
3. **La misma carpeta con `/` o con `\` guardaba rutas distintas** y forzaba a
   reindexar las 50 000 fotos. Ahora la ruta se normaliza al listar.

## Cómo se verificó

Se indexó una carpeta de prueba con 12 copias del CR2 de la fase 0 más un JPEG
y un JPEG vertical, y otra con 300 JPEG.

| Prueba | Resultado |
|---|---|
| Metadatos del CR2 | `Canon EOS 40D · 1.3 s · f/8 · ISO 100 · 38 mm · 2017-12-18 20:05 · 3888×2592` |
| Miniaturas | 14 de 14 correctas, 0 fallos |
| Indexado en frío, 14 fotos | 207 ms (15,9 ms por foto) |
| Indexado en caliente, 14 fotos | 64 ms, 13 desde caché |
| Indexado en frío, 300 fotos | 325 ms |
| Indexado en caliente, 300 fotos | 116 ms, 300 desde caché |
| Foto vertical (orientación 6) | miniatura 213×320, derecha |
| Ventana con 300 fotos | arrancó y siguió abierta; 215 MB de memoria |

Comparación: revelar el RAW completo cuesta 1064 ms; la vista previa incrustada,
15 ms. Por eso la cuadrícula se llena rápido.

Para comparar el JPEG de referencia: la foto mide 3908×2602 según LibRaw y
3888×2592 según su EXIF. Es la diferencia normal entre el área activa y el
tamaño declarado por la cámara.

## Memoria de la vista de contactos

Se midió con `--gallerytest`, que indexa una carpeta, recorre sus filas y lee la
memoria del proceso después de cada salto. Carpeta de prueba: 3000 JPEG de
1200×800 (500 filas, 6 columnas).

| Momento | Memoria |
|---|---|
| ventana vacía | 69 MB |
| 3000 fotos indexadas, sin miniaturas cargadas | 81 MB |
| recorriendo toda la lista (pico) | 111 MB |
| las 3000 miniaturas a la vez, a propósito | 904 MB |
| después de soltarlas | 131 MB |

Miniaturas cargadas: 30 al abrir, 36 en el pico al recorrer, 3000 solo cuando
la prueba las fuerza todas. Cada miniatura de 320 px ocupa unos 271 KB en
memoria. Por eso tener 3000 serían 0,8 GB y 50 000 serían 13 GB: inviable.

Con carga por filas, una ventana de 1240×820 en un monitor normal usa unas 36
miniaturas (unos 10 MB) más los metadatos. Los metadatos pesan unos 4 KB por
foto: 12 MB por 3000, o unos 200 MB por 50 000. Esa cifra de 50 000 es una
cuenta, no una medición: se probó con 3000.

Un salto de 100 filas cuesta unos 58 ms (Debug), que incluye dibujar las filas
nuevas y leer de la caché las miniaturas de esa zona. La app abierta con las
3000 fotos usó 136 MB.

## Caché: limpieza y tope

La caché guarda una miniatura por foto. Antes nada la limpiaba: las miniaturas de
fotos borradas o editadas quedaban para siempre.

- **Índice.** Un archivo de texto (`index.tsv`) guarda, por cada miniatura, de qué
  foto salió, su tamaño y su fecha. Con eso se sabe si la foto cambió.
- **Limpieza al abrir la app**, en segundo plano. Borra:
  - miniaturas de fotos que ya no existen;
  - miniaturas de fotos que cambiaron (mismo nombre, otro tamaño o fecha);
  - archivos sueltos que no están en el índice, si tienen más de un minuto
    (para no tocar una miniatura que se está escribiendo).
- **Tope de 2 GB.** Si el total lo pasa, borra las miniaturas más viejas hasta
  quedar al 80 % del tope. También se revisa al terminar de importar una carpeta,
  como mucho una vez cada 30 minutos.

Comandos:

```
LightSeeAI.exe --cachetest [salida.txt]      (prueba con carpetas temporales)
LightSeeAI.exe --cacheclean [salida.txt]     (limpia la caché real)
```

Resultados medidos:

| Prueba | Resultado |
|---|---|
| 12 miniaturas, borrar 2 fotos | borra 2, quedan 10; la miniatura válida se conserva |
| editar 2 fotos | borra las 2 miniaturas viejas |
| segunda pasada seguida | 0 borradas |
| tope a la mitad (103 KB → 52 KB) | borra 7, quedan 3 con 34 KB |
| tercera pasada | 0 borradas (índice consistente) |
| caché real con 3323 archivos sin índice | borra 3323 una sola vez |
| después de indexar 4 fotos y borrar una | borra 1, conserva 3 |

La primera vez que corre esta versión se borra toda la caché vieja, porque sus
archivos no tienen registro y no se puede saber de qué foto salieron. Se vuelve
a llenar sola al abrir las carpetas.

## Barra de estado

Muestra estos datos leídos del RAW, tanto en la vista de contactos (foto
seleccionada) como en la vista de una foto:

- cámara (marca y modelo),
- objetivo,
- velocidad de obturación,
- apertura, ISO, distancia focal y fecha,
- tamaño en píxeles y peso del archivo.

Verificado con el CR2 de prueba, que no trae la etiqueta estándar del objetivo:

```
Canon EOS 40D   EF-S17-85mm f/4-5.6 IS USM   1.3 s   f/8   ISO 100
38 mm   2017-12-18 20:05   2602×3908   10.4 MB
```

`--viewtest` comprueba que la barra contiene cámara, objetivo, velocidad e ISO,
y que ninguno de los cuatro sale como «—» en ese archivo.

Comandos de prueba sin ventana:

```
LightSeeAI.exe --index <carpeta> <salida.txt>
LightSeeAI.exe --render-folder <carpeta> <salida.png>
LightSeeAI.exe --viewtest <raw> <salida.txt> [salida.png] [raw de referencia]
```

`--index` escribe el recuento, los tiempos, los aciertos de caché y una línea
por foto con todos los metadatos. `--render-folder` dibuja la vista de contactos
a PNG sin mostrar la ventana. `--viewtest` prueba el visor (ver abajo).

## Visor: zoom, arrastre y orientación

Se agregó `--viewtest`, que abre la ventana fuera de pantalla, carga un RAW
y comprueba el visor con números. Para tener un RAW vertical se cambió la
etiqueta de orientación de la foto de prueba a 6, sin tocar los píxeles.

| Prueba | Resultado |
|---|---|
| Orientación EXIF 6 | imagen 2602×3908 (vertical), antes salía 3908×2602 |
| Ajuste | escala 0,178; entra completa; centrada al píxel |
| Zoom x1,7 con el cursor sobre un punto | el punto de la imagen no se mueve (error 0,000 px) |
| Arrastre 137×91 px | los desplazamientos cambian exactamente eso |
| Límite | en el borde, seguir arrastrando no deja hueco |
| 100 % | escala 1,000 (un píxel de imagen por píxel físico) |
| Píxel bajo el cursor | el color de la imagen y el de pantalla coinciden exacto |
| Contenido tras arrastrar | se mueve (−137, +91) con error 0,0 de 255 |
| Giro | igual a rotar 90° la misma foto: diferencia media 0,000 |
| Miniatura | 212×320, derecha |
| Foto horizontal (control) | 3908×2602, todo pasa |

**Fallo corregido:** la orientación EXIF no se aplicaba. Se creía que el
decodificador giraba la foto; no lo hace. Un RAW vertical se veía de costado y
su miniatura quedaba bien, así que la cuadrícula y la vista grande no coincidían.
Ahora se lee la orientación y se gira la imagen al abrirla.

También se conectó el lector de metadatos con el visor: la barra de estado ya
muestra cámara, velocidad, apertura, ISO y fecha (antes salían guiones).

## Revisión: qué cambiaría

Lista corta, en orden de impacto:

1. **Paginado de la lista de rutas.** Las fichas ya no viven todas en memoria.
   Falta que la lista de rutas venga por páginas de SQLite, para 200 000 fotos
   o más.
2. **Cambiar las filas de 6 por un panel que acomode fichas.** Al cambiar el
   ancho de la ventana se reagrupan todas las filas y se pierde la posición. Un
   panel virtual propio acomoda al ancho actual y no reagrupa nada.
3. **No leer el RAW entero para buscar la vista previa.** `EmbeddedPreview` lee el
   archivo completo (10 a 100 MB) y hay hasta 4 en paralelo. Conviene limitarse a
   los primeros MB o recorrer el archivo por bloques: es el mayor pico de memoria
   durante la importación.
4. **Guardar la fecha como fecha, no como texto.** Hoy `Taken` es
   «2017-12-18 20:05». Con `DateTime` se puede ordenar y filtrar, y el formato
   queda en la interfaz.
5. **Separar las notas de fabricante.** El objetivo se lee solo de Canon.
   Conviene un archivo por marca y probarlo con Nikon, Sony y Fuji.
6. **Limpieza de caché más barata.** Pregunta el estado de cada foto al abrir la
   app. Con 50 000 son varios segundos de disco; basta con hacerlo una vez al día.
7. **Clave de caché por ruta, tamaño y fecha.** Si otra herramienta edita una foto
   sin cambiar el tamaño ni la fecha, la miniatura queda vieja.
8. **Mover las pruebas a un proyecto aparte.** `--viewtest`, `--gallerytest`,
   `--cachetest` e `--index` viven hoy dentro del ejecutable de la app.
9. **`ThumbnailCache.PathFor` devuelve otra clave si el archivo ya no existe**
   (usa solo la ruta). Nada depende de eso hoy, pero es una trampa: debería
   devolver null o lanzar un error.

## Límites conocidos

- **La búsqueda mira solo el nombre y las palabras clave.** No busca en cámara,
  objetivo, fecha ni otros metadatos.
- **La búsqueda distingue acentos.** «playa» no encuentra «playá».
- **Las marcas se copian al `.xmp`, pero no dentro del archivo.** Un programa
  que lea solo el EXIF de la foto no las ve.
- **La lista de rutas vive en memoria.** Con 50 000 fotos son unos 50 000
  textos (medido: 8 MB al recorrer; 109 MB de ventana con 50 000). Con 200 000
  conviene pedir las rutas por páginas a SQLite.
- **Cada fila consulta el catálogo al entrar en pantalla.** Son 8 334 consultas
  si se recorre todo. Medido en Release: 86 ms por salto grande y 13 ms por
  fila con la rueda.
- **El arranque se midió con 50 000 copias de un JPEG chico.** La cantidad de
  fotos es real; el peso de los archivos no.
- **La revisión del catálogo tarda 2,9 s** con 50 000 fotos. Va en segundo plano
  y no frena la ventana, pero usa el disco mientras tanto.
- **La primera apertura de una carpeta grande indexa todo:** 35 s con 50 000
  archivos chicos. No se midió con RAW.
- **Deshacer no es infinito.** Guarda los últimos 20 cambios, y solo de marcas:
  no deshace filtros, búsquedas ni el indexado.
- **Solo una carpeta, sin subcarpetas.** No hay árbol de carpetas ni discos.
- **El objetivo se lee de las notas de Canon.** Es la única marca que se pudo
  probar. En Nikon, Sony o Fuji se usa la etiqueta EXIF estándar (`0xA434`); si
  el archivo no la escribe, el objetivo queda en «—». Falta probar con un
  archivo de cada marca.
- **La limpieza corre al abrir la app y después de importar,** no mientras se
  usa. Si una importación pasa el tope, el recorte ocurre al terminar esa
  importación (o al abrir la app la próxima vez).
- **El tope es fijo en 2 GB.** No hay opción en la interfaz para cambiarlo.
- **Miniaturas de 320 px.** No hay segundo tamaño de 1024 px para la vista
  grande; la vista de foto sigue revelando el RAW.
- **Todavía se guardan los metadatos de todas las fotos en memoria.** Con 50 000
  se estiman unos 200 MB. El catálogo en SQLite de la próxima parte lo resuelve.
- **La medición es con 3000 fotos, no con 50 000.** Falta correr la prueba con
  una carpeta grande de verdad, y con una compilación Release.
- **No se probó a mano** el desplazamiento con la rueda, la selección con el
  ratón ni el cambio de ancho de la ventana. La cuadrícula y la barra de estado
  se revisaron con `--render-folder`.
- **El zoom y el arrastre se probaron sin ratón.** `--viewtest` llama a las
  mismas funciones que usa el ratón, pero no simula el dispositivo: falta la
  prueba con rueda, clic y doble clic reales.
- **El visor se probó con escala de pantalla 100 %.** Con pantalla al 150 % o
  200 % la cuenta del 100 % usa el DPI, pero no se midió en esa configuración.
