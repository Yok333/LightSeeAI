# -*- coding: utf-8 -*-
"""Motor de edición de fotos de LightSeeAI.

Ajustes de luz y color, efectos, presets, histograma y valores por defecto.
No usa Tkinter: trabaja solo con imágenes de Pillow.
"""

import colorsys
import math
import random
import re
from functools import lru_cache

from PIL import (
    Image, ImageChops, ImageColor, ImageDraw, ImageEnhance, ImageFilter,
    ImageOps,
)

VISTA_ORIGEN = 1080    # lado mayor de la foto que se procesa en la vista previa

# Lado de la guia para el tono local con filtro guiado (sin halos).
TONO_GUIADO_LADO = 192
HISTOGRAMA_LUCES = 250   # canal desde el que un pixel cuenta como luz cortada
HISTOGRAMA_SOMBRAS = 5   # canal hasta el que un pixel cuenta como sombra cortada
HISTOGRAMA_AVISO = 0.5   # % de pixeles para avisar de luces o sombras cortadas


FUENTES_FIRMA = ("arialbd.ttf", "segoeuib.ttf", "arial.ttf")

FUENTES_DISPONIBLES = {
    "Segoe UI": ("segoeui.ttf", "segoeuib.ttf"),
    "Arial": ("arial.ttf", "arialbd.ttf"),
    "Georgia": ("georgia.ttf", "georgiab.ttf"),
    "Times New Roman": ("times.ttf", "timesbd.ttf"),
    "Impact": ("impact.ttf",),
    "Consolas": ("consola.ttf", "consolab.ttf"),
    "Cursive": ("segoesc.ttf", "georgiai.ttf", "ariali.ttf"),
    "Verdana": ("verdana.ttf", "verdanab.ttf"),
    "Tahoma": ("tahoma.ttf", "tahomabd.ttf"),
    "Trebuchet MS": ("trebuc.ttf", "trebucbd.ttf"),
    "Courier New": ("cour.ttf", "courbd.ttf"),
    "Cambria": ("cambria.ttc", "cambriab.ttf"),
    "Constantia": ("constan.ttf", "constanb.ttf"),
    "Candara": ("candara.ttf", "candarab.ttf"),
    "Palatino Linotype": ("pala.ttf", "palab.ttf"),
    "Bahnschrift": ("bahnschrift.ttf",),
    "Ink Free": ("Inkfree.ttf",),
    "Segoe Print": ("segoepr.ttf", "segoeprb.ttf"),
    "Segoe Script": ("segoesc.ttf", "segoescb.ttf"),
    "Lucida Console": ("lucon.ttf",),
    "Franklin Gothic": ("framd.ttf",),
    "Gabriola": ("Gabriola.ttf",),
}

TAMANOS_FIRMA = {"Small": 0.7, "Normal": 1.0, "Large": 1.5}

POSICIONES = {
    "Bottom right": "abajo_derecha",
    "Bottom left": "abajo_izquierda",
    "Top right": "arriba_derecha",
    "Top left": "arriba_izquierda",
}

POSICION_TEXTO = {
    "abajo_derecha": "bottom right",
    "abajo_izquierda": "bottom left",
    "arriba_derecha": "top right",
    "arriba_izquierda": "top left",
}

# Nombres que quedaron guardados en español, en versiones anteriores.
POSICIONES_VIEJAS = {
    "Abajo derecha": "Bottom right",
    "Abajo izquierda": "Bottom left",
    "Arriba derecha": "Top right",
    "Arriba izquierda": "Top left",
}


FILTROS = (
    "None", "B&W", "Sepia", "Warm", "Cool", "Vivid", "Fade", "Drama", "Noir",
)

# Ajustes de luz y color de la vista previa. Todo en 0 deja la foto igual.
AJUSTES_DEFECTO = {
    "exposicion": 0, "brillo": 0, "contraste": 0, "luces": 0,
    "blancos": 0, "sombras": 0, "negros": 0, "saturacion": 0,
    "vibrance": 0, "temperatura": 0, "tinte": 0, "matiz": 0,
    "nitidez": 0, "textura": 0, "mascara_enfoque": 0, "claridad": 0,
    "dehaze": 0, "ruido_color": 0, "ruido": 0,
}
# Efectos creativos de la vista previa. Todo en 0 deja la foto igual.
EFECTOS_DEFECTO = {
    "vineta": 0, "grano": 0, "resplandor": 0, "fuga_luz": 0,
    "split_toning": 0, "tilt_shift": 0, "aberracion": 0, "orton": 0,
    "duotono": 0, "polvo": 0, "color_pop": 0,
    "prisma": 0, "vhs": 0,
}
# Colores que se eligen para Split tone, Duotone, Color pop y Light leak.
TONO_SOMBRAS_DEFECTO = "#78a8ff"
TONO_LUCES_DEFECTO = "#874e16"
DUO_NEGRO_DEFECTO = "#182a54"
DUO_CLARO_DEFECTO = "#f6e8c8"
POP_COLOR_DEFECTO = "#d94f3a"
FUGA_COLOR_DEFECTO = "#ffac5c"
COLORES_EFECTO = {
    "tono_sombras": TONO_SOMBRAS_DEFECTO,
    "tono_luces": TONO_LUCES_DEFECTO,
    "duo_negro": DUO_NEGRO_DEFECTO,
    "duo_claro": DUO_CLARO_DEFECTO,
    "pop_color": POP_COLOR_DEFECTO,
    "fuga_color": FUGA_COLOR_DEFECTO,
}
TITULOS_COLOR_EFECTO = {
    "tono_sombras": "Split tone: shadows",
    "tono_luces": "Split tone: lights",
    "duo_negro": "Duotone: dark colour",
    "duo_claro": "Duotone: light colour",
    "pop_color": "Color pop: keep colour",
    "fuga_color": "Light leak: colour",
}
# Mezclador de color: 8 bandas de tono, cada una con tono, saturacion y luz.
COLORES_MEZCLA = (
    ("rojo", "Red", 0), ("naranja", "Orange", 21),
    ("amarillo", "Yellow", 43), ("verde", "Green", 85),
    ("aguamarina", "Aqua", 128), ("azul", "Blue", 170),
    ("morado", "Purple", 191), ("magenta", "Magenta", 224),
)
MEZCLA_CAMPOS = (
    ("tono", "Hue"), ("saturacion", "Saturation"),
    ("luminancia", "Luminance"),
)
# Graduacion de color: un color y una fuerza para sombras, medios y luces.
GRADACION_COLORES = {
    "sombras": "#3a7ca5", "medios": "#8a7a6a", "luces": "#e6b566",
}
TITULOS_GRADACION = {
    "sombras": "Colour grading: shadows",
    "medios": "Colour grading: midtones",
    "luces": "Colour grading: highlights",
}
ZONAS_GRADACION = (
    ("sombras", "Shadows", "fuerza_sombras"),
    ("medios", "Midtones", "fuerza_medios"),
    ("luces", "Highlights", "fuerza_luces"),
)
# Mezclador de blanco y negro: cuanto pesan el canal rojo y el azul.
BN_DEFECTO = {"rojo": 0, "azul": 0}
# Presets: looks listos que se suman a los deslizadores, con su intensidad.
# Cada preset tiene su grupo, ajustes de luz y color, efectos, filtro y
# mezcla de blanco y negro. Son valores propios inspirados en looks clasicos.
PRESETS_GRUPOS = ("Colour", "Film", "B&W", "Landscape", "Portrait", "Style")
PRESETS = {
    "Warm Glow": {
        "grupo": "Colour",
        "ajustes": {"exposicion": 6, "contraste": 8, "luces": -12,
                    "sombras": 14, "blancos": 4, "vibrance": 10,
                    "temperatura": 14, "claridad": -4},
        "efectos": {"grano": 6, "vineta": 8},
    },
    "Cool Morning": {
        "grupo": "Colour",
        "ajustes": {"exposicion": 4, "contraste": 4, "luces": 6,
                    "sombras": 10, "blancos": 4, "vibrance": 8,
                    "temperatura": -16, "tinte": 2},
        "efectos": {"grano": 5},
    },
    "Teal & Orange": {
        "grupo": "Colour",
        "ajustes": {"contraste": 14, "luces": -12, "blancos": 6,
                    "sombras": 12, "saturacion": 4, "vibrance": 18,
                    "temperatura": 6, "claridad": 4},
        "efectos": {"vineta": 10},
    },
    "Vivid Pop": {
        "grupo": "Colour",
        "ajustes": {"contraste": 14, "vibrance": 24, "saturacion": 10,
                    "claridad": 10, "textura": 8, "nitidez": 8},
        "efectos": {"vineta": 6},
    },
    "Soft Pastel": {
        "grupo": "Colour",
        "ajustes": {"exposicion": 8, "contraste": -10, "saturacion": -10,
                    "vibrance": -2, "negros": 14, "luces": -6,
                    "temperatura": 4},
        "efectos": {"resplandor": 10, "vineta": 6},
    },
    "Faded Matte": {
        "grupo": "Film",
        "ajustes": {"contraste": -12, "negros": 28, "luces": -8,
                    "saturacion": -10, "textura": -10, "claridad": -8},
        "efectos": {"grano": 10, "vineta": 8},
    },
    "Warm Film": {
        "grupo": "Film",
        "ajustes": {"temperatura": 14, "tinte": 3, "contraste": 6,
                    "sombras": 10, "saturacion": -4, "textura": -6},
        "efectos": {"grano": 14, "vineta": 10},
    },
    "Muted Film": {
        "grupo": "Film",
        "ajustes": {"saturacion": -18, "vibrance": -8, "contraste": -6,
                    "negros": 16, "luces": -6},
        "efectos": {"grano": 12, "vineta": 10},
    },
    "Vintage Slide": {
        "grupo": "Film",
        "ajustes": {"contraste": 14, "saturacion": -2, "vibrance": 10,
                    "temperatura": 10, "tinte": 2, "luces": -8,
                    "sombras": 4, "negros": 10, "textura": -2,
                    "claridad": -2},
        "efectos": {"grano": 10, "vineta": 14, "resplandor": 8},
    },
    "High Contrast B&W": {
        "grupo": "B&W", "filtro": "B&W",
        "ajustes": {"contraste": 24, "luces": -10, "sombras": -8,
                    "negros": -12, "claridad": 14, "textura": 12,
                    "mascara_enfoque": 30},
        "bn": {"rojo": 24, "azul": -12},
        "efectos": {"grano": 10, "vineta": 10},
    },
    "Soft B&W": {
        "grupo": "B&W", "filtro": "B&W",
        "ajustes": {"contraste": -8, "negros": 18, "sombras": 8,
                    "claridad": -8, "textura": -8},
        "bn": {"rojo": 10, "azul": 5},
        "efectos": {"grano": 8, "vineta": 12},
    },
    "Selenium Tone": {
        "grupo": "B&W", "filtro": "B&W",
        "ajustes": {"contraste": 12, "negros": 8, "luces": -6,
                    "textura": 6},
        "bn": {"rojo": 8, "azul": 6},
        "efectos": {"grano": 8},
    },
    "Noir Drama": {
        "grupo": "B&W", "filtro": "Noir",
        "ajustes": {"contraste": 10, "claridad": 10, "luces": -8,
                    "sombras": -8},
        "efectos": {"grano": 8, "vineta": 22},
    },
    "Crisp Landscape": {
        "grupo": "Landscape",
        "ajustes": {"contraste": 12, "claridad": 18, "textura": 14,
                    "dehaze": 14, "vibrance": 16, "saturacion": 4,
                    "luces": -8, "sombras": 8, "nitidez": 10,
                    "mascara_enfoque": 20},
        "efectos": {},
    },
    "Golden Hour": {
        "grupo": "Landscape",
        "ajustes": {"temperatura": 24, "tinte": 4, "luces": 6,
                    "sombras": 10, "vibrance": 12, "contraste": 6},
        "efectos": {"resplandor": 12, "vineta": 8},
    },
    "Blue Hour Boost": {
        "grupo": "Landscape",
        "ajustes": {"temperatura": -22, "tinte": 2, "sombras": 12,
                    "luces": -6, "vibrance": 14, "saturacion": 6,
                    "contraste": 6},
        "efectos": {"vineta": 10},
    },
    "Fresh Green": {
        "grupo": "Landscape",
        "ajustes": {"temperatura": -4, "vibrance": 16, "saturacion": 6,
                    "sombras": 8, "contraste": 8, "textura": 10},
        "efectos": {"grano": 4},
    },
    "Soft Skin": {
        "grupo": "Portrait",
        "ajustes": {"claridad": -8, "textura": -16, "sombras": 10,
                    "luces": -6, "vibrance": 8},
        "efectos": {"resplandor": 10, "vineta": 6},
    },
    "Bright & Airy": {
        "grupo": "Portrait",
        "ajustes": {"exposicion": 12, "contraste": -6, "sombras": 16,
                    "luces": -6, "blancos": 8, "vibrance": 8,
                    "temperatura": 4},
        "efectos": {"resplandor": 8},
    },
    "Warm Portrait": {
        "grupo": "Portrait",
        "ajustes": {"temperatura": 12, "tinte": 2, "sombras": 8,
                    "vibrance": 10, "claridad": -4},
        "efectos": {"vineta": 8},
    },
    "Moody": {
        "grupo": "Style",
        "ajustes": {"exposicion": -6, "contraste": 16, "luces": -16,
                    "sombras": -12, "negros": -10, "saturacion": -8,
                    "temperatura": -6, "claridad": 8},
        "efectos": {"vineta": 22, "grano": 8},
    },
    "Cinematic": {
        "grupo": "Style",
        "ajustes": {"contraste": 14, "luces": -12, "sombras": 10,
                    "negros": 8, "saturacion": -6, "vibrance": 8,
                    "claridad": 6, "dehaze": 6},
        "efectos": {"vineta": 18, "grano": 6},
    },
    "Dreamy": {
        "grupo": "Style",
        "ajustes": {"claridad": -14, "textura": -10, "sombras": 14,
                    "luces": 4, "vibrance": 6, "saturacion": -4},
        "efectos": {"resplandor": 22, "orton": 18, "vineta": 6},
    },
    "Retro Summer": {
        "grupo": "Style",
        "ajustes": {"temperatura": 12, "saturacion": 8, "vibrance": 12,
                    "contraste": 6, "negros": 10, "luces": -6},
        "efectos": {"grano": 14, "vineta": 14, "fuga_luz": 18},
    },
}
# Lista de presets que se muestran en la lista: todos, por grupo o favoritos.
GRUPOS_PRESET = ("All groups", "Favourites") + PRESETS_GRUPOS
# Relación de la foto que se publica. "Original" deja la de siempre.
RELACIONES = {
    "Original": None, "1:1": 1.0, "4:5": 0.8, "5:4": 5.0 / 4.0,
    "16:9": 16.0 / 9.0, "9:16": 9.0 / 16.0,
}
FONDOS_FOTO = ("Border colour", "Blurred photo", "Photo colour")
COLORES_BORDE = {
    "White": "#ffffff", "Cream": "#f5ecd9", "Black": "#111111",
    "Gray": "#8a8f98",
}
# Pasos que guarda Deshacer para la edición, el marco y la firma.
HISTORIAL_MAX = 120


def _canales(imagen, rojo=0, verde=0, azul=0):
    """Suma o resta luz a cada canal de color, sin pasarse de 0 ni de 255."""
    salida = []
    for canal, delta in zip(imagen.split()[:3], (rojo, verde, azul)):
        salida.append(canal.point(lambda v, d=delta: max(0, min(255, v + d))))
    return Image.merge("RGB", salida)


def _numero_ajuste(valor, minimo, maximo, defecto=0):
    """Convierte un valor de control a entero dentro del rango pedido."""
    try:
        return min(max(int(round(float(valor))), minimo), maximo)
    except (TypeError, ValueError):
        return defecto


def _hex_color(valor, por_defecto="#ffffff"):
    """Devuelve el color hex como tupla RGB; si no sirve, usa el de reserva."""
    try:
        return ImageColor.getrgb(str(valor))
    except (ValueError, AttributeError, TypeError):
        return ImageColor.getrgb(por_defecto)


def _color_hex(valor, por_defecto):
    """Devuelve un color «#rrggbb» en minúsculas, o el de reserva."""
    texto = str(valor or "").strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", texto):
        return texto
    return por_defecto


def _rgb_hex(valor, por_defecto):
    """Color RGB de un texto «#rrggbb»; si no sirve, usa el de reserva."""
    return ImageColor.getrgb(_color_hex(valor, por_defecto))


def _tabla_curva(funcion):
    """Tabla de 256 valores para los tres canales, con una curva suave."""
    return [
        max(0, min(255, int(round(funcion(v))))) for v in range(256)
    ] * 3


def _medias_caja(datos, ancho, alto, radio):
    """Media de una imagen de numeros en una ventana cuadrada (tabla de sumas)."""
    integral = [0.0] * ((ancho + 1) * (alto + 1))
    for y in range(alto):
        suma = 0.0
        base = y * ancho
        fila = (y + 1) * (ancho + 1)
        previa = fila - (ancho + 1)
        for x in range(ancho):
            suma += datos[base + x]
            integral[fila + x + 1] = integral[previa + x + 1] + suma
    salida = [0.0] * (ancho * alto)
    for y in range(alto):
        y0 = max(0, y - radio)
        y1 = min(alto, y + radio + 1)
        fila0 = y0 * (ancho + 1)
        fila1 = y1 * (ancho + 1)
        for x in range(ancho):
            x0 = max(0, x - radio)
            x1 = min(ancho, x + radio + 1)
            total = (
                integral[fila1 + x1] - integral[fila0 + x1]
                - integral[fila1 + x0] + integral[fila0 + x0]
            )
            salida[y * ancho + x] = total / ((x1 - x0) * (y1 - y0))
    return salida


def _filtro_guiado(gris, radio=8, eps=420.0):
    """Suaviza una imagen L sin cruzar los bordes (filtro guiado).

    Se usa como base del tono local: las luces y las sombras se mueven
    sobre una copia suave y la foto conserva sus bordes, sin halos.
    """
    ancho, alto = gris.size
    datos = [float(v) for v in gris.tobytes()]
    media_i = _medias_caja(datos, ancho, alto, radio)
    media_ii = _medias_caja([v * v for v in datos], ancho, alto, radio)
    a = [0.0] * (ancho * alto)
    b = [0.0] * (ancho * alto)
    for i in range(ancho * alto):
        mi = media_i[i]
        varianza = max(0.0, media_ii[i] - mi * mi)
        ai = varianza / (varianza + eps)
        a[i] = ai
        b[i] = mi * (1.0 - ai)
    media_a = _medias_caja(a, ancho, alto, radio)
    media_b = _medias_caja(b, ancho, alto, radio)
    salida = bytearray(ancho * alto)
    for i in range(ancho * alto):
        salida[i] = max(
            0, min(255, int(round(media_a[i] * datos[i] + media_b[i])))
        )
    return Image.frombytes("L", (ancho, alto), bytes(salida))


def _curva_tono(v, luces=0, blancos=0, sombras=0, negros=0):
    """Valor de la curva de tono (0 a 255): luces, blancos, sombras y negros."""
    if luces:
        if luces < 0:
            k = -luces / 100.0
            v = v - k * 95 * (v / 255.0) ** 2.2
        else:
            k = luces / 100.0
            v = v + k * 70 * (v / 255.0) ** 2.2
    if blancos:
        k = blancos / 100.0
        v = v + k * (140 if k > 0 else 130) * (v / 255.0) ** 3
    if sombras:
        if sombras > 0:
            k = sombras / 100.0
            v = v + k * 110 * (1 - v / 255.0) ** 2
        else:
            k = -sombras / 100.0
            v = v * (1 - k * 0.4 * (1 - v / 255.0))
    if negros:
        k = negros / 100.0
        v = v + k * (90 if k > 0 else 125) * (1 - v / 255.0) ** 3.2
    return max(0.0, min(255.0, v))


def _tono_local(imagen, luces=0, blancos=0, sombras=0, negros=0):
    """Mueve luces, blancos, sombras y negros sin halos en los bordes.

    La curva se calcula sobre una base suave de la foto (filtro guiado) y a
    la foto solo se le suma el cambio: los bordes mantienen su contraste.
    """
    ancho, alto = imagen.size
    escala = min(1.0, float(TONO_GUIADO_LADO) / max(1, max(ancho, alto)))
    if escala < 1.0:
        medida = (
            max(8, int(round(ancho * escala))),
            max(8, int(round(alto * escala))),
        )
        gris = imagen.convert("L").resize(medida, Image.Resampling.BILINEAR)
    else:
        gris = imagen.convert("L")
    radio = max(4, int(round(min(gris.size) / 10.0)))
    base = _filtro_guiado(gris, radio=radio, eps=420.0)
    tabla = [
        max(-255, min(255, int(round(
            _curva_tono(v, luces, blancos, sombras, negros) - v
        )))) + 128
        for v in range(256)
    ]
    cambio = base.point(tabla)
    if cambio.size != imagen.size:
        cambio = cambio.resize(imagen.size, Image.Resampling.BICUBIC)
    return ImageChops.add(
        imagen, Image.merge("RGB", (cambio, cambio, cambio)),
        scale=1.0, offset=-128,
    )


def _mover_banda_hsv(imagen, centro, tono=0, saturacion=0, luminancia=0,
                     ancho=20.0, suave=10.0):
    """Mueve el tono, la saturacion o la luz de una banda de color.

    Solo cambia los pixeles de color cuyo tono cae dentro de la banda; el
    borde de la banda se mezcla poco a poco con el resto de la foto.
    """
    if not (tono or saturacion or luminancia):
        return imagen
    tono_hsv, saturacion_hsv, valor_hsv = imagen.convert("HSV").split()

    def cerca(x):
        distancia = abs(x - centro)
        distancia = min(distancia, 256.0 - distancia)
        if distancia <= ancho:
            return 255
        return max(0, int(round(
            255 * (1.0 - (distancia - ancho) / float(suave))
        )))

    mascara = ImageChops.multiply(
        tono_hsv.point(cerca),
        saturacion_hsv.point(lambda x: min(255, int(x * 255 / 45))),
    )
    if mascara.getextrema()[1] <= 0:
        return imagen
    if tono:
        giro = int(round(tono * 0.30))
        tono_hsv = tono_hsv.point(lambda x, g=giro: (x + g) % 256)
    if saturacion:
        k = 1 + saturacion / 100.0
        saturacion_hsv = saturacion_hsv.point(
            lambda x, k=k: min(255, int(round(x * k)))
        )
    if luminancia:
        if luminancia > 0:
            k = luminancia / 100.0
            valor_hsv = valor_hsv.point(
                lambda x, k=k: min(255, int(round(x + k * 70 * (x / 255.0))))
            )
        else:
            k = 1 + luminancia / 100.0 * 0.6
            valor_hsv = valor_hsv.point(lambda x, k=k: int(round(x * k)))
    cambia = Image.merge(
        "HSV", (tono_hsv, saturacion_hsv, valor_hsv)
    ).convert("RGB")
    return Image.composite(cambia, imagen, mascara)


def aplicar_mezclador(imagen, mezclador=None):
    """Aplica el mezclador de 8 colores: tono, saturacion y luz por color."""
    if not isinstance(mezclador, dict):
        return imagen
    for clave, _texto, centro in COLORES_MEZCLA:
        datos = mezclador.get(clave)
        if not isinstance(datos, dict):
            continue
        tono = _numero_ajuste(datos.get("tono", 0), -100, 100)
        saturacion = _numero_ajuste(datos.get("saturacion", 0), -100, 100)
        luminancia = _numero_ajuste(datos.get("luminancia", 0), -100, 100)
        if tono or saturacion or luminancia:
            imagen = _mover_banda_hsv(
                imagen, centro, tono, saturacion, luminancia,
                ancho=18.0, suave=10.0,
            )
    return imagen


def aplicar_gradacion(imagen, gradacion=None):
    """Graduacion de color: tinte en sombras, medios y luces."""
    if not isinstance(gradacion, dict):
        return imagen
    gris = imagen.convert("L")
    for zona, _texto, fuerza_clave in ZONAS_GRADACION:
        fuerza = _numero_ajuste(gradacion.get(fuerza_clave, 0), 0, 100)
        if not fuerza:
            continue
        color = _rgb_hex(gradacion.get(zona), GRADACION_COLORES[zona])
        if zona == "sombras":
            mascara = gris.point(
                lambda v: int(round(255 * (1 - v / 255.0) ** 2))
            )
        elif zona == "luces":
            mascara = gris.point(
                lambda v: int(round(255 * (v / 255.0) ** 2))
            )
        else:
            mascara = gris.point(
                lambda v: int(round(
                    255 * 4 * (v / 255.0) * (1 - v / 255.0)
                ))
            )
        k = fuerza / 100.0 * 0.85
        mascara = mascara.point(lambda a, k=k: int(round(a * k)))
        # En soft light el gris 128 no cambia nada: el color elige el tinte.
        tenue = tuple(
            int(round(128 + (canal - 128) * min(1.0, k * 1.15)))
            for canal in color
        )
        tinte = Image.new("RGB", imagen.size, tenue)
        pintada = ImageChops.soft_light(imagen, tinte)
        imagen = Image.composite(pintada, imagen, mascara)
    return imagen


# --- OkLCh: espacio de color para vibrance y Point Colour ---

_OKLCH_LUT = 33          # entradas por canal de la tabla de color 3D
_OKLCH_MIN_CROMA = 0.05  # debajo de esto un pixel casi no tiene color


def _srgb_a_lineal(canal):
    """Pasa un canal sRGB (0 a 1) a luz lineal."""
    if canal <= 0.04045:
        return canal / 12.92
    return ((canal + 0.055) / 1.055) ** 2.4


def _lineal_a_srgb(canal):
    """Pasa un canal de luz lineal (0 a 1) a sRGB (0 a 1)."""
    if canal <= 0.0:
        return 0.0
    if canal >= 1.0:
        return 1.0
    if canal <= 0.0031308:
        return 12.92 * canal
    return 1.055 * canal ** (1.0 / 2.4) - 0.055


def _srgb_a_oklch(rojo, verde, azul):
    """sRGB (0 a 1) a OkLCh: luz, croma y tono en grados (0 a 360).

    OkLCh es un espacio de color pensado para que un cambio de luz o de
    color se note parejo en toda la foto.
    """
    r = _srgb_a_lineal(rojo)
    g = _srgb_a_lineal(verde)
    b = _srgb_a_lineal(azul)
    l = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    luz = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    croma = math.hypot(a, b)
    if croma < 1e-6:
        return luz, 0.0, 0.0
    return luz, croma, math.degrees(math.atan2(b, a)) % 360.0


def _oklch_a_srgb(luz, croma, tono):
    """OkLCh a sRGB (0 a 1). Lo que sale del espacio sRGB se recorta."""
    giro = math.radians(tono)
    a = croma * math.cos(giro)
    b = croma * math.sin(giro)
    l_ = luz + 0.3963377774 * a + 0.2158037573 * b
    m_ = luz - 0.1055613458 * a - 0.0638541728 * b
    s_ = luz - 0.0894841775 * a - 1.2914855480 * b
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_
    rojo = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    verde = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    azul = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return (
        _lineal_a_srgb(min(1.0, max(0.0, rojo))),
        _lineal_a_srgb(min(1.0, max(0.0, verde))),
        _lineal_a_srgb(min(1.0, max(0.0, azul))),
    )


def _rgb_a_oklch(rojo, verde, azul):
    """Como _srgb_a_oklch, con los canales de 0 a 255."""
    return _srgb_a_oklch(rojo / 255.0, verde / 255.0, azul / 255.0)


def _oklch_a_rgb(luz, croma, tono):
    """Como _oklch_a_srgb, con los canales de 0 a 255."""
    r, g, b = _oklch_a_srgb(luz, croma, tono)
    return (
        int(round(r * 255.0)), int(round(g * 255.0)), int(round(b * 255.0))
    )


@lru_cache(maxsize=8)
def _lut_vibrance(vibrance):
    """Tabla de color 3D para la vibrance, en OkLCh.

    La tabla se guarda: al mover el deslizador solo se arma una vez por
    valor, y el resto de la foto se cambia de una pasada.
    """
    k = vibrance / 100.0

    def cambiar(r, g, b):
        luz, croma, tono = _srgb_a_oklch(r, g, b)
        if croma <= 1e-4:
            return r, g, b
        if k > 0:
            # Los colores apagados ganan mas color que los ya vivos.
            nuevo = croma + k * 1.15 * croma * (1.0 - croma / 0.30)
        else:
            nuevo = croma * (1.0 + k * 0.55)
        return _oklch_a_srgb(luz, max(0.0, nuevo), tono)

    return ImageFilter.Color3DLUT.generate(_OKLCH_LUT, cambiar)


@lru_cache(maxsize=8)
def _lut_punto_color(tono_ref, tono, saturacion, luminancia, rango):
    """Tabla de color 3D para Point Colour, en OkLCh."""
    k_tono = tono / 100.0 * 42.0
    k_sat = saturacion / 100.0
    k_lum = luminancia / 100.0
    k_luz = 0.40 if k_lum > 0 else 0.60
    ancho = 8.5 + rango * 0.6

    def cambiar(r, g, b):
        luz, croma, tono_px = _srgb_a_oklch(r, g, b)
        distancia = abs(tono_px - tono_ref)
        distancia = min(distancia, 360.0 - distancia)
        if distancia > ancho:
            peso = 1.0 - (distancia - ancho) / 17.0
            if peso <= 0.0:
                return r, g, b
        else:
            peso = 1.0
        if croma < _OKLCH_MIN_CROMA:
            peso *= croma / _OKLCH_MIN_CROMA
            if peso <= 0.0:
                return r, g, b
        nueva_luz = luz * (1.0 + k_luz * k_lum)
        nueva_croma = max(0.0, croma * (1.0 + k_sat))
        nr, ng, nb = _oklch_a_srgb(
            min(1.0, max(0.0, nueva_luz)), nueva_croma, tono_px + k_tono
        )
        return (
            r + peso * (nr - r),
            g + peso * (ng - g),
            b + peso * (nb - b),
        )

    return ImageFilter.Color3DLUT.generate(_OKLCH_LUT, cambiar)


def aplicar_punto_color(imagen, punto=None):
    """Point colour: retoca el tono, la saturacion o la luz de un solo color.

    Trabaja en OkLCh: el tono gira en grados, la saturacion sube o baja la
    croma y la luminancia cambia solo la luz del color elegido.
    """
    if not isinstance(punto, dict):
        return imagen
    color = str(punto.get("color") or "").strip().lower()
    if not re.fullmatch(r"#[0-9a-f]{6}", color):
        return imagen
    tono = _numero_ajuste(punto.get("tono", 0), -100, 100)
    saturacion = _numero_ajuste(punto.get("saturacion", 0), -100, 100)
    luminancia = _numero_ajuste(punto.get("luminancia", 0), -100, 100)
    if not (tono or saturacion or luminancia):
        return imagen
    rojo, verde, azul = _rgb_hex(color, "#808080")
    _luz, croma, tono_ref = _rgb_a_oklch(rojo, verde, azul)
    if croma < 0.02:
        # Un gris no tiene tono que cambiar.
        return imagen
    rango = _numero_ajuste(punto.get("rango", 40), 0, 100)
    return imagen.filter(
        _lut_punto_color(
            round(tono_ref, 1), tono, saturacion, luminancia, rango
        )
    )


def _afilar(imagen, radio, porcentaje, umbral):
    """Enfoca la foto con un radio, una fuerza y un umbral."""
    return imagen.filter(
        ImageFilter.UnsharpMask(
            radius=radio, percent=porcentaje, threshold=umbral
        )
    )


def _difuminar(imagen, radio, mezcla):
    """Mezcla la foto con una copia desenfocada."""
    suave = imagen.filter(ImageFilter.GaussianBlur(radio))
    return Image.blend(imagen, suave, mezcla)


def aplicar_ajustes(imagen, ajustes=None, mezclador=None, gradacion=None,
                    punto_color=None):
    """Aplica los ajustes de luz y color de la vista previa.

    Cada valor va de -100 a 100, y 0 deja la foto igual. Despues de los
    deslizadores van el mezclador de color, la graduacion y Point colour.
    """
    fuente = ajustes if isinstance(ajustes, dict) else {}
    valores = {
        clave: _numero_ajuste(fuente.get(clave, 0), -100, 100)
        for clave in AJUSTES_DEFECTO
    }
    lado = max(1, min(imagen.size))
    if any(valores.values()):
        exposicion = valores["exposicion"]
        if exposicion:
            # En pasos de luz: +50 sube un paso (el doble de luz) y -50 lo baja.
            ev = exposicion / 50.0
            tabla = _tabla_curva(
                lambda v: 255.0 * ((v / 255.0) ** (2 ** (-ev)))
            )
            imagen = imagen.point(tabla)
        brillo = valores["brillo"]
        if brillo:
            imagen = ImageEnhance.Brightness(imagen).enhance(2 ** (brillo / 100.0))
        contraste = valores["contraste"]
        if contraste:
            imagen = ImageEnhance.Contrast(imagen).enhance(1 + contraste / 220.0)
        luces = valores["luces"]
        blancos = valores["blancos"]
        sombras = valores["sombras"]
        negros = valores["negros"]
        if luces or blancos or sombras or negros:
            imagen = _tono_local(imagen, luces, blancos, sombras, negros)
        saturacion = valores["saturacion"]
        if saturacion:
            imagen = ImageEnhance.Color(imagen).enhance(1 + saturacion / 100.0)
    vibrance = valores["vibrance"]
    if vibrance:
        # En OkLCh se levanta el color (la croma) de los tonos apagados sin
        # mover la luz de cada pixel.
        viva = imagen.filter(_lut_vibrance(vibrance))
        # La vibrance cuida los tonos de piel: alli el cambio es mas suave.
        piel = _mascara_piel(imagen)
        piel = piel.filter(ImageFilter.GaussianBlur(1.5))
        piel = piel.point(lambda v: int(round(v * 0.6)))
        imagen = Image.composite(imagen, viva, piel)
    temperatura = valores["temperatura"]
    if temperatura:
        delta = int(round(temperatura * 0.35))
        imagen = _canales(imagen, delta, 0, -delta)
    tinte = valores["tinte"]
    if tinte:
        delta = int(round(tinte * 0.3))
        imagen = _canales(imagen, delta, -int(round(delta * 0.8)), delta)
    matiz = valores["matiz"]
    if matiz:
        # El tono de Pillow da la vuelta completa en 256 pasos.
        tono_hsv, saturacion_hsv, valor_hsv = imagen.convert("HSV").split()
        giro_hsv = int(round(matiz * 1.28))
        tono_hsv = tono_hsv.point(lambda x, g=giro_hsv: (x + g) % 256)
        imagen = Image.merge(
            "HSV", (tono_hsv, saturacion_hsv, valor_hsv)
        ).convert("RGB")
    nitidez = valores["nitidez"]
    if nitidez:
        if nitidez > 0:
            k = nitidez / 100.0
            imagen = _afilar(
                imagen, max(1.0, lado / 600.0),
                int(round(50 + k * 170)), 1,
            )
        else:
            k = -nitidez / 100.0
            imagen = _difuminar(
                imagen,
                max(0.6, lado / 260.0 * (0.3 + 0.7 * k)), k * 0.75,
            )
    textura = valores["textura"]
    if textura:
        if textura > 0:
            k = textura / 100.0
            imagen = _afilar(
                imagen, max(1.0, lado / 300.0),
                int(round(45 + k * 185)), 2,
            )
        else:
            k = -textura / 100.0
            imagen = _difuminar(
                imagen,
                max(0.7, lado / 240.0 * (0.25 + 0.75 * k)), k * 0.85,
            )
    claridad = valores["claridad"]
    if claridad:
        if claridad > 0:
            radio = max(2.0, imagen.width / 110.0)
            imagen = _afilar(imagen, radio, int(claridad * 1.7), 3)
        else:
            k = -claridad / 100.0
            imagen = _difuminar(
                imagen,
                max(1.0, lado / 140.0 * (0.35 + 0.65 * k)), k * 0.85,
            )
    dehaze = valores["dehaze"]
    if dehaze:
        if dehaze > 0:
            k = dehaze / 100.0
            imagen = _afilar(
                imagen, max(6.0, lado / 22.0),
                int(round(40 + k * 130)), 1,
            )
        else:
            # Hacia la izquierda se añade un velo gris, como neblina.
            k = -dehaze / 100.0
            velo = Image.new("RGB", imagen.size, (206, 212, 220))
            imagen = Image.blend(imagen, velo, 0.45 * k)
            imagen = ImageEnhance.Contrast(imagen).enhance(1 - 0.18 * k)
    ruido_color = valores["ruido_color"]
    if ruido_color > 0:
        # El ruido de color vive en Cb y Cr: se suavizan sin tocar la luz.
        # El radio crece con la barra y con la foto, para que el cambio se
        # note igual en la vista previa y en la foto publicada.
        k = ruido_color / 100.0
        luz_y, cb, cr = imagen.convert("YCbCr").split()
        radio = 0.4 + (lado / 72.0) * k * k
        cb = cb.filter(ImageFilter.GaussianBlur(radio))
        cr = cr.filter(ImageFilter.GaussianBlur(radio))
        imagen = Image.merge("YCbCr", (luz_y, cb, cr)).convert("RGB")
    ruido = valores["ruido"]
    if ruido > 0:
        # Quita el grano con un suavizado que crece con la barra y con la foto,
        # para que el cambio se note igual en la vista previa y en la foto
        # publicada. En los bordes marcados manda la foto original.
        k = ruido / 100.0
        suave = imagen.filter(ImageFilter.MedianFilter(5))
        suave = suave.filter(
            ImageFilter.GaussianBlur(0.4 + (lado / 140.0) * k * k)
        )
        detalle = ImageChops.difference(imagen, suave).convert("L")
        mascara = detalle.point(
            lambda v, k=k: int(round(k * 255 * max(0.0, 1.0 - v / 80.0)))
        )
        imagen = Image.composite(suave, imagen, mascara)
    mascara_enfoque = valores["mascara_enfoque"]
    if mascara_enfoque > 0:
        # Focus mask: el umbral deja fuera las zonas planas; solo se afilan
        # los bordes y el detalle de la foto.
        k = mascara_enfoque / 100.0
        imagen = _afilar(
            imagen, max(1.2, lado / 380.0),
            int(round(80 + k * 220)), int(round(1 + k * 3)),
        )
    imagen = aplicar_mezclador(imagen, mezclador)
    imagen = aplicar_gradacion(imagen, gradacion)
    return aplicar_punto_color(imagen, punto_color)


def _auto_luz(imagen):
    """Brillo y contraste para los deslizadores, mirando el histograma.

    Estira las sombras y las luces hasta casi todo el rango y acerca la
    luz media al centro. Devuelve (brillo, contraste) de -100 a 100.
    """
    gris = ImageOps.grayscale(imagen)
    gris.thumbnail((256, 256), Image.Resampling.BILINEAR)
    hist = gris.histogram()
    total = float(sum(hist)) or 1.0

    def percentil(parte):
        acumulado = 0
        for valor, veces in enumerate(hist):
            acumulado += veces
            if acumulado >= total * parte:
                return valor
        return 255

    bajo = percentil(0.02)
    alto = percentil(0.98)
    if alto - bajo < 12:
        bajo, alto = 0, 255
    ganancia = 236.0 / max(1, alto - bajo)
    contraste = _numero_ajuste((ganancia - 1.0) * 220.0, -100, 100)
    factor_contraste = 1 + contraste / 220.0

    def media_con(brillo):
        """Luz media de la foto con ese brillo y el contraste elegido."""
        factor_brillo = 2 ** (brillo / 100.0)
        suma = 0.0
        for valor, veces in enumerate(hist):
            if not veces:
                continue
            v = min(255.0, valor * factor_brillo)
            v = (v - 128.0) * factor_contraste + 128.0
            suma += min(255.0, max(0.0, v)) * veces
        return suma / total

    # El brillo que más acerca la luz media al centro (126 de 255).
    minimo, maximo = -100.0, 100.0
    for _ in range(18):
        medio = (minimo + maximo) / 2.0
        if media_con(medio) < 126.0:
            minimo = medio
        else:
            maximo = medio
    brillo = _numero_ajuste((minimo + maximo) / 2.0, -100, 100)
    return brillo, contraste


@lru_cache(maxsize=4)
def _tabla_corte(limite, arriba):
    """Tabla de 256 valores: 255 si el canal pasa el corte y 0 si no."""
    return [
        255 if (valor >= limite if arriba else valor <= limite) else 0
        for valor in range(256)
    ]


def datos_histograma(imagen):
    """Histograma de la foto y % de luces y sombras cortadas."""
    rgb = imagen.convert("RGB")
    total = max(1, rgb.width * rgb.height)
    luz = rgb.convert("L").histogram()
    hist = rgb.histogram()
    rojo, verde, azul = rgb.split()
    corte_alto = _tabla_corte(HISTOGRAMA_LUCES, True)
    corte_bajo = _tabla_corte(HISTOGRAMA_SOMBRAS, False)
    altos = ImageChops.lighter(
        ImageChops.lighter(
            rojo.point(corte_alto), verde.point(corte_alto)
        ),
        azul.point(corte_alto),
    )
    bajos = ImageChops.darker(
        ImageChops.darker(
            rojo.point(corte_bajo), verde.point(corte_bajo)
        ),
        azul.point(corte_bajo),
    )
    return {
        "luz": luz,
        "rojo": hist[0:256],
        "verde": hist[256:512],
        "azul": hist[512:768],
        "luces": round(100.0 * altos.histogram()[255] / total, 1),
        "sombras": round(100.0 * bajos.histogram()[255] / total, 1),
    }


def texto_histograma(luces, sombras):
    """Aviso bajo el histograma: luces o sombras cortadas."""
    partes = []
    if luces >= HISTOGRAMA_AVISO:
        partes.append(f"Lights clipped: {luces:.1f}%")
    if sombras >= HISTOGRAMA_AVISO:
        partes.append(f"Shadows clipped: {sombras:.1f}%")
    if not partes:
        return "Lights and shadows are fine."
    return "  ·  ".join(partes)


def _mascara_vineta(lado=96):
    """Máscara de la viñeta: negra en el centro y blanca en las esquinas."""
    centro = (lado - 1) / 2.0
    radio = (centro * centro + centro * centro) ** 0.5
    datos = bytearray()
    for y in range(lado):
        for x in range(lado):
            distancia = ((x - centro) ** 2 + (y - centro) ** 2) ** 0.5 / radio
            parte = min(1.0, max(0.0, (distancia - 0.35) / 0.65))
            datos.append(int(round(255 * parte ** 1.8)))
    return Image.frombytes("L", (lado, lado), bytes(datos))


@lru_cache(maxsize=4)
def _mascara_fuga(lado=64):
    """Máscara de la fuga de luz: clara en la esquina de arriba a la derecha."""
    datos = bytearray()
    for y in range(lado):
        for x in range(lado):
            dx = (lado - 1 - x) / float(lado - 1)
            dy = y / float(lado - 1)
            distancia = (dx * dx + dy * dy) ** 0.5 / 1.41421356
            parte = max(0.0, 1.0 - distancia)
            datos.append(int(round(255 * parte ** 1.6)))
    return Image.frombytes("L", (lado, lado), bytes(datos))


@lru_cache(maxsize=4)
def _banda_prisma(lado=160, angulo=34):
    """Color del prisma: espectro diagonal que cubre toda la imagen."""
    rad = math.radians(angulo)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    maximo = (lado - 1) * (cos_a + sin_a)
    # Rampa diagonal directa: de 0 a 255 en todo el cuadro, sin bordes.
    datos = bytearray()
    for y in range(lado):
        for x in range(lado):
            avance = (x * cos_a + y * sin_a) / maximo
            datos.append(int(round(255 * min(1.0, max(0.0, avance)))))
    diagonal = Image.frombytes("L", (lado, lado), bytes(datos))
    # La máscara es blanca en todo el cuadro: el prisma cubre la foto.
    mascara = Image.new("L", (lado, lado), 255)
    canales = [
        diagonal.point(
            lambda v, fase=fase: int(
                round(127.5 + 127.5 * math.sin(
                    v / 255.0 * 6 * math.pi + fase
                ))
            )
        )
        for fase in (0.0, 2.0944, 4.1888)
    ]
    return mascara, Image.merge("RGB", canales)


def _capas_polvo(ancho, alto, k):
    """Mascaras de polvo claro y oscuro, como el de una foto vieja.

    Dibuja motas irregulares (algunas juntas, como en una foto guardada),
    fibras cortas y rayas finas con algo de curva. Se dibuja a mayor
    tamano y se achica, para que los bordes queden suaves. El azar es
    fijo: la misma foto da siempre el mismo polvo.
    """
    k = min(max(float(k), 0.0), 1.0)
    factor = min(2.0, 1600.0 / max(1, max(ancho, alto)))
    w = max(2, int(round(ancho * factor)))
    h = max(2, int(round(alto * factor)))
    base = max(1.0, float(min(w, h)))
    azar = random.Random(1977)
    clara = Image.new("L", (w, h), 0)
    oscura = Image.new("L", (w, h), 0)
    pincel_claro = ImageDraw.Draw(clara)
    pincel_oscuro = ImageDraw.Draw(oscura)

    # Algunas zonas tienen mas polvo, como las esquinas de una foto.
    grupos = [
        (azar.uniform(0, w), azar.uniform(0, h),
         azar.uniform(0.05, 0.13) * base)
        for _ in range(4)
    ]
    fuerza_alfa = 0.5 + 0.5 * k
    cantidad = int(round(40 + 420 * k))
    for _ in range(cantidad):
        if azar.random() < 0.45:
            gx, gy, gr = azar.choice(grupos)
            x = gx + azar.gauss(0.0, gr)
            y = gy + azar.gauss(0.0, gr)
        else:
            x = azar.uniform(0, w)
            y = azar.uniform(0, h)
        x = min(max(x, 1.0), w - 1.0)
        y = min(max(y, 1.0), h - 1.0)
        radio = max(0.6, base * (0.0015 + azar.random() ** 2.0 * 0.0055))
        lados = azar.randint(5, 9)
        giro = azar.uniform(0, 2 * math.pi)
        puntos = []
        for j in range(lados):
            angulo = giro + 2 * math.pi * j / lados
            lejos = radio * azar.uniform(0.65, 1.2)
            puntos.append((
                x + lejos * math.cos(angulo),
                y + lejos * math.sin(angulo),
            ))
        if azar.random() < 0.72:
            alfa = int(round(azar.randint(60, 170) * fuerza_alfa))
            pincel_claro.polygon(puntos, fill=alfa)
        else:
            alfa = int(round(azar.randint(55, 140) * fuerza_alfa))
            pincel_oscuro.polygon(puntos, fill=alfa)

    # Fibras cortas y finas, como pelusas de la funda.
    grosor = max(1, int(round(base * 0.002)))
    for _ in range(int(round(2 + 12 * k))):
        x0 = azar.uniform(0.05 * w, 0.95 * w)
        y0 = azar.uniform(0, h)
        largo = base * azar.uniform(0.02, 0.06)
        angulo = azar.uniform(0, 2 * math.pi)
        x2 = x0 + math.cos(angulo) * largo
        y2 = y0 + math.sin(angulo) * largo
        x1 = (x0 + x2) / 2 + azar.uniform(-0.45, 0.45) * largo
        y1 = (y0 + y2) / 2 + azar.uniform(-0.45, 0.45) * largo
        puntos = []
        for paso in range(10):
            t = paso / 9.0
            bx = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * x1 + t * t * x2
            by = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * y1 + t * t * y2
            puntos.append((bx, by))
        alfa = int(round(azar.randint(50, 120) * fuerza_alfa))
        pincel_claro.line(puntos, fill=alfa, width=grosor, joint="curve")

    # Rayas finas, casi verticales, con poca curva y opacidad cambiante.
    for _ in range(int(round(1 + 8 * k))):
        x0 = azar.uniform(0.06 * w, 0.94 * w)
        y0 = azar.uniform(-0.05 * h, 0.60 * h)
        largo = h * azar.uniform(0.10, 0.30) * (0.65 + 0.45 * k)
        deriva = azar.uniform(-0.02, 0.02) * w
        curva = azar.uniform(-0.007, 0.007) * w
        alfa = azar.randint(70, 150) * fuerza_alfa
        pasos = 18
        anterior = None
        for paso in range(pasos + 1):
            t = paso / float(pasos)
            x = x0 + deriva * t + curva * math.sin(math.pi * t)
            x += azar.uniform(-0.6, 0.6)
            y = y0 + largo * t
            if anterior is not None:
                tramo = alfa * (0.25 + 0.75 * math.sin(math.pi * t))
                tramo *= azar.uniform(0.55, 1.0)
                pincel_claro.line(
                    (anterior, (x, y)),
                    fill=int(round(min(255, tramo))), width=grosor,
                )
            anterior = (x, y)
    return (
        clara.resize((ancho, alto), Image.Resampling.LANCZOS),
        oscura.resize((ancho, alto), Image.Resampling.LANCZOS),
    )


def aplicar_efectos(imagen, efectos=None,
                    tono_sombras=TONO_SOMBRAS_DEFECTO,
                    tono_luces=TONO_LUCES_DEFECTO,
                    duo_negro=DUO_NEGRO_DEFECTO,
                    duo_claro=DUO_CLARO_DEFECTO,
                    pop_color=POP_COLOR_DEFECTO,
                    fuga_color=FUGA_COLOR_DEFECTO):
    """Aplica los efectos creativos de la vista previa.

    Cada valor va de 0 a 100, y 0 deja la foto igual. Los colores de
    Split tone, Duotone, Color pop y Light leak se eligen aparte.
    """
    if not isinstance(efectos, dict):
        return imagen
    valores = {
        clave: _numero_ajuste(efectos.get(clave, 0), 0, 100)
        for clave in EFECTOS_DEFECTO
    }
    if not any(valores.values()):
        return imagen
    ancho, alto = imagen.size
    lado = max(1, min(ancho, alto))
    resplandor = valores["resplandor"]
    if resplandor:
        radio = max(1.5, ancho / 90.0 + resplandor / 100.0 * ancho / 35.0)
        suave = imagen.filter(ImageFilter.GaussianBlur(radio))
        suave = ImageEnhance.Brightness(suave).enhance(1 + resplandor / 150.0)
        brillo = ImageChops.screen(imagen, suave)
        imagen = Image.blend(imagen, brillo, resplandor / 100.0 * 0.7)
    orton = valores["orton"]
    if orton:
        k = orton / 100.0
        suave = imagen.filter(ImageFilter.GaussianBlur(max(2.0, lado / 45.0)))
        suave = ImageEnhance.Brightness(suave).enhance(1 + 0.22 * k)
        mezcla = ImageChops.screen(imagen, suave)
        imagen = Image.blend(imagen, mezcla, 0.75 * k)
    duotono = valores["duotono"]
    if duotono:
        k = duotono / 100.0
        gris = ImageOps.grayscale(imagen)
        duo = ImageOps.colorize(
            gris,
            black=_rgb_hex(duo_negro, DUO_NEGRO_DEFECTO),
            white=_rgb_hex(duo_claro, DUO_CLARO_DEFECTO),
        )
        imagen = Image.blend(imagen, duo, k)
    split = valores["split_toning"]
    if split:
        k = min(1.0, split / 100.0 * 1.4)
        gris = imagen.convert("L")
        sombras = gris.point(
            lambda v, k=k: int(round(((1 - v / 255.0) ** 1.8) * 255 * k))
        )
        frio = ImageChops.multiply(
            imagen,
            Image.new(
                "RGB", imagen.size,
                _rgb_hex(tono_sombras, TONO_SOMBRAS_DEFECTO),
            ),
        )
        imagen = Image.composite(frio, imagen, sombras)
        calidas = gris.point(
            lambda v, k=k: int(round(((v / 255.0) ** 1.8) * 255 * k))
        )
        calido = ImageChops.screen(
            imagen,
            Image.new(
                "RGB", imagen.size,
                _rgb_hex(tono_luces, TONO_LUCES_DEFECTO),
            ),
        )
        imagen = Image.composite(calido, imagen, calidas)
    pop = valores["color_pop"]
    if pop:
        k = pop / 100.0
        rojo_c, verde_c, azul_c = _rgb_hex(pop_color, POP_COLOR_DEFECTO)
        tono_obj = colorsys.rgb_to_hsv(
            rojo_c / 255.0, verde_c / 255.0, azul_c / 255.0
        )[0] * 255.0

        def _cerca(x):
            distancia = abs(x - tono_obj)
            distancia = min(distancia, 256.0 - distancia)
            return int(round(
                255 * min(1.0, max(0.0, (34.0 - distancia) / 14.0))
            ))

        tono_hsv, saturacion_hsv, _valor = imagen.convert("HSV").split()
        # Los grises y los tonos lejanos al elegido se quedan sin color.
        mascara = ImageChops.multiply(
            tono_hsv.point(_cerca),
            saturacion_hsv.point(
                lambda x: int(round(
                    255 * min(1.0, max(0.0, (x - 28) / 40.0))
                ))
            ),
        )
        gris = ImageOps.grayscale(imagen).convert("RGB")
        con_pop = Image.composite(imagen, gris, mascara)
        imagen = Image.blend(imagen, con_pop, k)
    fuga = valores["fuga_luz"]
    if fuga:
        k = fuga / 100.0
        mascara = _mascara_fuga().resize(imagen.size, Image.Resampling.BICUBIC)
        mascara = mascara.point(lambda a, k=k: int(round(a * k * 0.9)))
        luz = Image.new(
            "RGB", imagen.size, _rgb_hex(fuga_color, FUGA_COLOR_DEFECTO)
        )
        con_fuga = ImageChops.screen(imagen, luz)
        imagen = Image.composite(con_fuga, imagen, mascara)
    aberracion = valores["aberracion"]
    if aberracion:
        k = aberracion / 100.0
        desplazamiento = max(1, int(round(ancho * 0.03 * k)))
        rojo, verde, azul = imagen.split()
        rojo = rojo.resize(
            (ancho + 2 * desplazamiento, alto + 2 * desplazamiento),
            Image.Resampling.BICUBIC,
        ).crop(
            (desplazamiento, desplazamiento,
             desplazamiento + ancho, desplazamiento + alto)
        )
        azul = azul.resize(
            (max(1, ancho - 2 * desplazamiento),
             max(1, alto - 2 * desplazamiento)),
            Image.Resampling.BICUBIC,
        ).resize((ancho, alto), Image.Resampling.BICUBIC)
        imagen = Image.merge("RGB", (rojo, verde, azul))
    tilt = valores["tilt_shift"]
    if tilt:
        k = tilt / 100.0
        radio = (1.5 + tilt / 5.0) * max(1.0, lado / 700.0)
        fondo = imagen.filter(ImageFilter.GaussianBlur(radio))
        mascara = Image.new("L", imagen.size, 255)
        dibujo = ImageDraw.Draw(mascara)
        dibujo.rectangle((0, alto * 0.36, ancho, alto * 0.64), fill=0)
        mascara = mascara.filter(
            ImageFilter.GaussianBlur(max(3.0, alto * 0.055))
        )
        mascara = mascara.point(lambda a, k=k: int(round(a * k)))
        imagen = Image.composite(fondo, imagen, mascara)
    prisma = valores["prisma"]
    if prisma:
        k = prisma / 100.0
        banda, color = _banda_prisma()
        banda = banda.resize(imagen.size, Image.Resampling.BICUBIC)
        color = color.resize(imagen.size, Image.Resampling.BICUBIC)
        con_prisma = Image.composite(
            ImageChops.screen(imagen, color), imagen, banda
        )
        imagen = Image.blend(imagen, con_prisma, k)
    vineta = valores["vineta"]
    if vineta:
        mascara = _mascara_vineta().resize(
            imagen.size, Image.Resampling.BICUBIC
        )
        fuerza = vineta / 100.0
        mascara = mascara.point(lambda a, k=fuerza: int(round(a * k)))
        negro = Image.new("RGB", imagen.size, (0, 0, 0))
        imagen = Image.composite(negro, imagen, mascara)
    grano = valores["grano"]
    if grano:
        sigma = 4 + grano * 0.14
        ruido = Image.effect_noise(imagen.size, sigma).convert("RGB")
        imagen = ImageChops.add(imagen, ruido, scale=1.0, offset=-128)
    vhs = valores["vhs"]
    if vhs:
        k = vhs / 100.0
        desplazamiento = max(1, int(round(ancho * 0.006 * k)))
        rojo, verde, azul = imagen.split()
        rojo = ImageChops.offset(rojo, desplazamiento, 0)
        azul = ImageChops.offset(azul, -desplazamiento, 0)
        imagen = Image.merge("RGB", (rojo, verde, azul))
        patron = bytes(
            int(round(255 - (78 * k if fila % 3 == 0 else 0)))
            for fila in range(alto)
        )
        lineas = Image.frombytes("L", (1, alto), patron).resize(
            imagen.size, Image.Resampling.NEAREST
        )
        imagen = ImageChops.multiply(
            imagen, Image.merge("RGB", (lineas, lineas, lineas))
        )
        ruido = Image.effect_noise(imagen.size, 6 + 16 * k).convert("RGB")
        ruido = ruido.point(
            lambda v, k=k: int(round(128 + (v - 128) * k))
        )
        imagen = ImageChops.add(imagen, ruido, scale=1.0, offset=-128)
        imagen = ImageEnhance.Color(imagen).enhance(1 - 0.18 * k)
    polvo = valores["polvo"]
    if polvo:
        clara, oscura = _capas_polvo(ancho, alto, polvo / 100.0)
        if clara.getbbox():
            luz = Image.new("RGB", imagen.size, (250, 244, 230))
            imagen = Image.composite(luz, imagen, clara)
        if oscura.getbbox():
            sombra = Image.new("RGB", imagen.size, (26, 22, 18))
            imagen = Image.composite(sombra, imagen, oscura)
    return imagen


def _encuadrar(imagen, zoom=1.0, centro_x=0.5, centro_y=0.5):
    """Recorta un pedazo interior según el zoom y el centro, y lo agranda."""
    try:
        zoom = min(max(float(zoom or 1.0), 1.0), 3.0)
    except (TypeError, ValueError):
        zoom = 1.0
    if zoom <= 1.0001:
        return imagen
    try:
        centro_x = min(max(float(centro_x), 0.0), 1.0)
        centro_y = min(max(float(centro_y), 0.0), 1.0)
    except (TypeError, ValueError):
        centro_x = centro_y = 0.5
    ancho, alto = imagen.size
    nuevo_ancho = max(1, int(round(ancho / zoom)))
    nuevo_alto = max(1, int(round(alto / zoom)))
    izq = int(round(centro_x * ancho - nuevo_ancho / 2))
    arriba = int(round(centro_y * alto - nuevo_alto / 2))
    izq = min(max(izq, 0), ancho - nuevo_ancho)
    arriba = min(max(arriba, 0), alto - nuevo_alto)
    recorte = imagen.crop((izq, arriba, izq + nuevo_ancho, arriba + nuevo_alto))
    if recorte.size == (ancho, alto):
        return recorte
    return recorte.resize((ancho, alto), Image.Resampling.LANCZOS)


def abrir_para_vista(ruta, maximo=VISTA_ORIGEN):
    """Abre la foto y la achica para la vista previa, sin cambiar su forma."""
    with Image.open(ruta) as original:
        try:
            original.draft("RGB", (maximo, maximo))
        except AttributeError:
            pass
        imagen = ImageOps.exif_transpose(original)
        imagen.thumbnail((maximo, maximo), Image.Resampling.LANCZOS)
        return imagen


def preset_valido(nombre):
    """Devuelve el nombre del preset si existe, o una cadena vacía."""
    nombre = str(nombre or "").strip()
    return nombre if nombre in PRESETS else ""


def componer_preset(ajustes=None, efectos=None, filtro="None",
                    preset="", intensidad_preset=100, bn_rojo=0, bn_azul=0):
    """Mezcla los deslizadores de la foto con un preset y su intensidad.

    El preset es una capa: sus valores se suman a los deslizadores, con la
    intensidad de 0 a 200 %. Devuelve (filtro, fuerza_filtro, ajustes,
    efectos, bn_rojo, bn_azul).
    """
    fuente_ajustes = ajustes if isinstance(ajustes, dict) else {}
    fuente_efectos = efectos if isinstance(efectos, dict) else {}
    base_ajustes = {
        clave: _numero_ajuste(fuente_ajustes.get(clave, 0), -100, 100)
        for clave in AJUSTES_DEFECTO
    }
    base_efectos = {
        clave: _numero_ajuste(fuente_efectos.get(clave, 0), 0, 100)
        for clave in EFECTOS_DEFECTO
    }
    if filtro not in FILTROS:
        filtro = "None"
    fuerza = 1.0
    bn_rojo = _numero_ajuste(bn_rojo, -100, 100)
    bn_azul = _numero_ajuste(bn_azul, -100, 100)
    nombre = preset_valido(preset)
    intensidad = _numero_ajuste(intensidad_preset, 0, 200, 100)
    if not nombre or intensidad <= 0:
        return filtro, fuerza, base_ajustes, base_efectos, bn_rojo, bn_azul
    k = intensidad / 100.0
    datos = PRESETS[nombre]
    for clave, valor in (datos.get("ajustes") or {}).items():
        if clave in base_ajustes:
            nuevo = base_ajustes[clave] + int(round(valor * k))
            base_ajustes[clave] = max(-100, min(100, nuevo))
    for clave, valor in (datos.get("efectos") or {}).items():
        if clave in base_efectos:
            nuevo = base_efectos[clave] + int(round(valor * k))
            base_efectos[clave] = max(0, min(100, nuevo))
    mezcla = datos.get("bn") or {}
    bn_rojo = max(-100, min(100, bn_rojo + int(round(mezcla.get("rojo", 0) * k))))
    bn_azul = max(-100, min(100, bn_azul + int(round(mezcla.get("azul", 0) * k))))
    filtro_preset = datos.get("filtro") or ""
    if filtro_preset and filtro == "None":
        filtro = filtro_preset
        # Con poca intensidad el filtro también se mezcla con la foto original.
        fuerza = min(1.0, k)
    return filtro, fuerza, base_ajustes, base_efectos, bn_rojo, bn_azul


def normalizar_edicion(datos):
    """Devuelve la edición completa de una foto, con valores seguros."""
    datos = datos if isinstance(datos, dict) else {}
    filtro = str(datos.get("filtro") or "None")
    if filtro not in FILTROS:
        filtro = "None"
    try:
        giro = int(round(float(datos.get("giro", 0)))) % 360
    except (TypeError, ValueError):
        giro = 0
    try:
        zoom = round(min(max(float(datos.get("zoom", 1.0)), 1.0), 3.0), 2)
    except (TypeError, ValueError):
        zoom = 1.0
    try:
        centro_x = float(datos.get("centro_x", 0.5))
    except (TypeError, ValueError):
        centro_x = 0.5
    try:
        centro_y = float(datos.get("centro_y", 0.5))
    except (TypeError, ValueError):
        centro_y = 0.5
    # Con zoom, el centro del recorte no puede salirse de la foto.
    limite = 0.5 / zoom
    centro_x = round(min(max(centro_x, limite), 1.0 - limite), 4)
    centro_y = round(min(max(centro_y, limite), 1.0 - limite), 4)
    datos_ajustes = datos.get("ajustes")
    if not isinstance(datos_ajustes, dict):
        datos_ajustes = {}
    datos_efectos = datos.get("efectos")
    if not isinstance(datos_efectos, dict):
        datos_efectos = {}
    relacion = str(datos.get("relacion") or "Original")
    if relacion not in RELACIONES:
        relacion = "Original"
    datos_bn = datos.get("bn_mezcla")
    if not isinstance(datos_bn, dict):
        datos_bn = {}
    datos_mezclador = datos.get("mezclador")
    if not isinstance(datos_mezclador, dict):
        datos_mezclador = {}
    datos_gradacion = datos.get("gradacion")
    if not isinstance(datos_gradacion, dict):
        datos_gradacion = {}
    datos_punto = datos.get("punto_color")
    if not isinstance(datos_punto, dict):
        datos_punto = {}
    return {
        "giro": giro,
        "voltear": bool(datos.get("voltear", False)),
        "enderezar": _numero_ajuste(datos.get("enderezar", 0), -15, 15),
        "perspectiva": _numero_ajuste(datos.get("perspectiva", 0), -100, 100),
        "relacion": relacion,
        "filtro": filtro,
        "zoom": zoom,
        "centro_x": centro_x,
        "centro_y": centro_y,
        "preset": preset_valido(datos.get("preset")),
        "intensidad_preset": _numero_ajuste(
            datos.get("intensidad_preset", 100), 0, 200, 100
        ),
        "bn_mezcla": {
            "rojo": _numero_ajuste(datos_bn.get("rojo", 0), -100, 100),
            "azul": _numero_ajuste(datos_bn.get("azul", 0), -100, 100),
        },
        "mezclador": {
            clave: {
                campo: _numero_ajuste(
                    (datos_mezclador.get(clave) or {}).get(campo, 0)
                    if isinstance(datos_mezclador.get(clave), dict) else 0,
                    -100, 100,
                )
                for campo, _texto in MEZCLA_CAMPOS
            }
            for clave, _texto, _centro in COLORES_MEZCLA
        },
        "gradacion": {
            **{
                zona: _color_hex(
                    datos_gradacion.get(zona), GRADACION_COLORES[zona]
                )
                for zona in GRADACION_COLORES
            },
            **{
                fuerza: _numero_ajuste(
                    datos_gradacion.get(fuerza, 0), 0, 100
                )
                for _zona, _texto, fuerza in ZONAS_GRADACION
            },
        },
        "punto_color": {
            "color": _color_hex(datos_punto.get("color"), ""),
            "tono": _numero_ajuste(datos_punto.get("tono", 0), -100, 100),
            "saturacion": _numero_ajuste(
                datos_punto.get("saturacion", 0), -100, 100
            ),
            "luminancia": _numero_ajuste(
                datos_punto.get("luminancia", 0), -100, 100
            ),
            "rango": _numero_ajuste(datos_punto.get("rango", 40), 0, 100),
        },
        "ajustes": {
            clave: _numero_ajuste(datos_ajustes.get(clave, 0), -100, 100)
            for clave in AJUSTES_DEFECTO
        },
        "efectos": {
            clave: _numero_ajuste(datos_efectos.get(clave, 0), 0, 100)
            for clave in EFECTOS_DEFECTO
        },
        "tono_sombras": _color_hex(
            datos.get("tono_sombras"), TONO_SOMBRAS_DEFECTO
        ),
        "tono_luces": _color_hex(datos.get("tono_luces"), TONO_LUCES_DEFECTO),
        "duo_negro": _color_hex(datos.get("duo_negro"), DUO_NEGRO_DEFECTO),
        "duo_claro": _color_hex(datos.get("duo_claro"), DUO_CLARO_DEFECTO),
        "pop_color": _color_hex(datos.get("pop_color"), POP_COLOR_DEFECTO),
        "fuga_color": _color_hex(datos.get("fuga_color"), FUGA_COLOR_DEFECTO),
        "bokeh": _numero_ajuste(datos.get("bokeh", 0), 0, 100),
        "suavizar_piel": _numero_ajuste(datos.get("suavizar_piel", 0), 0, 100),
    }


def parametros_sin_color(parametros):
    """Los mismos parametros con su encuadre, pero sin color ni efectos."""
    datos = dict(parametros)
    datos.update(
        filtro="None", ajustes=None, efectos=None, preset="",
        intensidad_preset=0, bn_mezcla={}, mezclador={}, gradacion={},
        punto_color={}, bokeh=0, suavizar_piel=0,
    )
    return datos


def parametros_sin_edicion(parametros):
    """Los mismos parametros de la foto con luz, color y efectos apagados."""
    datos = parametros_sin_color(parametros)
    datos.update(enderezar=0, perspectiva=0)
    return datos


def _mascara_piel(imagen):
    """Devuelve una máscara L con los pixeles de tono de piel."""
    y, cb, cr = imagen.convert("YCbCr").split()
    rango_cb = cb.point(lambda v: 255 if 77 <= v <= 127 else 0)
    rango_cr = cr.point(lambda v: 255 if 133 <= v <= 173 else 0)
    rango_y = y.point(lambda v: 255 if 50 <= v <= 240 else 0)
    return ImageChops.multiply(
        ImageChops.multiply(rango_cb, rango_cr), rango_y
    )
