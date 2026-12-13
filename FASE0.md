# Fase 0 — resultado

Una ventana de Windows que abre un RAW, lo muestra con color administrado y
permite zoom y arrastre.

## Decisión: C#

Núcleo en **C#** con WPF sobre .NET 8. Decodificación con **Magick.NET**
(que trae LibRaw compilado) y conversión de color con el perfil ICC del
monitor.

### Por qué

1. **Llega antes a una vista previa buena.** Rust necesita rustup, MSVC y
   CMake para compilar LibRaw. Esta máquina no tiene ninguno. C# solo necesitó
   el SDK de .NET, que se instaló en 2 minutos y sin permisos de administrador.
2. **No hay que compilar código nativo.** Magick.NET trae LibRaw, Little CMS y
   los decodificadores ya compilados para Windows. En Rust habría que compilar
   y empaquetar esas mismas piezas.
3. **Tiene todo lo que pide la fase.** WPF da la ventana y el zoom, y la API de
   color de Windows da el perfil del monitor sin librerías extra.

Lo que se midió: desde cero hasta una foto visible con color correcto, en una
sesión de trabajo.

Cuando Rust conviene: si más adelante importa el rendimiento del pipeline, el
catálogo con 200 000 fotos o Mac y Linux. El núcleo actual está aislado en
`Imaging/`, así que se puede sustituir sin tocar la interfaz.

## Qué hace

- Abre CR2, CR3, NEF, ARW, DNG, RAF, RW2, ORF y otros, con botón o arrastrando.
- Decodifica con LibRaw y muestra la foto ajustada a la ventana.
- Zoom con la rueda, anclado al cursor. Arrastre con el botón izquierdo.
- Atajos: `F` ajustar, `1` tamaño real (un píxel de imagen por píxel de
  pantalla), `+` y `-` zoom, `Ctrl+O` abrir.
- Color administrado: convierte de sRGB al perfil ICC del monitor. Se puede
  apagar con un botón para comparar.
- Barra de estado con tamaño, perfil de color, tiempos y datos EXIF.

## Cómo ejecutar

```
cd src/LightSeeAI
C:\Users\Franc\.dotnet\dotnet.exe run
```

O compilar y abrir el ejecutable:

```
dotnet build -c Release
bin\Release\net8.0-windows\win-x64\LightSeeAI.exe
```

## Cómo se verificó

- **Decodificación y color:** media de canales de la foto de prueba
  (Canon EOS 40D, 3908×2602): `171 / 136 / 102`. LibRaw de referencia con
  balance de cámara y brillo automático: `170.9 / 135.9 / 102.3`. Diferencia
  máxima: 0,1.
- **Perfil de color:** Windows informa `sRGB Color Space Profile.icm` y la
  imagen se convierte a ese perfil. En un monitor de gamut amplio la
  conversión cambia los valores.
- **Interfaz:** se dibuja la ventana completa fuera de pantalla y se guarda en
  PNG (`--render`), para revisar el diseño sin abrir ventanas.
- **Tiempos:** 1,07 s de decodificación, 8 ms de color, 1,25 s en total, en
  frío y en Debug.

Comandos de prueba sin ventana:

```
LightSeeAI.exe --selftest <raw> <salida.png> <salida.txt>
LightSeeAI.exe --render <raw> <salida.png>
```

## Límites conocidos

- Los EXIF no llegan por el decodificador de Magick.NET. Ya se resolvió en la
  fase 1 con un lector propio: la cámara, el ISO y la fecha se ven en la barra
  de estado (ver `FASE1.md`).
- La vista previa se trabaja en 8 bits. El revelado de la fase 2 usará 16 bits
  en coma flotante.
- 1,1 s por foto es lento para pasar de una a otra. Falta caché y decodificación
  en segundo plano.
- La orientación de fotos verticales se probó en la fase 1: había un fallo y
  está corregido. Ver `FASE1.md`.
- El zoom y el arrastre están implementados, pero no se probaron a mano.

## Siguiente paso

Fase 1: catálogo. Leer una carpeta, indexar en segundo plano, caché de
miniaturas, estrellas y palabras clave. Ahí entra el lector de metadatos que
falta aquí.
