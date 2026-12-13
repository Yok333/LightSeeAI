# Atajos de teclado

Cada atajo de esta lista existe en el código. Al lado está el archivo y la línea
donde se atiende.

Las teclas no actúan mientras el cursor está en un cuadro de texto. Así se puede
escribir «1» o «A» en la búsqueda sin cambiar marcas.

## Cuadrícula de contactos

| Tecla | Qué hace | Dónde |
| --- | --- | --- |
| Flechas ← → ↑ ↓ | Mueve la foto principal, una posición o una fila | `MainWindow.xaml.cs:1883` |
| Inicio | Va a la primera foto | `MainWindow.xaml.cs:1899` |
| Fin | Va a la última foto | `MainWindow.xaml.cs:1903` |
| 0 | Quita las estrellas de la selección | `MainWindow.xaml.cs:1907` |
| 1 a 5 | Pone 1 a 5 estrellas a la selección | `MainWindow.xaml.cs:1912` |
| Enter | Abre la foto principal | `MainWindow.xaml.cs:1937` |
| Escape | Deja una sola foto elegida | `MainWindow.xaml.cs:1879` |
| Ctrl+A | Elige todas las fotos visibles | `MainWindow.xaml.cs:1858` |
| Ctrl+Z | Deshace el último cambio de marcas | `MainWindow.xaml.cs:1867` |

## Vista de foto

| Tecla | Qué hace | Dónde |
| --- | --- | --- |
| Escape | Vuelve a la cuadrícula | `MainWindow.xaml.cs:1948` |
| F | Ajusta la foto a la ventana | `MainWindow.xaml.cs:1952` |
| 1 | Muestra al 100 %, un píxel por píxel | `MainWindow.xaml.cs:1956` |
| + o = | Acerca | `MainWindow.xaml.cs:1961` |
| − | Aleja | `MainWindow.xaml.cs:1966` |
| Ctrl+O | Abre otro RAW | `MainWindow.xaml.cs:1971` |

## Cuadro de palabras clave

| Tecla | Qué hace | Dónde |
| --- | --- | --- |
| Enter | Guarda las palabras de la selección | `MainWindow.xaml.cs:732` |

## Con el ratón

- Clic: elige una foto. Ctrl+clic: suma o quita. Mayús+clic: elige un tramo
  (`MainWindow.xaml.cs:691`).
- Doble clic en una ficha: abre la foto (`MainWindow.xaml.cs:700`).
- Clic en las estrellas de una ficha: pone esa cantidad de estrellas
  (`MainWindow.xaml.cs:706`).
- Clic en la franja de color: pasa al color siguiente (`MainWindow.xaml.cs:722`).
- Rueda sobre la foto: acerca o aleja donde está el puntero
  (`PhotoViewer.cs:247`).
- Doble clic en la foto: alterna ajustar y 100 % (`PhotoViewer.cs:264`).
- Arrastrar con el botón izquierdo: mueve la foto (`PhotoViewer.cs:257`).
- Arrastrar una carpeta o un RAW a la ventana: la abre
  (`MainWindow.xaml.cs:1984`).

## Accesibilidad: qué falta

Esto es lo que se puede usar sin ratón y lo que todavía no.

Lo que ya funciona:

- Elegir foto, abrir, calificar, deshacer, filtrar y escribir palabras se puede
  hacer solo con teclado.
- La foto se ajusta, se amplía y se mueve con teclas.

Lo que falta:

- **Foco visible en las fichas.** Cada ficha tiene `Focusable="False"` y no hay
  anillo de foco (`MainWindow.xaml:115`). Con teclado no se ve dónde está el
  cursor.
- **Nombres para lectores de pantalla.** El proyecto no usa
  `AutomationProperties`. Un lector lee el texto de los botones, pero no qué foto
  está elegida ni cuántas estrellas tiene.
- **Color de etiqueta sin ratón.** No hay tecla para pintar el color. Solo existe
  con los botones de la barra (`MainWindow.xaml:276`) o con la franja de la ficha
  (`MainWindow.xaml:177`), y esos botones no toman foco.
- **La curva de tonos.** El control tiene `Focusable = false`
  (`CurveEditor.cs:28`), así que se edita solo con el ratón.
- **Abrir carpeta con teclado.** Ctrl+O abre un RAW, no una carpeta. No hay tecla
  para «Abrir carpeta».
- **Escalado de pantalla.** La ventana abre en 1240×820 píxeles
  (`MainWindow.xaml:10`). No se probó al 150 % ni en pantallas de 1366×768.
- **Aviso de zoom.** La etiqueta del zoom cambia en pantalla, pero no se anuncia
  a un lector de pantalla.
