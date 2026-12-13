# Fase 2 — Revelado (primer tramo)

Estado: hecho el revelado mínimo, con vista previa y exportación. Fecha:
diciembre 2026.

## Qué hace

- Panel de revelado en la vista de foto: exposición, temperatura, matiz,
  saturación y curva tonal.
- La curva se edita con el ratón: arrastrar un punto, clic para agregar, clic
  derecho para quitar.
- Vista previa en pantalla, a 1600 px de lado (medido: 9 ms por ajuste).
- Exportar JPEG a tamaño completo, en sRGB, sin tocar el original.
- Los ajustes se guardan en el `.xmp` de la foto, junto a las marcas.

## Cómo funciona

1. **Temperatura y exposición en luz lineal.** Se pasa de sRGB a lineal con una
   tabla, se multiplica por la ganancia de cada canal y se vuelve a sRGB.
   Temperatura más alta calienta la foto; el matiz compensa el verde.
2. **Curva y saturación en sRGB.** La curva interpola en línea recta entre sus
   puntos, por canal. La saturación mezcla cada canal con la luminancia.
3. **Vista previa.** Se guarda una copia reducida de la foto y se aplica la
   tubería en paralelo por filas. El original no se toca.
4. **Exportación.** Se vuelve a leer el RAW en sRGB, se aplica la misma tubería a
   tamaño completo y se escribe el JPEG primero en un temporal.

## Archivo `.xmp`

En el mismo archivo de las marcas, con nombres estándar de cámara RAW:

| Ajuste | Nombre |
|---|---|
| Exposición | `crs:Exposure2012` |
| Temperatura | `crs:Temperature` |
| Matiz | `crs:Tint` |
| Saturación | `crs:Saturation` |
| Curva | `crs:ToneCurvePV2012` (lista de `x, y`) |

Guardar marcas no borra los ajustes, y guardar ajustes no borra las marcas.

## Medidas

| Prueba | Resultado |
|---|---|
| Vista previa de 1600×1067 | 9 ms por ajuste |
| Exportar dos veces un CR2 de prueba | 2,5 s en total |
| JPEG exportado con +1 EV | media 171 → 220 |

## Comandos

```
LightSeeAI.exe --developtest [salida.txt]   (XMP, tubería, exportación y ventana)
LightSeeAI.exe --render <raw> <salida.png>  (ventana con el panel de revelado)
```

## Límites

- **La vista previa es de 1600 px.** El 100 % se ve suave; el archivo exportado
  sí usa todos los píxeles.
- **La vista previa se revela después de convertir al perfil del monitor.** En
  un monitor sRGB coincide con el archivo; en uno de gama amplia puede diferir
  un poco en el color.
- **El JPEG sale con 8 bits y sin EXIF.** No se copian cámara, fecha ni objetivo.
- **No hay historial, copias virtuales ni copiar y pegar ajustes.**
- **No hay quitar ruido, enfocar, corregir lente ni recortar.**
- **Se exporta de a una foto.** No hay lote ni reglas de carpeta.
- **La curva interpola en línea recta** entre puntos, no con curvas suaves.
- **La temperatura es un desplazamiento**, no lee el balance de blancos de la
  cámara. Dos fotos con luces distintas necesitan valores distintos.
