"""Pruebas fijas de LightSeeAI: efectos, ajustes, borradores viejos, estilos,
export, ventana de exportar, Deshacer, publicar, auto post, actualizacion y
copias automaticas.

Solo usa Python, Pillow y tkinter. La ventana principal queda oculta y los
datos van a una carpeta temporal: no se toca nada real de la app.
Se ejecuta desde la carpeta del proyecto:

    python pruebas.py
"""

import hashlib
import json
import queue
import random
import shutil
import sys
import tempfile
import traceback
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageChops, ImageDraw, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publicar_instagram as pi  # noqa: E402
import instalador as ins  # noqa: E402
import empaquetar_lightroom as lr  # noqa: E402

EFECTOS_ESPERADOS = [
    "vineta", "grano", "resplandor", "fuga_luz", "split_toning",
    "tilt_shift", "aberracion", "orton", "duotono", "polvo",
    "color_pop", "prisma", "vhs",
]
AJUSTES_ESPERADOS = [
    "exposicion", "brillo", "contraste", "luces", "blancos", "sombras",
    "negros", "saturacion", "vibrance", "temperatura", "tinte", "matiz",
    "nitidez", "textura", "mascara_enfoque", "claridad", "dehaze",
    "ruido_color", "ruido",
]
CLAVES_EDICION = {
    "giro", "voltear", "enderezar", "perspectiva", "relacion", "filtro",
    "zoom", "centro_x", "centro_y", "preset", "intensidad_preset",
    "bn_mezcla", "mezclador", "gradacion", "punto_color", "ajustes",
    "efectos", "tono_sombras", "tono_luces", "duo_negro", "duo_claro",
    "pop_color", "fuga_color", "bokeh", "suavizar_piel",
}
CLAVES_MARCO = {
    "borde_blanco", "borde_color", "borde_grosor", "polaroid", "fondo",
    "firma_activa", "firma", "posicion", "firma_tamano", "firma_letra",
    "firma_opacidad", "firma_logo_activo", "firma_logo", "marco_tipo",
}

_foto_base = None


def foto_prueba():
    """Foto con degradado, bloques de color y ruido, para que todo se note."""
    global _foto_base
    if _foto_base is None:
        ancho, alto = 320, 240
        imagen = Image.new("RGB", (ancho, alto))
        for y in range(alto):
            for x in range(ancho):
                imagen.putpixel(
                    (x, y),
                    (int(255 * x / ancho), int(255 * y / alto),
                     200 - int(180 * x / ancho)),
                )
        dibujo = ImageDraw.Draw(imagen)
        for i in range(12):
            x = (i * 23) % (ancho - 40)
            y = (i * 37) % (alto - 30)
            dibujo.rectangle(
                (x, y, x + 35, y + 25),
                fill=((i * 70) % 256, (i * 120 + 40) % 256, (i * 190 + 80) % 256),
            )
        azar = random.Random(5)
        for _ in range(600):
            x, y = azar.randrange(ancho), azar.randrange(alto)
            imagen.putpixel(
                (x, y), (azar.randrange(256), azar.randrange(256),
                         azar.randrange(256))
            )
        _foto_base = imagen
    return _foto_base.copy()


def bytes_de(imagen):
    return imagen.tobytes()


def salidas_distintas(funcion, clave, valores=(30, 60, 100)):
    """Cuantas fotos distintas da un ajuste o efecto en la foto de prueba."""
    imagen = foto_prueba()
    salidas = {bytes_de(imagen)}
    for valor in valores:
        salidas.add(bytes_de(funcion(imagen, {clave: valor})))
    return len(salidas)


class PruebaEfectos(unittest.TestCase):
    """Los 13 efectos creativos de la vista previa."""

    def test_lista_de_efectos(self):
        self.assertEqual(list(pi.EFECTOS_DEFECTO), EFECTOS_ESPERADOS)
        self.assertEqual(len(pi.EFECTOS_DEFECTO), 13)
        for quitado in ("movimiento", "espejo", "poster"):
            self.assertNotIn(quitado, pi.EFECTOS_DEFECTO)

    def test_todo_en_cero_deja_la_foto_igual(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(
            bytes_de(pi.aplicar_efectos(imagen, pi.EFECTOS_DEFECTO)), base
        )
        self.assertEqual(bytes_de(pi.aplicar_efectos(imagen, None)), base)
        self.assertEqual(bytes_de(pi.aplicar_efectos(imagen, {})), base)
        self.assertEqual(bytes_de(pi.aplicar_efectos(imagen, "mal")), base)

    def test_cada_efecto_cambia_la_foto(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        for clave in EFECTOS_ESPERADOS:
            with self.subTest(efecto=clave):
                salida = pi.aplicar_efectos(imagen, {clave: 100})
                self.assertEqual(salida.size, imagen.size)
                self.assertEqual(salida.mode, "RGB")
                self.assertNotEqual(bytes_de(salida), base)

    def test_los_tres_efectos_quitados_no_hacen_nada(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        for clave in ("movimiento", "espejo", "poster", "inventado"):
            with self.subTest(clave=clave):
                salida = pi.aplicar_efectos(imagen, {clave: 100})
                self.assertEqual(bytes_de(salida), base)

    def test_valores_fuera_de_rango(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        cien = bytes_de(pi.aplicar_efectos(imagen, {"vineta": 100}))
        self.assertEqual(
            bytes_de(pi.aplicar_efectos(imagen, {"vineta": 500})), cien
        )
        self.assertEqual(
            bytes_de(pi.aplicar_efectos(imagen, {"vineta": -50})), base
        )
        self.assertEqual(
            bytes_de(pi.aplicar_efectos(imagen, {"vineta": "mal"})), base
        )

    def test_todos_los_efectos_juntos(self):
        imagen = foto_prueba()
        salida = pi.aplicar_efectos(
            imagen, {clave: 100 for clave in EFECTOS_ESPERADOS}
        )
        self.assertEqual(salida.size, imagen.size)
        self.assertEqual(salida.mode, "RGB")
        self.assertNotEqual(bytes_de(salida), bytes_de(imagen))

    def test_polvo_es_determinista_y_cambia_con_la_intensidad(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        suave = bytes_de(pi.aplicar_efectos(imagen, {"polvo": 40}))
        fuerte = bytes_de(pi.aplicar_efectos(imagen, {"polvo": 100}))
        self.assertNotEqual(suave, base)
        self.assertNotEqual(fuerte, base)
        self.assertNotEqual(fuerte, suave)
        self.assertEqual(
            bytes_de(pi.aplicar_efectos(imagen, {"polvo": 100})), fuerte
        )

    def test_polvo_cubre_poco_y_tiene_motas_claras_y_oscuras(self):
        clara, oscura = pi._capas_polvo(240, 180, 1.0)
        for capa in (clara, oscura):
            self.assertEqual(capa.mode, "L")
            self.assertEqual(capa.size, (240, 180))
        total = 240 * 180
        claro = list(clara.tobytes())
        oscuro = list(oscura.tobytes())
        self.assertTrue(any(valor > 0 for valor in claro))
        self.assertTrue(any(valor > 0 for valor in oscuro))
        self.assertLess(sum(1 for v in claro if v > 0), total * 0.15)
        self.assertLess(sum(1 for v in oscuro if v > 0), total * 0.15)

    def test_polvo_se_nota_en_una_foto(self):
        imagen = Image.new("RGB", (432, 432), (128, 128, 128))
        salida = pi.aplicar_efectos(imagen, {"polvo": 100})
        distintos = sum(
            a != b for a, b in zip(imagen.tobytes(), salida.tobytes())
        )
        self.assertGreater(distintos, len(imagen.tobytes()) * 0.05)

    def test_efectos_debiles_se_notan(self):
        imagen = foto_prueba()
        for clave, minimo in (
            ("aberracion", 1.5), ("split_toning", 2.0), ("tilt_shift", 2.0),
        ):
            with self.subTest(efecto=clave):
                salida = pi.aplicar_efectos(imagen, {clave: 100})
                cambio = ImageStat.Stat(ImageChops.difference(imagen, salida))
                self.assertGreater(sum(cambio.mean) / 3.0, minimo)

    def test_colores_de_efecto(self):
        self.assertEqual(set(pi.COLORES_EFECTO), set(pi.TITULOS_COLOR_EFECTO))
        self.assertEqual(pi.COLORES_EFECTO["tono_sombras"], pi.TONO_SOMBRAS_DEFECTO)
        self.assertEqual(pi.COLORES_EFECTO["tono_luces"], pi.TONO_LUCES_DEFECTO)
        self.assertEqual(pi.COLORES_EFECTO["duo_negro"], pi.DUO_NEGRO_DEFECTO)
        self.assertEqual(pi.COLORES_EFECTO["duo_claro"], pi.DUO_CLARO_DEFECTO)
        self.assertEqual(pi.COLORES_EFECTO["pop_color"], pi.POP_COLOR_DEFECTO)
        self.assertEqual(pi.COLORES_EFECTO["fuga_color"], pi.FUGA_COLOR_DEFECTO)
        for clave, color in pi.COLORES_EFECTO.items():
            with self.subTest(color=clave):
                self.assertRegex(color, r"^#[0-9a-f]{6}$")


class PruebaAjustes(unittest.TestCase):
    """Los 19 ajustes de luz y color."""

    def test_lista_de_ajustes(self):
        self.assertEqual(list(pi.AJUSTES_DEFECTO), AJUSTES_ESPERADOS)
        self.assertEqual(len(pi.AJUSTES_DEFECTO), 19)

    def test_todo_en_cero_deja_la_foto_igual(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(
            bytes_de(pi.aplicar_ajustes(imagen, pi.AJUSTES_DEFECTO)), base
        )
        self.assertEqual(bytes_de(pi.aplicar_ajustes(imagen, None)), base)
        self.assertEqual(bytes_de(pi.aplicar_ajustes(imagen, {})), base)
        self.assertEqual(bytes_de(pi.aplicar_ajustes(imagen, "mal")), base)

    def test_cada_ajuste_cambia_la_foto(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        for clave in AJUSTES_ESPERADOS:
            with self.subTest(ajuste=clave, valor=60):
                salida = pi.aplicar_ajustes(imagen, {clave: 60})
                self.assertEqual(salida.size, imagen.size)
                self.assertEqual(salida.mode, "RGB")
                self.assertNotEqual(bytes_de(salida), base)
        for clave in AJUSTES_ESPERADOS:
            with self.subTest(ajuste=clave, valor=-60):
                salida = pi.aplicar_ajustes(imagen, {clave: -60})
                if clave in ("ruido", "ruido_color", "mascara_enfoque"):
                    # Quitar ruido y el enfoque solo funcionan hacia la derecha.
                    self.assertEqual(bytes_de(salida), base)
                else:
                    self.assertNotEqual(bytes_de(salida), base)

    def test_ruido_color_se_nota_en_todo_el_rango(self):
        self.assertEqual(salidas_distintas(pi.aplicar_ajustes, "ruido_color"), 4)
        imagen = foto_prueba()
        salida = pi.aplicar_ajustes(imagen, {"ruido_color": 100})
        y0, cb0, cr0 = imagen.convert("YCbCr").split()
        y1, cb1, cr1 = salida.convert("YCbCr").split()
        luz = sum(ImageStat.Stat(ImageChops.difference(y0, y1)).mean)
        color = sum(ImageStat.Stat(ImageChops.difference(cb0, cb1)).mean)
        color += sum(ImageStat.Stat(ImageChops.difference(cr0, cr1)).mean)
        self.assertLess(luz, color)

    def test_ruido_se_nota_en_todo_el_rango(self):
        self.assertEqual(salidas_distintas(pi.aplicar_ajustes, "ruido"), 4)

    def test_blancos_se_nota_en_todo_el_rango(self):
        self.assertEqual(salidas_distintas(pi.aplicar_ajustes, "blancos"), 4)
        self.assertGreater(pi._curva_tono(180, blancos=100) - 180, 40)
        self.assertLess(abs(pi._curva_tono(40, blancos=100) - 40), 5)
        self.assertGreater(180 - pi._curva_tono(180, blancos=-100), 40)

    def test_ajustes_debiles_se_notan(self):
        imagen = foto_prueba()
        casos = (
            ("nitidez", 100), ("nitidez", -100),
            ("textura", 100), ("textura", -100),
            ("mascara_enfoque", 100), ("claridad", -100),
            ("negros", 100), ("negros", -100),
        )
        for clave, valor in casos:
            with self.subTest(ajuste=clave, valor=valor):
                salida = pi.aplicar_ajustes(imagen, {clave: valor})
                cambio = ImageStat.Stat(ImageChops.difference(imagen, salida))
                self.assertGreater(sum(cambio.mean) / 3.0, 1.0)
        for clave in ("nitidez", "textura", "negros"):
            with self.subTest(ajuste=clave, niveles=(30, 60, 100)):
                self.assertEqual(
                    salidas_distintas(pi.aplicar_ajustes, clave), 4
                )

    def test_valores_fuera_de_rango(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        maximo = bytes_de(pi.aplicar_ajustes(imagen, {"brillo": 100}))
        minimo = bytes_de(pi.aplicar_ajustes(imagen, {"brillo": -100}))
        self.assertEqual(
            bytes_de(pi.aplicar_ajustes(imagen, {"brillo": 500})), maximo
        )
        self.assertEqual(
            bytes_de(pi.aplicar_ajustes(imagen, {"brillo": -500})), minimo
        )
        self.assertEqual(
            bytes_de(pi.aplicar_ajustes(imagen, {"brillo": "mal"})), base
        )

    def test_auto_luz(self):
        imagen = foto_prueba()
        brillo, contraste = pi._auto_luz(imagen)
        self.assertIsInstance(brillo, int)
        self.assertIsInstance(contraste, int)
        self.assertGreaterEqual(brillo, -100)
        self.assertLessEqual(brillo, 100)
        self.assertGreaterEqual(contraste, -100)
        self.assertLessEqual(contraste, 100)


class PruebaPresets(unittest.TestCase):
    """Presets: looks listos, grupos, favoritos e intensidad (0 a 200 %)."""

    def test_tabla_de_presets(self):
        self.assertEqual(len(pi.PRESETS), 24)
        self.assertEqual(
            list(pi.PRESETS_GRUPOS),
            ["Colour", "Film", "B&W", "Landscape", "Portrait", "Style"],
        )
        for nombre, datos in pi.PRESETS.items():
            with self.subTest(preset=nombre):
                self.assertIn(datos["grupo"], pi.PRESETS_GRUPOS)
                for clave, valor in (datos.get("ajustes") or {}).items():
                    self.assertIn(clave, pi.AJUSTES_DEFECTO)
                    self.assertGreaterEqual(valor, -100)
                    self.assertLessEqual(valor, 100)
                for clave, valor in (datos.get("efectos") or {}).items():
                    self.assertIn(clave, pi.EFECTOS_DEFECTO)
                    self.assertGreaterEqual(valor, 0)
                    self.assertLessEqual(valor, 100)
                filtro = datos.get("filtro", "")
                self.assertTrue(filtro == "" or filtro in pi.FILTROS)
                for campo, valor in (datos.get("bn") or {}).items():
                    self.assertIn(campo, ("rojo", "azul"))
                    self.assertGreaterEqual(valor, -100)
                    self.assertLessEqual(valor, 100)
        for grupo in pi.PRESETS_GRUPOS:
            self.assertTrue(
                any(d["grupo"] == grupo for d in pi.PRESETS.values())
            )

    def test_vintage_slide_sin_polvo(self):
        efectos = pi.PRESETS["Vintage Slide"]["efectos"]
        self.assertNotIn("polvo", efectos)
        self.assertGreater(efectos.get("resplandor", 0), 0)
        self.assertGreater(efectos.get("grano", 0), 0)
        self.assertGreater(efectos.get("vineta", 0), 0)

    def test_preset_valido_y_valores_seguros(self):
        self.assertEqual(pi.preset_valido("Warm Glow"), "Warm Glow")
        self.assertEqual(pi.preset_valido(" No existe "), "")
        self.assertEqual(pi.preset_valido(None), "")
        self.assertEqual(
            pi.normalizar_edicion({"preset": "Warm Glow"})["preset"],
            "Warm Glow",
        )
        self.assertEqual(
            pi.normalizar_edicion({"preset": "Nope"})["preset"], ""
        )
        self.assertEqual(pi.normalizar_edicion({})["intensidad_preset"], 100)
        self.assertEqual(
            pi.normalizar_edicion({"intensidad_preset": 999})[
                "intensidad_preset"
            ],
            200,
        )
        self.assertEqual(
            pi.normalizar_edicion({"intensidad_preset": -5})[
                "intensidad_preset"
            ],
            0,
        )

    def test_cada_preset_cambia_la_foto(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        for nombre in pi.PRESETS:
            with self.subTest(preset=nombre):
                salida = pi.ajustar_imagen(
                    imagen, False, preset=nombre, intensidad_preset=100
                )
                self.assertEqual(salida.mode, "RGB")
                self.assertEqual(salida.size, imagen.size)
                self.assertNotEqual(bytes_de(salida), base)

    def test_intensidad_cero_deja_la_foto_igual(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        for nombre in ("Warm Glow", "High Contrast B&W", "Noir Drama"):
            with self.subTest(preset=nombre):
                salida = pi.ajustar_imagen(
                    imagen, False, preset=nombre, intensidad_preset=0
                )
                self.assertEqual(bytes_de(salida), base)

    def test_la_intensidad_se_suma_a_los_deslizadores(self):
        filtro, fuerza, ajustes, efectos, _br, _ba = pi.componer_preset(
            {"contraste": 10}, {"vineta": 5}, "None", "Warm Glow", 200
        )
        self.assertEqual(filtro, "None")
        self.assertEqual(fuerza, 1.0)
        self.assertEqual(ajustes["contraste"], 26)
        self.assertEqual(ajustes["exposicion"], 12)
        self.assertEqual(efectos["vineta"], 21)
        self.assertEqual(efectos["grano"], 12)
        # Preset que no existe: los deslizadores quedan igual.
        _f, _fu, ajustes, efectos, _br, _ba = pi.componer_preset(
            {"contraste": 1}, {}, "Warm", "No existe", 200
        )
        self.assertEqual(ajustes["contraste"], 1)
        self.assertEqual(efectos["grano"], 0)
        # Los valores se quedan dentro de su rango.
        _f, _fu, ajustes, efectos, _br, _ba = pi.componer_preset(
            {"contraste": 95}, {}, "None", "High Contrast B&W", 200
        )
        self.assertEqual(ajustes["contraste"], 100)

    def test_preset_en_blanco_y_negro(self):
        filtro, fuerza, ajustes, efectos, rojo, azul = pi.componer_preset(
            {}, {}, "None", "High Contrast B&W", 50
        )
        self.assertEqual(filtro, "B&W")
        self.assertAlmostEqual(fuerza, 0.5)
        self.assertEqual(rojo, 12)
        self.assertEqual(azul, -6)
        self.assertEqual(ajustes["contraste"], 12)
        self.assertEqual(efectos["grano"], 5)
        # Si el usuario ya eligio un filtro, se queda el suyo.
        filtro, fuerza, *_ = pi.componer_preset(
            {}, {}, "Sepia", "High Contrast B&W", 100
        )
        self.assertEqual(filtro, "Sepia")
        self.assertEqual(fuerza, 1.0)
        imagen = foto_prueba()
        gris = pi.ajustar_imagen(
            imagen, False, preset="High Contrast B&W", intensidad_preset=100
        )
        canal_r, canal_g, canal_b = gris.split()
        self.assertEqual(bytes_de(canal_r), bytes_de(canal_g))
        self.assertEqual(bytes_de(canal_g), bytes_de(canal_b))


class PruebaFiltroBN(unittest.TestCase):
    """Blanco y negro con mezclador de canales y filtro a medias."""

    def test_mezcla_de_canales_cambia_el_blanco_y_negro(self):
        imagen = foto_prueba()
        base = bytes_de(pi.aplicar_filtro(imagen, "B&W"))
        con_mezcla = pi.aplicar_filtro(imagen, "B&W", 60, -20)
        self.assertNotEqual(bytes_de(con_mezcla), base)
        canal_r, canal_g, canal_b = con_mezcla.split()
        self.assertEqual(bytes_de(canal_r), bytes_de(canal_g))
        self.assertEqual(bytes_de(canal_r), bytes_de(canal_b))
        self.assertEqual(
            bytes_de(pi.aplicar_filtro(imagen, "B&W", 0, 0)), base
        )

    def test_rojo_y_azul_pesan_mas(self):
        rojo = Image.new("RGB", (8, 8), (220, 20, 20))
        azul = Image.new("RGB", (8, 8), (20, 20, 220))
        neutro = pi.aplicar_filtro(rojo, "B&W", 0, 0).getpixel((0, 0))[0]
        mas_rojo = pi.aplicar_filtro(rojo, "B&W", 100, 0).getpixel((0, 0))[0]
        self.assertGreater(mas_rojo, neutro)
        neutro_azul = pi.aplicar_filtro(azul, "B&W", 0, 0).getpixel((0, 0))[0]
        mas_azul = pi.aplicar_filtro(azul, "B&W", 0, 100).getpixel((0, 0))[0]
        self.assertGreater(mas_azul, neutro_azul)
        self.assertEqual(
            bytes_de(pi.aplicar_filtro(rojo, "B&W", 100, 0)),
            bytes_de(pi.aplicar_filtro(rojo, "B&W", 500, 0)),
        )

    def test_filtro_a_medias_y_sin_filtro(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(
            bytes_de(pi.aplicar_filtro(imagen, "B&W", fuerza=0)), base
        )
        self.assertEqual(bytes_de(pi.aplicar_filtro(imagen, "None")), base)
        self.assertEqual(bytes_de(pi.aplicar_filtro(imagen, "No existe")), base)
        self.assertEqual(
            bytes_de(pi.aplicar_filtro(imagen, "No existe", fuerza=0.5)),
            base,
        )
        self.assertEqual(
            bytes_de(pi.aplicar_filtro(imagen, "B&W", fuerza="mal")),
            bytes_de(pi.aplicar_filtro(imagen, "B&W")),
        )
        entero = pi.aplicar_filtro(imagen, "Sepia")
        medio = pi.aplicar_filtro(imagen, "Sepia", fuerza=0.5)
        self.assertNotEqual(bytes_de(medio), bytes_de(entero))
        self.assertNotEqual(bytes_de(medio), base)


class PruebaColorNuevo(unittest.TestCase):
    """Mezclador de 8 colores, graduacion de 3 vias y Point colour."""

    def test_mezclador_ocho_colores(self):
        self.assertEqual(len(pi.COLORES_MEZCLA), 8)
        self.assertEqual(
            list(pi.normalizar_edicion({})["mezclador"]),
            [clave for clave, _texto, _centro in pi.COLORES_MEZCLA],
        )
        for _clave, _texto, centro in pi.COLORES_MEZCLA:
            self.assertTrue(0 <= centro < 256)
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(bytes_de(pi.aplicar_mezclador(imagen, None)), base)
        self.assertEqual(bytes_de(pi.aplicar_mezclador(imagen, {})), base)
        self.assertEqual(
            bytes_de(pi.aplicar_mezclador(
                imagen, pi.normalizar_edicion({})["mezclador"]
            )),
            base,
        )

    def test_cada_color_del_mezclador_cambia_su_muestra(self):
        for clave, _texto, centro in pi.COLORES_MEZCLA:
            muestra = Image.new(
                "HSV", (12, 12), (centro, 190, 190)
            ).convert("RGB")
            base = bytes_de(muestra)
            for campo in ("tono", "saturacion", "luminancia"):
                with self.subTest(color=clave, campo=campo):
                    salida = pi.aplicar_mezclador(
                        muestra, {clave: {campo: 60}}
                    )
                    self.assertEqual(salida.mode, "RGB")
                    self.assertEqual(salida.size, muestra.size)
                    self.assertNotEqual(bytes_de(salida), base)
        # Valores fuera de rango y basura.
        muestra = Image.new("HSV", (12, 12), (170, 190, 190)).convert("RGB")
        tope = bytes_de(pi.aplicar_mezclador(
            muestra, {"azul": {"saturacion": 100}}
        ))
        self.assertEqual(
            bytes_de(pi.aplicar_mezclador(
                muestra, {"azul": {"saturacion": 900}}
            )),
            tope,
        )
        self.assertEqual(
            bytes_de(pi.aplicar_mezclador(
                muestra, {"azul": {"saturacion": "mal"}}
            )),
            bytes_de(muestra),
        )

    def test_graduacion_de_tres_vias(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(bytes_de(pi.aplicar_gradacion(imagen, None)), base)
        self.assertEqual(bytes_de(pi.aplicar_gradacion(imagen, {})), base)
        self.assertEqual(
            bytes_de(pi.aplicar_gradacion(imagen, {"fuerza_sombras": 0})), base
        )
        for zona, _texto, fuerza in pi.ZONAS_GRADACION:
            with self.subTest(zona=zona):
                salida = pi.aplicar_gradacion(imagen, {fuerza: 60})
                self.assertEqual(salida.mode, "RGB")
                self.assertNotEqual(bytes_de(salida), base)
        # Cada zona trabaja en su parte de la luz y casi no toca las otras.
        oscuro = Image.new("RGB", (8, 8), (30, 30, 30))
        medio = Image.new("RGB", (8, 8), (128, 128, 128))
        claro = Image.new("RGB", (8, 8), (225, 225, 225))

        def diferencia(a, b):
            return max(
                abs(x - y) for x, y in zip(a.tobytes(), b.tobytes())
            )

        self.assertNotEqual(
            bytes_de(pi.aplicar_gradacion(oscuro, {"fuerza_sombras": 60})),
            bytes_de(oscuro),
        )
        self.assertNotEqual(
            bytes_de(pi.aplicar_gradacion(medio, {"fuerza_medios": 60})),
            bytes_de(medio),
        )
        self.assertNotEqual(
            bytes_de(pi.aplicar_gradacion(claro, {"fuerza_luces": 60})),
            bytes_de(claro),
        )
        self.assertLessEqual(
            diferencia(
                pi.aplicar_gradacion(claro, {"fuerza_sombras": 60}), claro
            ),
            2,
        )
        self.assertLessEqual(
            diferencia(
                pi.aplicar_gradacion(oscuro, {"fuerza_luces": 60}), oscuro
            ),
            2,
        )
        # Un color gris no cambia la foto (solo el redondeo de 1 nivel).
        gris = {
            "fuerza_sombras": 80, "fuerza_medios": 80, "fuerza_luces": 80,
            "sombras": "#808080", "medios": "#808080", "luces": "#808080",
        }
        salida = pi.aplicar_gradacion(imagen, gris)
        self.assertLessEqual(
            max(abs(a - b) for a, b in zip(salida.tobytes(), imagen.tobytes())),
            1,
        )
        tope = bytes_de(pi.aplicar_gradacion(imagen, {"fuerza_luces": 100}))
        self.assertEqual(
            bytes_de(pi.aplicar_gradacion(imagen, {"fuerza_luces": 900})),
            tope,
        )

    def test_punto_color(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(bytes_de(pi.aplicar_punto_color(imagen, None)), base)
        self.assertEqual(bytes_de(pi.aplicar_punto_color(imagen, {})), base)
        # Sin color elegido no hace nada.
        self.assertEqual(
            bytes_de(pi.aplicar_punto_color(imagen, {"saturacion": -100})), base
        )
        self.assertEqual(
            bytes_de(pi.aplicar_punto_color(
                imagen, {"color": "rojo", "saturacion": 50}
            )),
            base,
        )
        self.assertEqual(
            bytes_de(pi.aplicar_punto_color(
                imagen, {"color": "#ff0000", "saturacion": 0}
            )),
            base,
        )
        muestra = Image.new("HSV", (12, 12), (170, 200, 180)).convert("RGB")
        mbase = bytes_de(muestra)
        for campo in ("tono", "saturacion", "luminancia"):
            with self.subTest(campo=campo):
                salida = pi.aplicar_punto_color(
                    muestra, {"color": "#2a6fd9", campo: 60}
                )
                self.assertEqual(salida.mode, "RGB")
                self.assertNotEqual(bytes_de(salida), mbase)
        # Un color lejano al de la muestra no la cambia.
        self.assertEqual(
            bytes_de(pi.aplicar_punto_color(
                muestra, {"color": "#d94f3a", "saturacion": 60}
            )),
            mbase,
        )
        tope = bytes_de(pi.aplicar_punto_color(
            muestra, {"color": "#2a6fd9", "saturacion": 100}
        ))
        self.assertEqual(
            bytes_de(pi.aplicar_punto_color(
                muestra, {"color": "#2a6fd9", "saturacion": 900}
            )),
            tope,
        )

    def test_balance_de_blancos_desde_gris(self):
        self.assertEqual(pi._balance_desde_color(128, 128, 128), (0, 0))
        for color in ((150, 140, 110), (110, 130, 150), (140, 140, 120)):
            with self.subTest(color=color):
                temperatura, tinte = pi._balance_desde_color(*color)
                self.assertGreaterEqual(temperatura, -100)
                self.assertLessEqual(temperatura, 100)
                self.assertGreaterEqual(tinte, -100)
                self.assertLessEqual(tinte, 100)
                plano = Image.new("RGB", (8, 8), color)
                salida = pi.aplicar_ajustes(
                    plano, {"temperatura": temperatura, "tinte": tinte}
                ).getpixel((0, 0))
                self.assertLess(
                    max(salida) - min(salida), max(color) - min(color)
                )


class PruebaOkLch(unittest.TestCase):
    """sRGB a OkLCh y su uso en vibrance y Point Colour."""

    def test_valores_conocidos(self):
        # Valores de OkLCh para los primarios y los grises.
        casos = (
            ((255, 0, 0), 0.6280, 0.2577, 29.23),
            ((0, 255, 0), 0.8664, 0.2948, 142.50),
            ((0, 0, 255), 0.4520, 0.3132, 264.05),
        )
        for color, luz, croma, tono in casos:
            with self.subTest(color=color):
                l, c, h = pi._rgb_a_oklch(*color)
                self.assertAlmostEqual(l, luz, delta=0.001)
                self.assertAlmostEqual(c, croma, delta=0.001)
                self.assertAlmostEqual(h, tono, delta=0.1)
        blanco = pi._rgb_a_oklch(255, 255, 255)
        self.assertAlmostEqual(blanco[0], 1.0, delta=0.001)
        self.assertLess(blanco[1], 0.001)
        negro = pi._rgb_a_oklch(0, 0, 0)
        self.assertLess(negro[0], 0.001)
        self.assertLess(negro[1], 0.001)
        gris = pi._rgb_a_oklch(128, 128, 128)
        self.assertLess(gris[1], 0.001)
        self.assertGreater(gris[0], 0.55)
        self.assertLess(gris[0], 0.65)
        # Mas luz, mas claro.
        luces = [pi._rgb_a_oklch(n, n, n)[0] for n in (0, 64, 128, 192, 255)]
        self.assertEqual(luces, sorted(luces))

    def test_ida_y_vuelta(self):
        for r in (0, 51, 102, 153, 204, 255):
            for g in (0, 51, 102, 153, 204, 255):
                for b in (0, 51, 102, 153, 204, 255):
                    with self.subTest(color=(r, g, b)):
                        luz, croma, tono = pi._rgb_a_oklch(r, g, b)
                        for canal, vuelta in zip(
                            (r, g, b), pi._oklch_a_rgb(luz, croma, tono)
                        ):
                            self.assertLessEqual(abs(canal - vuelta), 1)

    def test_vibrance_sube_los_colores_apagados(self):
        apagado = Image.new("RGB", (8, 8), (120, 112, 105))
        vivo = Image.new("RGB", (8, 8), (230, 60, 40))
        luz, croma, tono = pi._rgb_a_oklch(120, 112, 105)
        salida = pi.aplicar_ajustes(apagado, {"vibrance": 60})
        l2, c2, h2 = pi._rgb_a_oklch(*salida.getpixel((4, 4)))
        self.assertGreater(c2, croma * 1.4)
        self.assertAlmostEqual(l2, luz, delta=0.02)
        self.assertLess(abs(h2 - tono), 4.0)
        # Un color ya vivo gana menos color que uno apagado.
        _, c_vivo, _ = pi._rgb_a_oklch(230, 60, 40)
        sal_vivo = pi.aplicar_ajustes(vivo, {"vibrance": 60})
        _, c_vivo2, _ = pi._rgb_a_oklch(*sal_vivo.getpixel((4, 4)))
        self.assertGreater(c_vivo2, c_vivo)
        self.assertLess(c_vivo2 / c_vivo, c2 / croma)

    def test_vibrance_baja_el_color(self):
        color = Image.new("RGB", (8, 8), (42, 111, 217))
        luz, croma, _ = pi._rgb_a_oklch(42, 111, 217)
        salida = pi.aplicar_ajustes(color, {"vibrance": -100})
        l2, c2, _ = pi._rgb_a_oklch(*salida.getpixel((4, 4)))
        self.assertAlmostEqual(c2 / croma, 0.45, delta=0.05)
        self.assertAlmostEqual(l2, luz, delta=0.02)

    def test_vibrance_cuida_la_piel(self):
        piel = Image.new("RGB", (8, 8), (220, 170, 140))
        self.assertEqual(pi._mascara_piel(piel).getextrema(), (255, 255))
        _, c_piel, _ = pi._rgb_a_oklch(220, 170, 140)
        viva = piel.filter(pi._lut_vibrance(60)).getpixel((4, 4))
        _, c_viva, _ = pi._rgb_a_oklch(*viva)
        salida = pi.aplicar_ajustes(piel, {"vibrance": 60})
        _, c_sal, _ = pi._rgb_a_oklch(*salida.getpixel((4, 4)))
        self.assertGreater(c_sal, c_piel)
        # En la piel el cambio queda en un 40 % del cambio normal.
        self.assertAlmostEqual(
            (c_sal - c_piel) / (c_viva - c_piel), 0.4, delta=0.05
        )

    def test_vibrance_no_toca_grises(self):
        gris = Image.new("RGB", (8, 8), (128, 128, 128))
        for valor in (80, -80):
            with self.subTest(vibrance=valor):
                self.assertEqual(
                    bytes_de(pi.aplicar_ajustes(gris, {"vibrance": valor})),
                    bytes_de(gris),
                )

    def test_punto_color_en_oklch(self):
        base = Image.new("RGB", (8, 8), (42, 111, 217))
        luz, croma, tono = pi._rgb_a_oklch(42, 111, 217)
        # Saturacion: cambia la croma y deja la luz y el tono.
        salida = pi.aplicar_punto_color(
            base, {"color": "#2a6fd9", "saturacion": -60}
        )
        l2, c2, h2 = pi._rgb_a_oklch(*salida.getpixel((4, 4)))
        self.assertAlmostEqual(l2, luz, delta=0.02)
        self.assertAlmostEqual(c2 / croma, 0.4, delta=0.05)
        self.assertLess(abs(h2 - tono), 3.0)
        # Tono: gira unos 21 grados con +50 y conserva la luz.
        salida = pi.aplicar_punto_color(
            base, {"color": "#2a6fd9", "tono": 50}
        )
        l3, _, h3 = pi._rgb_a_oklch(*salida.getpixel((4, 4)))
        self.assertAlmostEqual((h3 - tono) % 360, 21.0, delta=1.0)
        self.assertAlmostEqual(l3, luz, delta=0.02)
        # Luminancia: sube o baja la luz y conserva el tono.
        for valor, factor in ((50, 1.2), (-50, 0.7)):
            with self.subTest(luminancia=valor):
                salida = pi.aplicar_punto_color(
                    base, {"color": "#2a6fd9", "luminancia": valor}
                )
                l4, _, h4 = pi._rgb_a_oklch(*salida.getpixel((4, 4)))
                self.assertAlmostEqual(l4, luz * factor, delta=0.03)
                self.assertLess(abs(h4 - tono), 3.0)

    def test_punto_color_rango(self):
        base = Image.new("RGB", (8, 8), (42, 111, 217))
        tono = pi._rgb_a_oklch(42, 111, 217)[2]
        vecino = pi._oklch_a_rgb(0.5579, 0.1768, tono + 50.0)
        color = "#%02x%02x%02x" % vecino
        lejos = pi.aplicar_punto_color(
            base, {"color": color, "saturacion": -60, "rango": 0}
        )
        self.assertEqual(bytes_de(lejos), bytes_de(base))
        cerca = pi.aplicar_punto_color(
            base, {"color": color, "saturacion": -60, "rango": 100}
        )
        self.assertNotEqual(bytes_de(cerca), bytes_de(base))

    def test_punto_color_no_toca_grises(self):
        gris = Image.new("RGB", (8, 8), (128, 128, 128))
        for datos in (
            {"color": "#808080", "saturacion": -100},
            {"color": "#808080", "tono": 60, "luminancia": 60},
        ):
            with self.subTest(datos=datos):
                self.assertEqual(
                    bytes_de(pi.aplicar_punto_color(gris, datos)),
                    bytes_de(gris),
                )
        # En una foto con gris y azul, solo cambia el azul.
        mixta = Image.new("RGB", (16, 8), (128, 128, 128))
        mixta.paste((42, 111, 217), (8, 0, 16, 8))
        salida = pi.aplicar_punto_color(
            mixta, {"color": "#2a6fd9", "saturacion": -100}
        )
        self.assertEqual(salida.getpixel((4, 4)), (128, 128, 128))
        r, g, b = salida.getpixel((12, 4))
        self.assertLessEqual(max(r, g, b) - min(r, g, b), 3)
        # Elegir un gris como color no cambia una foto con color.
        self.assertEqual(
            bytes_de(pi.aplicar_punto_color(
                mixta, {"color": "#808080", "saturacion": -100}
            )),
            bytes_de(mixta),
        )

    def test_tabla_3d_fiel_al_calculo(self):
        # La tabla 3D (rapida) sigue de cerca el calculo pixel a pixel.
        colores = [
            (r, g, b)
            for r in (30, 130, 230)
            for g in (40, 140, 240)
            for b in (50, 150, 250)
        ] + [(n, n, n) for n in (0, 64, 128, 200, 255)]
        fila = Image.new("RGB", (len(colores), 1))
        fila.putdata(colores)

        def error(tabla, exacta):
            datos = fila.filter(tabla).tobytes()
            peor = 0
            total = 0
            for i, color in enumerate(colores):
                esperado = exacta(*(c / 255.0 for c in color))
                for canal, real in enumerate(datos[i * 3:i * 3 + 3]):
                    diferencia = abs(
                        real - int(round(esperado[canal] * 255))
                    )
                    peor = max(peor, diferencia)
                    total += diferencia
            return total / (len(colores) * 3), peor

        def vibrance_exacta(k):
            def cambiar(r, g, b):
                luz, croma, tono = pi._srgb_a_oklch(r, g, b)
                if croma <= 1e-4:
                    return r, g, b
                if k > 0:
                    nueva = croma + k * 1.15 * croma * (1.0 - croma / 0.30)
                else:
                    nueva = croma * (1.0 + k * 0.55)
                return pi._oklch_a_srgb(luz, max(0.0, nueva), tono)

            return cambiar

        def punto_exacto(tono_ref, k_tono, k_sat, k_lum, rango):
            k_luz = 0.40 if k_lum > 0 else 0.60
            ancho = 8.5 + rango * 0.6

            def cambiar(r, g, b):
                luz, croma, tono_px = pi._srgb_a_oklch(r, g, b)
                distancia = abs(tono_px - tono_ref)
                distancia = min(distancia, 360.0 - distancia)
                peso = 1.0
                if distancia > ancho:
                    peso = 1.0 - (distancia - ancho) / 17.0
                if peso <= 0.0:
                    return r, g, b
                if croma < 0.05:
                    peso *= croma / 0.05
                    if peso <= 0.0:
                        return r, g, b
                luz2 = min(1.0, max(0.0, luz * (1.0 + k_luz * k_lum)))
                nr, ng, nb = pi._oklch_a_srgb(
                    luz2, max(0.0, croma * (1.0 + k_sat)),
                    tono_px + k_tono * 42.0,
                )
                return (
                    r + peso * (nr - r), g + peso * (ng - g),
                    b + peso * (nb - b),
                )

            return cambiar

        for nombre, tabla, exacta in (
            ("vibrance", pi._lut_vibrance(60), vibrance_exacta(0.6)),
            ("vibrance negativa", pi._lut_vibrance(-60),
             vibrance_exacta(-0.6)),
            ("punto color", pi._lut_punto_color(259.1, 30, -40, 20, 55),
             punto_exacto(259.1, 0.3, -0.4, 0.2, 55)),
        ):
            with self.subTest(tabla=nombre):
                media, peor = error(tabla, exacta)
                self.assertLess(media, 1.0)
                self.assertLessEqual(peor, 8)

    def test_tabla_se_guarda_para_repetir(self):
        self.assertIs(pi._lut_vibrance(25), pi._lut_vibrance(25))
        self.assertIsNot(pi._lut_vibrance(25), pi._lut_vibrance(30))
        self.assertIs(
            pi._lut_punto_color(259.1, 10, 20, 30, 40),
            pi._lut_punto_color(259.1, 10, 20, 30, 40),
        )
        self.assertIsNot(
            pi._lut_punto_color(259.1, 10, 20, 30, 40),
            pi._lut_punto_color(259.1, 10, 20, 30, 50),
        )


class PruebaTonoGuiado(unittest.TestCase):
    """Luces y sombras con filtro guiado (sin halos) y detalle nuevo."""

    def test_filtro_guiado(self):
        gris = foto_prueba().convert("L")
        suave = pi._filtro_guiado(gris, radio=6, eps=420.0)
        self.assertEqual(suave.size, gris.size)
        self.assertEqual(suave.mode, "L")
        self.assertNotEqual(bytes_de(suave), bytes_de(gris))
        # Una imagen de un solo color queda igual.
        plano = Image.new("L", (40, 30), 90)
        self.assertEqual(bytes_de(pi._filtro_guiado(plano)), bytes_de(plano))
        # Un borde nitido no se cruza: cada lado conserva su luz (sin halos).
        borde = Image.new("L", (64, 16), 40)
        borde.paste(200, (32, 0, 64, 16))
        suave = pi._filtro_guiado(borde, radio=8, eps=420.0)
        self.assertEqual(suave.getpixel((10, 8)), 40)
        self.assertEqual(suave.getpixel((54, 8)), 200)
        self.assertLessEqual(suave.getpixel((30, 8)), 60)
        self.assertGreaterEqual(suave.getpixel((34, 8)), 180)

    def test_tono_local(self):
        imagen = foto_prueba()
        base = bytes_de(imagen)
        self.assertEqual(bytes_de(pi._tono_local(imagen)), base)
        for valores in (
            {"luces": 60}, {"luces": -60}, {"blancos": 60},
            {"blancos": -60}, {"sombras": 60}, {"sombras": -60},
            {"negros": 60}, {"negros": -60},
        ):
            with self.subTest(valores=valores):
                salida = pi._tono_local(imagen, **valores)
                self.assertEqual(salida.mode, "RGB")
                self.assertEqual(salida.size, imagen.size)
                self.assertNotEqual(bytes_de(salida), base)
        # En un borde nitido, la zona oscura junto a la luz no se oscurece
        # de mas: luces y sombras no hacen halos.
        borde = Image.new("RGB", (80, 40), (40, 40, 40))
        borde.paste((200, 200, 200), (40, 0, 80, 40))
        salida = pi._tono_local(borde, luces=-80)
        for x in range(30, 40):
            with self.subTest(x=x):
                self.assertLessEqual(
                    abs(salida.getpixel((x, 20))[0] - 40), 3
                )
        self.assertLess(salida.getpixel((60, 20))[0], 190)

    def test_curva_de_tono(self):
        self.assertEqual(pi._curva_tono(100), 100.0)
        self.assertGreater(pi._curva_tono(30, sombras=50), 30.0)
        self.assertLess(pi._curva_tono(225, luces=-50), 225.0)
        self.assertGreater(pi._curva_tono(230, blancos=50), 230.0)
        self.assertLess(pi._curva_tono(230, blancos=-50), 230.0)

    def test_exposicion_es_un_paso_de_luz(self):
        gris = Image.new("RGB", (8, 8), (128, 128, 128))
        q = lambda valor: pi.aplicar_ajustes(  # noqa: E731
            gris, {"exposicion": valor}
        ).getpixel((0, 0))[0]
        self.assertEqual(q(0), 128)
        self.assertGreater(q(50), 170)
        self.assertLess(q(-50), 100)
        self.assertEqual(q(999), q(100))
        self.assertEqual(q(-999), q(-100))


class PruebaBorradoresViejos(unittest.TestCase):
    """Lectura de borradores de versiones viejas y valores seguros."""

    def test_borrador_vacio_o_raro(self):
        for datos in (None, {}, "mal", [], 7):
            with self.subTest(datos=datos):
                edicion = pi.normalizar_edicion(datos)
                self.assertEqual(set(edicion), CLAVES_EDICION)
                self.assertEqual(edicion["giro"], 0)
                self.assertEqual(edicion["voltear"], False)
                self.assertEqual(edicion["enderezar"], 0)
                self.assertEqual(edicion["perspectiva"], 0)
                self.assertEqual(edicion["relacion"], "Original")
                self.assertEqual(edicion["filtro"], "None")
                self.assertEqual(edicion["zoom"], 1.0)
                self.assertEqual(edicion["centro_x"], 0.5)
                self.assertEqual(edicion["centro_y"], 0.5)
                self.assertEqual(edicion["bokeh"], 0)
                self.assertEqual(edicion["suavizar_piel"], 0)
                self.assertEqual(list(edicion["ajustes"]), AJUSTES_ESPERADOS)
                self.assertTrue(all(v == 0 for v in edicion["ajustes"].values()))
                self.assertEqual(list(edicion["efectos"]), EFECTOS_ESPERADOS)
                self.assertTrue(all(v == 0 for v in edicion["efectos"].values()))
                self.assertEqual(edicion["tono_sombras"], pi.TONO_SOMBRAS_DEFECTO)
                self.assertEqual(edicion["tono_luces"], pi.TONO_LUCES_DEFECTO)
                self.assertEqual(edicion["duo_negro"], pi.DUO_NEGRO_DEFECTO)
                self.assertEqual(edicion["duo_claro"], pi.DUO_CLARO_DEFECTO)
                self.assertEqual(edicion["pop_color"], pi.POP_COLOR_DEFECTO)
                self.assertEqual(edicion["fuga_color"], pi.FUGA_COLOR_DEFECTO)

    def test_borrador_viejo_con_efectos_quitados(self):
        viejo = {
            "filtro": "Sepia",
            "giro": 450,
            "voltear": 1,
            "enderezar": 99,
            "perspectiva": -999,
            "relacion": "3:2",
            "zoom": 9,
            "centro_x": 5,
            "centro_y": -3,
            "ajustes": {"brillo": 150, "contraste": -150, "raro": 5},
            "efectos": {
                "movimiento": 100, "espejo": 80, "poster": 60,
                "vineta": 50, "prisma": 500, "raro": 70,
            },
            "tono_sombras": "rojo",
            "tono_luces": "#ABCDEF",
            "duo_negro": "#123456",
            "duo_claro": "zzz",
            "pop_color": "#GGGGGG",
            "fuga_color": "#010203",
            "bokeh": 200,
            "suavizar_piel": -4,
        }
        # Así se lee de un borrador guardado en JSON.
        datos = json.loads(json.dumps(viejo))
        edicion = pi.normalizar_edicion(datos)
        self.assertEqual(set(edicion), CLAVES_EDICION)
        self.assertEqual(edicion["filtro"], "Sepia")
        self.assertEqual(edicion["giro"], 90)
        self.assertIs(edicion["voltear"], True)
        self.assertEqual(edicion["enderezar"], 15)
        self.assertEqual(edicion["perspectiva"], -100)
        self.assertEqual(edicion["relacion"], "Original")
        self.assertEqual(edicion["zoom"], 3.0)
        self.assertEqual(edicion["centro_x"], 0.8333)
        self.assertEqual(edicion["centro_y"], 0.1667)
        self.assertEqual(edicion["ajustes"]["brillo"], 100)
        self.assertEqual(edicion["ajustes"]["contraste"], -100)
        self.assertNotIn("raro", edicion["ajustes"])
        self.assertEqual(list(edicion["efectos"]), EFECTOS_ESPERADOS)
        for quitado in ("movimiento", "espejo", "poster", "raro"):
            self.assertNotIn(quitado, edicion["efectos"])
        self.assertEqual(edicion["efectos"]["vineta"], 50)
        self.assertEqual(edicion["efectos"]["prisma"], 100)
        self.assertEqual(edicion["tono_sombras"], pi.TONO_SOMBRAS_DEFECTO)
        self.assertEqual(edicion["tono_luces"], "#abcdef")
        self.assertEqual(edicion["duo_negro"], "#123456")
        self.assertEqual(edicion["duo_claro"], pi.DUO_CLARO_DEFECTO)
        self.assertEqual(edicion["pop_color"], pi.POP_COLOR_DEFECTO)
        self.assertEqual(edicion["fuga_color"], "#010203")
        self.assertEqual(edicion["bokeh"], 100)
        self.assertEqual(edicion["suavizar_piel"], 0)

    def test_giros_y_valores_extremos(self):
        self.assertEqual(pi.normalizar_edicion({"giro": -90})["giro"], 270)
        self.assertEqual(pi.normalizar_edicion({"giro": 360})["giro"], 0)
        self.assertEqual(pi.normalizar_edicion({"giro": 720})["giro"], 0)
        self.assertEqual(pi.normalizar_edicion({"zoom": 0.2})["zoom"], 1.0)
        self.assertEqual(pi.normalizar_edicion({"zoom": 2.555})["zoom"], 2.56)
        self.assertEqual(pi.normalizar_edicion({"enderezar": -99})["enderezar"], -15)
        self.assertEqual(pi.normalizar_edicion({"perspectiva": 999})["perspectiva"], 100)
        self.assertEqual(
            pi.normalizar_edicion({"relacion": "9:16"})["relacion"], "9:16"
        )
        self.assertEqual(pi.normalizar_edicion({"filtro": "Noir"})["filtro"], "Noir")
        self.assertEqual(
            pi.normalizar_edicion({"filtro": "No existe"})["filtro"], "None"
        )
        self.assertEqual(
            pi.normalizar_edicion({"bokeh": -5})["bokeh"], 0
        )
        self.assertEqual(
            pi.normalizar_edicion({"suavizar_piel": 300})["suavizar_piel"], 100
        )

    def test_tipos_raros_de_borrador(self):
        edicion = pi.normalizar_edicion({
            "giro": "90",
            "ajustes": {"brillo": "50", "contraste": None},
            "efectos": {"vineta": 30.6},
            "centro_x": "no es número",
            "ajustes_extra": {"x": 1},
        })
        self.assertEqual(edicion["giro"], 90)
        self.assertEqual(edicion["ajustes"]["brillo"], 50)
        self.assertEqual(edicion["ajustes"]["contraste"], 0)
        self.assertEqual(edicion["efectos"]["vineta"], 31)
        self.assertEqual(edicion["centro_x"], 0.5)
        edicion = pi.normalizar_edicion({"ajustes": "mal", "efectos": [1, 2]})
        self.assertTrue(all(v == 0 for v in edicion["ajustes"].values()))
        self.assertTrue(all(v == 0 for v in edicion["efectos"].values()))

    def test_borrador_valido_se_conserva(self):
        valido = {
            "giro": 270, "voltear": True, "enderezar": 4, "perspectiva": 20,
            "relacion": "4:5", "filtro": "Warm", "zoom": 1.5,
            "centro_x": 0.4, "centro_y": 0.6,
            "ajustes": {
                "exposicion": 5, "brillo": 10, "contraste": -20, "luces": 30,
                "blancos": -12, "sombras": -10, "negros": 5,
                "saturacion": 15, "vibrance": 25, "temperatura": -8,
                "tinte": 6, "matiz": 12, "nitidez": 40, "textura": 20,
                "mascara_enfoque": 25, "claridad": 18, "dehaze": 22,
                "ruido_color": 30, "ruido": 35,
            },
            "efectos": {"vineta": 20, "prisma": 45, "vhs": 15},
            "tono_sombras": "#112233", "tono_luces": "#445566",
            "duo_negro": "#010203", "duo_claro": "#fafafa",
            "pop_color": "#ff0000", "fuga_color": "#00ff00",
            "bokeh": 30, "suavizar_piel": 40,
            "preset": "Warm Glow", "intensidad_preset": 120,
            "bn_mezcla": {"rojo": 25, "azul": -15},
            "mezclador": {
                "azul": {"tono": 5, "saturacion": 40, "luminancia": -10},
            },
            "gradacion": {
                "sombras": "#112233", "fuerza_sombras": 30,
                "fuerza_luces": 45,
            },
            "punto_color": {
                "color": "#d94f3a", "tono": 10, "saturacion": -50,
                "luminancia": 20, "rango": 55,
            },
        }
        edicion = pi.normalizar_edicion(valido)
        for clave in ("giro", "voltear", "enderezar", "perspectiva", "relacion",
                      "filtro", "zoom", "centro_x", "centro_y", "tono_sombras",
                      "tono_luces", "duo_negro", "duo_claro", "pop_color",
                      "fuga_color", "bokeh", "suavizar_piel", "preset",
                      "intensidad_preset"):
            with self.subTest(clave=clave):
                self.assertEqual(edicion[clave], valido[clave])
        self.assertEqual(edicion["ajustes"], valido["ajustes"])
        for clave, valor in valido["efectos"].items():
            self.assertEqual(edicion["efectos"][clave], valor)
        self.assertEqual(edicion["bn_mezcla"], valido["bn_mezcla"])
        self.assertEqual(
            edicion["mezclador"]["azul"], valido["mezclador"]["azul"]
        )
        self.assertEqual(
            edicion["mezclador"]["rojo"],
            {"tono": 0, "saturacion": 0, "luminancia": 0},
        )
        self.assertEqual(edicion["gradacion"]["sombras"], "#112233")
        self.assertEqual(edicion["gradacion"]["fuerza_sombras"], 30)
        self.assertEqual(edicion["gradacion"]["fuerza_luces"], 45)
        self.assertEqual(
            edicion["gradacion"]["medios"], pi.GRADACION_COLORES["medios"]
        )
        self.assertEqual(edicion["punto_color"], valido["punto_color"])


class PruebaEstilos(unittest.TestCase):
    """Estilos guardados: edición, marco, color y firma."""

    def test_estilo_viejo_solo_cambia_la_edicion(self):
        viejo = {"filtro": "Sepia", "efectos": {"vineta": 40}, "giro": 90}
        estilo = pi.normalizar_estilo(json.loads(json.dumps(viejo)))
        self.assertEqual(set(estilo), {"edicion", "marco"})
        self.assertIsNone(estilo["marco"])
        self.assertEqual(set(estilo["edicion"]), CLAVES_EDICION)
        self.assertEqual(estilo["edicion"]["filtro"], "Sepia")
        self.assertEqual(estilo["edicion"]["giro"], 90)
        self.assertEqual(estilo["edicion"]["efectos"]["vineta"], 40)
        self.assertEqual(estilo["edicion"]["efectos"]["prisma"], 0)

    def test_estilo_con_marco_y_firma(self):
        estilo = pi.normalizar_estilo({
            "edicion": {
                "filtro": "Vivid", "relacion": "1:1",
                "efectos": {"prisma": 60, "color_pop": 20},
                "tono_sombras": "#aabbcc",
            },
            "marco": {
                "borde_blanco": False, "borde_color": "#112233",
                "borde_grosor": 45, "polaroid": True, "fondo": "Blurred photo",
                "firma_activa": True, "firma": "  Ana  ",
                "posicion": "Arriba izquierda", "firma_tamano": "Large",
                "firma_letra": "Georgia", "firma_opacidad": 0.6,
                "firma_logo_activo": True,
                "firma_logo": r"C:\fotos\firma.png",
            },
        })
        self.assertEqual(estilo["edicion"]["filtro"], "Vivid")
        self.assertEqual(estilo["edicion"]["relacion"], "1:1")
        self.assertEqual(estilo["edicion"]["efectos"]["prisma"], 60)
        self.assertEqual(estilo["edicion"]["tono_sombras"], "#aabbcc")
        marco = estilo["marco"]
        self.assertEqual(set(marco), CLAVES_MARCO)
        self.assertIs(marco["borde_blanco"], False)
        self.assertEqual(marco["borde_color"], "#112233")
        self.assertEqual(marco["borde_grosor"], 45)
        self.assertIs(marco["polaroid"], True)
        self.assertEqual(marco["fondo"], "Blurred photo")
        self.assertIs(marco["firma_activa"], True)
        self.assertEqual(marco["firma"], "Ana")
        self.assertEqual(marco["posicion"], "Top left")
        self.assertEqual(marco["firma_tamano"], "Large")
        self.assertEqual(marco["firma_letra"], "Georgia")
        self.assertAlmostEqual(marco["firma_opacidad"], 0.6)
        self.assertIs(marco["firma_logo_activo"], True)
        self.assertEqual(marco["firma_logo"], r"C:\fotos\firma.png")

    def test_marco_con_valores_malos(self):
        marco = pi.normalizar_marco({
            "borde_blanco": 1, "borde_color": "rojo", "borde_grosor": 500,
            "polaroid": 0, "fondo": "Estrellas",
            "firma_activa": 1, "firma": None,
            "posicion": "En el centro", "firma_tamano": "Enorme",
            "firma_letra": "Comic Sans", "firma_opacidad": 9,
            "firma_logo_activo": 1, "firma_logo": 123,
        })
        self.assertEqual(set(marco), CLAVES_MARCO)
        self.assertIs(marco["borde_blanco"], True)
        self.assertEqual(marco["borde_color"], "#ffffff")
        self.assertEqual(marco["borde_grosor"], 100)
        self.assertIs(marco["polaroid"], False)
        self.assertEqual(marco["fondo"], "Border colour")
        self.assertIs(marco["firma_activa"], True)
        self.assertEqual(marco["firma"], "")
        self.assertEqual(marco["posicion"], "Bottom right")
        self.assertEqual(marco["firma_tamano"], "Normal")
        self.assertEqual(marco["firma_letra"], "Segoe UI")
        self.assertAlmostEqual(marco["firma_opacidad"], 1.0)
        self.assertIs(marco["firma_logo_activo"], True)
        self.assertEqual(marco["firma_logo"], "123")
        marco = pi.normalizar_marco({"firma_opacidad": 0.01})
        self.assertAlmostEqual(marco["firma_opacidad"], 0.2)
        self.assertEqual(pi.normalizar_marco({"borde_color": "#ABCDEF"})["borde_color"],
                         "#abcdef")
        self.assertEqual(pi.normalizar_marco(None), pi.normalizar_marco({}))

    def test_estilo_vacio_o_raro(self):
        for datos in (None, {}, "mal", [], 5):
            with self.subTest(datos=datos):
                estilo = pi.normalizar_estilo(datos)
                self.assertEqual(set(estilo), {"edicion", "marco"})
                self.assertIsNone(estilo["marco"])
                self.assertEqual(set(estilo["edicion"]), CLAVES_EDICION)
                self.assertEqual(estilo["edicion"]["filtro"], "None")
        estilo = pi.normalizar_estilo({"edicion": "mal", "marco": "mal"})
        self.assertIsNone(estilo["marco"])
        self.assertEqual(estilo["edicion"]["filtro"], "None")
        estilo = pi.normalizar_estilo({"edicion": {}, "marco": {}})
        self.assertEqual(estilo["marco"], pi.normalizar_marco({}))

    def test_estilo_quita_efectos_viejos(self):
        estilo = pi.normalizar_estilo({
            "edicion": {"efectos": {"movimiento": 90, "vhs": 25,
                                    "espejo": 70, "poster": 50}},
        })
        self.assertEqual(estilo["edicion"]["efectos"]["vhs"], 25)
        for quitado in ("movimiento", "espejo", "poster"):
            self.assertNotIn(quitado, estilo["edicion"]["efectos"])

    def test_estilo_guardado_en_json(self):
        original = {
            "edicion": pi.normalizar_edicion({"filtro": "Cool",
                                              "efectos": {"grano": 15}}),
            "marco": pi.normalizar_marco({
                "fondo": "Photo colour", "polaroid": True,
                "firma_activa": True, "firma": "LightSeeAI",
                "firma_opacidad": 0.85,
            }),
        }
        leido = pi.normalizar_estilo(json.loads(json.dumps(original)))
        self.assertEqual(leido, original)
        self.assertEqual(leido["marco"]["fondo"], "Photo colour")
        self.assertEqual(leido["edicion"]["efectos"]["grano"], 15)


class PruebaExportar(unittest.TestCase):
    """Nombres y calidad de los JPG de «Export JPG…»."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lightsee_pruebas_"))
        self.salida = self.tmp / "salida"
        self.salida.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def crear_foto(self, nombre, ruido=True):
        ruta = self.tmp / nombre
        imagen = Image.new("RGB", (420, 420), (40, 70, 110))
        dibujo = ImageDraw.Draw(imagen)
        for i in range(20):
            x, y = (i * 53) % 380, (i * 97) % 380
            dibujo.ellipse(
                (x, y, x + 60, y + 45),
                fill=((i * 91) % 256, (i * 47) % 256, (i * 133) % 256),
            )
        if ruido:
            capa = Image.effect_noise((420, 420), 40).convert("RGB")
            imagen = Image.blend(imagen, capa, 0.3)
        formato = "JPEG" if ruta.suffix.lower() in (".jpg", ".jpeg") else "PNG"
        imagen.save(ruta, formato, quality=95)
        return ruta

    def test_nombres_base_y_sufijos(self):
        foto = self.crear_foto("foto.jpg")
        primera = pi.preparar_foto(str(foto), str(self.salida))
        segunda = pi.preparar_foto(str(foto), str(self.salida))
        tercera = pi.preparar_foto(str(foto), str(self.salida))
        self.assertEqual(Path(primera).name, "foto.jpg")
        self.assertEqual(Path(segunda).name, "foto_1.jpg")
        self.assertEqual(Path(tercera).name, "foto_2.jpg")
        for ruta in (primera, segunda, tercera):
            self.assertTrue(Path(ruta).is_file())
            self.assertEqual(Path(ruta).parent, self.salida)
            with Image.open(ruta) as imagen:
                self.assertEqual(imagen.format, "JPEG")

    def test_salta_los_nombres_ocupados(self):
        foto = self.crear_foto("foto.jpg")
        (self.salida / "foto.jpg").write_bytes(b"ocupado")
        self.assertEqual(
            Path(pi.preparar_foto(str(foto), str(self.salida))).name,
            "foto_1.jpg",
        )
        (self.salida / "foto_2.jpg").write_bytes(b"ocupado")
        self.assertEqual(
            Path(pi.preparar_foto(str(foto), str(self.salida))).name,
            "foto_3.jpg",
        )

    def test_nombre_con_puntos_y_espacios(self):
        foto = self.crear_foto("mi foto.v2.jpg")
        primera = pi.preparar_foto(str(foto), str(self.salida))
        segunda = pi.preparar_foto(str(foto), str(self.salida))
        self.assertEqual(Path(primera).name, "mi foto.v2.jpg")
        self.assertEqual(Path(segunda).name, "mi foto.v2_1.jpg")

    def test_png_sale_como_jpg(self):
        foto = self.crear_foto("retrato.png")
        primera = pi.preparar_foto(str(foto), str(self.salida))
        self.assertEqual(Path(primera).name, "retrato.jpg")
        (self.salida / "retrato.jpg").write_bytes(b"ocupado")
        segunda = pi.preparar_foto(str(foto), str(self.salida))
        self.assertEqual(Path(segunda).name, "retrato_1.jpg")
        with Image.open(segunda) as imagen:
            self.assertEqual(imagen.format, "JPEG")

    def test_el_archivo_original_no_cambia(self):
        foto = self.crear_foto("foto.jpg")
        antes = foto.read_bytes()
        pi.preparar_foto(str(foto), str(self.salida))
        self.assertEqual(foto.read_bytes(), antes)

    def test_marco_cuadrado_por_defecto(self):
        foto = self.tmp / "ancha.png"
        Image.new("RGB", (320, 180), (90, 120, 60)).save(foto)
        destino = pi.preparar_foto(str(foto), str(self.salida))
        with Image.open(destino) as imagen:
            self.assertEqual(imagen.size[0], imagen.size[1])

    def test_calidad_del_jpg(self):
        foto = self.crear_foto("foto.jpg")
        baja = self.salida / "baja"
        alta = self.salida / "alta"
        media = self.salida / "media"
        defecto = self.salida / "defecto"
        for carpeta in (baja, alta, media, defecto):
            carpeta.mkdir()
        p60 = pi.preparar_foto(str(foto), str(baja), calidad=60)
        p100 = pi.preparar_foto(str(foto), str(alta), calidad=100)
        p92 = pi.preparar_foto(str(foto), str(media), calidad=92)
        p_def = pi.preparar_foto(str(foto), str(defecto))
        self.assertLess(
            Path(p60).stat().st_size, Path(p100).stat().st_size
        )
        self.assertEqual(
            Path(p92).read_bytes(), Path(p_def).read_bytes()
        )
        for ruta in (p60, p100, p92, p_def):
            with Image.open(ruta) as imagen:
                self.assertEqual(imagen.format, "JPEG")

    def test_calidad_mala_usa_la_de_reserva(self):
        foto = self.crear_foto("foto.jpg")
        rara = self.salida / "rara"
        tope = self.salida / "tope"
        normal = self.salida / "normal"
        cien = self.salida / "cien"
        for carpeta in (rara, tope, normal, cien):
            carpeta.mkdir()
        p_rara = pi.preparar_foto(str(foto), str(rara), calidad="mal")
        p_def = pi.preparar_foto(str(foto), str(normal))
        p_tope = pi.preparar_foto(str(foto), str(tope), calidad=500)
        p_cien = pi.preparar_foto(str(foto), str(cien), calidad=100)
        self.assertEqual(Path(p_rara).read_bytes(), Path(p_def).read_bytes())
        self.assertEqual(Path(p_tope).stat().st_size,
                         Path(p_cien).stat().st_size)



class BaseConApp(unittest.TestCase):
    """App real de Tk con la ventana principal oculta y datos temporales."""

    ARCHIVOS = (
        "SESSION_FILE", "DEVICE_FILE", "USER_FILE", "PASSWORD_FILE",
        "AJUSTES_FILE", "POSTED_FILE", "POSTS_FILE", "HUELLAS_FILE",
        "BORRADOR_FILE", "ESTILOS_FILE", "TEXTOS_FILE", "ACTIVIDAD_FILE",
        "ENTRADA_FILE", "ERROR_LOG_FILE", "CUENTAS_FILE", "CUENTAS_DIR",
        "CALENDARIO_FILE", "HISTORIAL_POSTS_FILE", "VOZ_FILE", "COLLAGES_DIR",
        "TAREAS_AUTO_FILE",
    )

    @classmethod
    def setUpClass(cls):
        cls._tmp = Path(tempfile.mkdtemp(prefix="lightsee_app_"))
        cls._datos = cls._tmp / "datos"
        cls._datos.mkdir()
        cls._guardado = {
            "DATA_DIR": pi.DATA_DIR, "BACKUPS_DIR": pi.BACKUPS_DIR
        }
        for nombre in cls.ARCHIVOS:
            cls._guardado[nombre] = getattr(pi, nombre)
        pi.DATA_DIR = cls._datos
        pi.BACKUPS_DIR = cls._tmp / "copias"
        for nombre in cls.ARCHIVOS:
            setattr(pi, nombre, cls._datos / Path(cls._guardado[nombre]).name)
        cls._guardar_identidad = pi.App._registrar_identidad
        cls._guardar_version = pi.App._revisar_version
        cls._guardar_inicio = pi.inicio_con_windows
        pi.App._registrar_identidad = lambda self: None
        pi.App._revisar_version = lambda self: None
        pi.inicio_con_windows = lambda: False
        try:
            cls.raiz = tk.Tk()
            cls.raiz.withdraw()
            cls.app = pi.App(cls.raiz)
        except tk.TclError as error:
            pi.App._registrar_identidad = cls._guardar_identidad
            pi.App._revisar_version = cls._guardar_version
            pi.inicio_con_windows = cls._guardar_inicio
            for nombre, valor in cls._guardado.items():
                setattr(pi, nombre, valor)
            shutil.rmtree(cls._tmp, ignore_errors=True)
            raise unittest.SkipTest(f"tkinter no esta disponible: {error}")
        pi.inicio_con_windows = cls._guardar_inicio
        cls._cancelar_timers()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.raiz.destroy()
        except tk.TclError:
            pass
        pi.App._registrar_identidad = cls._guardar_identidad
        pi.App._revisar_version = cls._guardar_version
        pi.inicio_con_windows = cls._guardar_inicio
        for nombre, valor in cls._guardado.items():
            setattr(pi, nombre, valor)
        shutil.rmtree(cls._tmp, ignore_errors=True)

    @classmethod
    def _cancelar_timers(cls):
        app = cls.app
        for attr in ("_id_cola", "_id_carpeta", "_id_auto", "_id_copia",
                     "_id_vista", "_id_ajuste_vista", "_id_espera_conectar"):
            valor = getattr(app, attr, None)
            if valor:
                try:
                    cls.raiz.after_cancel(valor)
                except tk.TclError:
                    pass
            setattr(app, attr, None)

    def setUp(self):
        app = self.app
        self._cancelar_timers()
        editor = getattr(app, "_ventana_editor_video", None)
        if editor is not None:
            try:
                editor.cerrar()
            except Exception:  # noqa: BLE001 - limpieza de la prueba
                pass
        for ventana in self._ventanas():
            ventana.destroy()
        app._ventana_asistente = None
        for atributo in ("_ventana_calendario", "_ventana_informe",
                         "_ventana_collage", "_ventana_cuadricula",
                         "_ventana_voz", "_ventana_editor_video"):
            setattr(app, atributo, None)
        app._conectar_espera_hasta = 0.0
        if getattr(app, "ocupado", False):
            app._poner_ocupado(False)
        if app.lista.get_children():
            app.lista.delete(*app.lista.get_children())
        app.lista.selection_set(())
        app.fotos.clear()
        app.transformaciones.clear()
        app.estilos.clear()
        app.estilo_defecto = ""
        app.combo_estilo.set("")
        app._refrescar_estilos()
        app._vista_base = None
        app._vista_base_pequena = None
        app._fila_vista = None
        app._deslizando = False
        app._cierre_desliz = None
        app._restaurando_historial = False
        app._cargando_ajustes = False
        app._actualizando_controles = True
        app._sin_historial = 1
        try:
            app._poner_marco(pi.normalizar_marco({}))
            app.export_calidad = 92
        finally:
            app._actualizando_controles = False
            app._sin_historial = 0
        app._look_antes = None
        app._historial_fusion = None
        app._cuentagotas = ""
        app._portapapeles_edicion = None
        app.preset_favoritos = []
        app.var_grupo_presets.set("All groups")
        app.var_mezcla_color.set("Red")
        app.var_preset.set("None")
        app.var_intensidad_preset.set(100)
        app.var_favorito_preset.set(False)
        app._refrescar_presets()
        app._reiniciar_historial()

    def tearDown(self):
        self._cancelar_timers()

    def _ventanas(self):
        def recorrer(widget):
            for hijo in widget.winfo_children():
                if isinstance(hijo, tk.Toplevel):
                    yield hijo
                yield from recorrer(hijo)
        return list(recorrer(self.raiz))

    def hijos(self, widget):
        for hijo in widget.winfo_children():
            yield hijo
            yield from self.hijos(hijo)

    def buscar(self, widget, tipo, texto=None):
        for hijo in self.hijos(widget):
            if isinstance(hijo, tipo):
                if texto is None or str(hijo.cget("text")) == texto:
                    return hijo
        return None

    def estado_boton(self, boton):
        return str(boton.cget("state"))

    def check_marcado(self, casilla):
        valor = self.raiz.getvar(str(casilla.cget("variable")))
        return str(valor) in ("1", "True", "true")

    @classmethod
    def crear_foto(cls, nombre, lado=420):
        ruta = cls._tmp / nombre
        imagen = Image.new("RGB", (lado, lado), (40, 70, 110))
        dibujo = ImageDraw.Draw(imagen)
        for i in range(20):
            x, y = (i * 53) % (lado - 40), (i * 97) % (lado - 40)
            dibujo.ellipse(
                (x, y, x + 60, y + 45),
                fill=((i * 91) % 256, (i * 47) % 256, (i * 133) % 256),
            )
        ruido = Image.effect_noise((lado, lado), 40).convert("RGB")
        imagen = Image.blend(imagen, ruido, 0.3)
        imagen.save(ruta, "JPEG", quality=95)
        return ruta

    def usar_fotos(self, *rutas):
        """Agrega fotos como si se hubieran elegido (no es paso de Undo)."""
        self._cancelar_timers()
        self.app._agregar_rutas([str(r) for r in rutas])
        self._cancelar_timers()
        if self.app.historial_pos == 0:
            # Punto de partida: la lista ya tiene las fotos, sin pasos.
            self.app._reiniciar_historial()

    def elegir(self, indice):
        self.app.lista.selection_set(self.app.fotos[indice])
        self.app._fila_vista = indice


class PruebaVentanaExport(BaseConApp):
    """Ventana «Export JPG…»: calidad, solo marcadas y exportacion."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.fotos_prueba = [cls.crear_foto(f"foto{i}.jpg") for i in (1, 2, 3)]

    def setUp(self):
        super().setUp()
        self.fotos = list(self.fotos_prueba)
        self.usar_fotos(*self.fotos)

    def marcar(self, *indices):
        self.app.lista.selection_set(tuple(str(self.fotos[i]) for i in indices))
        self.app._fila_vista = indices[0] if indices else None

    def abrir_dialogo(self, marcadas, interactuar):
        """Abre la ventana real y la maneja desde un callback de Tk."""
        errores = []
        intentos = {"n": 0}

        def actuar():
            ventanas = self._ventanas()
            if not ventanas:
                intentos["n"] += 1
                if intentos["n"] < 100:
                    self.raiz.after(20, actuar)
                return
            ventana = ventanas[-1]
            try:
                ventana.withdraw()
                interactuar(ventana)
            except Exception:  # noqa: BLE001 - se informa como fallo
                errores.append(traceback.format_exc())
            finally:
                if ventana.winfo_exists():
                    ventana.destroy()

        self.raiz.after(10, actuar)
        resultado = self.app._preguntar_exportacion(marcadas)
        self.assertFalse(errores, errores[0] if errores else "")
        return resultado

    def exportar(self, destino, opciones, marcar=()):
        """Ejecuta exportar_fotos con la ventana de opciones simulada."""
        self.marcar(*marcar)
        avisos = []
        llamadas = []

        def preguntar(marcadas):
            llamadas.append(("preguntar", marcadas))
            return opciones

        def hilo(funcion):
            llamadas.append("en_hilo")
            funcion()

        carpeta = str(destino) if destino else ""
        with mock.patch.object(self.app, "_preguntar_exportacion",
                               side_effect=preguntar), \
             mock.patch.object(self.app, "_en_hilo", side_effect=hilo), \
             mock.patch.object(self.app, "_avisar",
                               side_effect=lambda tipo, dato: avisos.append(
                                   (tipo, dato)
                               )), \
             mock.patch.object(pi.filedialog, "askdirectory",
                               return_value=carpeta):
            self.app.exportar_fotos()
        self._cancelar_timers()
        if self.app.ocupado:
            self.app._poner_ocupado(False)
        return avisos, llamadas

    def carpeta(self, nombre):
        ruta = self._tmp / nombre
        ruta.mkdir()
        return ruta

    def test_ventana_calidad_y_solo_marcadas(self):
        self.marcar(0, 2)
        datos = {}

        def interactuar(ventana):
            escala = self.buscar(ventana, tk.Scale)
            casilla = self.buscar(ventana, tk.Checkbutton)
            exportar_boton = self.buscar(ventana, ttk.Button, "Export…")
            cancelar = self.buscar(ventana, ttk.Button, "Cancel")
            datos["titulo"] = ventana.title()
            datos["partes"] = (escala is not None, casilla is not None,
                               exportar_boton is not None, cancelar is not None)
            datos["valor_inicial"] = escala.get()
            datos["desde"] = float(escala.cget("from"))
            datos["hasta"] = float(escala.cget("to"))
            datos["resolucion"] = float(escala.cget("resolution"))
            datos["texto_casilla"] = str(casilla.cget("text"))
            datos["estado_casilla"] = str(casilla.cget("state"))
            datos["marcada_antes"] = self.check_marcado(casilla)
            escala.set(70)
            casilla.invoke()
            datos["marcada_despues"] = self.check_marcado(casilla)
            exportar_boton.invoke()

        resultado = self.abrir_dialogo(2, interactuar)
        self.assertEqual(resultado, (70, True))
        self.assertEqual(datos["titulo"], "Export JPG")
        self.assertEqual(datos["partes"], (True, True, True, True))
        self.assertAlmostEqual(datos["valor_inicial"], 92, places=0)
        self.assertEqual((datos["desde"], datos["hasta"]), (50.0, 100.0))
        self.assertEqual(datos["resolucion"], 1.0)
        self.assertEqual(datos["texto_casilla"],
                         "Only the marked photos (2 of 3)")
        self.assertEqual(datos["estado_casilla"], "normal")
        self.assertIs(datos["marcada_antes"], False)
        self.assertIs(datos["marcada_despues"], True)

    def test_ventana_sin_marcadas_apaga_la_casilla(self):
        self.marcar()
        datos = {}

        def interactuar(ventana):
            escala = self.buscar(ventana, tk.Scale)
            casilla = self.buscar(ventana, tk.Checkbutton)
            exportar_boton = self.buscar(ventana, ttk.Button, "Export…")
            datos["texto"] = str(casilla.cget("text"))
            datos["estado"] = str(casilla.cget("state"))
            casilla.invoke()
            datos["marcada"] = self.check_marcado(casilla)
            escala.set(85)
            exportar_boton.invoke()

        resultado = self.abrir_dialogo(0, interactuar)
        self.assertEqual(resultado, (85, False))
        self.assertEqual(datos["texto"], "Only the marked photos (0 of 3)")
        self.assertEqual(datos["estado"], "disabled")
        self.assertIs(datos["marcada"], False)

    def test_ventana_cancelar_y_cerrar_devuelven_none(self):
        self.marcar(0, 1)

        def cancelar(ventana):
            self.buscar(ventana, ttk.Button, "Cancel").invoke()

        self.assertIsNone(self.abrir_dialogo(2, cancelar))

        def cerrar(ventana):
            ventana.destroy()

        self.assertIsNone(self.abrir_dialogo(2, cerrar))

    def test_ventana_recuerda_la_calidad_guardada(self):
        self.marcar(0)
        self.app.export_calidad = 64
        datos = {}

        def interactuar(ventana):
            escala = self.buscar(ventana, tk.Scale)
            datos["valor"] = escala.get()
            self.buscar(ventana, ttk.Button, "Cancel").invoke()

        self.assertIsNone(self.abrir_dialogo(1, interactuar))
        self.assertAlmostEqual(datos["valor"], 64, places=0)

    def test_exportar_solo_las_marcadas(self):
        self.marcar(1)
        destino = self.carpeta("solo_marcadas")
        avisos, llamadas = self.exportar(destino, (65, True), marcar=(1,))
        archivos = sorted(p.name for p in destino.iterdir())
        self.assertEqual(archivos, ["foto2.jpg"])
        with Image.open(destino / "foto2.jpg") as imagen:
            self.assertEqual(imagen.format, "JPEG")
            self.assertGreater(imagen.size[0], 0)
        self.assertIn(("preguntar", 1), llamadas)
        self.assertIn("en_hilo", llamadas)
        self.assertIn(("exportado", (str(destino), 1, 0)), avisos)
        self.assertEqual(self.app.export_calidad, 65)
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("export_calidad"), 65)
        self.app.export_calidad = 92
        self.app._cargar_ajustes()
        self.assertEqual(self.app.export_calidad, 65)

    def test_exportar_todas_con_la_calidad_elegida(self):
        self.marcar(1)
        solo = self.carpeta("una_60")
        todas = self.carpeta("todas_100")
        avisos_uno, _ = self.exportar(solo, (60, True), marcar=(1,))
        avisos_todas, llamadas = self.exportar(todas, (100, False), marcar=(1,))
        self.assertEqual(sorted(p.name for p in solo.iterdir()),
                         ["foto2.jpg"])
        self.assertEqual(sorted(p.name for p in todas.iterdir()),
                         ["foto1.jpg", "foto2.jpg", "foto3.jpg"])
        self.assertIn(("preguntar", 1), llamadas)
        self.assertIn(("exportado", (str(solo), 1, 0)), avisos_uno)
        self.assertIn(("exportado", (str(todas), 3, 0)), avisos_todas)
        self.assertLess((solo / "foto2.jpg").stat().st_size,
                        (todas / "foto2.jpg").stat().st_size)
        self.assertEqual(self.app.export_calidad, 100)
        for ruta in todas.iterdir():
            with Image.open(ruta) as imagen:
                self.assertEqual(imagen.format, "JPEG")

    def test_sin_marcadas_exporta_todas(self):
        self.marcar()
        destino = self.carpeta("sin_marcadas")
        avisos, llamadas = self.exportar(destino, (80, False), marcar=())
        self.assertIn(("preguntar", 0), llamadas)
        self.assertEqual(sorted(p.name for p in destino.iterdir()),
                         ["foto1.jpg", "foto2.jpg", "foto3.jpg"])
        self.assertIn(("exportado", (str(destino), 3, 0)), avisos)

    def test_cancelar_la_carpeta_no_exporta(self):
        self.marcar(1)
        avisos, llamadas = self.exportar(None, (75, False), marcar=(1,))
        self.assertEqual(llamadas, [("preguntar", 1)])
        self.assertFalse(avisos)
        self.assertFalse(self.app.ocupado)

    def test_cancelar_la_ventana_no_exporta(self):
        self.marcar(1)
        with mock.patch.object(self.app, "_preguntar_exportacion",
                               return_value=None), \
             mock.patch.object(pi.filedialog, "askdirectory") as pedir, \
             mock.patch.object(self.app, "_en_hilo") as hilo:
            self.app.exportar_fotos()
        pedir.assert_not_called()
        hilo.assert_not_called()
        self.assertEqual(self.app.export_calidad, 92)


class PruebaDeshacer(BaseConApp):
    """Deshacer y Rehacer: fotos, marco, firma, estilos y «Apply to all»."""

    def setUp(self):
        super().setUp()
        nombre = self._testMethodName
        self.foto1 = self.crear_foto(f"{nombre}_a.jpg")
        self.foto2 = self.crear_foto(f"{nombre}_b.jpg")
        self.foto3 = self.crear_foto(f"{nombre}_c.jpg")
        self.rutas = [str(self.foto1), str(self.foto2), str(self.foto3)]

    def pasos(self):
        return len(self.app.historial_pila), self.app.historial_pos

    def test_edicion_de_foto_deshacer_y_rehacer(self):
        app = self.app
        self.usar_fotos(self.foto1, self.foto2)
        self.elegir(0)
        inicial = app._look_actual()
        self.assertEqual(self.pasos(), (1, 0))
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")
        # Sin pasos, Undo y Redo no hacen nada.
        app.deshacer_foto()
        app.rehacer_foto()
        self.assertEqual(self.pasos(), (1, 0))
        self.assertEqual(app._look_actual(), inicial)

        app.girar_foto(90)
        self.assertEqual(app._transformacion(self.rutas[0])["giro"], 90)
        self.assertEqual(self.pasos(), (2, 1))
        self.assertEqual(self.estado_boton(app.boton_deshacer), "normal")
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")

        app.var_filtro.set("Sepia")
        app._cambiar_filtro()
        self.assertEqual(app._transformacion(self.rutas[0])["filtro"], "Sepia")
        self.assertEqual(self.pasos(), (3, 2))

        # Un deslizador de efecto: un paso al soltar.
        app._empezar_deslizador()
        app.var_efectos["prisma"].set(40)
        app._cambiar_en_lista("efectos", "prisma", 0, 100)
        app._terminar_deslizador()
        self.assertEqual(app._transformacion(self.rutas[0])["efectos"]["prisma"],
                         40)
        self.assertEqual(self.pasos(), (4, 3))
        final = app._look_actual()

        # Reset de la foto: un paso; Undo lo devuelve.
        app.enderezar_foto()
        self.assertEqual(app._transformacion(self.rutas[0]),
                         pi.normalizar_edicion({}))
        self.assertEqual(self.pasos(), (5, 4))
        app.deshacer_foto()
        self.assertEqual(app._look_actual(), final)

        # Tres Undo mas vuelven al estado inicial, paso a paso.
        app.deshacer_foto()
        datos = app._transformacion(self.rutas[0])
        self.assertEqual(datos["filtro"], "Sepia")
        self.assertEqual(datos["efectos"]["prisma"], 0)
        app.deshacer_foto()
        datos = app._transformacion(self.rutas[0])
        self.assertEqual(datos["filtro"], "None")
        self.assertEqual(datos["giro"], 90)
        app.deshacer_foto()
        self.assertEqual(app._look_actual(), inicial)
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")
        self.assertEqual(self.estado_boton(app.boton_rehacer), "normal")

        for _ in range(3):
            app.rehacer_foto()
        self.assertEqual(app._look_actual(), final)
        self.assertEqual(self.estado_boton(app.boton_rehacer), "normal")
        app.rehacer_foto()
        self.assertEqual(app._transformacion(self.rutas[0]),
                         pi.normalizar_edicion({}))
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")

    def test_marco_y_borde_en_el_historial(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        inicial = app._look_actual()
        app.var_borde_color.set("Black")
        app._elegir_color_borde()
        self.assertEqual(app._marco_actual()["borde_color"], "#111111")
        app.var_borde_grosor.set(30.0)
        self.assertEqual(app._marco_actual()["borde_grosor"], 30)
        app.var_polaroid.set(True)
        self.assertIs(app._marco_actual()["polaroid"], True)
        app.var_fondo.set("Blurred photo")
        self.assertEqual(app._marco_actual()["fondo"], "Blurred photo")
        app.var_borde.set(False)
        self.assertIs(app._marco_actual()["borde_blanco"], False)
        self.assertEqual(self.pasos(), (6, 5))
        final = app._look_actual()

        app.deshacer_foto()
        marco = app._marco_actual()
        self.assertIs(marco["borde_blanco"], True)
        self.assertEqual(marco["borde_color"], "#111111")
        self.assertEqual(marco["borde_grosor"], 30)
        app.deshacer_foto()
        marco = app._marco_actual()
        self.assertEqual(marco["fondo"], "Border colour")
        self.assertIs(marco["polaroid"], True)
        app.deshacer_foto()
        self.assertIs(app._marco_actual()["polaroid"], False)
        self.assertEqual(app._marco_actual()["borde_grosor"], 30)
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["borde_grosor"], 0)
        self.assertEqual(app._marco_actual()["borde_color"], "#111111")
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["borde_color"], "#ffffff")
        self.assertEqual(app.var_borde_color.get(), "White")
        self.assertEqual(app._look_actual(), inicial)
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")

        for _ in range(5):
            app.rehacer_foto()
        self.assertEqual(app._look_actual(), final)
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")

    def test_firma_completa_en_el_historial(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        inicial = app._look_actual()

        app.var_firma.set(True)
        self.assertIs(app._marco_actual()["firma_activa"], True)
        self.assertEqual(self.pasos(), (2, 1))

        # Escribir la firma junta varios caracteres en un solo paso.
        app.entrada_firma.insert(0, "Ana")
        app._escribir_firma()
        self.assertEqual(app._marco_actual()["firma"], "Ana")
        self.assertEqual(self.pasos(), (3, 2))
        app.entrada_firma.insert("end", " Maria")
        app._escribir_firma()
        self.assertEqual(app._marco_actual()["firma"], "Ana Maria")
        self.assertEqual(self.pasos(), (3, 2))
        app._soltar_firma()
        app.entrada_firma.insert("end", "!")
        app._escribir_firma()
        self.assertEqual(app._marco_actual()["firma"], "Ana Maria!")
        self.assertEqual(self.pasos(), (4, 3))
        app._soltar_firma()

        app.var_posicion.set("Top left")
        self.assertEqual(app._marco_actual()["posicion"], "Top left")
        self.assertEqual(self.pasos(), (5, 4))
        app.var_tamano.set("Large")
        self.assertEqual(app._marco_actual()["firma_tamano"], "Large")
        self.assertEqual(self.pasos(), (6, 5))
        app.var_letra.set("Georgia")
        self.assertEqual(app._marco_actual()["firma_letra"], "Georgia")
        self.assertEqual(self.pasos(), (7, 6))
        app.var_opacidad.set(0.5)
        self.assertAlmostEqual(app._marco_actual()["firma_opacidad"], 0.5)
        self.assertEqual(self.pasos(), (8, 7))

        logo = self._tmp / f"{self._testMethodName}_logo.png"
        Image.new("RGBA", (80, 40), (255, 0, 40, 255)).save(logo)
        with mock.patch.object(pi.filedialog, "askopenfilename",
                               return_value=str(logo)):
            app.elegir_logo()
        marco = app._marco_actual()
        self.assertIs(marco["firma_logo_activo"], True)
        self.assertEqual(marco["firma_logo"], str(logo))
        self.assertIs(marco["firma_activa"], True)
        self.assertEqual(self.pasos(), (9, 8))
        final = app._look_actual()

        app.deshacer_foto()
        marco = app._marco_actual()
        self.assertIs(marco["firma_logo_activo"], False)
        self.assertEqual(marco["firma_logo"], "")
        self.assertAlmostEqual(marco["firma_opacidad"], 0.5)
        app.deshacer_foto()
        self.assertAlmostEqual(app._marco_actual()["firma_opacidad"],
                               inicial["marco"]["firma_opacidad"])
        self.assertEqual(app._marco_actual()["firma_letra"], "Georgia")
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["firma_letra"],
                         inicial["marco"]["firma_letra"])
        self.assertEqual(app._marco_actual()["firma_tamano"], "Large")
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["firma_tamano"],
                         inicial["marco"]["firma_tamano"])
        self.assertEqual(app._marco_actual()["posicion"], "Top left")
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["posicion"],
                         inicial["marco"]["posicion"])
        self.assertEqual(app._marco_actual()["firma"], "Ana Maria!")
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["firma"], "Ana Maria")
        app.deshacer_foto()
        self.assertEqual(app._marco_actual()["firma"], "")
        self.assertIs(app._marco_actual()["firma_activa"], True)
        app.deshacer_foto()
        self.assertEqual(app._look_actual(), inicial)
        self.assertIs(app._marco_actual()["firma_activa"], False)
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")

        for _ in range(8):
            app.rehacer_foto()
        self.assertEqual(app._look_actual(), final)
        self.assertIs(app._marco_actual()["firma_logo_activo"], True)
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")

    def test_apply_to_all_es_un_solo_paso(self):
        app = self.app
        self.usar_fotos(self.foto1, self.foto2, self.foto3)
        self.elegir(0)
        app.girar_foto(90)
        app.var_filtro.set("Sepia")
        app._cambiar_filtro()
        app._empezar_deslizador()
        app.var_zoom.set(1.4)
        app._cambiar_zoom()
        app._terminar_deslizador()
        app._empezar_deslizador()
        app.var_efectos["prisma"].set(30)
        app._cambiar_en_lista("efectos", "prisma", 0, 100)
        app.var_ajustes["brillo"].set(12)
        app._cambiar_en_lista("ajustes", "brillo", -100, 100)
        app._terminar_deslizador()
        antes = app._look_actual()
        pasos_antes = self.pasos()

        app.aplicar_a_todas()
        self.assertEqual(self.pasos(), (pasos_antes[0] + 1,
                                        pasos_antes[1] + 1))
        for ruta in self.rutas:
            datos = app._transformacion(ruta)
            self.assertEqual(datos["filtro"], "Sepia")
            self.assertEqual(datos["zoom"], 1.4)
            self.assertEqual(datos["efectos"]["prisma"], 30)
            self.assertEqual(datos["ajustes"]["brillo"], 12)
        self.assertEqual(app._transformacion(self.rutas[0])["giro"], 90)
        self.assertEqual(app._transformacion(self.rutas[1])["giro"], 0)
        self.assertEqual(app._transformacion(self.rutas[2])["giro"], 0)

        app.deshacer_foto()
        self.assertEqual(app._look_actual(), antes)
        self.assertEqual(app._transformacion(self.rutas[1])["filtro"], "None")
        self.assertEqual(app._transformacion(self.rutas[2])["zoom"], 1.0)
        app.rehacer_foto()
        self.assertEqual(app._transformacion(self.rutas[2])["filtro"], "Sepia")
        self.assertEqual(app._transformacion(self.rutas[1])["zoom"], 1.4)

    def test_estilo_aplicado_es_un_solo_paso(self):
        app = self.app
        self.usar_fotos(self.foto1, self.foto2)
        self.elegir(0)
        estilo = {
            "edicion": {
                "filtro": "Noir", "zoom": 1.2,
                "efectos": {"vineta": 50}, "ajustes": {"brillo": 15},
                "tono_sombras": "#112233",
            },
            "marco": {
                "borde_blanco": True, "borde_color": "#111111",
                "borde_grosor": 25, "polaroid": True,
                "fondo": "Photo colour", "firma_activa": True,
                "firma": "Estilo", "posicion": "Top left",
                "firma_tamano": "Large", "firma_letra": "Georgia",
                "firma_opacidad": 0.7, "firma_logo_activo": False,
                "firma_logo": "",
            },
        }
        app.estilos["Prueba"] = estilo
        app._refrescar_estilos(seleccionar="Prueba")
        antes = app._look_actual()
        pasos_antes = self.pasos()

        app._aplicar_estilo()
        self.assertEqual(self.pasos(), (pasos_antes[0] + 1,
                                        pasos_antes[1] + 1))
        datos = app._transformacion(self.rutas[0])
        self.assertEqual(datos["filtro"], "Noir")
        self.assertEqual(datos["zoom"], 1.2)
        self.assertEqual(datos["efectos"]["vineta"], 50)
        self.assertEqual(datos["ajustes"]["brillo"], 15)
        self.assertEqual(datos["tono_sombras"], "#112233")
        marco = app._marco_actual()
        self.assertEqual(marco["borde_color"], "#111111")
        self.assertEqual(marco["borde_grosor"], 25)
        self.assertIs(marco["polaroid"], True)
        self.assertEqual(marco["fondo"], "Photo colour")
        self.assertIs(marco["firma_activa"], True)
        self.assertEqual(marco["firma"], "Estilo")
        self.assertEqual(marco["posicion"], "Top left")
        self.assertEqual(marco["firma_tamano"], "Large")
        self.assertEqual(marco["firma_letra"], "Georgia")
        self.assertAlmostEqual(marco["firma_opacidad"], 0.7)
        self.assertEqual(app._transformacion(self.rutas[1]),
                         pi.normalizar_edicion({}))

        app.deshacer_foto()
        self.assertEqual(app._look_actual(), antes)
        self.assertEqual(app._transformacion(self.rutas[0])["filtro"], "None")
        app.rehacer_foto()
        self.assertEqual(app._transformacion(self.rutas[0])["filtro"], "Noir")
        self.assertEqual(app._marco_actual()["borde_color"], "#111111")
        self.assertEqual(app._marco_actual()["firma"], "Estilo")

    def test_estilo_viejo_deja_el_marco_igual(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_polaroid.set(True)
        app.var_firma.set(True)
        app.entrada_firma.insert(0, "Mia")
        app._escribir_firma()
        app._soltar_firma()
        antes = app._look_actual()
        app.estilos["Viejo"] = {"filtro": "Warm", "efectos": {"grano": 20}}
        app._refrescar_estilos(seleccionar="Viejo")
        pasos_antes = self.pasos()

        app._aplicar_estilo()
        self.assertEqual(self.pasos(), (pasos_antes[0] + 1,
                                        pasos_antes[1] + 1))
        datos = app._transformacion(self.rutas[0])
        self.assertEqual(datos["filtro"], "Warm")
        self.assertEqual(datos["efectos"]["grano"], 20)
        self.assertEqual(app._marco_actual(), antes["marco"])
        app.deshacer_foto()
        self.assertEqual(app._look_actual(), antes)

    def test_anadir_fotos_y_estilo_por_defecto_fuera_del_historial(self):
        app = self.app
        self.assertEqual(self.pasos(), (1, 0))
        app.estilos["Defecto"] = {
            "edicion": {"filtro": "Sepia", "efectos": {"vineta": 25}},
            "marco": {"borde_color": "#111111", "polaroid": True,
                      "firma_activa": True, "firma": "Nueva"},
        }
        app.estilo_defecto = "Defecto"
        app._agregar_rutas([str(self.foto1), str(self.foto2)])
        self._cancelar_timers()
        self.assertEqual(len(app.fotos), 2)
        for ruta in (self.rutas[0], self.rutas[1]):
            datos = app._transformacion(ruta)
            self.assertEqual(datos["filtro"], "Sepia")
            self.assertEqual(datos["efectos"]["vineta"], 25)
        marco = app._marco_actual()
        self.assertEqual(marco["firma"], "Nueva")
        self.assertEqual(marco["borde_color"], "#111111")
        self.assertIs(marco["polaroid"], True)
        self.assertEqual(self.pasos(), (1, 0))
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")

        app._agregar_rutas([str(self.foto3)])
        self._cancelar_timers()
        self.assertEqual(app._transformacion(self.rutas[2])["filtro"], "Sepia")
        self.assertEqual(self.pasos(), (1, 0))

    def test_guardar_renombrar_y_borrar_estilo_fuera_del_historial(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_filtro.set("Cool")
        app._cambiar_filtro()
        antes = app._look_actual()
        pasos = self.pasos()

        with mock.patch.object(pi.simpledialog, "askstring",
                               return_value="Mio"):
            app.guardar_estilo()
        self.assertIn("Mio", app.estilos)
        self.assertEqual(app.estilos["Mio"]["edicion"]["filtro"], "Cool")
        self.assertEqual(app.combo_estilo.get(), "Mio")
        self.assertEqual(self.pasos(), pasos)
        self.assertEqual(app._look_actual(), antes)

        with mock.patch.object(pi.simpledialog, "askstring",
                               return_value="Otro"):
            app.renombrar_estilo()
        self.assertNotIn("Mio", app.estilos)
        self.assertIn("Otro", app.estilos)
        self.assertEqual(app.combo_estilo.get(), "Otro")
        self.assertEqual(self.pasos(), pasos)
        self.assertEqual(app._look_actual(), antes)

        with mock.patch.object(pi.messagebox, "askyesno", return_value=True):
            app.borrar_estilo()
        self.assertNotIn("Otro", app.estilos)
        self.assertEqual(self.pasos(), pasos)
        self.assertEqual(app._look_actual(), antes)

    def test_editar_despues_de_deshacer_borra_rehacer(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.girar_foto(90)
        app.var_filtro.set("Sepia")
        app._cambiar_filtro()
        self.assertEqual(self.pasos(), (3, 2))
        app.deshacer_foto()
        self.assertEqual(app._transformacion(self.rutas[0])["filtro"], "None")
        self.assertEqual(self.estado_boton(app.boton_rehacer), "normal")

        app._empezar_deslizador()
        app.var_efectos["vineta"].set(20)
        app._cambiar_en_lista("efectos", "vineta", 0, 100)
        app._terminar_deslizador()
        self.assertEqual(self.estado_boton(app.boton_rehacer), "disabled")
        app.rehacer_foto()
        datos = app._transformacion(self.rutas[0])
        self.assertEqual(datos["filtro"], "None")
        self.assertEqual(datos["efectos"]["vineta"], 20)
        self.assertEqual(self.pasos(), (3, 2))
        app.deshacer_foto()
        self.assertEqual(app._transformacion(self.rutas[0])["giro"], 90)
        app.deshacer_foto()
        self.assertEqual(app._transformacion(self.rutas[0]),
                         pi.normalizar_edicion({}))
        self.assertEqual(self.pasos(), (3, 0))
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")

    def test_el_historial_tiene_tope(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        tope = pi.HISTORIAL_MAX
        self.assertGreater(tope, 10)
        for i in range(tope + 15):
            estado = app._transformacion(self.rutas[0])
            estado["ajustes"]["brillo"] = 1 if i % 2 == 0 else 2
            app.transformaciones[self.rutas[0]] = estado
            app._anotar_look()
        self.assertEqual(self.pasos(), (tope, tope - 1))
        for _ in range(tope + 5):
            app.deshacer_foto()
        self.assertEqual(app.historial_pos, 0)
        self.assertEqual(len(app.historial_pila), tope)
        self.assertEqual(self.estado_boton(app.boton_deshacer), "disabled")



class PruebaAjustesNuevosApp(BaseConApp):
    """Presets, mezclador, graduacion, cuentagotas y copiar/pegar en la app."""

    def setUp(self):
        super().setUp()
        nombre = self._testMethodName
        self.foto1 = self.crear_foto(f"{nombre}_a.jpg")
        self.foto2 = self.crear_foto(f"{nombre}_b.jpg")
        self.r1 = str(self.foto1)
        self.r2 = str(self.foto2)

    def pasos(self):
        return len(self.app.historial_pila), self.app.historial_pos

    def test_preset_es_un_paso_y_la_intensidad(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        inicial = app._look_actual()
        app.var_preset.set("Warm Glow")
        app._cambiar_preset()
        datos = app._transformacion(self.r1)
        self.assertEqual(datos["preset"], "Warm Glow")
        self.assertEqual(datos["intensidad_preset"], 100)
        self.assertIs(pi.App._tiene_look(datos), True)
        self.assertEqual(self.pasos(), (2, 1))
        # El mismo preset otra vez no hace un paso nuevo.
        app._cambiar_preset()
        self.assertEqual(self.pasos(), (2, 1))

        app._empezar_deslizador()
        app.var_intensidad_preset.set(150)
        app._cambiar_intensidad_preset()
        app._terminar_deslizador()
        self.assertEqual(
            app._transformacion(self.r1)["intensidad_preset"], 150
        )
        self.assertEqual(self.pasos(), (3, 2))

        app.deshacer_foto()
        self.assertEqual(
            app._transformacion(self.r1)["intensidad_preset"], 100
        )
        app.deshacer_foto()
        self.assertEqual(app._look_actual(), inicial)
        app.rehacer_foto()
        self.assertEqual(app._transformacion(self.r1)["preset"], "Warm Glow")

        app.var_preset.set("None")
        app._cambiar_preset()
        datos = app._transformacion(self.r1)
        self.assertEqual(datos["preset"], "")
        self.assertEqual(datos["intensidad_preset"], 100)
        self.assertEqual(self.pasos(), (3, 2))

    def test_preset_invalido_no_cambia_nada(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_preset.set("No existe")
        app._cambiar_preset()
        self.assertEqual(app._transformacion(self.r1)["preset"], "")
        self.assertEqual(self.pasos(), (1, 0))

    def test_favoritos_y_grupos(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_preset.set("Warm Glow")
        app._cambiar_preset()
        app.var_favorito_preset.set(True)
        app._cambiar_favorito_preset()
        self.assertEqual(app.preset_favoritos, ["Warm Glow"])
        self.assertIn("Warm Glow", app._lista_presets())
        app.var_grupo_presets.set("Favourites")
        app._cambiar_grupo_presets()
        self.assertEqual(app._lista_presets(), ["None", "Warm Glow"])
        app.var_grupo_presets.set("Film")
        app._cambiar_grupo_presets()
        self.assertEqual(
            app._lista_presets(),
            ["None"] + [
                nombre for nombre, datos in pi.PRESETS.items()
                if datos["grupo"] == "Film"
            ],
        )
        # El combo mantiene visible el preset de la foto aunque no sea del
        # grupo elegido.
        self.assertEqual(
            app._valores_presets(),
            ["None", "Warm Glow"] + [
                nombre for nombre, datos in pi.PRESETS.items()
                if datos["grupo"] == "Film"
            ],
        )
        self.assertIn(
            "Warm Glow",
            app.paneles_efecto[0]["combo_preset"].cget("values"),
        )
        # Los favoritos se guardan en ajustes.json.
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado["preset_favoritos"], ["Warm Glow"])
        app.var_grupo_presets.set("All groups")
        app._refrescar_presets()
        self.assertEqual(len(app._lista_presets()), len(pi.PRESETS) + 1)
        # Quitar el favorito.
        app.var_favorito_preset.set(False)
        app._cambiar_favorito_preset()
        self.assertEqual(app.preset_favoritos, [])
        # Sin preset elegido no se marca favorito.
        app.var_preset.set("None")
        app.var_favorito_preset.set(True)
        app._cambiar_favorito_preset()
        self.assertEqual(app.preset_favoritos, [])
        self.assertIs(app.var_favorito_preset.get(), False)
        self.assertEqual(self.pasos(), (2, 1))

    def test_mezclador_desde_la_app(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_mezcla_color.set("Blue")
        app._cambiar_mezcla_color()
        self.assertEqual(app._clave_mezcla(), "azul")
        app._empezar_deslizador()
        app.var_mezcla["saturacion"].set(40)
        app._cambiar_mezclador("saturacion")
        app._terminar_deslizador()
        datos = app._transformacion(self.r1)
        self.assertEqual(datos["mezclador"]["azul"]["saturacion"], 40)
        self.assertEqual(datos["mezclador"]["azul"]["tono"], 0)
        self.assertEqual(self.pasos(), (2, 1))
        # Cambiar de color carga sus valores y no pierde los del azul.
        app.var_mezcla_color.set("Red")
        app._cambiar_mezcla_color()
        self.assertEqual(app.var_mezcla["saturacion"].get(), 0)
        self.assertEqual(
            app._transformacion(self.r1)["mezclador"]["azul"]["saturacion"],
            40,
        )
        app.var_mezcla_color.set("Blue")
        app._cambiar_mezcla_color()
        self.assertEqual(app.var_mezcla["saturacion"].get(), 40)
        app.deshacer_foto()
        self.assertEqual(
            app._transformacion(self.r1)["mezclador"]["azul"]["saturacion"],
            0,
        )

    def test_graduacion_desde_la_app(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app._empezar_deslizador()
        app.var_gradacion["fuerza_sombras"].set(35)
        app._cambiar_gradacion("fuerza_sombras")
        app._terminar_deslizador()
        self.assertEqual(
            app._transformacion(self.r1)["gradacion"]["fuerza_sombras"], 35
        )
        self.assertEqual(self.pasos(), (2, 1))
        with mock.patch.object(pi.colorchooser, "askcolor",
                               return_value=((1, 2, 3), "#010203")):
            app._elegir_color_gradacion("luces")
        self.assertEqual(
            app._transformacion(self.r1)["gradacion"]["luces"], "#010203"
        )
        self.assertEqual(self.pasos(), (3, 2))
        with mock.patch.object(pi.colorchooser, "askcolor", return_value=None):
            app._elegir_color_gradacion("luces")
        self.assertEqual(self.pasos(), (3, 2))
        app.deshacer_foto()
        self.assertEqual(
            app._transformacion(self.r1)["gradacion"]["luces"],
            pi.GRADACION_COLORES["luces"],
        )

    def test_punto_color_y_cuentagotas(self):
        app = self.app
        uniforme = self._tmp / f"{self._testMethodName}_gris.jpg"
        Image.new("RGB", (200, 160), (150, 140, 110)).save(
            uniforme, "JPEG", quality=98
        )
        self.usar_fotos(uniforme)
        self.elegir(0)
        app._mostrar_vista()
        self.assertIsNotNone(app._vista_tam)
        ancho_img, alto_img = app._vista_tam
        caja_w = app.lienzo_vista.winfo_width()
        caja_h = app.lienzo_vista.winfo_height()
        if caja_w <= 1:
            caja_w = pi.VISTA_ANCHO - 2
        if caja_h <= 1:
            caja_h = (app._alto_vista_actual or pi.VISTA_ALTO) - 2
        evento = SimpleNamespace(
            widget=app.lienzo_vista,
            x=(caja_w - ancho_img) / 2 + ancho_img / 2,
            y=(caja_h - alto_img) / 2 + alto_img / 2,
        )
        app._activar_cuentagotas("wb")
        self.assertEqual(app._cuentagotas, "wb")
        app._apretar_vista(evento)
        self.assertEqual(app._cuentagotas, "")
        datos = app._transformacion(str(uniforme))
        self.assertLess(datos["ajustes"]["temperatura"], 0)
        self.assertNotEqual(datos["ajustes"]["temperatura"], 0)
        self.assertEqual(self.pasos(), (2, 1))

        # Point colour: elige el color del clic y mueve sus deslizadores.
        app._activar_cuentagotas("point")
        app._tomar_color(evento)
        datos = app._transformacion(str(uniforme))
        self.assertRegex(datos["punto_color"]["color"], r"^#[0-9a-f]{6}$")
        self.assertEqual(self.pasos(), (3, 2))
        app._empezar_deslizador()
        app.var_punto_color["saturacion"].set(-60)
        app._cambiar_punto("saturacion")
        app._terminar_deslizador()
        datos = app._transformacion(str(uniforme))
        self.assertEqual(datos["punto_color"]["saturacion"], -60)
        self.assertEqual(self.pasos(), (4, 3))
        # Un clic fuera de la foto no elige nada y deja el cuentagotas armado.
        app._activar_cuentagotas("point")
        app._apretar_vista(
            SimpleNamespace(widget=app.lienzo_vista, x=-50, y=-50)
        )
        self.assertEqual(app._cuentagotas, "point")
        app._activar_cuentagotas("point")
        self.assertEqual(app._cuentagotas, "")

    def test_mezclador_bn_desde_la_app(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_filtro.set("B&W")
        app._cambiar_filtro()
        app._empezar_deslizador()
        app.var_bn["rojo"].set(40)
        app._cambiar_bn("rojo")
        app._terminar_deslizador()
        self.assertEqual(
            app._transformacion(self.r1)["bn_mezcla"]["rojo"], 40
        )
        self.assertEqual(self.pasos(), (3, 2))

    def test_copiar_y_pegar_ajustes(self):
        app = self.app
        self.usar_fotos(self.foto1, self.foto2)
        self.elegir(0)
        app.var_preset.set("Warm Glow")
        app._cambiar_preset()
        app._empezar_deslizador()
        app.var_ajustes["brillo"].set(15)
        app._cambiar_en_lista("ajustes", "brillo", -100, 100)
        app._terminar_deslizador()
        estado1 = app._transformacion(self.r1)
        estado1["filtro"] = "Warm"
        estado1["zoom"] = 1.4
        estado1["relacion"] = "4:5"
        estado1["mezclador"]["azul"]["saturacion"] = 40
        estado1["gradacion"]["fuerza_luces"] = 30
        estado1["punto_color"].update(color="#d94f3a", saturacion=-50)
        estado1["bn_mezcla"]["rojo"] = 25
        app.transformaciones[self.r1] = estado1
        estado2 = app._transformacion(self.r2)
        estado2.update(
            giro=90, voltear=True, enderezar=5, perspectiva=10, bokeh=20,
            suavizar_piel=15,
        )
        app.transformaciones[self.r2] = estado2
        with mock.patch.object(pi.messagebox, "showinfo") as aviso:
            app.pegar_ajustes()
        aviso.assert_called_once()
        app.copiar_ajustes()
        self.elegir(1)
        antes = app._look_actual()
        app.pegar_ajustes()
        datos = app._transformacion(self.r2)
        self.assertEqual(datos["preset"], "Warm Glow")
        self.assertEqual(datos["ajustes"]["brillo"], 15)
        self.assertEqual(datos["filtro"], "Warm")
        self.assertEqual(datos["zoom"], 1.4)
        self.assertEqual(datos["relacion"], "4:5")
        self.assertEqual(datos["mezclador"]["azul"]["saturacion"], 40)
        self.assertEqual(datos["gradacion"]["fuerza_luces"], 30)
        self.assertEqual(datos["punto_color"]["color"], "#d94f3a")
        self.assertEqual(datos["punto_color"]["saturacion"], -50)
        self.assertEqual(datos["bn_mezcla"]["rojo"], 25)
        # El giro, el encuadre y el retoque de cada foto no viajan.
        self.assertEqual(datos["giro"], 90)
        self.assertIs(datos["voltear"], True)
        self.assertEqual(datos["enderezar"], 5)
        self.assertEqual(datos["perspectiva"], 10)
        self.assertEqual(datos["bokeh"], 20)
        self.assertEqual(datos["suavizar_piel"], 15)
        app.deshacer_foto()
        self.assertEqual(app._look_actual(), antes)
        # Copiar no cambia la foto original.
        self.assertEqual(
            app._transformacion(self.r1)["ajustes"]["brillo"], 15
        )

    def test_parametros_para_exportar_con_todo(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        estado = app._transformacion(self.r1)
        estado["preset"] = "Teal & Orange"
        estado["intensidad_preset"] = 120
        estado["ajustes"]["vibrance"] = 20
        estado["mezclador"]["azul"]["saturacion"] = 30
        estado["gradacion"]["fuerza_luces"] = 40
        estado["punto_color"] = {
            "color": "#d94f3a", "saturacion": -50, "tono": 10,
            "luminancia": 0, "rango": 40,
        }
        estado["bn_mezcla"]["rojo"] = 20
        estado["efectos"]["grano"] = 10
        app.transformaciones[self.r1] = estado
        parametros = app._parametros_foto(self.r1)
        self.assertEqual(parametros["preset"], "Teal & Orange")
        self.assertEqual(parametros["intensidad_preset"], 120)
        with Image.open(self.foto1) as original:
            editada = pi.ajustar_imagen(original, **parametros)
            plano = pi.ajustar_imagen(original, borde_blanco=True)
        self.assertNotEqual(bytes_de(editada), bytes_de(plano))
        with Image.open(self.foto1) as original:
            completo = bytes_de(pi.ajustar_imagen(original, **parametros))
            for clave, apagado in (
                ("preset", {"preset": ""}),
                ("ajustes", {"ajustes": None}),
                ("efectos", {"efectos": None}),
                ("mezclador", {"mezclador": None}),
                ("gradacion", {"gradacion": None}),
                ("punto_color", {"punto_color": None}),
            ):
                with self.subTest(capa=clave):
                    self.assertNotEqual(
                        bytes_de(pi.ajustar_imagen(
                            original, **dict(parametros, **apagado)
                        )),
                        completo,
                    )
            # La mezcla de blanco y negro solo actua con filtro B&W o Noir.
            bn_params = dict(
                parametros, filtro="B&W", preset="", intensidad_preset=0
            )
            con_bn = bytes_de(pi.ajustar_imagen(original, **bn_params))
            sin_bn = bytes_de(pi.ajustar_imagen(
                original, **dict(bn_params, bn_mezcla=None)
            ))
        self.assertNotEqual(con_bn, sin_bn)
        salida = self._tmp / f"{self._testMethodName}_out"
        salida.mkdir()
        destino = pi.preparar_foto(self.r1, str(salida), **parametros)
        self.assertTrue(Path(destino).is_file())
        # Before / After apaga todo, tambien lo nuevo.
        limpio = pi.parametros_sin_edicion(parametros)
        self.assertEqual(limpio["preset"], "")
        self.assertEqual(limpio["intensidad_preset"], 0)
        self.assertEqual(limpio["mezclador"], {})
        self.assertEqual(limpio["gradacion"], {})
        self.assertEqual(limpio["punto_color"], {})
        self.assertEqual(limpio["bn_mezcla"], {})
        with Image.open(self.foto1) as original:
            sin_edicion = pi.ajustar_imagen(original, **limpio)
        self.assertEqual(bytes_de(sin_edicion), bytes_de(plano))

    def test_before_after_con_preset(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app._mostrar_vista()

        def pixeles():
            imagen = pi.ImageTk.getimage(app._foto_vista).convert("RGB")
            return imagen.tobytes()

        base = pixeles()
        app.var_preset.set("Warm Glow")
        app._cambiar_preset()
        app._mostrar_vista()
        con_preset = pixeles()
        self.assertNotEqual(con_preset, base)
        app._apretar_antes()
        self.assertEqual(app._mirando_antes, True)
        self.assertEqual(pixeles(), base)
        app._soltar_antes()
        self.assertEqual(app._mirando_antes, False)
        # El grano cambia de una vista a otra, pero el preset vuelve.
        self.assertNotEqual(pixeles(), base)

    def test_cuentagotas_con_borde_blanco(self):
        app = self.app
        self.assertTrue(app.var_borde.get())
        foto = self._tmp / f"{self._testMethodName}_borde.jpg"
        imagen = Image.new("RGB", (300, 450), (30, 160, 60))
        imagen.paste((220, 20, 20), (0, 0, 60, 450))
        imagen.save(foto, "JPEG", quality=98)
        self.usar_fotos(foto)
        self.elegir(0)
        app._mostrar_vista()
        ancho_img, alto_img = app._vista_tam
        caja_w = app.lienzo_vista.winfo_width()
        caja_h = app.lienzo_vista.winfo_height()
        if caja_w <= 1:
            caja_w = pi.VISTA_ANCHO - 2
        if caja_h <= 1:
            caja_h = (app._alto_vista_actual or pi.VISTA_ALTO) - 2
        # Con borde blanco, la foto vertical va centrada en un cuadrado: la
        # franja roja esta en el borde izquierdo de la FOTO, no del marco.
        evento = SimpleNamespace(
            widget=app.lienzo_vista,
            x=(caja_w - ancho_img) / 2 + ancho_img * 0.22,
            y=(caja_h - alto_img) / 2 + alto_img * 0.5,
        )
        app._activar_cuentagotas("point")
        app._apretar_vista(evento)
        color = app._transformacion(str(foto))["punto_color"]["color"]
        rojo, verde, azul = (
            int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
        )
        self.assertGreater(rojo, 150)
        self.assertLess(verde, 100)
        self.assertLess(azul, 100)

    def test_pixel_de_vista_en_ventana_grande(self):
        app = self.app
        falso = object()
        anterior = getattr(app, "lienzo_vista_grande", None)
        try:
            app.lienzo_vista_grande = falso
            app._grande_dibujo = (10.0, 20.0, 400.0, 300.0)
            evento = SimpleNamespace(widget=falso, x=110.0, y=170.0)
            self.assertEqual(app._pixel_de_vista(evento), (0.25, 0.5))
            self.assertIsNone(app._pixel_de_vista(
                SimpleNamespace(widget=falso, x=5.0, y=170.0)
            ))
            app._grande_dibujo = None
            self.assertIsNone(app._pixel_de_vista(evento))
        finally:
            if anterior is None:
                delattr(app, "lienzo_vista_grande")
            else:
                app.lienzo_vista_grande = anterior
            app._grande_dibujo = None

    def test_doble_clic_en_intensidad_vuelve_a_100(self):
        app = self.app
        self.usar_fotos(self.foto1)
        self.elegir(0)
        app.var_preset.set("Warm Glow")
        app._cambiar_preset()
        app._empezar_deslizador()
        app.var_intensidad_preset.set(150)
        app._cambiar_intensidad_preset()
        app._terminar_deslizador()
        self.assertEqual(self.pasos(), (3, 2))
        app._reiniciar_deslizador(
            "intensidad", "intensidad", app.var_intensidad_preset, 0, 200,
            "%", SimpleNamespace(widget=object()), 100,
        )
        self.assertEqual(app.var_intensidad_preset.get(), 100)
        self.assertEqual(
            app._transformacion(self.r1)["intensidad_preset"], 100
        )
        self.assertEqual(self.pasos(), (4, 3))
        # Ya en 100 %, otro doble clic no hace un paso nuevo.
        app._reiniciar_deslizador(
            "intensidad", "intensidad", app.var_intensidad_preset, 0, 200,
            "%", None, 100,
        )
        self.assertEqual(self.pasos(), (4, 3))

    def test_rueda_baja_la_columna_derecha(self):
        app = self.app
        self.assertIsNotNone(getattr(app, "lienzo_derecha", None))
        self.assertIn("rueda", app.raiz.bind("<MouseWheel>"))

        class LienzoFalso:
            def __init__(self):
                self.llamadas = []

            def winfo_rootx(self):
                return 800

            def winfo_rooty(self):
                return 100

            def winfo_width(self):
                return 380

            def winfo_height(self):
                return 500

            def yview_scroll(self, pasos, unidad):
                self.llamadas.append((pasos, unidad))

        class Widget:
            def __init__(self, master=None):
                self.master = master

        marco = Widget()
        dentro = Widget(marco)
        fuera = Widget()
        lienzo = LienzoFalso()
        with mock.patch.object(app, "lienzo_derecha", lienzo), \
                mock.patch.object(app, "marco_derecha", marco):
            # La rueda sobre un control de la columna la desplaza.
            evento = SimpleNamespace(
                widget=dentro, delta=-120, x_root=0, y_root=0
            )
            self.assertEqual(app._rueda_columna_derecha(evento), "break")
            self.assertEqual(lienzo.llamadas[-1], (3, "units"))
            evento = SimpleNamespace(
                widget=dentro, delta=120, x_root=0, y_root=0
            )
            self.assertEqual(app._rueda_columna_derecha(evento), "break")
            self.assertEqual(lienzo.llamadas[-1], (-3, "units"))
            # Con el foco fuera, el puntero encima de la columna la mueve.
            evento = SimpleNamespace(
                widget=fuera, delta=-120, x_root=900, y_root=300
            )
            self.assertEqual(app._rueda_columna_derecha(evento), "break")
            self.assertEqual(lienzo.llamadas[-1], (3, "units"))
            # Con el puntero fuera, o sin giro, no cambia nada.
            antes = list(lienzo.llamadas)
            for x, delta in ((100, -120), (900, 0)):
                with self.subTest(x=x, delta=delta):
                    evento = SimpleNamespace(
                        widget=fuera, delta=delta, x_root=x, y_root=300
                    )
                    self.assertIsNone(app._rueda_columna_derecha(evento))
            self.assertEqual(lienzo.llamadas, antes)
        # La ventana grande usa el mismo desplazamiento.
        with mock.patch.object(app, "_ventana_efectos", object()), \
                mock.patch.object(app, "_lienzo_panel_grande", lienzo), \
                mock.patch.object(app, "_dentro_panel_grande", marco):
            evento = SimpleNamespace(
                widget=dentro, delta=-120, x_root=0, y_root=0
            )
            self.assertEqual(app._rueda_panel_grande(evento), "break")
            self.assertEqual(lienzo.llamadas[-1], (3, "units"))
        with mock.patch.object(app, "_ventana_efectos", None):
            evento = SimpleNamespace(
                widget=dentro, delta=-120, x_root=0, y_root=0
            )
            self.assertIsNone(app._rueda_panel_grande(evento))


class FalsoClienteInstagram:
    """Cliente de Instagram falso: publica o falla sin usar la red."""

    def __init__(self):
        self.error = None
        self.error_sesion = None
        self.al_publicar = None
        self.subidas = []
        self.historias = []
        self.carruseles = []
        self.comentarios = []
        self.reels = []
        self.videos_historia = []
        self.revisar_sesion = 0

    def _revisar(self):
        if self.al_publicar is not None:
            self.al_publicar()
        if self.error is not None:
            raise self.error

    def photo_upload(self, ruta, texto):
        self.subidas.append((str(ruta), texto))
        self._revisar()
        return SimpleNamespace(code="CODIGO", pk="123456")

    def photo_upload_to_story(self, ruta, texto):
        self.historias.append((str(ruta), texto))
        self._revisar()
        return SimpleNamespace(code="HISTORIA", pk="654321")

    def album_upload(self, rutas, texto):
        self.carruseles.append(([str(r) for r in rutas], texto))
        self._revisar()
        return SimpleNamespace(code="CARRUSEL", pk="999")

    def media_comment(self, media_id, texto):
        self.comentarios.append((str(media_id), texto))
        self._revisar()
        return SimpleNamespace(pk="comentario")

    def clip_upload(self, ruta, texto):
        self.reels.append((str(ruta), texto))
        self._revisar()
        return SimpleNamespace(code="REEL", pk="777")

    def video_upload_to_story(self, ruta, texto=""):
        self.videos_historia.append((str(ruta), texto))
        self._revisar()
        return SimpleNamespace(code="", pk="888")

    def get_timeline_feed(self):
        self.revisar_sesion += 1
        if self.error_sesion is not None:
            raise self.error_sesion
        return {}


class FalsoClienteSesion:
    """Cliente de Instagram falso para probar la sesion guardada sin red."""

    def __init__(self, usuario="ana", error_sesion=None, error_login=None):
        self.username = ""
        self.usuario = usuario
        self.error_sesion = error_sesion
        self.error_login = error_login
        self.consultas = 0
        self.ingresos = []
        self.guardadas = 0

    def account_info(self):
        self.consultas += 1
        if self.error_sesion is not None:
            raise self.error_sesion
        return SimpleNamespace(username=self.usuario)

    def login(self, usuario, clave, verification_code=""):
        self.ingresos.append((usuario, clave))
        if self.error_login is not None:
            raise self.error_login
        self.username = usuario
        return True

    def dump_settings(self, ruta):
        Path(ruta).write_text(
            '{"authorization_data": {"ds_user_id": "1"}}', encoding="utf-8"
        )
        self.guardadas += 1


class HiloEnLinea:
    """Hilo falso para las pruebas: corre la tarea al momento."""

    def __init__(self, target=None, args=(), kwargs=None, daemon=None,
                 **_otros):
        self._target = target
        self._args = tuple(args or ())
        self._kwargs = dict(kwargs or {})

    def start(self):
        if self._target is not None:
            self._target(*self._args, **self._kwargs)


class BaseConFalsos(BaseConApp):
    """App con reloj falso, cliente de Instagram falso y cola sincrona."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._n_carpeta = 0

    def setUp(self):
        super().setUp()
        app = self.app
        while not app.cola.empty():
            app.cola.get_nowait()
        self.reloj = datetime(2026, 12, 24, 9, 0)
        parche_reloj = mock.patch.object(
            pi, "_ahora", side_effect=lambda: self.reloj
        )
        parche_reloj.start()
        self.addCleanup(parche_reloj.stop)
        self.cliente = FalsoClienteInstagram()
        app.cliente = self.cliente
        app.ocupado = False
        app._ventana_revision = None
        app.detener.clear()
        app._saliendo = False
        app._actualizando = False
        app._version_nueva = ""
        app._url_version = ""
        app._url_instalador = ""
        app._tamano_instalador = 0
        app._hash_instalador = ""
        app._copia_auto = ""
        app._carpeta_copia_extra = ""
        app._copia_haciendo = False
        app._copia_pendiente = None
        app._id_copia = None
        app._ventana_asistente = None
        app._asistente_visto = False
        app._asistente_en_revision = False
        app.var_tray.set(False)
        app.var_inicio.set(False)
        app.var_auto.set(False)
        app.var_auto_hora.set("10")
        app.var_auto_destino.set("Feed post")
        for clave in pi.DIAS_AUTO:
            app.var_auto_dias[clave].set(False)
        app._auto_hecho = ""
        app._auto_hechos = set()
        app._auto_saltados = set()
        app._auto_aviso = ""
        app._auto_fallido = ""
        app._auto_fallido_slot = ""
        app._motivo_auto = ""
        app._auto_intento = None
        app._auto_reintento = None
        app._auto_avisado = ""
        app._auto_conectando = False
        app._auto_conexion_espera = None
        app._cola_auto_actual = []
        app.publicadas = {}
        app.huellas = set()
        app._cache_huellas = {}
        app.fallidas = set()
        app._motivo_lote = ""
        app.posts_dia = 0
        app.tope_dia = pi.MAX_POSTS_DIA
        app.ultimo_post = None
        app.textos_fotos = {}
        app.texto_comun = ""
        app._foto_texto = ""
        app.hashtags = list(pi.HASHTAGS_FOTOGRAFIA)
        app.hashtags_turno = 0
        app.hashtags_por_post = 15
        app.hashtags_puestos = []
        app.ruta_logo_firma = ""
        app.var_firma.set(False)
        app.var_firma_logo.set(False)
        app.var_hashtags.set(False)
        app.var_camara.set(False)
        app.var_gps.set(False)
        app.var_texto_ia.set(False)
        app.var_marco_tipo.set("Classic")
        app.var_primer_comentario.set("")
        app.var_hashtags_comentario.set(False)
        app.var_voz_ia.set(True)
        app.var_video_inicio.set("0")
        app.var_video_fin.set("0")
        app.var_musica.set("None")
        app.var_vol_musica.set(100)
        app.var_vol_original.set(50)
        app._video_vol_musica = None
        app._video_vol_original = None
        app.var_cuenta_sel.set("")
        app.cuentas = []
        app.cuenta_activa = ""
        app._calendario = {}
        app._destino_tanda = ""
        app._comentario_tanda = ""
        app._voz_cache = ""
        app._arrastre_cal = False
        app.var_subcarpetas.set(False)
        app.var_reintentar.set(False)
        app.var_borde.set(True)
        app.var_polaroid.set(False)
        app.var_pausa.set(5)
        app.var_pausa_unidad.set("minute(s)")
        app.var_pausa_hora.set("10")
        app.var_destino.set("feed")
        app.var_tope.set(str(pi.MAX_POSTS_DIA))
        app.entrada_firma.delete(0, "end")
        app.texto.delete("1.0", "end")
        for ruta in (pi.POSTED_FILE, pi.HUELLAS_FILE, pi.POSTS_FILE,
                     pi.SESSION_FILE, pi.BORRADOR_FILE, pi.ERROR_LOG_FILE,
                     pi.CUENTAS_FILE, pi.CALENDARIO_FILE,
                     pi.HISTORIAL_POSTS_FILE, pi.VOZ_FILE):
            ruta.unlink(missing_ok=True)
        shutil.rmtree(pi.CUENTAS_DIR, ignore_errors=True)
        self.avisos = []
        self.finales = []
        self.dialogos = []
        self.pausas = []
        self.foto = ""
        self._parches = [
            mock.patch.object(app, "_en_hilo", new=app._ejecutar),
            # En las pruebas no se descarga ffmpeg de internet ni se usa el
            # ffmpeg del sistema: las funciones de video estan simuladas.
            mock.patch.object(pi, "disponible", return_value=True),
            mock.patch.object(app, "_descargar_ffmpeg", new=lambda: None),
            mock.patch.object(app, "_avisar_fallo",
                              new=lambda texto: self.avisos.append(texto)),
            mock.patch.object(app, "_sonar", new=lambda: None),
            mock.patch.object(app, "_aviso_fin",
                              new=lambda texto: self.finales.append(texto)),
            mock.patch.object(app, "_notificar_windows",
                              new=lambda titulo, texto: True),
            mock.patch.object(pi.messagebox, "showinfo",
                              new=self._dialogo("showinfo")),
            mock.patch.object(pi.messagebox, "showerror",
                              new=self._dialogo("showerror")),
            mock.patch.object(pi.messagebox, "showwarning",
                              new=self._dialogo("showwarning")),
            mock.patch.object(pi.messagebox, "askyesno",
                              new=lambda *a, **k: True),
        ]
        for parche in self._parches:
            parche.start()
        self.addCleanup(self._cerrar_parches)

    def _dialogo(self, tipo):
        def anotar(*args, **_kwargs):
            self.dialogos.append((tipo, args))
            return True
        return anotar

    def _cerrar_parches(self):
        for parche in reversed(self._parches):
            parche.stop()

    def carpeta_nueva(self, prefijo="carpeta"):
        cls = type(self)
        cls._n_carpeta += 1
        ruta = self._tmp / f"{prefijo}_{cls._n_carpeta}"
        ruta.mkdir()
        return ruta

    def poner_foto(self, nombre="foto.jpg"):
        numero = type(self)._n_carpeta
        carpeta = self._tmp / f"fotos_{numero}"
        carpeta.mkdir(exist_ok=True)
        self.foto = self.crear_foto(f"fotos_{numero}/{nombre}")
        return self.foto

    def atender_cola(self):
        app = self.app
        for _ in range(200):
            try:
                tipo, dato = app.cola.get_nowait()
            except queue.Empty:
                break
            app._atender(tipo, dato)

    def revision(self):
        for ventana in self._ventanas():
            if ventana.title() == "Review before posting":
                return ventana
        return None

    def tocar_revision(self, texto):
        ventana = self.revision()
        self.assertIsNotNone(ventana, "no se abrio la revision")
        boton = self.buscar(ventana, ttk.Button, texto)
        self.assertIsNotNone(boton, f"falta el boton {texto} en la revision")
        ventana.withdraw()
        boton.invoke()

    def publicar(self, texto="", destino=None, solo_fallidas=False):
        app = self.app
        if destino is not None:
            app.var_destino.set(destino)
        if texto:
            app.texto.delete("1.0", "end")
            app.texto.insert("1.0", texto)
        app.publicar(solo_fallidas=solo_fallidas)
        if self.revision() is not None:
            self.tocar_revision("Post")
        self.atender_cola()

    def pausar(self, segundos, extra=""):
        self.pausas.append(segundos)
        return True

    def pausar_y_soltar_tope(self, segundos, extra=""):
        self.pausas.append(segundos)
        self.app.posts_dia = 0
        return True


class PruebaAutoPost(BaseConFalsos):
    """Auto post: hora, dia, PC apagada o dormida, fallos de red y reintentos."""

    def setUp(self):
        super().setUp()
        app = self.app
        app.var_auto.set(True)
        for indice, clave in enumerate(pi.DIAS_AUTO):
            app.var_auto_dias[clave].set(indice == self.reloj.weekday())
        self.carpeta = self.carpeta_nueva("auto")
        app.var_carpeta.set(str(self.carpeta))
        self.foto = ""

    def poner_foto(self, nombre="foto.jpg"):
        self.foto = self.crear_foto(f"{self.carpeta.name}/{nombre}")
        return self.foto

    def momento(self, dia=None):
        dia = dia or self.reloj.date()
        return self.app._momento_auto(dia)

    def intentar(self, cuando=None):
        if cuando is not None:
            self.reloj = cuando
        self.app._auto_intentar()
        self.atender_cola()

    def test_no_publica_antes_de_la_hora(self):
        self.poner_foto()
        self.intentar(self.momento() - timedelta(minutes=1))
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(self.app._auto_hecho, "")
        self.assertEqual(self.app._auto_fallido, "")

    def test_publica_a_la_hora_y_marca_el_dia(self):
        self.poner_foto()
        self.intentar(self.momento())
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(self.app._auto_hecho, "2026-12-24")
        self.assertEqual(self.app._auto_fallido, "")
        self.assertIsNone(self.app._auto_intento)
        self.assertTrue(self.app.publicadas)
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("auto_hecho"), "2026-12-24")

    def test_no_publica_dos_veces_el_mismo_dia(self):
        self.poner_foto()
        self.intentar(self.momento())
        self.assertEqual(len(self.cliente.subidas), 1)
        self.intentar(self.momento() + timedelta(hours=3))
        self.assertEqual(len(self.cliente.subidas), 1)

        self.poner_foto("foto2.jpg")
        manana = self.reloj.date() + timedelta(days=1)
        self.app.var_auto_dias[pi.DIAS_AUTO[manana.weekday()]].set(True)
        self.intentar(self.momento(manana) + timedelta(minutes=1))
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(self.app._auto_hecho, "2026-12-25")

    def test_publica_al_encender_mas_tarde_el_mismo_dia(self):
        # La PC estaba apagada o dormida a la hora; se enciende a las 22 h.
        self.poner_foto()
        tarde = self.momento() + timedelta(hours=12)
        self.assertEqual(tarde.date(), self.momento().date())
        self.intentar(tarde)
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(self.app._auto_hecho, "2026-12-24")

    def test_no_publica_si_ya_es_otro_dia(self):
        # Solo el jueves esta marcado: el viernes ya no publica el jueves.
        self.poner_foto()
        self.intentar(datetime(2026, 12, 25, 23, 0))
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(self.app._auto_hecho, "")

    def test_revisar_auto_publica_y_reprograma(self):
        self.poner_foto()
        self.reloj = self.momento() + timedelta(hours=6)
        self.app._revisar_auto()
        self._cancelar_timers()
        self.atender_cola()
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(self.app._auto_hecho, "2026-12-24")

    def test_falla_de_red_no_marca_el_dia(self):
        app = self.app
        self.poner_foto()
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.intentar(self.momento())
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "")
        self.assertEqual(app._auto_fallido, str(self.foto))
        self.assertIn("Auto post failed", app._texto_fallo())
        self.assertEqual(len(self.avisos), 1)
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("auto_hecho"), "")

    def test_falla_espera_antes_de_reintentar(self):
        app = self.app
        self.poner_foto()
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.reloj = self.momento()
        self.intentar()
        self.assertEqual(len(self.cliente.subidas), 1)
        self.cliente.error = None
        self.intentar(self.momento() + timedelta(minutes=1))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "")
        self.intentar(
            self.momento() + timedelta(minutes=pi.AUTO_ESPERA_FALLO)
        )
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app._auto_hecho, "2026-12-24")
        self.assertEqual(app._auto_fallido, "")
        self.assertIsNone(app._auto_reintento)
        self.assertEqual(app._texto_fallo(), "")

    def test_falla_varias_veces_avisa_una_sola_vez(self):
        app = self.app
        self.poner_foto()
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.reloj = self.momento()
        self.intentar()
        self.assertEqual(len(self.avisos), 1)
        self.reloj = self.momento() + timedelta(minutes=pi.AUTO_ESPERA_FALLO)
        self.intentar()
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app._auto_hecho, "")
        self.assertEqual(len(self.avisos), 1)
        self.assertEqual(app._auto_fallido, str(self.foto))
        self.cliente.error = None
        self.intentar(
            self.momento() + timedelta(minutes=2 * pi.AUTO_ESPERA_FALLO)
        )
        self.assertEqual(len(self.cliente.subidas), 3)
        self.assertEqual(app._auto_hecho, "2026-12-24")
        self.assertEqual(app._auto_fallido, "")
        self.assertEqual(app._auto_avisado, "")

    def test_la_red_vuelve_al_final_del_dia(self):
        app = self.app
        self.poner_foto()
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.reloj = self.momento()
        self.intentar()
        self.assertEqual(app._auto_hecho, "")
        self.cliente.error = None
        self.intentar(datetime(2026, 12, 24, 23, 30))
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_sin_foto_espera_y_publica_cuando_llega(self):
        app = self.app
        self.intentar(self.momento())
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app._auto_hecho, "")
        self.poner_foto()
        self.intentar(datetime(2026, 12, 24, 23, 45))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_sin_sesion_no_marca_el_dia_y_publica_al_conectar(self):
        app = self.app
        self.poner_foto()
        app.cliente = None
        self.intentar(self.momento())
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app._auto_hecho, "")
        app.cliente = self.cliente
        self.intentar(self.momento() + timedelta(minutes=10))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_sin_red_al_encender_recupera_la_sesion_sola(self):
        app = self.app
        self.poner_foto()
        app.cliente = None
        pi.SESSION_FILE.write_text("{}", encoding="utf-8")
        intentos = []

        def sin_red(usuario, clave, codigo):
            intentos.append(self.reloj)
            raise pi.requests.exceptions.ConnectionError("sin red")

        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(app, "_tarea_conectar", side_effect=sin_red):
            self.intentar(self.momento())
        self.assertEqual(len(intentos), 1)
        self.assertEqual(app._auto_hecho, "")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(self.avisos, [])
        self.assertFalse(app._auto_conectando)
        self.assertIn("no internet", app.registro.get("1.0", "end"))

        # Antes de la espera no vuelve a probar la sesion.
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(app, "_tarea_conectar", side_effect=sin_red):
            self.intentar(self.momento() + timedelta(minutes=1))
        self.assertEqual(len(intentos), 1)

        # Vuelve la red: la sesion se recupera y el auto post sale.
        def con_red(usuario, clave, codigo):
            intentos.append(self.reloj)
            app.cliente = self.cliente

        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(app, "_tarea_conectar", side_effect=con_red):
            self.intentar(
                self.momento() + timedelta(minutes=pi.AUTO_ESPERA_FALLO)
            )
        self.assertEqual(len(intentos), 2)
        self.assertEqual(app.cliente, self.cliente)
        self.intentar(
            self.momento() + timedelta(minutes=pi.AUTO_ESPERA_FALLO + 1)
        )
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_reintentar_fallido_publica_y_marca_el_dia(self):
        app = self.app
        self.poner_foto()
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.intentar(self.momento())
        self.assertEqual(app._auto_hecho, "")
        self.assertEqual(len(self.avisos), 1)
        self.cliente.error = None
        app.reintentar_fallidos()
        self.atender_cola()
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app._auto_hecho, "2026-12-24")
        self.assertEqual(app._auto_fallido, "")
        self.assertEqual(app._texto_fallo(), "")

    def test_firma_vacia_no_marca_el_dia_ni_repite_el_aviso(self):
        app = self.app
        self.poner_foto()
        app.var_firma.set(True)
        app.entrada_firma.delete(0, "end")
        app.var_firma_logo.set(False)
        self.reloj = self.momento()
        self.intentar()
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app._auto_hecho, "")
        self.assertEqual(
            app.registro.get("1.0", "end").count("signature is on"), 1
        )
        self.reloj = self.momento() + timedelta(seconds=30)
        self.intentar()
        self.assertEqual(
            app.registro.get("1.0", "end").count("signature is on"), 1
        )
        app.entrada_firma.insert(0, "Mia")
        self.reloj = self.momento() + timedelta(seconds=60)
        self.intentar()
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_auto_post_con_hashtags_avanza_turno(self):
        app = self.app
        app.hashtags = ["#uno", "#dos", "#tres"]
        app.hashtags_por_post = 2
        app.hashtags_turno = 0
        app.var_hashtags.set(True)
        app.texto.insert("1.0", "Hola")
        self.poner_foto()
        self.intentar(self.momento())
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(self.cliente.subidas[0][1], "Hola\n\n#uno #dos")
        self.assertEqual(app.hashtags_turno, 2)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_no_publica_si_ocupado_o_desactivado(self):
        app = self.app
        self.poner_foto()
        self.reloj = self.momento()
        app.ocupado = True
        self.intentar()
        self.assertEqual(self.cliente.subidas, [])
        app.ocupado = False
        app.var_auto.set(False)
        self.intentar(self.momento() + timedelta(minutes=1))
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app._auto_hecho, "")
        app.var_auto.set(True)
        self.intentar(self.momento() + timedelta(minutes=2))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_sin_carpeta_avisa_una_vez_y_no_marca_el_dia(self):
        app = self.app
        self.poner_foto()
        app.var_carpeta.set("")
        self.reloj = self.momento()
        self.intentar()
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app._auto_hecho, "")
        log = app.registro.get("1.0", "end")
        self.assertEqual(log.count("choose a folder first"), 1)
        self.reloj = self.momento() + timedelta(seconds=30)
        self.intentar()
        log = app.registro.get("1.0", "end")
        self.assertEqual(log.count("choose a folder first"), 1)
        app.var_carpeta.set(str(self.carpeta))
        self.reloj = self.momento() + timedelta(seconds=60)
        self.intentar()
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_dia_ya_hecho_no_publica_al_abrir_la_app(self):
        self.poner_foto()
        self.app._auto_hecho = "2026-12-24"
        self.intentar(self.momento() + timedelta(hours=1))
        self.assertEqual(self.cliente.subidas, [])

    def test_etiqueta_dice_que_espera_hoy(self):
        app = self.app
        self.poner_foto()
        self.reloj = self.momento() + timedelta(hours=1)
        app._actualizar_etiqueta_auto()
        self.assertEqual(
            str(app.etiqueta_auto.cget("text")),
            "Auto post: waiting to post today",
        )
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.intentar()
        app._actualizar_etiqueta_auto()
        self.assertEqual(
            str(app.etiqueta_auto.cget("text")),
            "Auto post: waiting to post today",
        )
        self.cliente.error = None
        self.intentar(self.momento() + timedelta(hours=1, minutes=5))
        app._actualizar_etiqueta_auto()
        texto = str(app.etiqueta_auto.cget("text"))
        self.assertTrue(texto.startswith("Next auto post: "), texto)

    def test_varias_horas_publica_en_cada_turno(self):
        app = self.app
        app.var_auto_hora.set("9, 14:30, 20")
        momentos = app._momentos_auto(self.reloj.date())
        self.assertEqual(len(momentos), 3)
        self.assertEqual([m.hour for m in momentos], [9, 14, 20])
        self.assertEqual(momentos[1].minute, 30)
        self.poner_foto("foto1.jpg")
        self.intentar(momentos[0])
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")
        self.poner_foto("foto2.jpg")
        self.intentar(momentos[1] - timedelta(minutes=1))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.intentar(momentos[1])
        self.assertEqual(len(self.cliente.subidas), 2)
        self.poner_foto("foto3.jpg")
        self.intentar(momentos[2] + timedelta(seconds=1))
        self.assertEqual(len(self.cliente.subidas), 3)
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("auto_horas"), "9, 14:30, 20")
        self.assertEqual(len(guardado.get("auto_hechos", [])), 3)

    def test_turnos_vencidos_solo_publica_el_ultimo(self):
        app = self.app
        app.var_auto_hora.set("9, 14:30, 20")
        momentos = app._momentos_auto(self.reloj.date())
        self.poner_foto("foto1.jpg")
        self.intentar(momentos[2] + timedelta(hours=1))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.intentar(self.reloj + timedelta(minutes=1))
        self.assertEqual(len(self.cliente.subidas), 1)
        self.poner_foto("foto2.jpg")
        self.intentar(self.reloj + timedelta(minutes=2))
        self.assertEqual(len(self.cliente.subidas), 1)
        claves = [app._clave_slot(m) for m in momentos]
        self.assertIn(claves[2], app._auto_hechos)
        self.assertNotIn(claves[0], app._auto_hechos)
        self.assertIn(claves[0], app._auto_saltados)
        self.assertIn(claves[1], app._auto_saltados)

    def test_cola_auto_visible_y_destino(self):
        app = self.app
        app.var_auto_hora.set("9, 14:30")
        self.reloj = datetime(2026, 12, 24, 8, 0)
        app._actualizar_etiqueta_auto()
        self.assertEqual(app.lista_auto.size(), pi.COLA_AUTO_VISIBLE)
        primera = app.lista_auto.get(0)
        self.assertIn("Feed", primera)
        self.assertIn("next", primera)
        self.assertIn("14:30", app.lista_auto.get(1))
        self.assertIn("scheduled", app.lista_auto.get(1))
        self.assertEqual(str(app.boton_saltar_auto.cget("state")), "normal")
        app.var_auto_destino.set("Story")
        self.assertIn("Story", app.lista_auto.get(0))
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("auto_destino"), "historia")
        self.poner_foto("foto1.jpg")
        self.intentar(app._momentos_auto(self.reloj.date())[0])
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(len(self.cliente.historias), 1)
        app.var_auto.set(False)
        app._actualizar_etiqueta_auto()
        self.assertEqual(app.lista_auto.get(0), "Auto post is off.")
        self.assertEqual(str(app.boton_saltar_auto.cget("state")), "disabled")
        self.assertEqual(app._cola_auto(), [])

    def test_saltar_un_envio_futuro(self):
        app = self.app
        app.var_auto_hora.set("9, 14:30")
        self.reloj = datetime(2026, 12, 24, 8, 0)
        app._actualizar_etiqueta_auto()
        app.lista_auto.selection_clear(0, "end")
        app.lista_auto.selection_set(0)
        app._saltar_auto()
        self.assertEqual(self.cliente.subidas, [])
        self.assertIn("Auto post skipped:", app.registro.get("1.0", "end"))
        self.assertIn("14:30", app.lista_auto.get(0))
        claves = [
            app._clave_slot(m) for m in app._momentos_auto(self.reloj.date())
        ]
        self.assertIn(claves[0], app._auto_saltados)
        self.poner_foto("foto1.jpg")
        self.intentar(self.reloj + timedelta(minutes=5))
        self.assertEqual(self.cliente.subidas, [])
        self.intentar(app._momentos_auto(self.reloj.date())[1])
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app._auto_hecho, "2026-12-24")

    def test_saltar_el_envio_de_ahora_avanza_al_siguiente(self):
        app = self.app
        app.var_auto_hora.set("9, 14:30")
        momentos = app._momentos_auto(self.reloj.date())
        self.reloj = momentos[0] + timedelta(minutes=1)
        app._actualizar_etiqueta_auto()
        self.assertIn("waiting", app.lista_auto.get(0))
        app._saltar_auto()
        self.assertIn("14:30", app.lista_auto.get(0))
        self.assertNotIn("waiting", app.lista_auto.get(0))
        self.poner_foto("foto1.jpg")
        self.intentar(self.reloj)
        self.assertEqual(self.cliente.subidas, [])
        self.intentar(momentos[1])
        self.assertEqual(len(self.cliente.subidas), 1)

    def test_saltar_el_envio_fallido_quita_el_aviso(self):
        app = self.app
        app.var_auto_hora.set("9, 14:30")
        momentos = app._momentos_auto(self.reloj.date())
        self.poner_foto("foto1.jpg")
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.intentar(momentos[0])
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertTrue(app._auto_fallido)
        self.assertIn("failed", app.lista_auto.get(0))
        self.assertIn("Auto post failed", app._texto_fallo())
        app._saltar_auto()
        self.assertEqual(app._auto_fallido, "")
        self.assertEqual(app._texto_fallo(), "")
        self.assertIsNone(app._auto_reintento)
        self.assertFalse(app.barra_fallos.winfo_ismapped())
        self.assertNotIn("failed", app.lista_auto.get(0))
        self.cliente.error = None
        self.intentar(momentos[1])
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app._auto_hecho, "2026-12-24")
        self.assertEqual(app._texto_fallo(), "")

    def test_horas_auto_validas_y_minutos_fijos(self):
        app = self.app
        self.assertEqual(
            app._leer_horas_auto("9, 14:30, 20"),
            [(9, None), (14, 30), (20, None)],
        )
        self.assertEqual(
            app._leer_horas_auto("abc, 25, 12:99"), [(10, None)]
        )
        self.assertEqual(
            app._leer_horas_auto("10, 10, 9:05"),
            [(9, 5), (10, None)],
        )
        app.var_auto_hora.set("14:30")
        momentos = app._momentos_auto(self.reloj.date())
        self.assertEqual(len(momentos), 1)
        self.assertEqual((momentos[0].hour, momentos[0].minute), (14, 30))

    def test_guardar_y_cargar_horas_destino_y_cola(self):
        app = self.app
        app.var_auto.set(True)
        app.var_auto_hora.set("9, 14:30, 20")
        app.var_auto_destino.set("Story")
        diario = app._momentos_auto(self.reloj.date())
        hecha = app._clave_slot(diario[0])
        saltada = app._clave_slot(diario[1])
        app._auto_hechos.add(hecha)
        app._auto_saltados.add(saltada)
        app._guardar_ajustes()
        app._cargando_ajustes = True
        app.var_auto_hora.set("7")
        app.var_auto_destino.set("Feed post")
        app._auto_hechos = set()
        app._auto_saltados = set()
        app._cargando_ajustes = False
        app._cargar_ajustes()
        self.assertEqual(app.var_auto_hora.get(), "9, 14:30, 20")
        self.assertEqual(app.var_auto_destino.get(), "Story")
        self.assertEqual(app._destino_auto(), "historia")
        self.assertIn(hecha, app._auto_hechos)
        self.assertIn(saltada, app._auto_saltados)
        self.assertEqual(
            [m.hour for m in app._momentos_auto(self.reloj.date())],
            [9, 14, 20],
        )

    def test_ajustes_viejos_de_auto_post(self):
        app = self.app
        pi.AJUSTES_FILE.write_text(json.dumps({
            "auto_hora": 7, "destino": "historia",
            "auto_hecho": "2026-12-24",
        }), encoding="utf-8")
        app._cargar_ajustes()
        self.assertEqual(app.var_auto_hora.get(), "7")
        self.assertEqual(app.var_auto_destino.get(), "Story")
        self.assertEqual(app._auto_hecho, "2026-12-24")
        self.assertEqual(app._auto_hechos, set())


class PruebaPublicar(BaseConFalsos):
    """Camino de publicar: revision, feed, carrusel, historia, tandas y fallos."""

    def setUp(self):
        super().setUp()
        self.carpeta = self.carpeta_nueva("publicar")
        self.app.var_carpeta.set(str(self.carpeta))

    def con_fotos(self, *nombres):
        rutas = [
            str(self.crear_foto(f"{self.carpeta.name}/{nombre}"))
            for nombre in nombres
        ]
        self.usar_fotos(*rutas)
        return rutas

    def test_sin_cuenta_avisa(self):
        self.con_fotos("foto1.jpg")
        self.app.cliente = None
        self.app.publicar()
        self.assertIsNone(self.revision())
        self.assertEqual(self.dialogos[-1][0], "showinfo")
        self.assertEqual(self.dialogos[-1][1][0], "No account")
        self.assertEqual(self.cliente.subidas, [])

    def test_sin_fotos_avisa(self):
        self.app.publicar()
        self.assertIsNone(self.revision())
        self.assertEqual(self.dialogos[-1][1][0], "No photos")
        self.assertEqual(self.cliente.subidas, [])

    def test_texto_demasiado_largo_avisa(self):
        self.con_fotos("foto1.jpg")
        self.app.texto.insert("1.0", "x" * (pi.MAX_TEXTO + 1))
        self.app.publicar()
        self.assertIsNone(self.revision())
        self.assertEqual(self.dialogos[-1][1][0], "Text too long")
        self.assertEqual(self.cliente.subidas, [])

    def test_firma_activa_vacia_avisa(self):
        app = self.app
        self.con_fotos("foto1.jpg")
        app.var_firma.set(True)
        app.entrada_firma.delete(0, "end")
        app.var_firma_logo.set(False)
        app.publicar()
        self.assertIsNone(self.revision())
        self.assertEqual(self.dialogos[-1][1][0], "Missing signature")
        self.assertEqual(self.cliente.subidas, [])

    def test_cancelar_la_revision_no_publica(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg")
        app.texto.insert("1.0", "Hola")
        app.publicar()
        self.assertIsNotNone(self.revision())
        self.tocar_revision("Back")
        self.atender_cola()
        self.assertIsNone(self.revision())
        self.assertIsNone(app._ventana_revision)
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app.fotos, rutas)
        self.assertEqual(app.publicadas, {})
        self.assertEqual(self.finales, [])

    def test_publicar_una_foto(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg")
        self.publicar(texto="Hola mundo")
        self.assertEqual(len(self.cliente.subidas), 1)
        archivo, texto = self.cliente.subidas[0]
        self.assertEqual(texto, "Hola mundo")
        self.assertTrue(archivo.endswith(".jpg"), archivo)
        self.assertNotEqual(archivo, rutas[0])
        self.assertEqual(app.fotos, [])
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)
        self.assertEqual(app.publicadas[app._clave_ruta(rutas[0])], "CODIGO")
        self.assertEqual(app.posts_dia, 1)
        lineas = pi.POSTED_FILE.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lineas), 1)
        self.assertIn("CODIGO" + chr(9) + rutas[0], lineas[0])
        posts = pi.POSTS_FILE.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(posts), 1)
        self.assertTrue(posts[0].endswith(chr(9) + "1"), posts[0])
        self.assertIn("CODIGO" + chr(9) + "123456", posts[0])
        self.assertTrue(
            any("The post is published." in t for t in self.finales)
        )
        self.assertEqual(app._texto_fallo(), "")
        self.assertEqual(self.avisos, [])
        self.assertFalse(app.ocupado)

    def test_publicar_carrusel(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg", "foto3.jpg")
        self.publicar(texto="Tres fotos")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(len(self.cliente.carruseles), 1)
        archivos, texto = self.cliente.carruseles[0]
        self.assertEqual(len(archivos), 3)
        self.assertEqual(len(set(archivos)), 3)
        self.assertEqual(texto, "Tres fotos")
        self.assertEqual(app.fotos, [])
        for ruta in rutas:
            self.assertIn(app._clave_ruta(ruta), app.publicadas)
        self.assertEqual(app.posts_dia, 1)
        posts = pi.POSTS_FILE.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(posts), 1)
        self.assertTrue(posts[0].endswith(chr(9) + "3"), posts[0])
        self.assertTrue(
            any("The post is published." in t for t in self.finales)
        )

    def test_publicar_historia(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg")
        self.publicar(texto="Historia", destino="historia")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(len(self.cliente.historias), 1)
        self.assertEqual(self.cliente.historias[0][1], "Historia")
        self.assertEqual(app.fotos, [])
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)
        self.assertEqual(app.posts_dia, 1)

    def test_historia_con_varias_fotos_solo_la_primera(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg")
        self.publicar(texto="Historia", destino="historia")
        self.assertIn(
            "Only the first photo goes to the story.",
            app.registro.get("1.0", "end"),
        )
        self.assertEqual(len(self.cliente.historias), 1)
        self.assertEqual(app.fotos, [rutas[1]])
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)
        self.assertNotIn(app._clave_ruta(rutas[1]), app.publicadas)
        self.assertEqual(app.posts_dia, 1)

    def test_una_foto_por_post_usa_texto_propio_y_pausa(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg")
        app.var_pausa.set(1)
        app.textos_fotos[rutas[1]] = "Texto dos"
        with mock.patch.object(app, "_pausa", side_effect=self.pausar):
            self.publicar(texto="Comun", destino="separadas")
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(self.cliente.subidas[0][1], "Comun")
        self.assertEqual(self.cliente.subidas[1][1], "Texto dos")
        self.assertEqual(self.pausas, [60.0])
        self.assertEqual(self.cliente.revisar_sesion, 1)
        self.assertIn(
            "The session is still good: the batch starts.",
            app.registro.get("1.0", "end"),
        )
        self.assertEqual(app.fotos, [])
        self.assertEqual(app.posts_dia, 2)
        for ruta in rutas:
            self.assertIn(app._clave_ruta(ruta), app.publicadas)
        self.assertTrue(
            any("2 of 2 photos posted." in t for t in self.finales)
        )

    def test_una_por_dia_espera_hasta_el_dia_siguiente(self):
        app = self.app
        self.con_fotos("foto1.jpg", "foto2.jpg")
        app.var_pausa_unidad.set("day(s)")
        app.var_pausa_hora.set("11")
        with mock.patch.object(app, "_pausa", side_effect=self.pausar):
            self.publicar(texto="Comun", destino="separadas")
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(len(self.pausas), 1)
        self.assertGreater(self.pausas[0], 0)
        self.assertIn(
            "Next photo tomorrow at 11:00",
            app.registro.get("1.0", "end"),
        )
        self.assertEqual(app.posts_dia, 2)
        self.assertEqual(app.fotos, [])
        self.assertEqual(len(app.publicadas), 2)

    def test_fallo_en_la_segunda_marca_solo_la_fallida(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg")
        app.var_pausa.set(1)

        def fallar_en_la_segunda():
            if len(self.cliente.subidas) >= 2:
                self.cliente.error = pi.requests.exceptions.ConnectionError(
                    "sin red"
                )

        self.cliente.al_publicar = fallar_en_la_segunda
        with mock.patch.object(app, "_pausa", side_effect=self.pausar):
            self.publicar(texto="Comun", destino="separadas")
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app.fotos, [rutas[1]])
        self.assertEqual(app.fallidas, {app._clave_ruta(rutas[1])})
        self.assertNotIn(app._clave_ruta(rutas[0]), app.fallidas)
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)
        self.assertNotIn(app._clave_ruta(rutas[1]), app.publicadas)
        self.assertEqual(app.posts_dia, 1)
        self.assertIn("1 photo(s) failed to post", app._texto_fallo())
        self.assertIn("No internet connection", app._texto_fallo())
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("1 photo(s) failed", self.avisos[0])
        self.assertTrue(
            any("1 of 2 photos posted. 1 failed." in t for t in self.finales)
        )

    def test_fallo_al_publicar_una_foto_y_reintentar_fallidas(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg")
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.publicar(texto="Hola")
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app.fotos, rutas)
        self.assertEqual(app.fallidas, {app._clave_ruta(rutas[0])})
        self.assertEqual(app.publicadas, {})
        self.assertEqual(app.posts_dia, 0)
        self.assertFalse(pi.POSTED_FILE.exists())
        self.assertIn("1 photo(s) failed to post", app._texto_fallo())
        self.assertEqual(len(self.avisos), 1)
        self.assertFalse(app.ocupado)

        self.cliente.error = None
        app.reintentar_fallidos()
        self.assertIsNotNone(self.revision())
        self.tocar_revision("Post")
        self.atender_cola()
        self.assertEqual(len(self.cliente.subidas), 2)
        self.assertEqual(app.fallidas, set())
        self.assertEqual(app.fotos, [])
        self.assertEqual(app._texto_fallo(), "")
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)
        self.assertEqual(app.posts_dia, 1)
        self.assertEqual(self.cliente.revisar_sesion, 0)

    def test_sesion_caducada_en_lote_no_publica(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg")
        self.cliente.error_sesion = pi.LoginRequired("expirada")
        app.var_pausa.set(1)
        with mock.patch.object(app, "_pausa", side_effect=self.pausar):
            self.publicar(texto="Comun", destino="separadas")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(self.cliente.revisar_sesion, 1)
        self.assertEqual(app.fotos, rutas)
        self.assertEqual(len(app.fallidas), 2)
        self.assertEqual(app.publicadas, {})
        self.assertEqual(app.posts_dia, 0)
        self.assertFalse(pi.POSTED_FILE.exists())
        self.assertIn("Session expired", app._texto_fallo())
        # Con la ventana oculta, el aviso sale en Windows y al abrirla.
        self.assertTrue(app._reconexion_pendiente)
        self.assertEqual(app._pagina_actual, "cuenta")
        app._reconexion_pendiente = False

    def test_sin_red_al_comprobar_la_sesion_del_lote(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg")
        self.cliente.error_sesion = (
            pi.requests.exceptions.ConnectionError("sin red")
        )
        app.var_pausa.set(1)
        with mock.patch.object(app, "_pausa", side_effect=self.pausar):
            self.publicar(texto="Comun", destino="separadas")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(app.fotos, rutas)
        self.assertEqual(len(app.fallidas), 2)
        self.assertEqual(app.posts_dia, 0)
        self.assertFalse(pi.POSTED_FILE.exists())
        self.assertIn("No internet connection", app._texto_fallo())
        self.assertEqual(self.dialogos[-1][1][0], "Session")
        self.assertIn(
            "could not check the session", self.dialogos[-1][1][1]
        )

    def test_tope_diario_espera_al_dia_siguiente(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg")
        app.tope_dia = 1
        app.posts_dia = 1
        with mock.patch.object(app, "_pausa",
                               side_effect=self.pausar_y_soltar_tope):
            self.publicar(texto="Hola")
        self.assertEqual(len(self.pausas), 1)
        self.assertGreater(self.pausas[0], 0)
        log = app.registro.get("1.0", "end")
        self.assertIn("Daily limit reached (1 posts)", log)
        self.assertIn("A new day started: the batch goes on.", log)
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(app.fotos, [])
        self.assertEqual(app.posts_dia, 1)
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)

    def test_detener_tanda_corta_el_lote(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg", "foto2.jpg")
        app.var_pausa.set(1)

        def detener_despues_de_la_primera():
            if len(self.cliente.subidas) >= 1:
                app.detener.set()

        self.cliente.al_publicar = detener_despues_de_la_primera
        with mock.patch.object(app, "_pausa", side_effect=self.pausar):
            self.publicar(texto="Comun", destino="separadas")
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(self.pausas, [])
        self.assertEqual(app.fotos, [rutas[1]])
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)
        self.assertNotIn(app._clave_ruta(rutas[1]), app.publicadas)
        self.assertEqual(app.posts_dia, 1)
        self.assertTrue(
            any("Batch stopped before the end." in t for t in self.finales)
        )

    def test_hashtags_se_agregan_al_texto_publicado(self):
        app = self.app
        rutas = self.con_fotos("foto1.jpg")
        app.hashtags = ["#uno", "#dos", "#tres"]
        app.hashtags_por_post = 2
        app.hashtags_turno = 0
        app.var_hashtags.set(True)
        self.publicar(texto="Hola")
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(self.cliente.subidas[0][1], "Hola\n\n#uno #dos")
        self.assertEqual(app.hashtags_turno, 2)
        self.assertIn(app._clave_ruta(rutas[0]), app.publicadas)


class FalsaRespuesta:
    """Respuesta de red falsa para las pruebas de la actualizacion."""

    def __init__(self, datos=b"", estado=200, cabeceras=None,
                 json_datos=None):
        self.datos = datos
        self.status_code = estado
        self.headers = cabeceras or {}
        self._json = json_datos

    @property
    def text(self):
        return self.datos.decode("utf-8", "replace")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise pi.requests.exceptions.HTTPError(
                f"HTTP {self.status_code}"
            )

    def iter_content(self, chunk_size=1):
        for inicio in range(0, len(self.datos), chunk_size):
            yield self.datos[inicio:inicio + chunk_size]

    def json(self):
        return self._json


class PruebaHash(unittest.TestCase):
    """SHA256 publicado en la release y en SUMAS.txt."""

    def test_sha256_de_archivo(self):
        with tempfile.TemporaryDirectory(prefix="lightsee_hash_") as carpeta:
            ruta = Path(carpeta) / "dato.bin"
            datos = b"LightSeeAI" * 1000
            ruta.write_bytes(datos)
            self.assertEqual(
                pi.sha256_archivo(ruta),
                hashlib.sha256(datos).hexdigest(),
            )

    def test_limpiar_hash(self):
        valor = "A" * 64
        self.assertEqual(pi.limpiar_hash(valor), "a" * 64)
        self.assertEqual(
            pi.limpiar_hash("sha256:" + valor), "a" * 64
        )
        self.assertEqual(pi.limpiar_hash("`" + valor + "`"), "a" * 64)
        for malo in ("", "abc", "z" * 64, None, "a" * 63, "a" * 65):
            self.assertEqual(pi.limpiar_hash(malo), "")

    def test_hash_en_la_tabla_de_la_release(self):
        bueno = "1" * 64
        otro = "2" * 64
        nl = chr(10)
        notas = nl.join([
            "LightSeeAI 9.9 for Windows.",
            "",
            "## Check that the file arrived complete (SHA256)",
            "",
            "| File | SHA256 |",
            "| --- | --- |",
            f"| LightSeeAI.exe | `{otro}` |",
            f"| LightSeeAI-Setup.exe | `{bueno}` |",
            "",
            "In Windows, run:",
            "",
            "```",
            "certutil -hashfile LightSeeAI-Setup.exe SHA256",
            "```",
            "",
        ])
        self.assertEqual(
            pi.sha256_publicado(notas, "LightSeeAI-Setup.exe"), bueno
        )
        self.assertEqual(
            pi.sha256_publicado(notas, "lightseeai-setup.exe"), bueno
        )
        self.assertEqual(pi.sha256_publicado(notas, "LightSeeAI.exe"), otro)
        self.assertEqual(pi.sha256_publicado(notas, "otro.exe"), "")
        self.assertEqual(pi.sha256_publicado("", "LightSeeAI-Setup.exe"), "")
        self.assertEqual(pi.sha256_publicado(notas, ""), "")

    def test_hash_en_sumas_txt(self):
        bueno = "3" * 64
        otro = "4" * 64
        nl = chr(10)
        texto = nl.join([
            f"{otro}  LightSeeAI.exe",
            f"{bueno} *LightSeeAI-Setup.exe",
            "",
        ])
        self.assertEqual(
            pi.sha256_publicado(texto, "LightSeeAI-Setup.exe"), bueno
        )
        self.assertEqual(pi.sha256_publicado(texto, "LightSeeAI.exe"), otro)


class PruebaActualizacion(BaseConFalsos):
    """Actualizacion: SHA256 publicado, descarga y comprobacion previa."""

    def setUp(self):
        super().setUp()
        app = self.app
        app._version_nueva = "9.9"
        app._url_version = (
            "https://github.com/Yok333/LightSeeAI/releases/tag/v9.9"
        )
        app._url_instalador = "https://ejemplo/LightSeeAI-Setup.exe"
        app._tamano_instalador = 0
        app._hash_instalador = ""
        app._actualizando = False
        app._saliendo = False

    def mensajes(self):
        salida = []
        while True:
            try:
                salida.append(self.app.cola.get_nowait())
            except queue.Empty:
                break
        return salida

    def test_bajar_con_hash_correcto(self):
        datos = b"LightSeeAI setup de prueba" * 100
        bueno = hashlib.sha256(datos).hexdigest()
        destino = self._tmp / "LightSeeAI-Setup-9.9.exe"
        respuesta = FalsaRespuesta(
            datos=datos,
            cabeceras={"Content-Length": str(len(datos))},
        )
        with mock.patch.object(pi.requests, "get", return_value=respuesta):
            self.app._bajar_actualizacion(
                self.app._url_instalador, destino, len(datos), bueno
            )
        salida = self.mensajes()
        self.assertEqual(
            salida[0], ("actualizacion", ("progreso", 100))
        )
        self.assertEqual(
            salida[-1], ("actualizacion", ("listo", str(destino)))
        )
        self.assertEqual(destino.read_bytes(), datos)

    def test_bajar_con_hash_incorrecto_borra_el_archivo(self):
        datos = b"LightSeeAI setup de prueba" * 100
        destino = self._tmp / "LightSeeAI-Setup-9.9.exe"
        respuesta = FalsaRespuesta(datos=datos)
        with mock.patch.object(pi.requests, "get", return_value=respuesta):
            self.app._bajar_actualizacion(
                self.app._url_instalador, destino, len(datos), "0" * 64
            )
        salida = self.mensajes()
        self.assertEqual(salida[-1], ("actualizacion", ("hash", "")))
        self.assertFalse(destino.exists())

    def test_bajar_sin_hash_publicado_no_instala(self):
        datos = b"LightSeeAI setup de prueba" * 100
        destino = self._tmp / "LightSeeAI-Setup-9.9.exe"
        respuesta = FalsaRespuesta(datos=datos)
        with mock.patch.object(pi.requests, "get", return_value=respuesta):
            self.app._bajar_actualizacion(
                self.app._url_instalador, destino, len(datos), ""
            )
        salida = self.mensajes()
        self.assertEqual(salida[-1], ("actualizacion", ("hash", "")))
        self.assertFalse(destino.exists())

    def test_bajar_tamano_incorrecto_no_instala(self):
        datos = b"LightSeeAI setup de prueba" * 100
        bueno = hashlib.sha256(datos).hexdigest()
        destino = self._tmp / "LightSeeAI-Setup-9.9.exe"
        respuesta = FalsaRespuesta(datos=datos)
        with mock.patch.object(pi.requests, "get", return_value=respuesta):
            self.app._bajar_actualizacion(
                self.app._url_instalador, destino, len(datos) + 1, bueno
            )
        salida = self.mensajes()
        self.assertEqual(salida[-1][0], "actualizacion")
        self.assertEqual(salida[-1][1][0], "error")
        self.assertFalse(destino.exists())

    def test_atender_listo_instala_con_hash_correcto(self):
        app = self.app
        datos = b"LightSeeAI setup" * 50
        ruta = self._tmp / "LightSeeAI-Setup-9.9.exe"
        ruta.write_bytes(datos)
        app._hash_instalador = hashlib.sha256(datos).hexdigest()
        llamadas = []

        def popen(args, **kwargs):
            llamadas.append((args, kwargs))
            return object()

        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.subprocess, "Popen", side_effect=popen), \
             mock.patch.object(app.raiz, "after", return_value="x"):
            app._atender_actualizacion(("listo", str(ruta)))
            self.assertEqual(llamadas, [])
            self.assertEqual(
                app.boton_actualizar.cget("text"), "Backing up..."
            )
            self.atender_cola()
        self.assertEqual(len(llamadas), 1)
        args = llamadas[0][0]
        self.assertEqual(args[0], str(ruta))
        self.assertIn("--update", args)
        self.assertIn("--dest", args)
        self.assertTrue(app._saliendo)
        self.assertFalse(app._actualizando)
        self.assertIn("Installing it now", app.registro.get("1.0", "end"))
        self.assertEqual(self.dialogos, [])

    def test_atender_listo_con_hash_incorrecto_no_ejecuta(self):
        app = self.app
        datos = b"LightSeeAI setup" * 50
        ruta = self._tmp / "LightSeeAI-Setup-9.9.exe"
        ruta.write_bytes(datos)
        app._hash_instalador = "0" * 64
        with mock.patch.object(pi.subprocess, "Popen") as popen, \
             mock.patch.object(app.raiz, "after", return_value="x"):
            app._atender_actualizacion(("listo", str(ruta)))
        popen.assert_not_called()
        self.assertFalse(app._saliendo)
        self.assertFalse(app._actualizando)
        self.assertTrue(
            any("SHA256" in str(dialogo[1]) for dialogo in self.dialogos)
        )
        self.assertIn(
            "does not match the SHA256", app.registro.get("1.0", "end")
        )

    def test_instalar_sin_hash_publicado_no_baja(self):
        app = self.app
        app._hash_instalador = ""
        app._tamano_instalador = 10
        with mock.patch.object(pi.os, "startfile", create=True) as startfile, \
             mock.patch.object(pi.requests, "get") as get, \
             mock.patch.object(pi.threading, "Thread") as hilo:
            app.instalar_actualizacion()
        get.assert_not_called()
        hilo.assert_not_called()
        startfile.assert_called_once_with(app._url_version)
        self.assertFalse(app._actualizando)
        self.assertTrue(
            any("SHA256" in str(dialogo[1]) for dialogo in self.dialogos)
        )

    def test_actualizacion_completa_verifica_e_instala(self):
        app = self.app
        datos = b"LightSeeAI setup completo" * 200
        bueno = hashlib.sha256(datos).hexdigest()
        app._tamano_instalador = len(datos)
        app._hash_instalador = bueno
        respuesta = FalsaRespuesta(
            datos=datos,
            cabeceras={"Content-Length": str(len(datos))},
        )
        llamadas = []

        def popen(args, **kwargs):
            llamadas.append(args)
            return object()

        with mock.patch.object(pi.requests, "get", return_value=respuesta), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.tempfile, "gettempdir",
                               return_value=str(self._tmp)), \
             mock.patch.object(pi.subprocess, "Popen", side_effect=popen), \
             mock.patch.object(app.raiz, "after", return_value="x"):
            app.instalar_actualizacion()
            self.atender_cola()
        self.assertFalse(app._actualizando)
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(
            llamadas[0][0], str(self._tmp / "LightSeeAI-Setup-9.9.exe")
        )
        self.assertTrue(app._saliendo)
        self.assertEqual(self.dialogos, [])

    def test_actualizacion_con_hash_incorrecto_no_ejecuta(self):
        app = self.app
        datos = b"LightSeeAI setup completo" * 200
        app._tamano_instalador = len(datos)
        app._hash_instalador = "0" * 64
        respuesta = FalsaRespuesta(
            datos=datos,
            cabeceras={"Content-Length": str(len(datos))},
        )
        with mock.patch.object(pi.requests, "get", return_value=respuesta), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.tempfile, "gettempdir",
                               return_value=str(self._tmp)), \
             mock.patch.object(pi.subprocess, "Popen") as popen, \
             mock.patch.object(app.raiz, "after", return_value="x"):
            app.instalar_actualizacion()
            self.atender_cola()
        popen.assert_not_called()
        self.assertFalse(app._saliendo)
        self.assertFalse(app._actualizando)
        self.assertFalse((self._tmp / "LightSeeAI-Setup-9.9.exe").exists())
        self.assertTrue(
            any("SHA256" in str(dialogo[1]) for dialogo in self.dialogos)
        )

    def test_instalar_hace_la_copia_de_datos_antes_de_ejecutar(self):
        app = self.app
        shutil.rmtree(pi.BACKUPS_DIR, ignore_errors=True)
        shutil.rmtree(pi.DATA_DIR, ignore_errors=True)
        pi.DATA_DIR.mkdir(parents=True, exist_ok=True)
        (pi.DATA_DIR / "marca.txt").write_text("dato", encoding="utf-8")
        datos = b"LightSeeAI setup" * 50
        ruta = self._tmp / "LightSeeAI-Setup-9.9.exe"
        ruta.write_bytes(datos)
        app._hash_instalador = hashlib.sha256(datos).hexdigest()
        antes = []

        def popen(args, **kwargs):
            antes.append(len(list(pi.BACKUPS_DIR.glob("datos-*.zip"))))
            return object()

        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.subprocess, "Popen", side_effect=popen), \
             mock.patch.object(app.raiz, "after", return_value="x"):
            app._atender_actualizacion(("listo", str(ruta)))
            self.assertEqual(antes, [])
            self.assertTrue(app._actualizando)
            self.atender_cola()
        self.assertEqual(antes, [1])
        self.assertFalse(app._actualizando)
        copias = list(pi.BACKUPS_DIR.glob("datos-*.zip"))
        self.assertEqual(len(copias), 1)
        with zipfile.ZipFile(copias[0]) as copia:
            self.assertIn("marca.txt", copia.namelist())
        self.assertEqual(app._copia_auto, "2026-12-24")
        self.assertTrue(app._saliendo)

    def test_si_falla_la_copia_no_instala(self):
        app = self.app
        datos = b"LightSeeAI setup" * 50
        ruta = self._tmp / "LightSeeAI-Setup-9.9.exe"
        ruta.write_bytes(datos)
        app._hash_instalador = hashlib.sha256(datos).hexdigest()
        with mock.patch.object(pi, "hacer_copia_automatica",
                               side_effect=OSError("sin espacio")), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.subprocess, "Popen") as popen, \
             mock.patch.object(app.raiz, "after", return_value="x"):
            app._atender_actualizacion(("listo", str(ruta)))
            self.atender_cola()
        popen.assert_not_called()
        self.assertFalse(app._saliendo)
        self.assertFalse(app._actualizando)
        self.assertFalse(app._copia_haciendo)
        self.assertEqual(app._copia_auto, "")
        self.assertTrue(
            any("backup" in str(dialogo[1]) for dialogo in self.dialogos)
        )
        self.assertIn(
            "Could not make the backup", app.registro.get("1.0", "end")
        )

    def datos_release(self, cuerpo, asset_extra=None):
        instalador = {
            "name": "LightSeeAI-Setup.exe",
            "browser_download_url": "https://ejemplo/LightSeeAI-Setup.exe",
            "size": 20,
        }
        instalador.update(asset_extra or {})
        return {
            "tag_name": "v9.9",
            "html_url": (
                "https://github.com/Yok333/LightSeeAI/releases/tag/v9.9"
            ),
            "body": cuerpo,
            "assets": [
                {
                    "name": "LightSeeAI.exe",
                    "browser_download_url": "https://ejemplo/LightSeeAI.exe",
                    "size": 10,
                },
                instalador,
            ],
        }

    def probar_revision(self, datos, respuesta_get=None):
        app = self.app
        respuesta = FalsaRespuesta(json_datos=datos)
        conseguir = respuesta_get or (lambda url, **_k: respuesta)
        revisar = type(self)._guardar_version
        with mock.patch.object(pi.requests, "get", side_effect=conseguir), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            revisar(app)
            self.atender_cola()

    def test_revisar_version_toma_el_hash_de_las_notas(self):
        app = self.app
        bueno = "a" * 64
        notas = chr(10).join([
            "| File | SHA256 |",
            "| --- | --- |",
            f"| LightSeeAI-Setup.exe | `{bueno}` |",
        ])
        self.probar_revision(self.datos_release(notas))
        self.assertEqual(app._version_nueva, "9.9")
        self.assertEqual(
            app._url_instalador, "https://ejemplo/LightSeeAI-Setup.exe"
        )
        self.assertEqual(app._tamano_instalador, 20)
        self.assertEqual(app._hash_instalador, bueno)
        self.assertTrue(app.boton_actualizar.winfo_manager())

    def test_revisar_version_usa_el_digest_del_asset(self):
        app = self.app
        bueno = "b" * 64
        datos = self.datos_release(
            "Sin tabla de hashes.", {"digest": "sha256:" + bueno}
        )
        self.probar_revision(datos)
        self.assertEqual(app._hash_instalador, bueno)

    def test_revisar_version_usa_sumas_txt_si_no_hay_hash(self):
        app = self.app
        bueno = "c" * 64
        datos = self.datos_release("Sin tabla de hashes.")
        datos["assets"].append({
            "name": "SUMAS.txt",
            "browser_download_url": "https://ejemplo/SUMAS.txt",
            "size": 80,
        })
        sumas = f"{bueno}  LightSeeAI-Setup.exe{chr(10)}"

        def responder(url, **_kwargs):
            if url == pi.URL_ULTIMA_VERSION:
                return FalsaRespuesta(json_datos=datos)
            return FalsaRespuesta(datos=sumas.encode("utf-8"))

        self.probar_revision(datos, responder)
        self.assertEqual(app._hash_instalador, bueno)

    def test_revisar_version_sin_hash_publicado(self):
        app = self.app
        self.probar_revision(self.datos_release("Sin tabla de hashes."))
        self.assertEqual(app._version_nueva, "9.9")
        self.assertEqual(
            app._url_instalador, "https://ejemplo/LightSeeAI-Setup.exe"
        )
        self.assertEqual(app._hash_instalador, "")


class PruebaCopias(BaseConFalsos):
    """Copias automaticas de datos: semanal, antes de actualizar y ultimas 3."""

    def setUp(self):
        super().setUp()
        self.copias = pi.BACKUPS_DIR
        self.datos = pi.DATA_DIR
        shutil.rmtree(self.copias, ignore_errors=True)
        shutil.rmtree(self.datos, ignore_errors=True)
        self.datos.mkdir(parents=True, exist_ok=True)
        (self.datos / "ajustes.json").write_text(
            '{"inicio": 1}', encoding="utf-8"
        )
        (self.datos / "ia").mkdir()
        (self.datos / "ia" / "history.db").write_bytes(b"historial")

    def test_copia_automatica_guarda_la_carpeta_datos(self):
        ruta = pi.hacer_copia_automatica(self.reloj)
        self.assertTrue(ruta.is_file())
        self.assertEqual(ruta.parent, self.copias)
        with zipfile.ZipFile(ruta) as copia:
            nombres = set(copia.namelist())
            self.assertIn("ajustes.json", nombres)
            self.assertIn("ia/history.db", nombres)
            self.assertEqual(copia.read("ajustes.json"), b'{"inicio": 1}')
            self.assertEqual(copia.read("ia/history.db"), b"historial")

    def test_conserva_las_ultimas_tres(self):
        rutas = []
        for dia in range(5):
            rutas.append(
                pi.hacer_copia_automatica(self.reloj + timedelta(days=dia))
            )
        quedan = sorted(self.copias.glob("datos-*.zip"))
        self.assertEqual(len(quedan), 3)
        self.assertEqual(quedan, rutas[-3:])
        for vieja in rutas[:2]:
            self.assertFalse(vieja.exists())
        with zipfile.ZipFile(quedan[-1]) as copia:
            self.assertFalse(
                any(nombre.startswith("copias") for nombre in copia.namelist())
            )

    def test_no_toca_archivos_ajenos_en_copias(self):
        self.copias.mkdir(parents=True, exist_ok=True)
        mia = self.copias / "mia.zip"
        mia.write_bytes(b"no tocar")
        nota = self.copias / "nota.txt"
        nota.write_text("hola", encoding="utf-8")
        for dia in range(5):
            pi.hacer_copia_automatica(self.reloj + timedelta(days=dia))
        self.assertTrue(mia.is_file())
        self.assertTrue(nota.is_file())
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 3)

    def test_misma_hora_no_se_pisa(self):
        primera = pi.hacer_copia_automatica(self.reloj)
        segunda = pi.hacer_copia_automatica(self.reloj)
        self.assertNotEqual(primera, segunda)
        self.assertTrue(primera.is_file())
        self.assertTrue(segunda.is_file())
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 2)

    def test_copia_semanal_primera_vez_y_a_los_siete_dias(self):
        app = self.app
        self.assertEqual(app._copia_auto, "")
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.assertEqual(app._copia_auto, "")
            self.assertTrue(app._copia_haciendo)
            self.atender_cola()
        self.assertFalse(app._copia_haciendo)
        self.assertEqual(app._copia_auto, "2026-12-24")
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("copia_auto"), "2026-12-24")
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 1)
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertFalse(
                app._copia_semanal(self.reloj + timedelta(days=6))
            )
            self.atender_cola()
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 1)
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(
                app._copia_semanal(self.reloj + timedelta(days=7))
            )
            self.atender_cola()
        self.assertEqual(app._copia_auto, "2026-12-31")
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 2)

    def test_copia_semanal_con_fecha_mala_hace_la_copia(self):
        app = self.app
        app._copia_auto = "no-es-fecha"
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.atender_cola()
        self.assertEqual(app._copia_auto, "2026-12-24")
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 1)

    def test_revisar_copia_automatica_guarda_y_reprograma(self):
        app = self.app
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app._revisar_copia_automatica()
            self.assertIsNotNone(app._id_copia)
            self._cancelar_timers()
            self.atender_cola()
        copias = list(self.copias.glob("datos-*.zip"))
        self.assertEqual(len(copias), 1)
        self.assertEqual(app._copia_auto, "2026-12-24")
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app._revisar_copia_automatica()
            self._cancelar_timers()
            self.atender_cola()
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 1)

    def test_la_copia_en_hilo_no_toca_la_interfaz(self):
        app = self.app
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(app, "escribir",
                               side_effect=AssertionError("UI")), \
             mock.patch.object(app, "estado",
                               side_effect=AssertionError("UI")), \
             mock.patch.object(app, "_guardar_ajustes",
                               side_effect=AssertionError("UI")), \
             mock.patch.object(app, "_atender_copia",
                               side_effect=AssertionError("UI")):
            self.assertTrue(app._empezar_copia(ahora=self.reloj))
        self.assertTrue(app._copia_haciendo)
        self.assertEqual(app._copia_auto, "")
        pendientes = list(app.cola.queue)
        self.assertEqual([tipo for tipo, _ in pendientes], ["copia"])
        tipo, dato = pendientes[0]
        self.assertEqual(dato["fecha"], "2026-12-24")
        self.assertEqual(dato["error"], "")
        self.assertFalse(dato["actualizar"])
        self.assertTrue(Path(dato["destino"]).is_file())
        self.atender_cola()
        self.assertFalse(app._copia_haciendo)
        self.assertEqual(app._copia_auto, "2026-12-24")

    def test_no_hay_dos_copias_a_la_vez(self):
        app = self.app
        self.atender_cola()
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.assertEqual(app.cola.qsize(), 1)
            self.assertFalse(
                app._copia_semanal(self.reloj + timedelta(days=8))
            )
            self.assertEqual(app.cola.qsize(), 1)
            self.atender_cola()
            self.assertFalse(app._copia_haciendo)
            self.assertTrue(
                app._copia_semanal(self.reloj + timedelta(days=8))
            )
            self.atender_cola()
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 2)

    def test_copia_semanal_fallida_avisa_y_reintenta(self):
        app = self.app
        with mock.patch.object(pi, "hacer_copia_automatica",
                               side_effect=OSError("sin espacio")), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.atender_cola()
        self.assertFalse(app._copia_haciendo)
        self.assertEqual(app._copia_auto, "")
        self.assertEqual(self.dialogos, [])
        self.assertIn(
            "Automatic backup: sin espacio", app.registro.get("1.0", "end")
        )
        with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.atender_cola()
        self.assertEqual(app._copia_auto, "2026-12-24")
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 1)

    def test_borra_zip_temporal_de_una_copia_cortada(self):
        self.copias.mkdir(parents=True, exist_ok=True)
        sobrante = self.copias / "datos-2026-12-20_090000.zip.tmp"
        sobrante.write_bytes(b"medias")
        ruta = pi.hacer_copia_automatica(self.reloj)
        self.assertFalse(sobrante.exists())
        self.assertTrue(ruta.is_file())

    def test_actualizacion_espera_a_la_copia_semanal(self):
        app = self.app
        app._version_nueva = "9.9"
        app._url_version = "https://ejemplo/release"
        datos = b"LightSeeAI setup" * 50
        ruta = self._tmp / "LightSeeAI-Setup-9.9.exe"
        ruta.write_bytes(datos)
        app._hash_instalador = hashlib.sha256(datos).hexdigest()
        llamadas = []

        def popen(args, **kwargs):
            llamadas.append(args)
            return object()

        with mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.subprocess, "Popen", side_effect=popen), \
             mock.patch.object(app.raiz, "after", return_value="x"):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.assertTrue(app._copia_haciendo)
            app._atender_actualizacion(("listo", str(ruta)))
            self.assertEqual(llamadas, [])
            self.assertTrue(app._actualizando)
            self.assertEqual(
                app.boton_actualizar.cget("text"), "Backing up..."
            )
            self.assertEqual(app._copia_pendiente, ruta)
            self.atender_cola()
        self.assertEqual(len(llamadas), 1)
        self.assertTrue(app._saliendo)
        self.assertFalse(app._actualizando)
        self.assertFalse(app._copia_haciendo)
        self.assertIsNone(app._copia_pendiente)
        self.assertEqual(app._copia_auto, "2026-12-24")
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 2)
        self.assertEqual(self.dialogos, [])

    def test_carpeta_extra_recibe_la_copia_y_conserva_tres(self):
        app = self.app
        extra = self._tmp / "nube"
        app._carpeta_copia_extra = str(extra)
        for dia in range(5):
            with mock.patch.object(pi.threading, "Thread", HiloEnLinea):
                self.assertTrue(
                    app._copia_semanal(self.reloj + timedelta(days=7 * dia))
                )
                self.atender_cola()
        texto = app.registro.get("1.0", "end")
        self.assertIn("Automatic backup copied to:", texto)
        self.assertIn(str(extra), texto)
        en_extra = sorted(extra.glob("datos-*.zip"))
        en_copias = sorted(self.copias.glob("datos-*.zip"))
        self.assertEqual(len(en_extra), 3)
        self.assertEqual([r.name for r in en_extra], [r.name for r in en_copias])
        self.assertEqual(
            json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8")).get(
                "copia_extra"
            ),
            str(extra),
        )

    def test_falla_la_carpeta_extra_solo_es_un_aviso(self):
        app = self.app
        app._carpeta_copia_extra = str(self._tmp / "nube" / "sub")
        self.dialogos.clear()
        with mock.patch.object(pi, "copiar_copia_a_carpeta",
                               side_effect=OSError("disco lleno")), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.atender_cola()
        self.assertFalse(app._copia_haciendo)
        self.assertEqual(app._copia_auto, "2026-12-24")
        self.assertEqual(len(list(self.copias.glob("datos-*.zip"))), 1)
        texto = app.registro.get("1.0", "end")
        self.assertIn("Automatic backup saved:", texto)
        self.assertIn("extra folder could not be saved: disco lleno", texto)
        self.assertEqual(self.dialogos, [])

    def test_copiar_copia_a_carpeta_no_pisa_ni_toca_ajenos(self):
        extra = self._tmp / "copia_extra"
        extra.mkdir(parents=True, exist_ok=True)
        (extra / "mia.zip").write_bytes(b"no tocar")
        ruta = pi.hacer_copia_automatica(self.reloj)
        primera = pi.copiar_copia_a_carpeta(ruta, extra)
        segunda = pi.copiar_copia_a_carpeta(ruta, extra)
        self.assertNotEqual(primera, segunda)
        self.assertTrue(primera.is_file())
        self.assertTrue(segunda.is_file())
        self.assertTrue((extra / "mia.zip").is_file())
        with self.assertRaises(OSError):
            pi.copiar_copia_a_carpeta(ruta, self.copias)

    def test_elegir_carpeta_extra_guarda_y_rechaza_datos_o_copias(self):
        app = self.app
        extra = self._tmp / "nube_extra"
        app._elegir_carpeta_copia_extra(carpeta=str(extra))
        self.assertEqual(app._carpeta_copia_extra, str(extra))
        self.assertEqual(app._texto_copia_extra(), str(extra))
        self.assertEqual(
            json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8")).get(
                "copia_extra"
            ),
            str(extra),
        )
        for mala in (pi.DATA_DIR, pi.DATA_DIR / "sub", pi.BACKUPS_DIR):
            with self.subTest(mala=mala):
                app._elegir_carpeta_copia_extra(carpeta=str(mala))
                self.assertEqual(app._carpeta_copia_extra, str(extra))
        self.assertTrue(self.dialogos)
        self.assertEqual(self.dialogos[-1][0], "showinfo")
        app._elegir_carpeta_copia_extra(carpeta="")
        self.assertEqual(app._carpeta_copia_extra, "")
        self.assertEqual(app._texto_copia_extra(), "No extra folder")
        self.assertEqual(
            json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8")).get(
                "copia_extra"
            ),
            "",
        )

    def test_cargar_ajustes_lee_la_carpeta_extra(self):
        app = self.app
        guardado = {}
        if pi.AJUSTES_FILE.exists():
            guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        guardado["copia_extra"] = str(self._tmp / "nube_json")
        pi.AJUSTES_FILE.write_text(json.dumps(guardado), encoding="utf-8")
        app._cargar_ajustes()
        self.assertEqual(app._carpeta_copia_extra, str(self._tmp / "nube_json"))

    def test_ventana_de_restaurar_muestra_carpeta_extra(self):
        app = self.app
        extra = self._tmp / "nube_ui"
        app._carpeta_copia_extra = str(extra)
        visto = {}

        def revisar():
            for ventana in self._ventanas():
                if ventana.title() != "Restore a backup":
                    continue
                visto["carpeta"] = (
                    self.buscar(ventana, tk.Label, str(extra)) is not None
                )
                visto["elegir"] = (
                    self.buscar(ventana, ttk.Button, "Choose folder...")
                    is not None
                )
                visto["quitar"] = (
                    self.buscar(ventana, ttk.Button, "No extra folder")
                    is not None
                )
                cancelar = self.buscar(ventana, ttk.Button, "Cancel")
                if cancelar is not None:
                    cancelar.invoke()
                return
            self.raiz.after(30, revisar)

        self.raiz.after(30, revisar)
        app.restaurar_copia()
        self.assertEqual(
            visto, {"carpeta": True, "elegir": True, "quitar": True}
        )

    def test_copia_automatica_excluye_modelo_registros_y_clave(self):
        (self.datos / "ia" / "local_ai").mkdir()
        (self.datos / "ia" / "local_ai" / "modelo.gguf").write_bytes(
            b"modelo" * 1000
        )
        (self.datos / "ia" / "logs").mkdir()
        (self.datos / "ia" / "logs" / "local_ai.log").write_text(
            "log", encoding="utf-8"
        )
        (self.datos / "actividad.txt").write_text("log", encoding="utf-8")
        (self.datos / "actividad.old.txt").write_text("viejo", encoding="utf-8")
        (self.datos / "clave.bin").write_bytes(b"secreto")
        ruta = pi.hacer_copia_automatica(self.reloj)
        with zipfile.ZipFile(ruta) as copia:
            nombres = set(copia.namelist())
        self.assertIn("ia/history.db", nombres)
        self.assertIn("ajustes.json", nombres)
        for prohibido in (
            "ia/local_ai/modelo.gguf", "ia/logs/local_ai.log",
            "actividad.txt", "actividad.old.txt", "clave.bin",
        ):
            self.assertNotIn(prohibido, nombres)

    def test_copia_manual_guarda_todo(self):
        (self.datos / "ia" / "local_ai").mkdir()
        (self.datos / "ia" / "local_ai" / "modelo.gguf").write_bytes(b"modelo")
        (self.datos / "clave.bin").write_bytes(b"secreto")
        destino = self._tmp / "manual.zip"
        nombres = pi.copiar_datos(destino)
        self.assertIn("ia/local_ai/modelo.gguf", nombres)
        self.assertIn("clave.bin", nombres)
        with zipfile.ZipFile(destino) as copia:
            self.assertIn("ia/local_ai/modelo.gguf", copia.namelist())

    def test_verificar_copia_detecta_daño_y_faltantes(self):
        ruta = pi.hacer_copia_automatica(self.reloj)
        with zipfile.ZipFile(ruta) as copia:
            nombres = copia.namelist()
        pi.verificar_copia(ruta, nombres)
        with self.assertRaises(zipfile.BadZipFile):
            pi.verificar_copia(ruta, nombres + ["falta.txt"])
        mala = self._tmp / "mala.zip"
        mala.write_bytes(b"no es un zip")
        with self.assertRaises(zipfile.BadZipFile):
            pi.verificar_copia(mala, [])
        corrupta = self._tmp / "corrupta.zip"
        with zipfile.ZipFile(corrupta, "w", zipfile.ZIP_STORED) as copia:
            copia.writestr("dato.txt", "hola mundo")
        corrupta.write_bytes(
            corrupta.read_bytes().replace(b"hola mundo", b"XXXX mundo")
        )
        with self.assertRaises(zipfile.BadZipFile):
            pi.verificar_copia(corrupta, ["dato.txt"])

    def test_si_la_copia_sale_dañada_no_se_guarda(self):
        with mock.patch.object(pi, "verificar_copia",
                               side_effect=zipfile.BadZipFile("roto")):
            with self.assertRaises(zipfile.BadZipFile):
                pi.hacer_copia_automatica(self.reloj)
        self.assertEqual(list(self.copias.glob("datos-*.zip")), [])
        self.assertEqual(list(self.copias.glob("*.tmp")), [])

    def test_copia_semanal_dañada_avisa_y_no_apunta_la_fecha(self):
        app = self.app
        with mock.patch.object(pi, "verificar_copia",
                               side_effect=zipfile.BadZipFile("roto")), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            self.assertTrue(app._copia_semanal(self.reloj))
            self.atender_cola()
        self.assertEqual(app._copia_auto, "")
        self.assertEqual(self.dialogos, [])
        self.assertIn("Automatic backup: roto", app.registro.get("1.0", "end"))

    def test_lista_de_copias_con_fecha_y_tamano(self):
        primera = pi.hacer_copia_automatica(self.reloj - timedelta(days=1))
        segunda = pi.hacer_copia_automatica(self.reloj)
        copias = pi.copias_automaticas()
        self.assertEqual([c[0] for c in copias], [segunda, primera])
        self.assertEqual(copias[0][1], "2026-12-24 09:00")
        self.assertEqual(copias[1][1], "2026-12-23 09:00")
        self.assertEqual(copias[0][2], segunda.stat().st_size)
        self.assertEqual(pi.fecha_copia("datos-2026-12-24_090000-2.zip"),
                         "2026-12-24 09:00")
        self.assertEqual(pi.tamano_texto(12), "12 B")
        self.assertEqual(pi.tamano_texto(2048), "2 KB")
        self.assertEqual(pi.tamano_texto(3 * 1024 * 1024), "3.0 MB")

    def test_ventana_de_restaurar_muestra_las_tres_copias(self):
        app = self.app
        for dia in range(4):
            pi.hacer_copia_automatica(self.reloj - timedelta(days=dia))
        antes = set(app.raiz.winfo_children())
        with mock.patch.object(app.raiz, "wait_window", return_value=None):
            app.restaurar_copia()
        nuevas = [w for w in app.raiz.winfo_children() if w not in antes]
        self.assertEqual(len(nuevas), 1)
        ventana = nuevas[0]
        textos = []
        botones = []

        def recorrer(widget):
            if isinstance(widget, ttk.Button):
                botones.append(str(widget.cget("text")))
            try:
                textos.append(str(widget.cget("text")))
            except tk.TclError:
                pass
            for hijo in widget.winfo_children():
                recorrer(hijo)

        recorrer(ventana)
        ventana.destroy()
        self.assertEqual(botones.count("Restore"), 3)
        self.assertTrue(any("2026-12-24 09:00" in t for t in textos))
        self.assertTrue(any("2026-12-22 09:00" in t for t in textos))
        self.assertFalse(any("2026-12-21 09:00" in t for t in textos))
        self.assertTrue(
            any(t.endswith(" KB") or t.endswith(" B") for t in textos
                if "2026-12-24 09:00" in t)
        )

    def test_restaurar_hace_copia_previa_y_devuelve_los_datos(self):
        app = self.app
        original = (self.datos / "ajustes.json").read_text(encoding="utf-8")
        (self.datos / "borrador.txt").write_text("viejo", encoding="utf-8")
        copia = pi.hacer_copia_automatica(self.reloj - timedelta(days=1))
        (self.datos / "ajustes.json").write_text(
            '{"cambio": 1}', encoding="utf-8"
        )
        (self.datos / "borrador.txt").unlink()
        previas = set(self.copias.glob("datos-*.zip"))
        self.assertTrue(app._restaurar_desde(copia))
        self.assertEqual(
            (self.datos / "ajustes.json").read_text(encoding="utf-8"),
            original,
        )
        self.assertEqual(
            (self.datos / "borrador.txt").read_text(encoding="utf-8"), "viejo"
        )
        despues = set(self.copias.glob("datos-*.zip"))
        nuevas = sorted(despues - previas)
        self.assertEqual(len(nuevas), 1)
        with zipfile.ZipFile(nuevas[0]) as z:
            self.assertEqual(z.read("ajustes.json"), b'{"cambio": 1}')
        registro = app.registro.get("1.0", "end")
        self.assertIn("Backup saved before restoring", registro)
        self.assertIn("Backup restored", registro)

    def test_restaurar_si_falla_la_copia_previa_no_toca_datos(self):
        app = self.app
        copia = pi.hacer_copia_automatica(self.reloj - timedelta(days=1))
        (self.datos / "ajustes.json").write_text(
            '{"cambio": 1}', encoding="utf-8"
        )
        with mock.patch.object(pi, "hacer_copia_automatica",
                               side_effect=OSError("sin espacio")):
            self.assertFalse(app._restaurar_desde(copia))
        self.assertEqual(
            (self.datos / "ajustes.json").read_text(encoding="utf-8"),
            '{"cambio": 1}',
        )
        self.assertTrue(any("backup" in str(d[1]) for d in self.dialogos))
        self.assertIn(
            "Nothing was restored", app.etiqueta_estado.cget("text")
        )

    def test_restaurar_copia_dañada_no_cambia_los_datos(self):
        app = self.app
        mala = self._tmp / "mala.zip"
        mala.write_bytes(b"no es un zip")
        self.assertFalse(app._restaurar_desde(mala))
        self.assertEqual(
            (self.datos / "ajustes.json").read_text(encoding="utf-8"),
            '{"inicio": 1}',
        )
        self.assertTrue(
            any("could not be opened" in str(d[1]) for d in self.dialogos)
        )

    def test_restaurar_elegida_pide_confirmacion(self):
        app = self.app
        copia = pi.hacer_copia_automatica(self.reloj - timedelta(days=1))
        (self.datos / "ajustes.json").write_text(
            '{"cambio": 1}', encoding="utf-8"
        )
        with mock.patch.object(pi.messagebox, "askyesno", return_value=False):
            app._restaurar_elegida(copia)
        self.assertEqual(
            (self.datos / "ajustes.json").read_text(encoding="utf-8"),
            '{"cambio": 1}',
        )
        app._restaurar_elegida(copia)
        self.assertEqual(
            (self.datos / "ajustes.json").read_text(encoding="utf-8"),
            '{"inicio": 1}',
        )

    def test_la_fecha_de_la_copia_se_guarda_en_ajustes(self):
        app = self.app
        app._copia_auto = "2026-12-20"
        app._guardar_ajustes()
        app._copia_auto = ""
        app._cargar_ajustes()
        self.assertEqual(app._copia_auto, "2026-12-20")


class FalsoWinreg:
    """Registro de Windows falso: guarda los valores en un diccionario."""

    HKEY_CURRENT_USER = "HKCU"
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        self.valores = {}
        self.falla = False

    def OpenKey(self, raiz, ruta, *args):
        if self.falla:
            raise OSError("sin acceso al registro")
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def QueryValueEx(self, clave, nombre):
        if self.falla or nombre not in self.valores:
            raise OSError("valor no encontrado")
        return self.valores[nombre], self.REG_SZ

    def SetValueEx(self, clave, nombre, reservado, tipo, valor):
        if self.falla:
            raise OSError("sin acceso al registro")
        self.valores[nombre] = valor

    def DeleteValue(self, clave, nombre):
        if self.falla:
            raise OSError("sin acceso al registro")
        if nombre not in self.valores:
            raise FileNotFoundError(nombre)
        del self.valores[nombre]


class PruebaInicio(BaseConFalsos):
    """Arranque con Windows y arranque en la bandeja."""

    def test_arranque_en_bandeja_con_argumento(self):
        self.assertTrue(pi.pedir_bandeja(["--tray"]))
        self.assertTrue(pi.pedir_bandeja(["foto.jpg", "--TRAY"]))
        self.assertFalse(pi.pedir_bandeja([]))
        self.assertFalse(pi.pedir_bandeja(["foto.jpg"]))

    def test_inicio_con_windows_activa_y_quita(self):
        falso = FalsoWinreg()
        with mock.patch.object(pi, "winreg", falso):
            self.assertFalse(pi.inicio_con_windows())
            self.assertTrue(pi.poner_inicio_windows(True))
            self.assertEqual(
                falso.valores[pi.RUN_NOMBRE], pi.comando_inicio()
            )
            self.assertIn("--tray", pi.comando_inicio())
            self.assertTrue(pi.inicio_con_windows())
            self.assertTrue(pi.poner_inicio_windows(False))
            self.assertNotIn(pi.RUN_NOMBRE, falso.valores)
            self.assertFalse(pi.inicio_con_windows())
            self.assertTrue(pi.poner_inicio_windows(False))

    def test_migrar_inicio_windows_pasa_entrada_vieja(self):
        falso = FalsoWinreg()
        falso.valores[pi.RUN_NOMBRE_ANTERIOR] = '"C:\\viejo\\SnaplyAI.exe" --tray'
        with mock.patch.object(pi, "winreg", falso):
            self.assertTrue(pi.migrar_inicio_windows())
            self.assertNotIn(pi.RUN_NOMBRE_ANTERIOR, falso.valores)
            self.assertEqual(falso.valores[pi.RUN_NOMBRE], pi.comando_inicio())
            self.assertTrue(pi.inicio_con_windows())
            falso.valores[pi.RUN_NOMBRE_ANTERIOR] = "resto viejo"
            self.assertTrue(pi.poner_inicio_windows(False))
            self.assertNotIn(pi.RUN_NOMBRE, falso.valores)
            self.assertNotIn(pi.RUN_NOMBRE_ANTERIOR, falso.valores)

    def test_inicio_con_windows_sin_acceso(self):
        falso = FalsoWinreg()
        falso.falla = True
        with mock.patch.object(pi, "winreg", falso):
            self.assertFalse(pi.inicio_con_windows())
            self.assertFalse(pi.poner_inicio_windows(True))
        with mock.patch.object(pi, "winreg", None):
            self.assertFalse(pi.inicio_con_windows())
            self.assertFalse(pi.poner_inicio_windows(True))

    def test_casilla_arranque_cambia_el_registro(self):
        app = self.app
        falso = FalsoWinreg()
        app.var_inicio.set(False)
        with mock.patch.object(pi, "winreg", falso):
            app.var_inicio.set(True)
            app._cambiar_inicio()
            self.assertIn(pi.RUN_NOMBRE, falso.valores)
            self.assertIn(
                "will start with Windows", app.registro.get("1.0", "end")
            )
            app.var_inicio.set(False)
            app._cambiar_inicio()
            self.assertNotIn(pi.RUN_NOMBRE, falso.valores)
        falso.falla = True
        app.var_inicio.set(True)
        with mock.patch.object(pi, "winreg", falso):
            app._cambiar_inicio()
        self.assertFalse(app.var_inicio.get())
        self.assertIn(
            "could not change the Windows startup option",
            app.registro.get("1.0", "end"),
        )


class _RutasMigrantes:
    """Aplica un resultado de migracion y restaura las rutas al salir."""

    NOMBRES = (
        "DATA_DIR", "BACKUPS_DIR", "SESSION_FILE", "DEVICE_FILE", "USER_FILE",
        "PASSWORD_FILE", "AJUSTES_FILE", "POSTED_FILE", "POSTS_FILE",
        "HUELLAS_FILE", "BORRADOR_FILE", "ESTILOS_FILE", "TEXTOS_FILE",
        "ACTIVIDAD_FILE", "ERROR_LOG_FILE", "ENTRADA_FILE", "CUENTAS_FILE",
        "CUENTAS_DIR", "CALENDARIO_FILE", "HISTORIAL_POSTS_FILE", "VOZ_FILE",
        "COLLAGES_DIR",
    )

    def __init__(self, resultado):
        self.resultado = resultado
        self.previos = {}
        self.env = None

    def __enter__(self):
        self.previos = {nombre: getattr(pi, nombre) for nombre in self.NOMBRES}
        self.env = pi.os.environ.get("LIGHTSEEAI_DIR")
        pi._aplicar_migracion(self.resultado)
        return self

    def __exit__(self, *args):
        for nombre, valor in self.previos.items():
            setattr(pi, nombre, valor)
        if self.env is None:
            pi.os.environ.pop("LIGHTSEEAI_DIR", None)
        else:
            pi.os.environ["LIGHTSEEAI_DIR"] = self.env
        return False


class PruebaMigracionDatos(unittest.TestCase):
    """Migracion automatica de los datos de SnaplyAI a LightSeeAI."""

    def setUp(self):
        self._tmp = Path(tempfile.mkdtemp(prefix="lightsee_migra_"))
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)
        self.vieja = self._tmp / "Programs" / "SnaplyAI"
        self.nueva = self._tmp / "Programs" / "LightSeeAI"
        self.datos_viejos = self.vieja / "datos"
        self.copias_viejas = self.vieja / "copias"
        (self.datos_viejos / "ia").mkdir(parents=True)
        self.copias_viejas.mkdir(parents=True)
        self.sesion = json.dumps({
            "authorization": "synthetic-session-token",
            "uuid": "synthetic-user",
        }).encode("utf-8")
        self.ajustes = {
            "firma_activa": True,
            "firma": "Old signature",
            "firma_logo_activo": True,
            "firma_logo": str(self.vieja / "logo_marca.png"),
            "carpeta": str(self.vieja / "fotos"),
            "export_calidad": 77,
            "asistente_visto": True,
            "vigilar": False,
        }
        (self.datos_viejos / "ajustes.json").write_text(
            json.dumps(self.ajustes), encoding="utf-8"
        )
        (self.datos_viejos / "sesion.json").write_bytes(self.sesion)
        (self.datos_viejos / "clave.bin").write_bytes(b"clave-cifrada")
        (self.datos_viejos / "usuario.txt").write_text("old_user", encoding="utf-8")
        (self.datos_viejos / "borrador.json").write_text(
            json.dumps({
                "texto": "Draft from older version",
                "fotos": [], "textos_fotos": {},
            }),
            encoding="utf-8",
        )
        (self.datos_viejos / "textos.json").write_text(
            json.dumps([{"nombre": "Old text", "texto": "Saved text"}]),
            encoding="utf-8",
        )
        (self.datos_viejos / "ia" / "config.json").write_text(
            json.dumps({"motor": "local"}), encoding="utf-8"
        )
        (self.vieja / "logo_marca.png").write_bytes(b"PNG-old-logo")
        with zipfile.ZipFile(
            self.copias_viejas / "datos-2026-12-24_120000.zip", "w"
        ) as copia:
            copia.writestr("ajustes.json", json.dumps({
                "firma": "Backup signature",
                "export_calidad": 66,
                "firma_logo": str(self.vieja / "logo_marca.png"),
            }))
            copia.writestr("sesion.json", self.sesion)
        for nombre in pi.ARCHIVOS_APP_ANTERIOR:
            (self.vieja / nombre).write_bytes(b"old app file")
        self.usuario = (
            "datos/ajustes.json", "datos/sesion.json", "datos/clave.bin",
            "datos/usuario.txt", "datos/borrador.json", "datos/textos.json",
            "datos/ia/config.json",
            "copias/datos-2026-12-24_120000.zip", "logo_marca.png",
        )
        self.antes = {
            rel: (self.vieja / rel).read_bytes() for rel in self.usuario
        }

    def _migrar(self):
        return pi.migrar_datos_legado(self.nueva, [self.vieja])

    def test_migra_todo_y_conserva_sesion_y_ajustes(self):
        info = self._migrar()
        self.assertEqual(info["estado"], "migrado")
        self.assertEqual(info["origen"], self.vieja)
        self.assertEqual(info["datos"], self.nueva / "datos")
        self.assertEqual(info["copias"], self.nueva / "copias")
        for rel, contenido in self.antes.items():
            if rel == "datos/ajustes.json":
                continue
            self.assertEqual((self.nueva / rel).read_bytes(), contenido)
        datos = json.loads(
            (self.nueva / "datos/ajustes.json").read_text(encoding="utf-8")
        )
        for clave, valor in self.ajustes.items():
            if clave in ("firma_logo", "carpeta"):
                continue
            self.assertEqual(datos[clave], valor)
        self.assertEqual(
            datos["firma_logo"], str(self.nueva / "logo_marca.png")
        )
        self.assertEqual(datos["carpeta"], str(self.nueva / "fotos"))
        self.assertFalse(self.datos_viejos.exists())
        self.assertFalse(self.copias_viejas.exists())
        self.assertFalse((self.vieja / "logo_marca.png").exists())
        self.assertFalse((self.nueva / ".migracion_lightseeai").exists())
        self.assertFalse((self.nueva / pi.MARCADOR_ORIGEN).exists())
        with _RutasMigrantes(info):
            self.assertEqual(pi.DATA_DIR, self.nueva / "datos")
            self.assertEqual(pi.SESSION_FILE.read_bytes(), self.sesion)
            self.assertEqual(pi.BACKUPS_DIR, self.nueva / "copias")
            self.assertEqual(
                pi.os.environ["LIGHTSEEAI_DIR"],
                str(self.nueva / "datos" / "ia"),
            )

    def test_borra_carpeta_vieja_si_solo_tenia_datos(self):
        for nombre in pi.ARCHIVOS_APP_ANTERIOR:
            (self.vieja / nombre).unlink()
        info = self._migrar()
        self.assertEqual(info["estado"], "migrado")
        self.assertFalse(self.vieja.exists())
        self.assertTrue((self.nueva / "datos/sesion.json").is_file())

    def test_sin_datos_viejos_no_hace_nada(self):
        info = pi.migrar_datos_legado(
            self.nueva, [self._tmp / "Programs" / "no_existe"]
        )
        self.assertEqual(info["estado"], "sin_datos")
        self.assertEqual(info["datos"], self.nueva / "datos")
        self.assertFalse((self.nueva / "datos").exists())
        self.assertFalse((self.nueva / "copias").exists())

    def test_no_pisa_datos_nuevos_que_ya_existen(self):
        (self.nueva / "datos").mkdir(parents=True)
        marcador = self.nueva / "datos/ajustes.json"
        marcador.write_text('{"firma": "nueva"}', encoding="utf-8")
        info = self._migrar()
        self.assertEqual(info["estado"], "existente")
        self.assertEqual(
            marcador.read_text(encoding="utf-8"), '{"firma": "nueva"}'
        )
        self.assertTrue((self.datos_viejos / "sesion.json").is_file())
        self.assertFalse((self.nueva / "datos/sesion.json").exists())

    def test_si_falla_copia_conserva_datos_viejos_y_avisa(self):
        with mock.patch.object(
            pi.shutil, "copytree", side_effect=OSError("disk full (simulated)")
        ):
            info = self._migrar()
        self.assertEqual(info["estado"], "error")
        self.assertEqual(info["datos"], self.vieja / "datos")
        self.assertEqual(info["copias"], self.vieja / "copias")
        for rel, contenido in self.antes.items():
            self.assertEqual((self.vieja / rel).read_bytes(), contenido)
        self.assertFalse((self.nueva / "datos").exists())
        self.assertFalse((self.nueva / "copias").exists())
        self.assertFalse((self.nueva / ".migracion_lightseeai").exists())
        mensaje = info["mensaje"]
        self.assertIn("could not copy your SnaplyAI data", mensaje)
        self.assertIn("safe", mensaje)
        self.assertIn(str(self.vieja / "datos"), mensaje)
        self.assertIn("disk full (simulated)", mensaje)
        with _RutasMigrantes(info):
            self.assertEqual(pi.DATA_DIR, self.vieja / "datos")
            self.assertEqual(pi.BACKUPS_DIR, self.vieja / "copias")
            self.assertEqual(pi.SESSION_FILE.read_bytes(), self.sesion)
            self.assertEqual(pi.USER_FILE.read_text(encoding="utf-8"), "old_user")

    def test_busca_snaplyai_en_la_carpeta_del_usuario(self):
        carpeta = self._tmp / "usuario" / "SnaplyAI"
        (carpeta / "datos").mkdir(parents=True)
        (carpeta / "datos" / "sesion.json").write_bytes(self.sesion)
        base = self._tmp / "Programas" / "LightSeeAI"
        entorno = {
            "LOCALAPPDATA": str(self._tmp / "local"),
            "APPDATA": str(self._tmp / "roaming"),
            "ProgramFiles": str(self._tmp / "pf"),
            "ProgramFiles(x86)": str(self._tmp / "pf86"),
        }
        with mock.patch.object(
            pi.Path, "home", return_value=self._tmp / "usuario"
        ), mock.patch.dict(pi.os.environ, entorno), mock.patch.object(
            pi.winreg, "OpenKey", side_effect=OSError
        ):
            encontradas = pi.buscar_datos_snaplyai(base)
        self.assertIn(carpeta, encontradas)

    def test_importar_conserva_la_sesion_nueva_y_trae_lo_que_falta(self):
        datos = self.nueva / "datos"
        (datos / "ia").mkdir(parents=True)
        sesion_nueva = b'{"authorization": "sesion-nueva"}'
        (datos / "sesion.json").write_bytes(sesion_nueva)
        (datos / "ajustes.json").write_text(
            json.dumps({"export_calidad": 92, "nuevo": True}),
            encoding="utf-8",
        )
        (datos / "publicadas.txt").write_text("ruta\tnueva\n", encoding="utf-8")
        (self.datos_viejos / "publicadas.txt").write_text(
            "ruta\tvieja\nruta\tnueva\n", encoding="utf-8"
        )
        (self.datos_viejos / "huellas.txt").write_text("abc\n", encoding="utf-8")
        (self.datos_viejos / "ia" / "local_ai").mkdir()
        (self.datos_viejos / "ia" / "local_ai" / "modelo.bin").write_bytes(
            b"grande"
        )
        info = pi.importar_datos_snaplyai(self.vieja, self.nueva)
        self.assertEqual(info["estado"], "importado")
        self.assertGreater(info["copiados"], 0)
        self.assertEqual((datos / "sesion.json").read_bytes(), sesion_nueva)
        ajustes = json.loads(
            (datos / "ajustes.json").read_text(encoding="utf-8")
        )
        self.assertEqual(ajustes["export_calidad"], 92)
        self.assertTrue(ajustes["nuevo"])
        self.assertEqual(ajustes["firma"], "Old signature")
        lineas = (datos / "publicadas.txt").read_text(
            encoding="utf-8"
        ).splitlines()
        self.assertIn("ruta\tvieja", lineas)
        self.assertIn("ruta\tnueva", lineas)
        self.assertTrue((datos / "huellas.txt").is_file())
        self.assertTrue((datos / "textos.json").is_file())
        self.assertEqual((datos / "clave.bin").read_bytes(), b"clave-cifrada")
        self.assertFalse((datos / "ia" / "local_ai").exists())
        self.assertTrue(
            (self.nueva / "copias" / "datos-2026-12-24_120000.zip").is_file()
        )
        self.assertEqual(
            (self.datos_viejos / "sesion.json").read_bytes(), self.sesion
        )

    def test_copia_vieja_de_snaplyai_se_restaura_desde_lightseeai(self):
        info = self._migrar()
        with _RutasMigrantes(info):
            falso = SimpleNamespace(raiz=None, textos=[])
            falso.escribir = falso.textos.append
            falso.estado = lambda texto, color=None: falso.textos.append(texto)
            copia_vieja = (
                self.nueva / "copias" / "datos-2026-12-24_120000.zip"
            )
            self.assertTrue(pi.App._restaurar_desde(falso, copia_vieja))
            datos = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
            self.assertEqual(datos["firma"], "Backup signature")
            self.assertEqual(datos["export_calidad"], 66)
            self.assertEqual(
                datos["firma_logo"], str(self.nueva / "logo_marca.png")
            )
            self.assertEqual(pi.SESSION_FILE.read_bytes(), self.sesion)
            self.assertTrue(any("Backup restored" in t for t in falso.textos))
            self.assertGreaterEqual(
                len(list((self.nueva / "copias").glob("datos-*.zip"))), 2
            )


class PruebaInstalador(unittest.TestCase):
    """Instalar, quitar y ventana del desinstalador, sin tocar accesos ni el
    registro."""

    def setUp(self):
        self._tmp = Path(tempfile.mkdtemp(prefix="lightsee_inst_"))
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)

    def _carpeta_con_datos(self, nombre="app"):
        destino = self._tmp / nombre
        (destino / "datos").mkdir(parents=True)
        for archivo in ("LightSeeAI.exe", "Uninstall LightSeeAI.exe", "README.txt"):
            (destino / archivo).write_bytes(b"x")
        (destino / "datos" / "marca.txt").write_text("dato", encoding="utf-8")
        return destino

    def test_desinstalar_sin_ventana_conserva_datos_si_no_se_piden(self):
        destino = self._carpeta_con_datos()
        with mock.patch.object(ins, "quitar_accesos") as accesos, \
                mock.patch.object(ins, "quitar_registro") as registro:
            self.assertEqual(ins.desinstalar_silencioso(destino, False), 0)
        accesos.assert_called_once_with()
        registro.assert_called_once_with()
        self.assertFalse((destino / "LightSeeAI.exe").exists())
        self.assertFalse((destino / "README.txt").exists())
        self.assertEqual(
            (destino / "datos" / "marca.txt").read_text(encoding="utf-8"),
            "dato",
        )

    def test_desinstalar_sin_ventana_borra_datos_si_se_piden(self):
        destino = self._carpeta_con_datos()
        with mock.patch.object(ins, "quitar_accesos"), \
                mock.patch.object(ins, "quitar_registro"):
            self.assertEqual(ins.desinstalar_silencioso(destino, True), 0)
        self.assertFalse(destino.exists())

    def test_borrar_al_cerrar_conserva_datos_hasta_terminar(self):
        destino = self._carpeta_con_datos("cierre")
        with mock.patch.object(ins.time, "sleep"):
            ins.borrar_cuando_cierre(destino, True)
        self.assertFalse((destino / "LightSeeAI.exe").exists())
        self.assertTrue((destino / "datos" / "marca.txt").is_file())
        destino2 = self._carpeta_con_datos("cierre2")
        with mock.patch.object(ins.time, "sleep"):
            ins.borrar_cuando_cierre(destino2, False)
        self.assertFalse(destino2.exists())

    def test_instalar_sin_ventana_usa_la_opcion_de_escritorio(self):
        destino = self._tmp / "nueva"
        with mock.patch.object(ins, "instalar") as instalar:
            self.assertEqual(ins.instalar_silencioso(destino, False), 0)
        instalar.assert_called_once_with(destino, False)
        with mock.patch.object(ins, "instalar", side_effect=OSError("sin sitio")), \
                mock.patch.object(ins, "aviso") as aviso:
            self.assertEqual(ins.instalar_silencioso(destino), 1)
        self.assertTrue(aviso.call_args[0][2])

    def test_argumentos_en_linea_de_comandos(self):
        destino = self._tmp / "destino"
        with mock.patch.object(ins.sys, "argv", [
                "LightSeeAI Setup.exe", "--quiet", "--no-desktop",
                "--dest", str(destino)]), \
                mock.patch.object(ins, "instalar_silencioso",
                                  return_value=0) as instalar:
            with self.assertRaises(SystemExit) as salida:
                ins.main()
        self.assertEqual(salida.exception.code, 0)
        instalar.assert_called_once_with(destino, False)
        with mock.patch.object(ins.sys, "argv", [
                "Uninstall LightSeeAI.exe", "--uninstall", "--quiet",
                "--remove-data"]), \
                mock.patch.object(ins, "desinstalar_silencioso",
                                  return_value=0) as desinstalar:
            with self.assertRaises(SystemExit) as salida:
                ins.main()
        self.assertEqual(salida.exception.code, 0)
        desinstalar.assert_called_once_with(None, True)

    def _ventana_quitar(self, destino, marcar):
        ventana = object.__new__(ins.Ventana)
        ventana.quitar = True
        ventana.destino = destino
        ventana.var_extra = SimpleNamespace(get=lambda: marcar)
        ventana.estado = SimpleNamespace(configure=lambda **_k: None)
        return ventana

    def _desinstalar_desde_la_ventana(self, marcar, nombre):
        """Como Windows Settings: abre el desinstalador y se pulsa Remove."""
        destino = self._carpeta_con_datos(nombre)
        propio = destino / "Uninstall LightSeeAI.exe"
        temp = self._tmp / f"temp_{nombre}"
        temp.mkdir()
        with mock.patch.object(ins.sys, "frozen", True, create=True), \
                mock.patch.object(ins.sys, "executable", str(propio)), \
                mock.patch.object(ins, "quitar_accesos") as accesos, \
                mock.patch.object(ins, "quitar_registro") as registro, \
                mock.patch.object(ins, "quitar_inicio_windows") as inicio, \
                mock.patch.object(ins.tempfile, "gettempdir",
                                  return_value=str(temp)), \
                mock.patch.object(ins.subprocess, "Popen") as popen:
            self._ventana_quitar(destino, marcar)._quitar()
        accesos.assert_called_once_with()
        registro.assert_called_once_with()
        inicio.assert_called_once_with(destino)
        return destino, temp, popen.call_args[0][0]

    def test_windows_settings_quitar_sin_marcar_conserva_datos(self):
        destino, temp, argumentos = self._desinstalar_desde_la_ventana(
            False, "ajustes_sin"
        )
        copia = temp / "lightseeai_limpiar.exe"
        self.assertEqual(argumentos[:3], [str(copia), "--limpiar", str(destino)])
        self.assertIn("--conservar-datos", argumentos)
        self.assertTrue(copia.is_file())
        self.assertTrue((destino / "datos" / "marca.txt").is_file())
        # La copia temporal termina el trabajo cuando el desinstalador cierra.
        with mock.patch.object(ins.sys, "argv",
                               [str(copia)] + argumentos[1:]), \
                mock.patch.object(ins.time, "sleep"):
            ins.main()
        self.assertEqual(
            (destino / "datos" / "marca.txt").read_text(encoding="utf-8"),
            "dato",
        )
        self.assertEqual([h.name for h in destino.iterdir()], ["datos"])
        self.assertFalse((destino / "LightSeeAI.exe").exists())
        self.assertFalse((destino / "Uninstall LightSeeAI.exe").exists())

    def test_windows_settings_quitar_marcando_borra_datos(self):
        destino, temp, argumentos = self._desinstalar_desde_la_ventana(
            True, "ajustes_con"
        )
        self.assertNotIn("--conservar-datos", argumentos)
        self.assertFalse((destino / "datos").exists())
        with mock.patch.object(ins.sys, "argv",
                               [str(temp / "lightseeai_limpiar.exe")] + argumentos[1:]), \
                mock.patch.object(ins.time, "sleep"):
            ins.main()
        self.assertFalse(destino.exists())

    def test_windows_settings_usa_la_ventana_del_desinstalador(self):
        with mock.patch.object(ins.sys, "argv",
                               ["Uninstall LightSeeAI.exe", "--uninstall"]), \
                mock.patch.object(ins, "Ventana") as ventana:
            ins.main()
        ventana.assert_called_once_with(True)


class _RegistroFalso:
    """Registro de Windows falso para Run y Uninstall."""

    HKEY_CURRENT_USER = "HKCU"
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self, valores=None, existentes=None):
        self.valores = dict(valores or {})
        self.existentes = set(
            existentes if existentes is not None else self.valores
        )
        self.borradas = []

    def OpenKey(self, raiz, ruta, *args):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def QueryValueEx(self, clave, nombre):
        if nombre not in self.valores:
            raise FileNotFoundError(nombre)
        return self.valores[nombre], self.REG_SZ

    def SetValueEx(self, clave, nombre, reservado, tipo, valor):
        self.valores[nombre] = valor
        self.existentes.add(nombre)

    def DeleteValue(self, clave, nombre):
        self.borradas.append(nombre)
        self.valores.pop(nombre, None)
        self.existentes.discard(nombre)

    def DeleteKey(self, raiz, clave):
        if clave not in self.existentes:
            raise FileNotFoundError(clave)
        self.existentes.remove(clave)
        self.borradas.append(clave)


class PruebaReemplazoInstalador(unittest.TestCase):
    """El instalador reemplaza SnaplyAI y migra el arranque con Windows."""

    def setUp(self):
        # resolve() quita nombres cortos de Windows (RUNNER~1) de las rutas
        # temporales, para que las comparaciones usen la misma ruta canonica.
        self._tmp = Path(tempfile.mkdtemp(prefix="lightsee_reemplazo_")).resolve()
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)
        self.programas = self._tmp / "Programs"
        self.vieja = self.programas / "SnaplyAI"
        self.nueva = self.programas / "LightSeeAI"
        self.fuente = self._tmp / "fuente"
        (self.vieja / "datos").mkdir(parents=True)
        (self.vieja / "copias").mkdir()
        self.fuente.mkdir()
        for nombre in ins.ARCHIVOS_APP_ANTERIOR:
            (self.vieja / nombre).write_bytes(b"viejo")
        (self.vieja / "datos" / "ajustes.json").write_text(
            '{"firma": "vieja"}', encoding="utf-8"
        )
        (self.vieja / "datos" / "sesion.json").write_text(
            '{"authorization": "sesion"}', encoding="utf-8"
        )
        (self.vieja / "copias" / "datos-2026-01-01_100000.zip").write_bytes(b"PK")
        (self.vieja / "logo_marca.png").write_bytes(b"logo")
        for nombre in (
            "LightSeeAI.exe", "Uninstall LightSeeAI.exe", "icono.ico",
            "logo.png", "README.txt",
        ):
            (self.fuente / nombre).write_bytes(b"nuevo")

    def _instalar(self, escritorio=False):
        with mock.patch.object(ins, "carpeta_origen", return_value=self.fuente), \
                mock.patch.object(ins, "carpeta_app", return_value=self.nueva), \
                mock.patch.object(ins, "carpeta_app_anterior",
                                  return_value=self.vieja), \
                mock.patch.object(ins, "_carpeta_anterior_registro",
                                  return_value=None), \
                mock.patch.object(ins, "crear_acceso") as acceso, \
                mock.patch.object(ins, "registrar") as registrar, \
                mock.patch.object(ins, "migrar_inicio_windows") as inicio, \
                mock.patch.object(ins, "quitar_accesos_anteriores") as acc_old, \
                mock.patch.object(ins, "quitar_registro_anterior") as reg_old:
            resultado = ins.instalar(self.nueva, escritorio)
        return resultado, acceso, registrar, inicio, acc_old, reg_old

    def test_instalar_reemplaza_app_vieja_y_conserva_sus_datos(self):
        resultado, acceso, registrar, inicio, acc_old, reg_old = self._instalar()
        self.assertIn("copied", resultado)
        for nombre in (
            "LightSeeAI.exe", "icono.ico", "logo.png", "README.txt",
        ):
            self.assertTrue((self.nueva / nombre).is_file())
        for nombre in ins.ARCHIVOS_APP_ANTERIOR:
            self.assertFalse((self.vieja / nombre).exists())
        self.assertEqual(
            (self.vieja / "datos" / "ajustes.json").read_text(encoding="utf-8"),
            '{"firma": "vieja"}',
        )
        self.assertTrue((self.vieja / "datos" / "sesion.json").is_file())
        self.assertTrue(
            (self.vieja / "copias" / "datos-2026-01-01_100000.zip").is_file()
        )
        self.assertTrue((self.vieja / "logo_marca.png").is_file())
        marcador = self.nueva / ins.MARCADOR_ORIGEN
        self.assertEqual(Path(marcador.read_text(encoding="utf-8")), self.vieja)
        acceso.assert_called_once()
        self.assertEqual(acceso.call_args[0][0], ins.carpeta_inicio() / "LightSeeAI.lnk")
        registrar.assert_called_once_with(self.nueva, self.nueva / ins.EXE_APP)
        inicio.assert_called_once_with(self.nueva / ins.EXE_APP)
        acc_old.assert_called_once_with()
        reg_old.assert_called_once_with()

    def test_si_la_vieja_solo_tenia_apps_se_borra_la_carpeta(self):
        shutil.rmtree(self.vieja / "datos")
        shutil.rmtree(self.vieja / "copias")
        (self.vieja / "logo_marca.png").unlink()
        resultado, acceso, _registrar, _inicio, _acc, _reg = self._instalar(True)
        self.assertIn("copied", resultado)
        self.assertFalse(self.vieja.exists())
        self.assertFalse((self.nueva / ins.MARCADOR_ORIGEN).exists())
        self.assertEqual(acceso.call_count, 2)

    def test_no_toca_la_vieja_si_el_destino_no_es_el_normal(self):
        with mock.patch.object(ins, "carpeta_app", return_value=self._tmp / "otro"), \
                mock.patch.object(ins, "carpeta_app_anterior",
                                  return_value=self.vieja), \
                mock.patch.object(ins, "_carpeta_anterior_registro",
                                  return_value=None):
            con_datos = ins.limpiar_instalacion_anterior(self._tmp / "temporal")
        self.assertEqual(con_datos, [])
        for nombre in ins.ARCHIVOS_APP_ANTERIOR:
            self.assertTrue((self.vieja / nombre).is_file())

    def test_quitar_accesos_quita_nuevos_y_viejos(self):
        inicio = self._tmp / "inicio"
        escritorio = self._tmp / "escritorio"
        inicio.mkdir()
        escritorio.mkdir()
        for carpeta in (inicio, escritorio):
            for nombre in ("LightSeeAI.lnk", "SnaplyAI.lnk", "otro.lnk"):
                (carpeta / nombre).write_bytes(b"x")
        with mock.patch.object(ins, "carpeta_inicio", return_value=inicio), \
                mock.patch.object(ins, "carpeta_escritorio", return_value=escritorio):
            ins.quitar_accesos()
        for carpeta in (inicio, escritorio):
            self.assertEqual([h.name for h in carpeta.iterdir()], ["otro.lnk"])

    def test_quitar_registro_quita_ambas_claves(self):
        falso = _RegistroFalso(existentes={
            ins.CLAVE_DESINSTALACION, ins.CLAVE_ANTERIOR,
        })
        with mock.patch.object(ins, "winreg", falso):
            ins.quitar_registro()
        self.assertFalse(falso.existentes)
        self.assertCountEqual(falso.borradas, [
            ins.CLAVE_DESINSTALACION, ins.CLAVE_ANTERIOR,
        ])

    def test_migrar_inicio_windows_pasa_al_nombre_nuevo(self):
        self.nueva.mkdir(parents=True)
        exe_viejo = self.vieja / "SnaplyAI.exe"
        falso = _RegistroFalso({
            "SnaplyAI": f'"{exe_viejo}" --tray',
            "Otro": "no tocar",
        })
        with mock.patch.object(ins, "winreg", falso), \
                mock.patch.object(ins, "carpeta_app", return_value=self.nueva):
            self.assertTrue(ins.migrar_inicio_windows(self.nueva / ins.EXE_APP))
        self.assertNotIn("SnaplyAI", falso.valores)
        self.assertEqual(
            falso.valores["LightSeeAI"],
            f'"{self.nueva / ins.EXE_APP}" --tray',
        )
        self.assertEqual(falso.valores["Otro"], "no tocar")
        with mock.patch.object(ins, "winreg", falso), \
                mock.patch.object(ins, "carpeta_app", return_value=self.nueva):
            self.assertTrue(ins.quitar_inicio_windows(self.nueva))
        self.assertNotIn("LightSeeAI", falso.valores)
        self.assertEqual(falso.valores["Otro"], "no tocar")

    def test_quitar_inicio_con_destino_ajeno_no_toca_el_registro_real(self):
        normal = self._tmp / "Programs" / "LightSeeAI"
        normal.mkdir(parents=True)
        falso = _RegistroFalso({
            "LightSeeAI": f'"{normal / ins.EXE_APP}" --tray',
            "SnaplyAI": f'"{self.vieja / ins.EXE_APP_ANTERIOR}" --tray',
        })
        with mock.patch.object(ins, "winreg", falso), \
                mock.patch.object(ins, "carpeta_app", return_value=normal):
            self.assertTrue(ins.quitar_inicio_windows(self._tmp / "otro"))
        self.assertIn("LightSeeAI", falso.valores)
        self.assertIn("SnaplyAI", falso.valores)
        with mock.patch.object(ins, "winreg", falso), \
                mock.patch.object(ins, "carpeta_app", return_value=normal):
            self.assertTrue(ins.quitar_inicio_windows(normal))
        self.assertNotIn("LightSeeAI", falso.valores)
        self.assertNotIn("SnaplyAI", falso.valores)


class IconoTrayFalso:
    """Icono de bandeja falso: anota avisos y si lo detuvieron."""

    def __init__(self):
        self.avisos = []
        self.detenido = False

    def notify(self, mensaje, titulo):
        self.avisos.append((mensaje, titulo))

    def stop(self):
        self.detenido = True


class PruebaAsistente(BaseConFalsos):
    """Asistente de primera vez y boton Check everything."""

    def setUp(self):
        super().setUp()
        app = self.app
        app.cliente = None
        app.cuenta = ""
        app.var_carpeta.set("")
        app.var_vigilar.set(False)
        app.var_tray.set(False)
        app.var_inicio.set(False)
        app.var_firma.set(False)
        app.var_firma_logo.set(False)
        app.ruta_logo_firma = ""
        app.entrada_firma.delete(0, "end")
        app.var_borde.set(True)
        app.var_auto.set(False)
        app.var_auto_hora.set("10")
        app.var_auto_destino.set("Feed post")
        for clave in pi.DIAS_AUTO:
            app.var_auto_dias[clave].set(False)
        app._asistente_visto = False
        app._ventana_asistente = None
        app._asistente_en_revision = False
        app.etiquetas_asistente_check = {}

    def abrir(self, paso=0):
        app = self.app
        app.abrir_asistente(paso)
        self.raiz.update_idletasks()
        return app._ventana_asistente

    def revisar(self):
        return {
            d["clave"]: d for d in self.app._revisar_configuracion()
        }

    def test_abre_primera_vez_y_guarda_la_marca(self):
        app = self.app
        self.assertEqual(str(app.boton_asistente.cget("text")), "Setup guide")
        # Si la ventana esta escondida en la bandeja, no se abre solo.
        with mock.patch.object(app.raiz, "state", return_value="withdrawn"), \
                mock.patch.object(app.raiz, "winfo_viewable",
                                  return_value=False):
            app._abrir_asistente_primera_vez()
        self.assertIsNone(app._ventana_asistente)
        self.assertIs(app._asistente_visto, False)
        with mock.patch.object(app.raiz, "state", return_value="normal"), \
                mock.patch.object(app.raiz, "winfo_viewable",
                                  return_value=True):
            app._abrir_asistente_primera_vez()
        ventana = app._ventana_asistente
        self.assertIsNotNone(ventana)
        self.assertEqual(ventana.title(), "First-time setup")
        self.assertEqual(
            str(app.etiqueta_asistente_paso.cget("text")), "Step 1 of 4"
        )
        self.assertIn(
            "Connect your account",
            str(app.etiqueta_asistente_titulo.cget("text")),
        )
        self.assertTrue(str(
            app.etiqueta_asistente_estado.cget("text")
        ).startswith("To do: Connect your Instagram account"))
        app.boton_asistente_cerrar.invoke()
        self.assertIsNone(app._ventana_asistente)
        self.assertIs(app._asistente_visto, True)
        self.assertNotIn(ventana, self._ventanas())
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertIs(guardado.get("asistente_visto"), True)
        # Ya visto: no se abre solo otra vez.
        with mock.patch.object(app.raiz, "state", return_value="normal"), \
                mock.patch.object(app.raiz, "winfo_viewable",
                                  return_value=True):
            app._abrir_asistente_primera_vez()
        self.assertIsNone(app._ventana_asistente)
        # El boton de la cabecera lo abre cuando quieras.
        app.boton_asistente.invoke()
        self.assertIsNotNone(app._ventana_asistente)
        self.assertEqual(app._ventana_asistente.title(), "First-time setup")
        app.cerrar_asistente()

    def test_pasos_cuatro_y_navegacion(self):
        app = self.app
        self.abrir()
        self.assertEqual(
            str(app.boton_asistente_atras.cget("state")), "disabled"
        )
        self.assertEqual(
            str(app.boton_asistente_siguiente.cget("text")), "Next"
        )
        app.boton_asistente_siguiente.invoke()
        self.assertEqual(
            str(app.etiqueta_asistente_paso.cget("text")), "Step 2 of 4"
        )
        self.assertIn(
            "photo folder",
            str(app.etiqueta_asistente_titulo.cget("text")),
        )
        self.assertTrue(str(
            app.etiqueta_asistente_estado.cget("text")
        ).startswith("To do: Choose the folder"))
        app.boton_asistente_atras.invoke()
        self.assertEqual(
            str(app.etiqueta_asistente_paso.cget("text")), "Step 1 of 4"
        )
        for _ in range(3):
            app.boton_asistente_siguiente.invoke()
        self.assertEqual(
            str(app.etiqueta_asistente_paso.cget("text")), "Step 4 of 4"
        )
        estado = str(app.etiqueta_asistente_estado.cget("text"))
        self.assertIn("Optional: Auto post is off", estado)
        self.assertIn("To do: Turn on «Minimize to the tray»", estado)
        self.assertEqual(
            str(app.boton_asistente_siguiente.cget("text")), "Finish"
        )
        app.boton_asistente_siguiente.invoke()
        self.assertIsNone(app._ventana_asistente)
        self.assertIs(app._asistente_visto, True)

    def test_check_everything_dice_que_falta(self):
        app = self.app
        self.abrir()
        app.boton_asistente_check.invoke()
        self.assertTrue(app._asistente_en_revision)
        self.assertEqual(
            str(app.etiqueta_asistente_resumen.cget("text")),
            "Still to do: 3 items.",
        )
        etiquetas = app.etiquetas_asistente_check
        self.assertEqual(
            set(etiquetas),
            {"cuenta", "carpeta", "firma", "horario", "avisos"},
        )
        self.assertTrue(str(etiquetas["cuenta"].cget("text")).startswith(
            "TO DO — Account: Connect"
        ))
        self.assertTrue(str(etiquetas["carpeta"].cget("text")).startswith(
            "TO DO — Photos folder: Choose"
        ))
        self.assertTrue(str(etiquetas["firma"].cget("text")).startswith(
            "OPTIONAL — Signature:"
        ))
        self.assertIn("Signature is off", str(etiquetas["firma"].cget("text")))
        self.assertTrue(str(etiquetas["horario"].cget("text")).startswith(
            "OPTIONAL — Auto post time:"
        ))
        self.assertTrue(str(etiquetas["avisos"].cget("text")).startswith(
            "TO DO — Notifications: Turn on"
        ))
        # Configurar lo necesario y volver a revisar.
        self.cliente = FalsoClienteInstagram()
        app.cliente = self.cliente
        app.cuenta = "ana"
        carpeta = self.carpeta_nueva("guide")
        app.var_carpeta.set(str(carpeta))
        app.var_vigilar.set(True)
        app.var_tray.set(True)
        app.boton_asistente_volver.invoke()
        self.assertFalse(app._asistente_en_revision)
        app.boton_asistente_check.invoke()
        self.assertEqual(
            str(app.etiqueta_asistente_resumen.cget("text")),
            "All set. Nothing is missing.",
        )
        etiquetas = app.etiquetas_asistente_check
        self.assertEqual(
            str(etiquetas["cuenta"].cget("text")),
            "OK — Account: Connected as @ana.",
        )
        self.assertIn(
            "OK — Photos folder: Folder:",
            str(etiquetas["carpeta"].cget("text")),
        )
        self.assertTrue(str(etiquetas["firma"].cget("text")).startswith(
            "OPTIONAL"
        ))
        self.assertTrue(str(etiquetas["horario"].cget("text")).startswith(
            "OPTIONAL"
        ))
        self.assertIn(
            "OK — Notifications:", str(etiquetas["avisos"].cget("text"))
        )
        app.cerrar_asistente()

    def test_check_detecta_carpeta_firma_y_horario(self):
        app = self.app
        self.cliente = FalsoClienteInstagram()
        app.cliente = self.cliente
        app.cuenta = "ana"
        app.var_tray.set(True)
        app.var_carpeta.set(str(self._tmp / "no_existe"))
        datos = self.revisar()
        self.assertEqual(datos["carpeta"]["estado"], "falta")
        self.assertIn("missing", datos["carpeta"]["texto"])
        carpeta = self.carpeta_nueva("guide")
        app.var_carpeta.set(str(carpeta))
        app.var_vigilar.set(False)
        datos = self.revisar()
        self.assertEqual(datos["carpeta"]["estado"], "falta")
        self.assertIn(
            "Watch folder for new photos", datos["carpeta"]["texto"]
        )
        app.var_vigilar.set(True)
        self.assertEqual(self.revisar()["carpeta"]["estado"], "ok")
        app.var_firma.set(True)
        datos = self.revisar()
        self.assertEqual(datos["firma"]["estado"], "falta")
        self.assertIn("no name or image", datos["firma"]["texto"])
        app.entrada_firma.insert(0, "Ana")
        datos = self.revisar()
        self.assertEqual(datos["firma"]["estado"], "ok")
        self.assertIn("«Ana»", datos["firma"]["texto"])
        app.var_auto.set(True)
        datos = self.revisar()
        self.assertEqual(datos["horario"]["estado"], "falta")
        self.assertIn("no day selected", datos["horario"]["texto"])
        app.var_auto_dias[pi.DIAS_AUTO[3]].set(True)
        app.var_auto_hora.set("abc, 25")
        datos = self.revisar()
        self.assertEqual(datos["horario"]["estado"], "falta")
        self.assertIn(
            "Times is empty or not valid", datos["horario"]["texto"]
        )
        app.var_auto_hora.set("9, 14:30")
        app.var_auto_destino.set("Story")
        datos = self.revisar()
        self.assertEqual(datos["horario"]["estado"], "ok")
        self.assertIn("9, 14:30 on Thu, to Story.", datos["horario"]["texto"])
        app.var_tray.set(False)
        app.var_inicio.set(False)
        datos = self.revisar()
        self.assertEqual(datos["avisos"]["estado"], "falta")
        self.assertIn("Minimize to the tray", datos["avisos"]["texto"])
        app.var_inicio.set(True)
        self.assertEqual(self.revisar()["avisos"]["estado"], "ok")
        self.assertEqual(
            len([
                d for d in app._revisar_configuracion()
                if d["estado"] == "falta"
            ]),
            0,
        )

    def test_controles_del_asistente_cambian_el_estado(self):
        app = self.app
        self.abrir()
        app.boton_asistente_siguiente.invoke()
        casilla = self.buscar(
            app._ventana_asistente, tk.Checkbutton,
            "Watch folder for new photos",
        )
        self.assertIsNotNone(casilla)
        self.assertFalse(app.var_vigilar.get())
        casilla.invoke()
        self.assertTrue(app.var_vigilar.get())
        app.boton_asistente_siguiente.invoke()
        firma = self.buscar(
            app._ventana_asistente, tk.Checkbutton,
            "Signature on every photo",
        )
        self.assertIsNotNone(firma)
        firma.invoke()
        self.assertTrue(app.var_firma.get())
        self.assertIn(
            "has no name or image",
            str(app.etiqueta_asistente_estado.cget("text")),
        )
        app.entrada_firma.insert(0, "Ana")
        app._asistente_cambio()
        self.assertTrue(str(
            app.etiqueta_asistente_estado.cget("text")
        ).startswith("Ready: Signature on every photo"))
        app.boton_asistente_siguiente.invoke()
        bandeja = self.buscar(
            app._ventana_asistente, tk.Checkbutton, "Minimize to the tray"
        )
        self.assertIsNotNone(bandeja)
        bandeja.invoke()
        self.assertTrue(app.var_tray.get())
        self.assertIn(
            "Ready: Notifications are on",
            str(app.etiqueta_asistente_estado.cget("text")),
        )
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertIs(guardado.get("tray"), True)
        self.assertIs(guardado.get("firma_activa"), True)
        self.assertIs(guardado.get("vigilar"), True)
        app.cerrar_asistente()

    def test_asistente_lleva_a_la_seccion_elegida(self):
        app = self.app
        self.abrir()
        self.assertEqual(
            str(app.boton_asistente_accion.cget("text")), "Go to account"
        )
        with mock.patch.object(app.raiz, "deiconify"), \
                mock.patch.object(app.raiz, "lift"), \
                mock.patch.object(app.raiz, "attributes"), \
                mock.patch.object(app.raiz, "update_idletasks"):
            app.boton_asistente_accion.invoke()
        self.assertIsNone(app._ventana_asistente)
        self.assertTrue(app._asistente_visto)
        self.assertTrue(app.formulario_cuenta.winfo_manager())
        app.abrir_asistente(1)
        self.assertEqual(
            str(app.boton_asistente_accion.cget("text")), "Choose folder…"
        )
        with mock.patch.object(app, "elegir_carpeta") as elegir, \
                mock.patch.object(app.raiz, "deiconify"), \
                mock.patch.object(app.raiz, "lift"), \
                mock.patch.object(app.raiz, "attributes"), \
                mock.patch.object(app.raiz, "update_idletasks"):
            app.boton_asistente_accion.invoke()
        elegir.assert_called_once_with()
        self.assertIsNone(app._ventana_asistente)
        app.abrir_asistente(2)
        with mock.patch.object(app.raiz, "deiconify"), \
                mock.patch.object(app.raiz, "lift"), \
                mock.patch.object(app.raiz, "attributes"), \
                mock.patch.object(app.raiz, "update_idletasks"):
            app.boton_asistente_accion.invoke()
        self.assertIsNone(app._ventana_asistente)
        app.abrir_asistente(3)
        with mock.patch.object(app.raiz, "deiconify"), \
                mock.patch.object(app.raiz, "lift"), \
                mock.patch.object(app.raiz, "attributes"), \
                mock.patch.object(app.raiz, "update_idletasks"):
            app.boton_asistente_accion.invoke()
        self.assertIsNone(app._ventana_asistente)

    def test_marca_del_asistente_se_guarda_y_se_carga(self):
        app = self.app
        app._asistente_visto = False
        app._guardar_ajustes()
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertIs(guardado.get("asistente_visto"), False)
        app._asistente_visto = True
        app._guardar_ajustes()
        app._cargando_ajustes = False
        app._asistente_visto = False
        app._cargar_ajustes()
        self.assertIs(app._asistente_visto, True)
        # Un archivo viejo sin la marca no abre el asistente solo.
        pi.AJUSTES_FILE.write_text(
            json.dumps({"vigilar": False}), encoding="utf-8"
        )
        app._asistente_visto = False
        app._cargar_ajustes()
        self.assertIs(app._asistente_visto, True)


class PruebaVentanaPrincipal(BaseConFalsos):
    """Atajos, dialogo de cierre, cerrar del todo y opcion de bandeja."""

    def test_no_guarda_ajustes_mientras_estan_cargando(self):
        app = self.app
        archivo = pi.AJUSTES_FILE
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text('{"firma": "marca"}', encoding="utf-8")
        app._cargando_ajustes = True
        try:
            app._guardar_ajustes()
        finally:
            app._cargando_ajustes = False
        self.assertEqual(
            archivo.read_text(encoding="utf-8"), '{"firma": "marca"}'
        )

    def test_marca_nueva_sin_nombre_viejo_en_la_interfaz(self):
        self.assertEqual(self.raiz.title(), "LightSeeAI")
        self.assertEqual(pi.APP_NOMBRE, "LightSeeAI")
        self.assertEqual(pi.LEMA, "SHOOT · SIGN · SHARE")
        textos = []

        def recorrer(widget):
            try:
                texto = widget.cget("text")
            except tk.TclError:
                texto = ""
            if texto:
                textos.append(str(texto))
            for hijo in widget.winfo_children():
                recorrer(hijo)

        recorrer(self.raiz)
        self.assertIn(pi.LEMA, textos)
        for texto in textos:
            self.assertNotIn("Snaply", texto)
            self.assertNotIn("SNAPLY", texto.upper())

    def _pulsar_en_dialogo_de_cierre(self, texto):
        def buscar():
            for ventana in self._ventanas():
                if ventana.title() != "Close LightSeeAI":
                    continue
                boton = self.buscar(ventana, ttk.Button, texto)
                if boton is not None:
                    boton.invoke()
                return
            self.raiz.after(30, buscar)
        self.raiz.after(30, buscar)

    def test_atajos_de_la_ventana_principal(self):
        app = self.app
        for secuencia in ("<Control-p>", "<Control-o>", "<Delete>",
                          "<Control-z>", "<Control-y>", "<Left>", "<Right>",
                          "<KeyPress-b>", "<KeyPress-B>",
                          "<KeyRelease-b>", "<KeyRelease-B>", "<FocusOut>"):
            with self.subTest(secuencia=secuencia):
                self.assertTrue(str(app.raiz.bind(secuencia)).strip())

    def test_delete_quita_la_foto_salvo_en_cajas_de_texto(self):
        app = self.app
        self.usar_fotos(self.crear_foto("atajo_quitada.jpg"))
        self.assertEqual(len(app.fotos), 1)
        with mock.patch.object(app, "_campo_de_texto", return_value=True), \
                mock.patch.object(app, "quitar_foto") as quitar:
            self.assertIsNone(app._atajo_quitar())
        quitar.assert_not_called()
        self.assertEqual(len(app.fotos), 1)
        with mock.patch.object(app, "_campo_de_texto", return_value=False), \
                mock.patch.object(app, "quitar_foto") as quitar:
            self.assertEqual(app._atajo_quitar(), "break")
        quitar.assert_called_once_with()

    def test_dialogo_de_cierre_devuelve_los_tres_botones(self):
        app = self.app
        with mock.patch.object(pi, "pystray", object()):
            for texto, esperado in (
                ("Keep running in the background", "tray"),
                ("Close completely", "cerrar"),
                ("Cancel", "cancelar"),
            ):
                with self.subTest(texto=texto):
                    self._pulsar_en_dialogo_de_cierre(texto)
                    self.assertEqual(app._preguntar_cierre(), esperado)
        self.assertEqual(self._ventanas(), [])

    def test_boton_reportar_problema_abre_ventana_y_github(self):
        app = self.app
        self.assertEqual(
            str(app.boton_problema.cget("text")), "Report a problem"
        )
        app.boton_problema.invoke()
        self.raiz.update_idletasks()
        ventana = next(
            (v for v in self._ventanas() if v.title() == "Report a problem"),
            None,
        )
        self.assertIsNotNone(ventana)
        area = self.buscar(ventana, tk.Text)
        self.assertIsNotNone(area)
        self.assertIn(
            f"LightSeeAI version: {pi.VERSION}", area.get("1.0", "end")
        )
        self.buscar(ventana, ttk.Button, "Copy report").invoke()
        self.assertIn("Problem with LightSeeAI", self.raiz.clipboard_get())
        with mock.patch.object(pi.webbrowser, "open", return_value=True) as abrir:
            self.buscar(ventana, ttk.Button, "Open GitHub issue").invoke()
        abrir.assert_called_once()
        self.assertTrue(abrir.call_args[0][0].startswith(pi.URL_ISSUES))
        app.abrir_informe_problema()
        self.raiz.update_idletasks()
        cuantas = len([
            v for v in self._ventanas() if v.title() == "Report a problem"
        ])
        self.assertEqual(cuantas, 1)
        self.buscar(ventana, ttk.Button, "Close").invoke()
        self.assertIsNone(app._ventana_problema)

    def test_cerrar_con_cancelar_no_cierra(self):
        app = self.app
        with mock.patch.object(app, "_preguntar_cierre",
                               return_value="cancelar"), \
                mock.patch.object(app, "_a_tray") as a_tray, \
                mock.patch.object(app, "_guardar_ajustes") as guardar:
            app._cerrar()
        a_tray.assert_not_called()
        guardar.assert_not_called()
        self.assertTrue(app.raiz.winfo_exists())

    def test_cerrar_con_bandeja_no_destruye_la_ventana(self):
        app = self.app
        with mock.patch.object(app, "_preguntar_cierre",
                               return_value="tray"), \
                mock.patch.object(app, "_a_tray") as a_tray, \
                mock.patch.object(app, "raiz") as raiz:
            app._cerrar()
        a_tray.assert_called_once_with()
        raiz.destroy.assert_not_called()

    def test_cerrar_completamente_guarda_y_destruye(self):
        app = self.app
        app._saliendo = False
        app.ocupado = False
        with mock.patch.object(app, "_preguntar_cierre",
                               return_value="cerrar"), \
                mock.patch.object(app, "_detener_tray") as detener, \
                mock.patch.object(app, "_guardar_ajustes") as guardar, \
                mock.patch.object(app, "_guardar_borrador") as borrador, \
                mock.patch.object(app.raiz, "destroy") as destruir:
            app._cerrar()
        detener.assert_called_once_with()
        guardar.assert_called_once_with()
        borrador.assert_called_once_with()
        self.assertIsNone(list(app._auto_ia_cola.queue)[-1])
        destruir.assert_called_once_with()

    def test_a_tray_esconde_la_ventana_y_avisa(self):
        app = self.app
        icono = IconoTrayFalso()
        app._icono_tray = None
        self.addCleanup(setattr, app, "_icono_tray", None)
        with mock.patch.object(
                app, "_iniciar_tray",
                side_effect=lambda: setattr(app, "_icono_tray", icono)), \
                mock.patch.object(app, "_guardar_ajustes") as guardar, \
                mock.patch.object(app.raiz, "withdraw") as esconder:
            app._a_tray()
        guardar.assert_called_once_with()
        esconder.assert_called_once_with()
        self.assertEqual(len(icono.avisos), 1)
        self.assertIs(app._icono_tray, icono)
        self.assertIn(
            "LightSeeAI keeps running in the tray",
            app.registro.get("1.0", "end"),
        )

    def test_a_tray_sin_icono_deja_la_ventana_abierta(self):
        app = self.app
        app._icono_tray = None
        with mock.patch.object(app, "_iniciar_tray"), \
                mock.patch.object(app.raiz, "withdraw") as esconder, \
                mock.patch.object(app, "_guardar_ajustes") as guardar:
            app._a_tray()
        esconder.assert_not_called()
        guardar.assert_not_called()
        self.assertIn(
            "The tray icon could not be added",
            app.registro.get("1.0", "end"),
        )

    def test_iniciar_tray_arma_el_menu_y_detener_lo_quita(self):
        app = self.app
        app._icono_tray = None
        self.addCleanup(setattr, app, "_icono_tray", None)
        creados = []

        class IconoFalso(IconoTrayFalso):
            def __init__(self, nombre, imagen, titulo, menu):
                super().__init__()
                self.nombre = nombre
                self.titulo = titulo
                self.menu = menu
                self.corrio = False
                creados.append(self)

            def run_detached(self):
                self.corrio = True

        class ElementoFalso:
            def __init__(self, texto, accion, default=False):
                self.texto = texto
                self.accion = accion
                self.default = default

        falso = SimpleNamespace(
            Menu=lambda *items: list(items),
            MenuItem=ElementoFalso,
            Icon=IconoFalso,
        )
        with mock.patch.object(pi, "pystray", falso), \
                mock.patch.object(app, "_imagen_tray", return_value=object()):
            app._iniciar_tray()
        self.assertEqual(len(creados), 1)
        icono = creados[0]
        self.assertTrue(icono.corrio)
        self.assertIs(app._icono_tray, icono)
        self.assertEqual(icono.nombre, "LightSeeAI")
        self.assertEqual(icono.titulo, f"LightSeeAI {pi.VERSION}")
        abrir, salir = icono.menu
        self.assertEqual(abrir.texto, "Open LightSeeAI")
        self.assertTrue(abrir.default)
        app.cola.queue.clear()
        abrir.accion()
        salir.accion()
        self.assertEqual(app.cola.get_nowait(), ("tray", "abrir"))
        self.assertEqual(app.cola.get_nowait(), ("tray", "salir"))
        app._detener_tray()
        self.assertIsNone(app._icono_tray)
        self.assertTrue(icono.detenido)


class PruebaErrores(unittest.TestCase):
    """Registro de fallos en datos/error.log y aviso al usuario."""

    def setUp(self):
        self._tmp = Path(tempfile.mkdtemp(prefix="lightsee_error_"))
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)
        self.log = self._tmp / "datos" / "error.log"
        parche = mock.patch.object(pi, "ERROR_LOG_FILE", self.log)
        parche.start()
        self.addCleanup(parche.stop)

    @staticmethod
    def _fallo(mensaje="algo"):
        try:
            raise ValueError(mensaje)
        except ValueError:
            return sys.exc_info()

    def test_apunta_version_python_y_traza(self):
        self.assertEqual(pi.registrar_error("prueba", self._fallo("se rompio")), self.log)
        texto = self.log.read_text(encoding="utf-8")
        self.assertIn(f"LightSeeAI {pi.VERSION}", texto)
        self.assertIn("Python ", texto)
        self.assertIn("(prueba)", texto)
        self.assertIn("Traceback", texto)
        self.assertIn("ValueError: se rompio", texto)
        pi.registrar_error("otra", "sin traza")
        texto = self.log.read_text(encoding="utf-8")
        self.assertEqual(texto.count("--- "), 2)
        self.assertIn("sin traza", texto)

    def test_archivo_grande_pasa_a_old(self):
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.log.write_text("x" * (pi.ERROR_LOG_MAX + 1), encoding="utf-8")
        pi.registrar_error("prueba", self._fallo())
        viejo = self.log.with_name("error.old.log")
        self.assertTrue(viejo.is_file())
        self.assertGreaterEqual(viejo.stat().st_size, pi.ERROR_LOG_MAX)
        self.assertLess(self.log.stat().st_size, 5000)
        self.assertIn("ValueError", self.log.read_text(encoding="utf-8"))

    def test_si_no_se_puede_escribir_devuelve_none(self):
        self.log.parent.write_text("no es carpeta", encoding="utf-8")
        self.assertIsNone(pi.registrar_error("prueba", "x"))

    def test_manejadores_apuntan_y_avisan_una_vez(self):
        class RaizFalsa:
            report_callback_exception = None

        raiz = RaizFalsa()
        guardado = (sys.excepthook, pi.threading.excepthook)
        self.addCleanup(lambda: setattr(sys, "excepthook", guardado[0]))
        self.addCleanup(lambda: setattr(pi.threading, "excepthook", guardado[1]))
        with mock.patch.object(pi, "_avisar_error") as avisar, \
                mock.patch.object(pi, "_ERROR_AVISADO", False):
            pi.instalar_registro_errores(raiz)
            self.assertIsNotNone(raiz.report_callback_exception)
            info = self._fallo("fallo de ventana")
            raiz.report_callback_exception(*info)
            raiz.report_callback_exception(*info)
            self.assertEqual(avisar.call_count, 1)
            self.assertIs(avisar.call_args[0][2], raiz)
            self.assertIn(str(self.log), avisar.call_args[0][1])
            contenido = self.log.read_text(encoding="utf-8")
            self.assertEqual(contenido.count("(ventana)"), 2)
            datos = SimpleNamespace(
                thread=SimpleNamespace(name="Trabajo"),
                exc_type=info[0], exc_value=info[1], exc_traceback=info[2],
            )
            pi.threading.excepthook(datos)
            self.assertIn("(hilo Trabajo)", self.log.read_text(encoding="utf-8"))
            with mock.patch.object(sys, "__excepthook__") as base:
                pi.sys.excepthook(*self._fallo("suelto"))
            base.assert_called_once()
            self.assertIn("(programa)", self.log.read_text(encoding="utf-8"))

    def test_fallo_al_arrancar_apunta_avisa_y_sale_con_1(self):
        with mock.patch.object(pi, "tomar_turno", return_value=True), \
                mock.patch.object(pi, "crear_evento_mostrar"), \
                mock.patch.object(pi, "TkinterDnD", None), \
                mock.patch.object(pi.tk, "Tk",
                                  side_effect=RuntimeError("sin pantalla")), \
                mock.patch.object(pi, "_avisar_error") as avisar:
            self.assertEqual(pi.main(), 1)
        avisar.assert_called_once()
        self.assertIn("could not start", avisar.call_args[0][1])
        self.assertIn(str(self.log), avisar.call_args[0][1])
        self.assertIsNone(avisar.call_args[0][2])
        self.assertIn(
            "RuntimeError: sin pantalla", self.log.read_text(encoding="utf-8")
        )

    def test_informe_problema_lleva_version_sistema_y_ultimas_lineas(self):
        self.log.parent.mkdir(parents=True, exist_ok=True)
        lineas = [f"linea vieja {i}" for i in range(60)] + [
            "password=hunter2",
            'sessionid: "abc123"',
            "Authorization: Bearer tok_xyz",
            r'  File "C:\Users\Franc\AppData\Local\Programs\LightSeeAI"',
            "ValueError: ultimo fallo",
        ]
        self.log.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        texto = pi.texto_informe_problema(sistema="Windows 11 (10.0.26100)")
        self.assertIn(f"LightSeeAI version: {pi.VERSION}", texto)
        self.assertIn("System: Windows 11 (10.0.26100)", texto)
        self.assertIn(f"Python: {pi.sys.version_info[0]}.", texto)
        self.assertIn("ValueError: ultimo fallo", texto)
        self.assertIn("linea vieja 50", texto)
        self.assertNotIn("linea vieja 34", texto)
        self.assertIn(r"C:\Users\<user>\AppData", texto)
        self.assertIn("password=<hidden>", texto)
        self.assertIn("sessionid: <hidden>", texto)
        self.assertNotIn("hunter2", texto)
        self.assertNotIn("abc123", texto)
        self.assertNotIn("tok_xyz", texto)
        self.assertNotIn("Franc", texto)

    def test_informe_problema_recorta_log_muy_largo(self):
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.log.write_text("x" * (pi.INFORME_MAX + 500), encoding="utf-8")
        texto = pi.texto_informe_problema()
        self.assertIn("[Earlier lines left out]", texto)
        self.assertNotIn("x" * (pi.INFORME_MAX + 1), texto)

    def test_informe_problema_sin_error_log(self):
        texto = pi.texto_informe_problema(self._tmp / "no_existe.log")
        self.assertIn("No errors in error.log.", texto)
        self.assertIn(f"LightSeeAI version: {pi.VERSION}", texto)
        self.assertIn("System: ", texto)

    def test_url_informe_github_codifica_titulo_y_cuerpo(self):
        url = pi.url_informe_github("Falla con & acento", "Linea 1\nLinea 2")
        self.assertTrue(url.startswith(pi.URL_ISSUES + "?title="))
        self.assertIn("Falla+con+%26+acento", url)
        self.assertIn("Linea+1%0ALinea+2", url)


class PruebaHistogramaDatos(unittest.TestCase):
    """Histograma de la foto y aviso de luces y sombras cortadas."""

    def test_foto_blanca_y_foto_negra(self):
        datos = pi.datos_histograma(
            Image.new("RGB", (30, 20), (255, 255, 255))
        )
        self.assertEqual(datos["luces"], 100.0)
        self.assertEqual(datos["sombras"], 0.0)
        self.assertEqual(sum(datos["luz"]), 600)
        self.assertEqual(sum(datos["rojo"]), 600)
        self.assertEqual(sum(datos["verde"]), 600)
        self.assertEqual(sum(datos["azul"]), 600)
        self.assertEqual(datos["luz"][255], 600)
        negra = pi.datos_histograma(Image.new("RGB", (10, 10), (0, 0, 0)))
        self.assertEqual(negra["luces"], 0.0)
        self.assertEqual(negra["sombras"], 100.0)
        gris = pi.datos_histograma(Image.new("RGB", (10, 10), (128, 128, 128)))
        self.assertEqual(gris["luces"], 0.0)
        self.assertEqual(gris["sombras"], 0.0)
        self.assertEqual(gris["luz"][128], 100)

    def test_cuenta_porcentaje_por_pixeles(self):
        imagen = Image.new("RGB", (10, 10), (128, 128, 128))
        dibujo = ImageDraw.Draw(imagen)
        dibujo.rectangle((0, 0, 4, 0), fill=(255, 255, 255))
        dibujo.rectangle((0, 1, 1, 1), fill=(0, 0, 0))
        datos = pi.datos_histograma(imagen)
        self.assertEqual(datos["luces"], 5.0)
        self.assertEqual(datos["sombras"], 2.0)

    def test_un_canal_claro_cuenta_como_luz_cortada(self):
        datos = pi.datos_histograma(
            Image.new("RGB", (4, 1), (128, 128, 255))
        )
        self.assertEqual(datos["luces"], 100.0)
        self.assertEqual(datos["sombras"], 0.0)

    def test_texto_histograma(self):
        self.assertEqual(
            pi.texto_histograma(0.1, 0.4), "Lights and shadows are fine."
        )
        self.assertEqual(
            pi.texto_histograma(2.0, 0.0), "Lights clipped: 2.0%"
        )
        self.assertEqual(
            pi.texto_histograma(0.0, 1.0), "Shadows clipped: 1.0%"
        )
        self.assertEqual(
            pi.texto_histograma(2.0, 1.0),
            "Lights clipped: 2.0%  ·  Shadows clipped: 1.0%",
        )


class PruebaColoresEfectoApp(BaseConApp):
    """Los colores de efecto van debajo del deslizador de su efecto."""

    def test_colores_debajo_de_su_deslizador(self):
        app = self.app
        panel = app.paneles_efecto[0]
        marco = panel["frame"]
        hijos = marco.pack_slaves()
        botones = panel["botones_colores"]
        esperados = {
            "fuga_luz": ("Light leak", ("fuga_color",)),
            "split_toning": (
                "Split tone", ("tono_sombras", "tono_luces")
            ),
            "duotono": ("Duotone", ("duo_negro", "duo_claro")),
            "color_pop": ("Color pop", ("pop_color",)),
        }
        for efecto, (texto, claves) in esperados.items():
            with self.subTest(efecto=efecto):
                fila = None
                for hijo in marco.winfo_children():
                    if not isinstance(hijo, tk.Frame):
                        continue
                    etiqueta = next((
                        w for w in hijo.winfo_children()
                        if isinstance(w, tk.Label)
                        and str(w.cget("text")) == texto
                    ), None)
                    escala = next((
                        w for w in hijo.winfo_children()
                        if isinstance(w, tk.Scale)
                        and str(w.cget("variable"))
                        == str(app.var_efectos[efecto])
                    ), None)
                    if etiqueta is not None and escala is not None:
                        fila = hijo
                        break
                self.assertIsNotNone(fila, f"falta la fila de {texto}")
                fila_color = botones[claves[0]].master
                self.assertIs(fila_color.master, marco)
                self.assertEqual(
                    hijos.index(fila_color), hijos.index(fila) + 1
                )
                for clave in claves:
                    self.assertIs(botones[clave].master, fila_color)
                    self.assertEqual(
                        str(botones[clave].cget("bg")),
                        pi.COLORES_EFECTO[clave],
                    )
        self.assertEqual(
            set(botones),
            {"tono_sombras", "tono_luces", "duo_negro", "duo_claro",
             "pop_color", "fuga_color"},
        )


class PruebaHistogramaApp(BaseConApp):
    """El panel Adjust & effects muestra el histograma de la foto."""

    def test_panel_muestra_histograma_y_aviso(self):
        panel = self.app.paneles_efecto[0]
        self.assertIn("histograma", panel)
        self.assertIn("etiqueta_histograma", panel)
        blanca = Image.new("RGB", (60, 40), (255, 255, 255))
        self.app._pintar_histograma(panel, pi.datos_histograma(blanca))
        self.assertTrue(panel["histograma"].find_withtag("hist"))
        self.assertEqual(
            panel["etiqueta_histograma"].cget("text"),
            "Lights clipped: 100.0%",
        )
        gris = Image.new("RGB", (60, 40), (128, 128, 128))
        self.app._pintar_histograma(panel, pi.datos_histograma(gris))
        self.assertEqual(
            panel["etiqueta_histograma"].cget("text"),
            "Lights and shadows are fine.",
        )

    def test_histograma_sin_foto_se_limpia(self):
        panel = self.app.paneles_efecto[0]
        self.app._pintar_histograma(panel, None)
        self.assertFalse(panel["histograma"].find_withtag("hist"))
        self.assertEqual(
            panel["etiqueta_histograma"].cget("text"), "No photo"
        )

    def test_histograma_de_la_foto_se_actualiza(self):
        foto = self.crear_foto("histograma.jpg")
        self.usar_fotos(foto)
        self.elegir(0)
        self.app._actualizar_histograma(forzar=True)
        self.assertIsNotNone(self.app._histograma_actual)
        self.assertEqual(sum(self.app._histograma_actual["luz"]), 256 * 256)


class PruebaDpi(unittest.TestCase):
    """Escala de Windows para las pantallas al 125-150 %."""

    def test_escala_desde_dpi(self):
        self.assertEqual(pi.escala_desde_dpi(96), 1.0)
        self.assertEqual(pi.escala_desde_dpi(120), 1.25)
        self.assertEqual(pi.escala_desde_dpi(144), 1.5)
        self.assertEqual(pi.escala_desde_dpi(192), 2.0)
        self.assertEqual(pi.escala_desde_dpi(72), 1.0)
        self.assertEqual(pi.escala_desde_dpi(0), 1.0)
        self.assertEqual(pi.escala_desde_dpi("mal"), 1.0)

    def test_escala_dpi_lee_tk(self):
        raiz = SimpleNamespace(winfo_fpixels=lambda _medida: 144.0)
        self.assertEqual(pi.escala_dpi(raiz), 1.5)
        self.assertEqual(pi.escala_dpi(SimpleNamespace()), 1.0)

    def test_tamano_con_escala_no_sale_de_la_pantalla(self):
        self.assertEqual(
            pi.tamano_con_escala(1200, 990, 1.0, 1920, 1080),
            (1200, 990),
        )
        self.assertEqual(
            pi.tamano_con_escala(1200, 990, 1.5, 1920, 1080),
            (1800, 960),
        )
        self.assertEqual(
            pi.tamano_con_escala(1200, 990, 1.25, 1366, 768),
            (1366, 668),
        )

    def test_px_agranda_los_pixeles_de_diseno(self):
        app = SimpleNamespace(_escala=1.5)
        self.assertEqual(pi.App._px(app, 366), 549)
        self.assertEqual(pi.App._px(app, 0), 1)


class PruebaZipLightroom(unittest.TestCase):
    """El ZIP de la release lleva el plugin y las instrucciones."""

    def test_zip_lleva_plugin_e_instrucciones_sin_ruta_local(self):
        with tempfile.TemporaryDirectory(prefix="lightsee_zip_") as carpeta:
            destino = lr.crear_zip(Path(carpeta) / "LightSeeAI-Lightroom.zip")
            with zipfile.ZipFile(destino) as comprimido:
                self.assertIsNone(comprimido.testzip())
                nombres = set(comprimido.namelist())
                self.assertIn("PublicarEnInstagram.lrplugin/Info.lua", nombres)
                self.assertIn(
                    "PublicarEnInstagram.lrplugin/PublicarEnInstagram.lua",
                    nombres,
                )
                self.assertIn("INSTALL_LIGHTROOM.txt", nombres)
                self.assertFalse(
                    [n for n in nombres if n.endswith("ruta_app.txt")]
                )


class PruebaInterfaz(BaseConApp):
    """Pasos, ayuda, linea de estado, boton Publish y marcas de la lista."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.foto1 = cls.crear_foto("interfaz1.jpg")
        cls.foto2 = cls.crear_foto("interfaz2.jpg")

    def setUp(self):
        super().setUp()
        app = self.app
        if app.ocupado:
            app._poner_ocupado(False)
        app.cliente = None
        app.cuenta = ""
        app.publicadas = {}
        app.textos_fotos.clear()
        app._textos_fallidos.clear()
        app._reconexion_pendiente = False
        app.texto_comun = ""
        app._foto_texto = ""
        app.var_texto_ia.set(False)
        app._mostrar_pagina("cuenta")
        app._poner_texto("")
        app._refrescar_estado()

    def test_una_pagina_a_la_vez_y_botones_de_paso(self):
        app = self.app
        self.assertEqual(app._pagina_actual, "cuenta")
        for clave in ("fotos", "borde", "publicar"):
            self.assertFalse(app.paginas[clave].winfo_manager())
        self.assertTrue(app.paginas["cuenta"].winfo_manager())
        self.assertEqual(str(app.etiqueta_pagina.cget("text")), "Step 1 of 4")
        self.assertEqual(str(app.boton_pagina_atras.cget("state")), "disabled")
        app._mover_pagina(1)
        self.assertEqual(app._pagina_actual, "fotos")
        self.assertTrue(app.paginas["fotos"].winfo_manager())
        self.assertFalse(app.paginas["cuenta"].winfo_manager())
        self.assertEqual(str(app.etiqueta_pagina.cget("text")), "Step 2 of 4")
        self.assertEqual(str(app.boton_pagina_atras.cget("state")), "normal")
        app._mostrar_pagina("publicar")
        self.assertEqual(app._pagina_actual, "publicar")
        self.assertEqual(
            str(app.boton_pagina_adelante.cget("state")), "disabled"
        )
        app._mover_pagina(1)
        self.assertEqual(app._pagina_actual, "publicar")
        self.assertEqual(
            [str(b.cget("text")) for b in app.botones_pestana.values()],
            ["1 Account", "2 Photos", "4 Border", "5 Publish"],
        )
        # Las secciones 2 y 3 comparten paso: el texto va debajo de las fotos.
        titulos = [
            str(w.cget("text")) for w in self.hijos(app.paginas["fotos"])
            if isinstance(w, tk.Label)
            and str(w.cget("text")) in ("2 · PHOTOS", "3 · POST TEXT")
        ]
        self.assertEqual(titulos, ["2 · PHOTOS", "3 · POST TEXT"])
        padre = app.texto.master
        while padre is not None and padre is not app.paginas["fotos"]:
            padre = padre.master
        self.assertIs(padre, app.paginas["fotos"])
        # Cada seccion tiene su ayuda: «?» la abre y la cierra.
        ayudas = [
            w for w in self.hijos(app.paginas["fotos"])
            if isinstance(w, tk.Label)
            and str(w.cget("text")) == pi.AYUDAS_SECCION["fotos"]
        ]
        self.assertEqual(len(ayudas), 1)
        ayuda = ayudas[0]
        self.assertFalse(ayuda.winfo_manager())
        app._alternar_ayuda(ayuda)
        self.assertTrue(ayuda.winfo_manager())
        app._alternar_ayuda(ayuda)
        self.assertFalse(ayuda.winfo_manager())

    def test_inicio_lista_y_marcas(self):
        app = self.app
        self.assertTrue(app.marco_inicio.winfo_manager())
        self.assertEqual(
            str(app.etiqueta_resumen.cget("text")),
            "No photos · text empty · not connected",
        )
        self.assertEqual(
            str(app.etiqueta_siguiente.cget("text")),
            "Next: connect your account.",
        )
        self.usar_fotos(self.foto1, self.foto2)
        self.assertFalse(app.marco_inicio.winfo_manager())
        self.assertEqual(app._pagina_actual, "fotos")
        self.assertEqual(
            str(app.etiqueta_fotos.cget("text")),
            "0 of 2 ready · 0 of 2 texts",
        )
        self._cancelar_timers()
        # Con texto comun, todas las fotos estan listas.
        app._poner_texto("Hola")
        self.assertEqual(
            str(app.etiqueta_fotos.cget("text")),
            "2 of 2 ready · 0 of 2 texts",
        )
        self.assertIn("text ready", str(app.etiqueta_resumen.cget("text")))
        # Con texto por foto, cuenta solo las que tienen el suyo.
        app.var_texto_ia.set(True)
        app._foto_texto = ""
        app.textos_fotos[app.fotos[0]] = "Solo la primera"
        app._refrescar_estado()
        self.assertEqual(
            str(app.etiqueta_fotos.cget("text")),
            "1 of 2 ready · 1 of 2 texts",
        )
        self.assertIn("✓ text", str(app.lista.item(app.fotos[0], "text")))
        self.assertNotIn("✓ text", str(app.lista.item(app.fotos[1], "text")))
        # Una foto que fallo con la IA lleva su marca.
        app._textos_fallidos.add(app.fotos[1])
        app._refrescar_estado()
        self.assertIn("✗ text", str(app.lista.item(app.fotos[1], "text")))
        app._textos_fallidos.discard(app.fotos[1])
        # Una foto publicada antes lleva su marca.
        app.publicadas[app._clave_ruta(app.fotos[1])] = "123"
        app._refrescar_estado()
        self.assertIn("✓ posted", str(app.lista.item(app.fotos[1], "text")))

    def test_texto_de_cada_foto_se_ve_en_la_caja(self):
        app = self.app
        self.usar_fotos(self.foto1, self.foto2)
        self._cancelar_timers()
        app.var_texto_ia.set(True)
        app.textos_fotos[app.fotos[0]] = "Texto de la primera"
        app.textos_fotos[app.fotos[1]] = "Texto de la segunda"
        self.elegir(0)
        app._mostrar_vista()
        self._cancelar_timers()
        self.assertEqual(app._texto(), "Texto de la primera")
        self.assertEqual(app._foto_texto, app.fotos[0])
        self.elegir(1)
        app._mostrar_vista()
        self._cancelar_timers()
        self.assertEqual(app._texto(), "Texto de la segunda")
        self.assertEqual(app._foto_texto, app.fotos[1])

    def test_reto_de_instagram_pide_codigo_en_la_ventana(self):
        app = self.app
        cliente = app._nuevo_cliente()
        self.assertEqual(cliente.challenge_code_handler, app._codigo_de_reto)
        self.assertEqual(
            cliente.change_password_handler, app._sin_cambio_de_clave
        )
        with self.assertRaises(pi.ChallengeRequired):
            app._sin_cambio_de_clave("ana")
        for respuesta, esperado in ((" 654321 ", "654321"), (None, "")):
            listo = pi.threading.Event()
            visto = []

            def avisar(tipo, dato, listo=listo, visto=visto):
                visto.append((tipo, dato))
                if tipo == "dos_pasos":
                    listo.set()

            resultado = {}
            with mock.patch.object(app, "_avisar", side_effect=avisar):
                hilo = pi.threading.Thread(
                    target=lambda r=resultado: r.setdefault(
                        "codigo", app._codigo_de_reto("ana", "email")
                    )
                )
                hilo.start()
                self.assertTrue(listo.wait(5))
                self.assertIn(
                    ("log", "Instagram asked for a verification code."),
                    visto,
                )
                with mock.patch.object(
                    pi.simpledialog, "askstring", return_value=respuesta
                ):
                    app._pedir_codigo()
                hilo.join(5)
            self.assertEqual(resultado.get("codigo"), esperado)
            self.assertIsNone(app._reto_espera)

    def test_perfil_de_dispositivo_estable(self):
        app = self.app
        for ruta in (pi.DEVICE_FILE, pi.SESSION_FILE):
            try:
                ruta.unlink()
            except FileNotFoundError:
                pass
        primero = app._nuevo_cliente()
        self.assertTrue(pi.DEVICE_FILE.exists())
        self.assertEqual(primero.device_settings.get("model"), "Pixel 8 Pro")
        segundo = app._nuevo_cliente()
        self.assertEqual(segundo.uuid, primero.uuid)
        self.assertEqual(segundo.phone_id, primero.phone_id)
        self.assertEqual(segundo.android_device_id, primero.android_device_id)

    def test_texto_con_ia_de_una_sola_foto(self):
        app = self.app
        self.usar_fotos(self.foto1, self.foto2)
        self.elegir(0)
        app._mostrar_vista()
        self._cancelar_timers()
        generado = SimpleNamespace(
            captions=["Texto de la elegida"], hashtag_line="#uno #dos"
        )
        servicio = SimpleNamespace(
            generate=lambda ruta, save=True: generado
        )
        motor = {
            "servicio": SimpleNamespace(
                CaptionService=lambda ajustes, historia: servicio
            ),
            "HistoryStore": lambda: None,
        }
        app._ia_foto_hilo = None
        with mock.patch.object(app, "_leer_ia", return_value=(motor, None)), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app.escribir_ia_foto()
            dato = None
            while True:
                tipo, dato = app.cola.get_nowait()
                if tipo == "ia_foto":
                    break
            app._atender(tipo, dato)
        self.assertEqual(
            app.textos_fotos[app.fotos[0]], "Texto de la elegida\n\n#uno #dos"
        )
        self.assertTrue(app.var_texto_ia.get())
        self.assertEqual(app._texto(), "Texto de la elegida\n\n#uno #dos")
        self.assertIn("✓ text", str(app.lista.item(app.fotos[0], "text")))
        self.assertEqual(
            str(app.etiqueta_fotos.cget("text")),
            "1 of 2 ready · 1 of 2 texts",
        )
        # Si la IA no da texto, la foto queda marcada como fallida.
        app._ia_foto_hilo = None
        self.elegir(1)
        servicio = SimpleNamespace(
            generate=mock.Mock(side_effect=RuntimeError("sin texto"))
        )
        with mock.patch.object(app, "_leer_ia", return_value=(motor, None)), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app.escribir_ia_foto()
            while True:
                tipo, dato = app.cola.get_nowait()
                if tipo == "ia_foto":
                    break
            app._atender(tipo, dato)
        self.assertIn(app.fotos[1], app._textos_fallidos)
        self.assertIn("✗ text", str(app.lista.item(app.fotos[1], "text")))
        self.assertEqual(
            str(app.etiqueta_fotos.cget("text")),
            "1 of 2 ready · 1 of 2 texts",
        )

    def test_sesion_caducada_en_bandeja_avisa_y_reconecta(self):
        app = self.app
        avisos = []
        dialogos = []
        with mock.patch.object(
            app, "_notificar_windows",
            side_effect=lambda titulo, texto: avisos.append(
                (titulo, texto)
            ) or True,
        ):
            app._atender("sesion", ("caducada", []))
        self.assertEqual(len(avisos), 1)
        self.assertIn("Connect again", avisos[0][1])
        self.assertTrue(app._reconexion_pendiente)
        self.assertEqual(app._pagina_actual, "cuenta")
        with mock.patch.object(
            pi.messagebox, "showwarning",
            side_effect=lambda *a, **k: dialogos.append(a),
        ):
            app._pedir_reconectar()
        self.assertFalse(app._reconexion_pendiente)
        self.assertEqual(len(dialogos), 1)
        self.assertIn("tray", dialogos[0][1])
        self.assertEqual(dialogos[0][0], "Session")

    def test_importar_snaplyai_desde_la_ventana(self):
        app = self.app
        origen = Path(tempfile.gettempdir()) / "SnaplyAI"
        resultado = {
            "estado": "importado", "copiados": 3, "origen": origen,
            "mensaje": "Imported 3 file(s) from SnaplyAI.",
        }
        with mock.patch.object(
            pi, "buscar_datos_snaplyai", return_value=[origen]
        ), mock.patch.object(
            pi, "importar_datos_snaplyai", return_value=resultado
        ) as importar, mock.patch.object(
            pi.messagebox, "askyesno", return_value=True
        ), mock.patch.object(pi.messagebox, "showinfo") as info:
            app.importar_snaplyai()
        importar.assert_called_once()
        self.assertEqual(str(importar.call_args[0][0]), str(origen))
        self.assertTrue(info.called)

    def test_publish_solo_cuando_todo_esta_listo(self):
        app = self.app
        self.addCleanup(setattr, app, "cliente", None)
        self.addCleanup(setattr, app, "cuenta", "")
        self.assertEqual(str(app.boton_publicar.cget("state")), "disabled")
        app.cliente = object()
        app.cuenta = "ana"
        app._refrescar_estado()
        self.assertEqual(str(app.boton_publicar.cget("state")), "disabled")
        self.assertEqual(
            str(app.etiqueta_siguiente.cget("text")),
            "Next: add your photos.",
        )
        self.usar_fotos(self.foto1)
        app._refrescar_estado()
        self.assertEqual(str(app.boton_publicar.cget("state")), "disabled")
        self.assertEqual(
            str(app.etiqueta_siguiente.cget("text")),
            "Next: write the post text.",
        )
        app._poner_texto("Hola")
        self._cancelar_timers()
        self.assertEqual(str(app.boton_publicar.cget("state")), "normal")
        self.assertEqual(
            str(app.etiqueta_siguiente.cget("text")), "Ready to publish."
        )
        self.assertIn("@ana connected", str(app.etiqueta_resumen.cget("text")))
        # Ocupado o texto demasiado largo: Publish no se puede apretar.
        app._poner_ocupado(True)
        self.assertEqual(str(app.boton_publicar.cget("state")), "disabled")
        app._poner_ocupado(False)
        self.assertEqual(str(app.boton_publicar.cget("state")), "normal")
        app._poner_texto("x" * (pi.MAX_TEXTO + 1))
        self._cancelar_timers()
        self.assertEqual(str(app.boton_publicar.cget("state")), "disabled")
        self.assertEqual(
            str(app.etiqueta_siguiente.cget("text")),
            "Next: shorten the post text.",
        )
        app._poner_texto("")
        self._cancelar_timers()
        self.assertEqual(str(app.boton_publicar.cget("state")), "disabled")


class PruebaExtrasLibres(unittest.TestCase):
    """Extras gratis: collage, informe, voz, calendario, cuentas y marcos."""

    def setUp(self):
        self._tmp = Path(tempfile.mkdtemp(prefix="lightsee_extras_"))
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)

    def _foto(self, nombre, color=(120, 60, 30), tamano=(400, 300)):
        ruta = self._tmp / nombre
        Image.new("RGB", tamano, color).save(ruta, "JPEG", quality=95)
        return ruta

    def test_collage_de_dos_y_tres_fotos(self):
        import extras
        a = self._foto("a.jpg", (200, 30, 30))
        b = self._foto("b.jpg", (30, 200, 30))
        c = self._foto("c.jpg", (30, 30, 200))
        salida = extras.crear_collage([a, b], self._tmp / "dos.jpg", columnas=2, margen=20)
        with Image.open(salida) as imagen:
            self.assertEqual(imagen.size[0], 1080)
            self.assertLess(imagen.size[1], 1080)
        salida = extras.crear_collage([a, b, c], self._tmp / "tres.jpg", columnas=2, margen=0)
        with Image.open(salida) as imagen:
            self.assertEqual(imagen.size, (1080, 1080))
        with self.assertRaises(ValueError):
            extras.crear_collage([a], self._tmp / "uno.jpg")

    def test_informe_apunta_y_resume(self):
        import extras
        archivo = self._tmp / "historial.jsonl"
        self.assertTrue(extras.anotar_post(archivo, {"fecha": "2026-12-24 10:00:00", "ok": True, "fotos": ["a.jpg"], "destino": "Photo", "codigo": "X"}))
        self.assertTrue(extras.anotar_post(archivo, {"fecha": "2026-12-24 11:00:00", "ok": False, "fotos": ["b.jpg"], "destino": "Photo", "motivo": "No internet"}))
        posts = extras.leer_posts(archivo)
        self.assertEqual(len(posts), 2)
        resumen = extras.resumen_posts(posts)
        self.assertEqual((resumen["ok"], resumen["fallidas"], resumen["total"]), (1, 1, 2))
        self.assertIn("2026-12-24", resumen["ultima"])

    def test_voz_guarda_textos_sin_hashtags(self):
        import extras
        archivo = self._tmp / "voz.txt"
        extras.guardar_voz(archivo, "La luz entra por la ventana.\n\n#photo #light", 30)
        extras.guardar_voz(archivo, "La luz entra por la ventana.", 30)
        extras.guardar_voz(archivo, "Otra tarde en el puerto.", 30)
        self.assertEqual(extras.leer_voz(archivo), ["La luz entra por la ventana.", "Otra tarde en el puerto."])
        extras.guardar_voz(archivo, "   ", 30)
        self.assertEqual(len(extras.leer_voz(archivo, limite=0)), 2)

    def test_calendario_y_cuentas_en_archivos(self):
        import extras
        datos, cuantas = extras.asignar_calendario({}, "2026-12-28", ["C:/fotos/a.jpg", "C:/fotos/b.jpg"])
        self.assertEqual(cuantas, 2)
        _, repetidas = extras.asignar_calendario(datos, "2026-12-28", ["C:/fotos/a.jpg"])
        self.assertEqual(repetidas, 0)
        self.assertEqual(extras.fotos_calendario(datos, "2026-12-28"), [str(Path("C:/fotos/a.jpg")), str(Path("C:/fotos/b.jpg"))])
        self.assertEqual(extras.fotos_calendario(extras.quitar_calendario(datos, "2026-12-28"), "2026-12-28"), [])
        archivo = self._tmp / "cuentas.json"
        self.assertTrue(extras.guardar_cuentas(archivo, {"activa": "ana", "cuentas": ["ana", "bea", "ana"]}))
        self.assertEqual(extras.leer_cuentas(archivo), {"activa": "ana", "cuentas": ["ana", "bea"]})
        self.assertEqual(extras.nombre_carpeta_cuenta("a/b c"), "a_b_c")

    def test_marcos_nuevos_cambian_la_foto(self):
        imagen = Image.new("RGB", (200, 150), (90, 140, 190))
        base = pi.ajustar_imagen(imagen, True, borde_color="#ffffff", borde_grosor=0)
        for tipo in pi.MARCOS_FOTO:
            otra = pi.ajustar_imagen(imagen, True, borde_color="#ffffff", borde_grosor=0, marco_tipo=tipo)
            if tipo != "Classic":
                self.assertNotEqual(otra.tobytes(), base.tobytes(), tipo)
        pelicula = pi.ajustar_imagen(imagen, True, borde_color="#ffffff", borde_grosor=0, marco_tipo="Film")
        self.assertEqual(pelicula.getpixel((2, 2)), (13, 13, 15))
        postal = pi.ajustar_imagen(imagen, True, borde_color="#ffffff", borde_grosor=0, marco_tipo="Postcard")
        self.assertEqual(postal.getpixel((2, 2)), (244, 239, 230))
        self.assertEqual(pi.marco_efectivo("Classic", True), "Polaroid")
        self.assertEqual(pi.marco_efectivo("Film", True), "Film")
        normal = pi.normalizar_marco({"polaroid": True})
        self.assertEqual(normal["marco_tipo"], "Polaroid")
        self.assertIs(normal["polaroid"], True)
        self.assertEqual(pi.normalizar_marco({"marco_tipo": "Film"})["marco_tipo"], "Film")
        self.assertEqual(pi.normalizar_marco({"marco_tipo": "raro"})["marco_tipo"], "Classic")

    def test_fuentes_nuevas_de_firma(self):
        for nombre in ("Verdana", "Cambria", "Ink Free", "Segoe Script", "Courier New"):
            self.assertIn(nombre, pi.FUENTES_DISPONIBLES)
            self.assertIsNotNone(pi.fuente_firma(20, nombre))

    def test_voz_de_la_ia_en_prompt_demo_y_config(self):
        from captionai.ai.demo import _con_voz
        from captionai.ai.local import build_local_captions_messages
        from captionai.ai.prompts import build_prompt
        from captionai.config import Settings, load_settings, normalize, save_settings
        from captionai.image_meta import analyze_photo
        ruta = self._foto("voz.jpg")
        info = analyze_photo(str(ruta))
        ajustes = normalize(Settings(language="es", style_samples="La luz entra por la ventana.\nOtra tarde en el puerto."))
        prompt = build_prompt(info, ajustes)
        self.assertIn("Mi voz", prompt)
        self.assertIn("La luz entra por la ventana.", prompt)
        mensajes = build_local_captions_messages(ajustes, "data:image/jpeg;base64,AA==", 1)
        self.assertIn("Mi voz", mensajes[1]["content"][0]["text"])
        sin_voz = build_prompt(info, normalize(Settings(language="es")))
        self.assertNotIn("Mi voz", sin_voz)
        largos = "La luz entra por la ventana.\nOtra tarde en el puerto."
        cortas = _con_voz(["Una frase bastante larga que no tiene nada que ver con mis textos anteriores de siempre."], largos)
        self.assertLess(len(cortas[0].split()), 10)
        con_emoji = _con_voz(["Un texto cualquiera de la foto."], "Corta 😊\nOtra corta 😊")
        self.assertTrue(con_emoji[0].endswith("😊"))
        archivo = self._tmp / "config.json"
        save_settings(ajustes, archivo)
        guardado = archivo.read_text(encoding="utf-8")
        self.assertNotIn("style_samples", guardado)
        self.assertEqual(load_settings(archivo).style_samples, "")

    def test_editar_cuadro_video_igual_que_la_foto(self):
        imagen = Image.new("RGB", (500, 400), (120, 90, 60))
        for x in range(500):
            for y in range(0, 400, 20):
                imagen.putpixel((x, y), (x % 256, y % 256, (x + y) % 256))
        params = {
            "giro": 90, "voltear": True, "filtro": "B&W", "zoom": 1.2,
            "centro_x": 0.6, "centro_y": 0.4,
            "ajustes": {"exposicion": 15, "contraste": 10},
        }
        foto = pi.ajustar_imagen(imagen, False, **params)
        cuadro = pi.editar_cuadro_video(imagen, params)
        self.assertEqual(foto.size, cuadro.size)
        self.assertEqual(foto.tobytes(), cuadro.tobytes())
        bn = pi.editar_cuadro_video(imagen, {"filtro": "B&W"})
        r, g, b = bn.getpixel((100, 100))[:3]
        self.assertLessEqual(abs(r - g) + abs(g - b), 6)
        base = pi.editar_cuadro_video(imagen, {})
        preset = pi.editar_cuadro_video(imagen, {"preset": "Vivid Pop"})
        self.assertNotEqual(base.tobytes(), preset.tobytes())
        luz = pi.editar_cuadro_video(imagen, {"ajustes": {"exposicion": 40}})
        self.assertGreater(
            sum(ImageStat.Stat(luz).mean), sum(ImageStat.Stat(base).mean)
        )
        self.assertEqual(
            pi.editar_cuadro_video(imagen, {"giro": 90}).size, (400, 500)
        )
        recorte = pi.editar_cuadro_video(imagen, {"relacion": "4:5"})
        self.assertEqual(recorte.size, (320, 400))
        izq = pi.editar_cuadro_video(imagen, {"zoom": 2.0, "centro_x": 0.25})
        der = pi.editar_cuadro_video(imagen, {"zoom": 2.0, "centro_x": 0.75})
        self.assertEqual(izq.size, imagen.size)
        self.assertNotEqual(izq.tobytes(), der.tobytes())
        self.assertNotEqual(base.tobytes(), izq.tobytes())
        self.assertTrue(pi.edicion_video_activa({"giro": 90}))
        self.assertTrue(pi.edicion_video_activa({"filtro": "Sepia"}))
        self.assertTrue(pi.edicion_video_activa({"preset": "Vivid Pop"}))
        self.assertTrue(pi.edicion_video_activa({"ajustes": {"exposicion": 10}}))
        self.assertTrue(pi.edicion_video_activa({"relacion": "1:1"}))
        self.assertTrue(pi.edicion_video_activa({"zoom": 1.5}))
        self.assertFalse(pi.edicion_video_activa({}))
        self.assertFalse(pi.edicion_video_activa({"giro": 0, "zoom": 1.0}))

    def test_fotograma_en_el_segundo_del_corte(self):
        import reels
        if not reels.disponible():
            self.skipTest("ffmpeg no esta instalado")
        video = self._tmp / "dos_colores.mp4"
        reels._correr([
            reels.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=red:s=160x90:r=10:d=1",
            "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10:d=1",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0",
            "-pix_fmt", "yuv420p", str(video),
        ])
        self.assertTrue(video.exists())
        rojo = reels.fotograma(video, 0.0)
        azul = reels.fotograma(video, 1.4)
        self.assertIsNotNone(rojo)
        self.assertIsNotNone(azul)
        self.assertNotEqual(rojo, azul)
        with Image.open(rojo) as im:
            r, g, b = im.convert("RGB").getpixel((80, 45))
        self.assertGreater(r, 150)
        self.assertLess(b, 110)
        with Image.open(azul) as im:
            r, g, b = im.convert("RGB").getpixel((80, 45))
        self.assertGreater(b, 150)
        self.assertLess(r, 110)
        self.assertIsNone(reels.fotograma(video, 50.0))

    def test_video_editado_sin_ffmpeg_del_sistema(self):
        import os
        import reels
        programa = reels.ffmpeg()
        if not programa:
            self.skipTest("ffmpeg no esta instalado")
        video = self._tmp / "muestra_editar.mp4"
        reels._correr([
            programa, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=10:duration=1",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(video),
        ])
        self.assertTrue(video.exists())
        bin_vacio = self._tmp / "bin_vacio"
        bin_vacio.mkdir()
        entorno = {
            "LIGHTSEEAI_FFMPEG": programa,
            "LIGHTSEEAI_BIN": str(bin_vacio),
            "PATH": r"C:\Windows\System32",
        }
        with mock.patch.dict(os.environ, entorno):
            self.assertIsNone(shutil.which("ffmpeg"))
            self.assertEqual(Path(reels.ffmpeg()), Path(programa))
            reel = reels.preparar_video(
                video, self._tmp / "reel_editado", overlay=None,
                fondo="#ffffff", desde=0.0, hasta=1.0, giro=180,
                cuadro=lambda imagen: pi.editar_cuadro_video(
                    imagen, {
                        "giro": 180, "filtro": "B&W", "zoom": 1.2,
                        "ajustes": {"exposicion": 20},
                    }
                ),
            )
            self.assertTrue(reel.exists())
            datos = reels.datos_video(reel)
            self.assertEqual((datos["ancho"], datos["alto"]), (1080, 1920))
            self.assertAlmostEqual(datos["duracion"], 1.0, delta=0.35)
            info = reels._correr(
                [programa, "-hide_banner", "-i", str(reel)], timeout=30
            )
            self.assertIn("Audio:", (info.stderr or "") + (info.stdout or ""))
            cuadro = reels.fotograma(reel, 0.4)
            self.assertIsNotNone(cuadro)
            with Image.open(cuadro) as im:
                rgb = im.convert("RGB").resize((90, 160))
                pixeles = list(rgb.getdata())
            gris = sum(
                abs(r - g) + abs(g - b) for r, g, b in pixeles
            ) / len(pixeles)
            self.assertLess(gris, 12.0)

    def test_musica_libre_incluida(self):
        import os
        import reels
        pistas = reels.pistas_musica()
        self.assertGreaterEqual(len(pistas), 3)
        for nombre, ruta in pistas:
            self.assertTrue(Path(ruta).is_file(), ruta)
            self.assertRegex(nombre, r"^[A-Za-z ]+$")
        self.assertEqual(
            Path(reels.ruta_musica("Sunny Walk")), Path(pistas[0][1])
        )
        self.assertEqual(reels.ruta_musica("None"), "")
        self.assertEqual(reels.ruta_musica("no existe"), "")
        with mock.patch.dict(
            os.environ, {"LIGHTSEEAI_MUSICA": str(self._tmp / "nada")}
        ):
            self.assertEqual(reels.pistas_musica(), [])

    def test_ffplay_y_tira_de_fotogramas(self):
        import os
        import reels
        carpeta = self._tmp / "bin_play"
        carpeta.mkdir()
        entorno = {
            "LIGHTSEEAI_FFMPEG": str(carpeta / "ffmpeg.exe"),
            "LIGHTSEEAI_BIN": str(carpeta),
            "PATH": r"C:\Windows\System32",
        }
        with mock.patch.dict(os.environ, entorno), \
                mock.patch.object(reels.shutil, "which", return_value=None):
            self.assertEqual(reels.ffplay(), "")
            (carpeta / "ffmpeg.exe").write_bytes(b"MZ")
            self.assertEqual(reels.ffplay(), "")
            (carpeta / "ffplay.exe").write_bytes(b"MZ")
            self.assertEqual(reels.ffplay(), str(carpeta / "ffplay.exe"))
        if not reels.disponible():
            self.skipTest("ffmpeg no esta instalado")
        video = self._tmp / "tira_video.mp4"
        reels._correr([
            reels.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=10:duration=2",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            str(video),
        ])
        tira = reels.tira_fotogramas(video, 6, 48, 32)
        self.assertIsNotNone(tira)
        with Image.open(tira) as imagen:
            self.assertEqual(imagen.size, (192, 48))
        self.assertEqual(reels.tira_fotogramas(video, 6, 48, 32), tira)
        self.assertIsNone(reels.tira_fotogramas(self._tmp / "nada.mp4"))

    def test_proxy_de_video_y_volumenes(self):
        import re
        import reels
        if not reels.disponible():
            self.skipTest("ffmpeg no esta instalado")
        programa = reels.ffmpeg()
        video = self._tmp / "vol_video.mp4"
        reels._correr([
            programa, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=10:duration=2",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            str(video),
        ])

        def medir(ruta):
            salida = reels._correr([
                programa, "-hide_banner", "-i", str(ruta), "-af",
                "volumedetect", "-f", "null", "-",
            ], timeout=60)
            texto = (salida.stderr or "") + (salida.stdout or "")
            return float(
                re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", texto).group(1)
            )

        proxy = reels.preparar_video(
            video, self._tmp / "proxy_vol", fondo="#ffffff",
            desde=0.0, hasta=2.0, musica="Sunny Walk",
            volumen_musica=1.0, volumen_original=0.5,
            tamano=(234, 416), fps=24,
        )
        datos = reels.datos_video(proxy)
        self.assertEqual((datos["ancho"], datos["alto"]), (234, 416))
        self.assertAlmostEqual(datos["fps"], 24.0, delta=0.6)
        self.assertAlmostEqual(datos["duracion"], 2.0, delta=0.35)
        self.assertTrue(datos.get("audio"))
        alto = reels.preparar_video(
            video, self._tmp / "proxy_alto", musica="Calm Sea",
            volumen_musica=1.0, tamano=(234, 416), fps=24,
        )
        bajo = reels.preparar_video(
            video, self._tmp / "proxy_bajo", musica="Calm Sea",
            volumen_musica=0.25, tamano=(234, 416), fps=24,
        )
        self.assertGreater(medir(alto) - medir(bajo), 9.0)
        foto = self._foto("foto_vol.jpg")
        reel_alto = reels.preparar_reel_fotos(
            [foto], self._tmp / "reel_vol_alto", musica="Tiny Steps",
            segundos=1.0, volumen_musica=1.0,
        )
        reel_bajo = reels.preparar_reel_fotos(
            [foto], self._tmp / "reel_vol_bajo", musica="Tiny Steps",
            segundos=1.0, volumen_musica=0.25,
        )
        self.assertGreater(medir(reel_alto) - medir(reel_bajo), 9.0)

    def test_video_con_musica_y_corte_sin_ffmpeg_del_sistema(self):
        import os
        import reels
        programa = reels.ffmpeg()
        if not programa:
            self.skipTest("ffmpeg no esta instalado")
        video = self._tmp / "muestra_musica.mp4"
        reels._correr([
            programa, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=10:duration=2",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            str(video),
        ])
        self.assertTrue(video.exists())
        self.assertFalse(reels.datos_video(video).get("audio"))
        bin_vacio = self._tmp / "bin_musica"
        bin_vacio.mkdir()
        entorno = {
            "LIGHTSEEAI_FFMPEG": programa,
            "LIGHTSEEAI_BIN": str(bin_vacio),
            "PATH": r"C:\Windows\System32",
        }
        with mock.patch.dict(os.environ, entorno):
            self.assertIsNone(shutil.which("ffmpeg"))
            reel = reels.preparar_video(
                video, self._tmp / "reel_musica", fondo="#ffffff",
                desde=0.2, hasta=1.4, musica="Calm Sea",
            )
            datos = reels.datos_video(reel)
            self.assertEqual((datos["ancho"], datos["alto"]), (1080, 1920))
            self.assertAlmostEqual(datos["duracion"], 1.2, delta=0.35)
            self.assertTrue(datos.get("audio"))
            volumen = reels._correr(
                [programa, "-hide_banner", "-i", str(reel), "-af",
                 "volumedetect", "-f", "null", "-"], timeout=60,
            )
            texto = (volumen.stderr or "") + (volumen.stdout or "")
            self.assertIn("mean_volume", texto)
            editado = reels.preparar_video(
                video, self._tmp / "reel_musica_editado", fondo="#ffffff",
                desde=0.0, hasta=1.0, giro=180, musica="Sunny Walk",
                cuadro=lambda imagen: pi.editar_cuadro_video(
                    imagen, {"giro": 180, "filtro": "B&W"}
                ),
            )
            datos = reels.datos_video(editado)
            self.assertEqual((datos["ancho"], datos["alto"]), (1080, 1920))
            self.assertAlmostEqual(datos["duracion"], 1.0, delta=0.35)
            self.assertTrue(datos.get("audio"))

    def test_reel_de_fotos_con_musica(self):
        import reels
        if not reels.disponible():
            self.skipTest("ffmpeg no esta instalado")
        fotos = []
        for indice, color in enumerate(((200, 60, 40), (40, 90, 200))):
            ruta = self._tmp / f"foto_reel_{indice}.jpg"
            Image.new("RGB", (600, 600), color).save(ruta, "JPEG", quality=95)
            fotos.append(ruta)
        reel = reels.preparar_reel_fotos(
            fotos, self._tmp / "reel_fotos", musica="Tiny Steps",
            fondo="#ffffff", segundos=1.0,
        )
        datos = reels.datos_video(reel)
        self.assertEqual((datos["ancho"], datos["alto"]), (1080, 1920))
        self.assertAlmostEqual(datos["duracion"], 2.0, delta=0.35)
        self.assertTrue(datos.get("audio"))
        cuadro = reels.fotograma(reel, 1.4)
        self.assertIsNotNone(cuadro)
        with Image.open(cuadro) as im:
            r, g, b = im.convert("RGB").resize((90, 160)).getpixel((45, 80))
        self.assertGreater(b, r)
        mudo = reels.preparar_reel_fotos(
            fotos, self._tmp / "reel_fotos_mudo", musica="", segundos=1.0,
        )
        self.assertFalse(reels.datos_video(mudo).get("audio"))
        with self.assertRaises(RuntimeError):
            reels.preparar_reel_fotos([], self._tmp / "vacio")

    def test_video_con_ffmpeg(self):
        import reels
        if not reels.disponible():
            self.skipTest("ffmpeg no esta instalado")
        video = self._tmp / "corto.mp4"
        reels._correr([
            reels.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24:duration=2",
            "-pix_fmt", "yuv420p", str(video),
        ])
        self.assertTrue(video.exists())
        self.assertTrue(reels.es_video(video))
        self.assertFalse(reels.es_video("foto.jpg"))
        datos = reels.datos_video(video)
        self.assertAlmostEqual(datos["duracion"], 2.0, delta=0.4)
        self.assertIsNotNone(reels.fotograma(video))
        reel = reels.preparar_video(video, self._tmp / "reel", fondo="#ffffff", desde=0, hasta=1)
        self.assertTrue(reel.exists())
        salida = reels.datos_video(reel)
        self.assertEqual((salida["ancho"], salida["alto"]), (1080, 1920))
        self.assertLessEqual(salida["duracion"], 1.4)
        self.assertIsNotNone(pi.miniatura_foto(video))


    def test_calendario_mover_copiar_y_ordenar_pines(self):
        import extras
        datos = {
            "2026-12-28": ["a.jpg", "b.jpg"],
            "2026-12-29": ["c.jpg"],
        }
        nuevo, movido = extras.mover_pin_calendario(datos, "2026-12-28", 0, "2026-12-29")
        self.assertTrue(movido)
        self.assertEqual(nuevo["2026-12-29"], ["c.jpg", "a.jpg"])
        self.assertEqual(nuevo["2026-12-28"], ["b.jpg"])
        self.assertEqual(datos["2026-12-28"], ["a.jpg", "b.jpg"])
        nuevo, movido = extras.mover_pin_calendario(nuevo, "2026-12-29", 1, "2026-12-29", antes_de=0)
        self.assertTrue(movido)
        self.assertEqual(nuevo["2026-12-29"], ["a.jpg", "c.jpg"])
        nuevo, movido = extras.mover_pin_calendario(nuevo, "2026-12-29", 0, "2026-12-28", copiar=True)
        self.assertTrue(movido)
        self.assertEqual(nuevo["2026-12-28"], ["b.jpg", "a.jpg"])
        self.assertEqual(nuevo["2026-12-29"], ["a.jpg", "c.jpg"])
        _, repetido = extras.mover_pin_calendario(nuevo, "2026-12-28", 1, "2026-12-29", copiar=True)
        self.assertFalse(repetido)
        nuevo, movido = extras.mover_pin_calendario(nuevo, "2026-12-28", 1, "2027-01-02")
        self.assertTrue(movido)
        self.assertEqual(nuevo["2026-12-28"], ["b.jpg"])
        _, malo = extras.mover_pin_calendario(nuevo, "2026-12-28", 9, "2027-01-02")
        self.assertFalse(malo)
        self.assertEqual(extras.mover_pin_calendario({}, "2026-12-28", 0, "2026-12-29"), ({}, False))

    def test_estado_posts_por_dia(self):
        import extras
        posts = [
            {"fecha": "2026-12-24 10:00:00", "ok": True},
            {"fecha": "2026-12-24 11:00:00", "ok": False},
            {"fecha": "2026-12-25 11:00:00", "ok": False},
            {"fecha": "raro", "ok": True},
            "no es un dict",
        ]
        self.assertEqual(
            extras.estado_posts_por_dia(posts),
            {"2026-12-24": "ok", "2026-12-25": "fallo"},
        )
        self.assertEqual(extras.estado_posts_por_dia([]), {})

    def test_ffmpeg_se_descarga_y_comprueba(self):
        import hashlib
        import http.server
        import threading
        import zipfile
        import reels
        servidor_dir = self._tmp / "srv"
        servidor_dir.mkdir()
        paquete = servidor_dir / "ffmpeg.zip"
        with zipfile.ZipFile(paquete, "w") as zipfile_abierto:
            zipfile_abierto.writestr("ffmpeg-test/bin/ffmpeg.exe", b"MZ-ffmpeg-falso")
            zipfile_abierto.writestr("ffmpeg-test/bin/ffplay.exe", b"MZ-ffplay-falso")
        sha = hashlib.sha256(paquete.read_bytes()).hexdigest()
        (servidor_dir / "ffmpeg.zip.sha256").write_text(
            sha + "  ffmpeg.zip\n", encoding="utf-8"
        )

        class Manejador(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        import functools
        manejador = functools.partial(Manejador, directory=str(servidor_dir))
        servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), manejador)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        url = f"http://127.0.0.1:{servidor.server_address[1]}/ffmpeg.zip"
        avance = []
        destino = self._tmp / "bin"
        ruta = reels.instalar_ffmpeg(
            carpeta=destino, url_zip=url, progreso=avance.append
        )
        self.assertEqual(Path(ruta), destino / "ffmpeg.exe")
        self.assertEqual(Path(ruta).read_bytes(), b"MZ-ffmpeg-falso")
        self.assertEqual(
            (destino / "ffplay.exe").read_bytes(), b"MZ-ffplay-falso"
        )
        self.assertTrue(avance)
        self.assertEqual(avance[-1], 100)
        (servidor_dir / "ffmpeg.zip.sha256").write_text("0" * 64, encoding="utf-8")
        malo = self._tmp / "bin_malo"
        with self.assertRaises(RuntimeError):
            reels.instalar_ffmpeg(carpeta=malo, url_zip=url)
        self.assertFalse((malo / "ffmpeg.exe").exists())

    def test_tarea_auto_xml_y_sincronizar(self):
        from types import SimpleNamespace
        from datetime import datetime
        archivo = self._tmp / "tareas_auto.json"
        xml_leido = []
        llamadas = []

        def correr(orden, **kwargs):
            llamadas.append(list(orden))
            if "/XML" in orden:
                ruta = Path(orden[orden.index("/XML") + 1])
                xml_leido.append(ruta.read_bytes().decode("utf-16"))
            return SimpleNamespace(returncode=0)

        ejecutable = ("C:/app/LightSeeAI.exe", "--tray")
        ahora = datetime(2026, 12, 27, 10, 0)
        self.assertTrue(pi.sincronizar_tarea_auto(
            "ana", [(9, None), (14, 30)], [0, 2], ahora=ahora,
            archivo=archivo, correr=correr, ejecutable=ejecutable,
        ))
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(llamadas[0][:3], ["schtasks", "/Create", "/TN"])
        self.assertIn("LightSeeAI AutoPost ana", llamadas[0])
        xml = xml_leido[0]
        self.assertEqual(xml.count("<CalendarTrigger>"), 2)
        self.assertIn("<Monday/><Wednesday/>", xml)
        self.assertIn("T09:00:00", xml)
        self.assertIn("T14:30:00", xml)
        self.assertIn("<StartWhenAvailable>true</StartWhenAvailable>", xml)
        self.assertIn("<Command>C:/app/LightSeeAI.exe</Command>", xml)
        self.assertIn("<Arguments>--tray</Arguments>", xml)
        self.assertEqual(pi._leer_tarea_auto(archivo)["nombre"], "LightSeeAI AutoPost ana")
        self.assertTrue(pi.sincronizar_tarea_auto(
            "ana", [(9, None), (14, 30)], [0, 2], ahora=ahora,
            archivo=archivo, correr=correr, ejecutable=ejecutable,
        ))
        self.assertEqual(len(llamadas), 1)
        self.assertTrue(pi.sincronizar_tarea_auto(
            "ana", [(9, None)], [0, 2], ahora=ahora,
            archivo=archivo, correr=correr, ejecutable=ejecutable,
        ))
        self.assertEqual(len(llamadas), 2)
        self.assertTrue(pi.sincronizar_tarea_auto(
            "bea", [(9, None)], [0, 2], ahora=ahora,
            archivo=archivo, correr=correr, ejecutable=ejecutable,
        ))
        self.assertIn("/Delete", llamadas[2])
        self.assertIn("LightSeeAI AutoPost ana", llamadas[2])
        self.assertIn("LightSeeAI AutoPost bea", llamadas[3])
        self.assertTrue(pi.sincronizar_tarea_auto(
            "bea", [], [], ahora=ahora, archivo=archivo, correr=correr,
            ejecutable=ejecutable,
        ))
        self.assertIn("/Delete", llamadas[-1])
        self.assertEqual(pi._leer_tarea_auto(archivo), {})
        fallo = lambda orden, **kwargs: SimpleNamespace(returncode=1)
        self.assertFalse(pi.sincronizar_tarea_auto(
            "ana", [(9, None)], [0], ahora=ahora, archivo=archivo,
            correr=fallo, ejecutable=ejecutable,
        ))
        self.assertEqual(pi._leer_tarea_auto(archivo), {})
        self.assertEqual(pi.xml_tarea_auto([], [0], "a.exe", "--tray"), "")
        self.assertEqual(pi.xml_tarea_auto([(9, None)], [], "a.exe", "--tray"), "")
        self.assertEqual(pi._nombre_tarea_auto("a/b c"), "LightSeeAI AutoPost a_b_c")
        self.assertEqual(pi._nombre_tarea_auto(""), "LightSeeAI AutoPost default")


class PruebaExtrasApp(BaseConFalsos):
    """Extras gratis en la ventana: marcos, comentario, informe, voz, video, calendario, cuentas y collage."""

    def setUp(self):
        super().setUp()
        app = self.app
        app.var_hashtags.set(False)
        app.var_camara.set(False)
        app.var_firma.set(False)
        app.var_borde.set(True)

    def test_controles_nuevos_en_la_ventana(self):
        app = self.app
        self.assertEqual(list(app.combo_marco_tipo.cget("values")), list(pi.MARCOS_FOTO))
        app.var_marco_tipo.set("Film")
        self.assertEqual(app._parametros_borde()["marco_tipo"], "Film")
        self.assertEqual(app._marco_actual()["marco_tipo"], "Film")
        self.assertIsNotNone(self.buscar(app.paginas["publicar"], ttk.Button, "Calendar…"))
        self.assertIsNotNone(self.buscar(app.paginas["publicar"], ttk.Button, "Post report…"))
        self.assertIsNotNone(self.buscar(app.paginas["fotos"], ttk.Button, "Collage…"))
        self.assertIsNotNone(self.buscar(app.paginas["fotos"], ttk.Button, "Feed grid"))
        self.assertIsNotNone(self.buscar(app.paginas["fotos"], ttk.Button, "My voice"))
        self.assertIsNotNone(app.entrada_comentario)
        self.assertIsNotNone(app.etiqueta_voz)

    def test_primer_comentario_lleva_hashtags_y_se_anota(self):
        app = self.app
        foto = self.poner_foto("comentario.jpg")
        self.usar_fotos(foto)
        app.var_hashtags.set(True)
        app.hashtags = ["#uno", "#dos"]
        app.var_hashtags_comentario.set(True)
        app.var_primer_comentario.set("Gracias por leer.")
        self.publicar("Hola a todos desde el puerto")
        self.assertEqual(len(self.cliente.subidas), 1)
        subida = self.cliente.subidas[0][1]
        self.assertEqual(subida, "Hola a todos desde el puerto")
        self.assertEqual(self.cliente.comentarios, [("123456", "Gracias por leer.\n#uno #dos")])
        posts = pi.leer_posts(pi.HISTORIAL_POSTS_FILE)
        self.assertEqual(len(posts), 1)
        self.assertTrue(posts[0]["ok"])
        self.assertEqual(posts[0]["destino"], "Photo")
        self.assertEqual(posts[0]["fotos"], ["comentario.jpg"])
        self.assertEqual(pi.leer_voz(pi.VOZ_FILE), ["Hola a todos desde el puerto"])
        self.assertEqual(str(app.etiqueta_voz.cget("text")), "1 past text")
        self.assertIn("First comment added", app.registro.get("1.0", "end"))

    def test_informe_lista_exitos_y_fallos(self):
        app = self.app
        foto = self.poner_foto("ok.jpg")
        self.usar_fotos(foto)
        self.publicar("Texto publicado")
        foto = self.poner_foto("mal.jpg")
        self.usar_fotos(foto)
        self.cliente.error = pi.requests.exceptions.ConnectionError("sin red")
        self.publicar("Texto fallido")
        self.cliente.error = None
        posts = pi.leer_posts(pi.HISTORIAL_POSTS_FILE)
        self.assertEqual(len(posts), 2)
        self.assertTrue(posts[0]["ok"])
        self.assertFalse(posts[1]["ok"])
        self.assertEqual(posts[1]["fotos"], ["mal.jpg"])
        self.assertTrue(posts[1]["motivo"])
        app.abrir_informe_posts()
        ventana = app._ventana_informe
        self.assertIsNotNone(ventana)
        self.assertEqual(str(ventana.title()), "Post report")
        self.assertIn("Published: 1", str(app.etiqueta_informe.cget("text")))
        self.assertIn("Failed: 1", str(app.etiqueta_informe.cget("text")))
        self.assertEqual(len(app.tabla_informe.get_children()), 2)
        self.assertIn("Retry failed", str(app.boton_informe_reintentar.cget("text")))
        self.assertIsNotNone(self.buscar(ventana, ttk.Button, "Refresh"))
        app._cerrar_informe_posts()
        self.assertIsNone(app._ventana_informe)

    def test_la_ia_usa_los_textos_publicados(self):
        app = self.app
        foto = self.poner_foto("voz.jpg")
        self.usar_fotos(foto)
        self.publicar("La luz de la tarde en el puerto.")
        self.assertEqual(pi.leer_voz(pi.VOZ_FILE), ["La luz de la tarde en el puerto."])
        leido = app._leer_ia()
        self.assertIsNotNone(leido)
        self.assertIn("La luz de la tarde en el puerto.", leido[1].style_samples)
        self.assertIn("La luz de la tarde en el puerto.", app._texto_voz())
        app.var_voz_ia.set(False)
        self.assertEqual(app._texto_voz(), "")
        self.assertEqual(app._leer_ia()[1].style_samples, "")
        app.var_voz_ia.set(True)
        app.abrir_voz()
        self.assertIsNotNone(app._ventana_voz)
        self.assertEqual(str(app._ventana_voz.title()), "My voice")
        self.assertEqual(app.lista_voz.size(), 1)
        self.buscar(app._ventana_voz, ttk.Button, "Close").invoke()
        self.assertIsNone(app._ventana_voz)

    def test_vista_previa_de_video_usa_edicion_y_corte(self):
        app = self.app
        video = self.poner_foto("clip_edit.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        cuadro = self._tmp / "cuadro_previo.jpg"
        Image.new("RGB", (400, 300), (120, 90, 60)).save(
            cuadro, "JPEG", quality=95
        )
        app.var_borde.set(False)
        app.var_firma.set(False)
        app.var_video_inicio.set("0")
        app.var_video_fin.set("0")
        app.transformaciones[str(video)] = {
            **pi.normalizar_edicion({}), "giro": 90, "filtro": "B&W",
            "preset": "Warm Glow",
        }
        llamadas = []

        def falso_fotograma(ruta, segundo=0.0):
            llamadas.append((str(ruta), segundo))
            return cuadro

        with mock.patch.object(pi, "fotograma", side_effect=falso_fotograma), \
                mock.patch.object(
                    pi, "datos_video", return_value={"duracion": 10.0}
                ), \
                mock.patch.object(
                    pi, "ajustar_imagen", wraps=pi.ajustar_imagen
                ) as espia:
            app._mostrar_vista()
            texto = str(app.etiqueta_vista.cget("text"))
            self.assertIn("edited", texto)
            self.assertIn("frame preview", texto)
            self.assertNotIn("cut", texto)
            vista = app._vista_tam
            self.assertIsNotNone(vista)
            self.assertGreater(vista[1], vista[0])
            opciones = [kw for _a, kw in espia.call_args_list]
            self.assertTrue(any(
                kw.get("giro") == 90 and kw.get("filtro") == "B&W"
                and kw.get("preset") == "Warm Glow" for kw in opciones
            ))
            app.var_video_inicio.set("3")
            self.assertIn((str(video), 3.0), llamadas)
            texto = str(app.etiqueta_vista.cget("text"))
            self.assertIn("cut 3.0 s", texto)
            app.var_video_fin.set("5")
            texto = str(app.etiqueta_vista.cget("text"))
            self.assertIn("cut 3.0 s–5.0 s", texto)

    def test_reel_usa_edicion_y_corte_guardados(self):
        app = self.app
        video = str(self.poner_foto("clip_ed.mp4"))
        params = {
            **pi.normalizar_edicion({}), "giro": 180, "filtro": "Noir",
            "ajustes": {"exposicion": 20}, "preset": "Vivid Pop",
        }
        app._video_corte = (1.0, 2.5)
        app._video_marco = {"tipo": "Classic", "grosor": 0, "color": "#ffffff"}
        app._video_edicion = {video: params}
        capturado = {}

        def falso_preparar(*args, **kwargs):
            capturado.update(kwargs)
            capturado["args"] = args
            destino = Path(kwargs.get("carpeta", str(self._tmp))) / "reel.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(pi, "preparar_video", side_effect=falso_preparar):
            app._preparar_video_archivo(
                video, self._tmp, False, "", "abajo_derecha", {}
            )
        self.assertEqual((capturado["desde"], capturado["hasta"]), (1.0, 2.5))
        self.assertEqual(capturado["giro"], 180)
        self.assertTrue(callable(capturado["cuadro"]))
        imagen = Image.new("RGB", (200, 100), (120, 90, 60))
        self.assertEqual(
            capturado["cuadro"](imagen).tobytes(),
            pi.editar_cuadro_video(imagen, params).tobytes(),
        )
        app._video_edicion = {video: pi.normalizar_edicion({})}
        with mock.patch.object(pi, "preparar_video", side_effect=falso_preparar):
            app._preparar_video_archivo(
                video, self._tmp, False, "", "abajo_derecha", {}
            )
        self.assertIsNone(capturado["cuadro"])
        self.assertEqual(capturado["giro"], 0)

    def test_publicar_video_guarda_edicion_y_corte(self):
        app = self.app
        video = self.poner_foto("clip_ed2.mp4")
        self.usar_fotos(video)
        app.var_video_inicio.set("1")
        app.var_video_fin.set("2")
        app.transformaciones[str(video)] = {
            **pi.normalizar_edicion({}), "giro": 90, "filtro": "Sepia",
        }
        visto = {}

        def falso_preparar(ruta, carpeta, *_args, **_kwargs):
            visto["corte"] = app._video_corte
            visto["edicion"] = dict(app._video_edicion)
            destino = Path(carpeta) / "reel.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(
            app, "_preparar_video_archivo", side_effect=falso_preparar
        ):
            self.publicar("Video", destino="separadas")
        self.assertEqual(visto["corte"], (1.0, 2.0))
        self.assertEqual(visto["edicion"][str(video)]["giro"], 90)
        self.assertEqual(visto["edicion"][str(video)]["filtro"], "Sepia")

    def test_musica_en_ajustes_y_en_el_video(self):
        app = self.app
        nombres = [nombre for nombre, _ruta in pi.pistas_musica()]
        self.assertGreaterEqual(len(nombres), 3)
        opciones = list(app.combo_musica.cget("values"))
        self.assertEqual(opciones[0], "None")
        for nombre in nombres:
            self.assertIn(nombre, opciones)
        video = str(self.poner_foto("clip_musica.mp4"))
        self.usar_fotos(video)
        app.var_video_inicio.set("1")
        app.var_video_fin.set("3")
        app.var_musica.set(nombres[0])
        app._cambiar_musica()
        guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(guardado.get("musica"), nombres[0])
        self.assertEqual(app._musica_elegida(), nombres[0])
        cuadro = self._tmp / "cuadro_musica.jpg"
        Image.new("RGB", (200, 150), (100, 80, 60)).save(
            cuadro, "JPEG", quality=95
        )
        with mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(
                    pi, "datos_video", return_value={"duracion": 10.0}
                ):
            app._mostrar_vista()
        self.assertIn(
            "music: " + nombres[0], str(app.etiqueta_vista.cget("text"))
        )
        capturado = {}

        def falso_preparar(*args, **kwargs):
            capturado.update(kwargs)
            destino = Path(self._tmp) / "reel_musica.mp4"
            destino.write_bytes(b"reel")
            return destino

        app._video_musica = app._musica_elegida()
        with mock.patch.object(pi, "preparar_video", side_effect=falso_preparar):
            app._preparar_video_archivo(
                video, self._tmp, False, "", "abajo_derecha", {}
            )
        self.assertEqual(
            Path(capturado.get("musica")), Path(pi.ruta_musica(nombres[0]))
        )
        app.var_musica.set(nombres[1])
        app._guardar_ajustes()
        app.var_musica.set("None")
        app._cargar_ajustes()
        self.assertEqual(app._musica_elegida(), nombres[1])
        app.var_musica.set("None")
        self.assertEqual(app._musica_elegida(), "")

    def test_publicar_reel_de_fotos_con_musica(self):
        app = self.app
        nombres = [nombre for nombre, _ruta in pi.pistas_musica()]
        foto1 = str(self.poner_foto("reel_a.jpg"))
        foto2 = str(self.poner_foto("reel_b.jpg"))
        self.usar_fotos(foto1, foto2)
        app.var_borde.set(True)
        app.var_musica.set(nombres[0])
        visto = {}

        def falso_reel(imagenes, carpeta, **kwargs):
            visto["imagenes"] = list(imagenes)
            visto["kwargs"] = kwargs
            visto["musica_envio"] = app._video_musica
            destino = Path(carpeta) / "reel_fotos.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(pi, "preparar_reel_fotos", side_effect=falso_reel):
            self.publicar("Reel de fotos", destino="reel")
        self.assertEqual(len(self.cliente.reels), 1)
        self.assertEqual(self.cliente.reels[0][1], "Reel de fotos")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(len(visto["imagenes"]), 2)
        self.assertEqual(
            Path(visto["kwargs"]["musica"]), Path(pi.ruta_musica(nombres[0]))
        )
        self.assertEqual(visto["kwargs"]["fondo"], "#ffffff")
        self.assertEqual(visto["kwargs"]["segundos"], pi.SEGUNDOS_FOTO_REEL)
        self.assertEqual(visto["musica_envio"], nombres[0])
        self.assertNotIn(foto1, app.fotos)
        self.assertNotIn(foto2, app.fotos)
        posts = pi.leer_posts(pi.HISTORIAL_POSTS_FILE)
        self.assertEqual(posts[-1]["destino"], "Photo reel")
        self.assertEqual(len(posts[-1]["fotos"]), 2)

    def test_reel_de_fotos_rechaza_videos(self):
        app = self.app
        video = self.poner_foto("clip_reel.mp4")
        self.usar_fotos(video)
        app.var_destino.set("reel")
        app.publicar()
        self.assertTrue(any(
            tipo == "showinfo" and "only works with photos" in str(args)
            for tipo, args in self.dialogos
        ))
        self.assertIsNone(self.revision())
        self.assertEqual(self.cliente.reels, [])

    def test_video_se_publica_como_reel(self):
        app = self.app
        video = self.poner_foto("clip.mp4")
        self.usar_fotos(video)
        self.assertIn(str(video), app.fotos)

        def falso_preparar(ruta, carpeta, *_args, **_kwargs):
            destino = Path(carpeta) / "reel_listo.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(app, "_preparar_video_archivo", side_effect=falso_preparar):
            self.publicar("Video de prueba", destino="separadas")
        self.assertEqual(len(self.cliente.reels), 1)
        self.assertEqual(self.cliente.reels[0][1], "Video de prueba")
        self.assertEqual(self.cliente.subidas, [])
        posts = pi.leer_posts(pi.HISTORIAL_POSTS_FILE)
        self.assertEqual(len(posts), 1)
        self.assertTrue(posts[0]["ok"])
        self.assertEqual(posts[0]["destino"], "Reel")
        self.assertEqual(posts[0]["fotos"], ["clip.mp4"])
        self.assertNotIn(str(video), app.fotos)

    def _esperar_hasta(self, condicion, segundos=8.0):
        import time
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            self.app.raiz.update()
            if condicion():
                return True
            time.sleep(0.02)
        return bool(condicion())

    def _archivos_editor(self):
        cuadro = self._tmp / "cuadro_editor.jpg"
        Image.new("RGB", (234, 416), (40, 90, 140)).save(
            cuadro, "JPEG", quality=90
        )
        tira = self._tmp / "tira_editor.png"
        Image.new("RGB", (768, 72), (80, 60, 40)).save(tira, "PNG")
        return cuadro, tira

    def test_ventana_editor_video_se_abre_y_se_cierra(self):
        app = self.app
        video = self.poner_foto("clip_editor_ui.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        boton_editor = self.buscar(
            app.paginas["publicar"], ttk.Button, "Video editor…"
        )
        self.assertIsNotNone(boton_editor)
        self.assertEqual(str(boton_editor.cget("style")), "Acento.TButton")
        cuadro, tira = self._archivos_editor()
        capturado = []

        def falso_preparar(ruta, carpeta, **kwargs):
            capturado.append(kwargs)
            destino = Path(carpeta) / "proxy.mp4"
            destino.write_bytes(b"proxy")
            return destino

        with mock.patch.object(
            pi, "datos_video", return_value={"duracion": 12.0, "audio": True}
        ), mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(pi, "tira_fotogramas", return_value=tira), \
                mock.patch.object(pi, "preparar_video", side_effect=falso_preparar), \
                mock.patch.object(pi, "ffplay", return_value=""), \
                mock.patch.object(pi, "disponible", return_value=True):
            ed = app.abrir_editor_video()
            self.assertIsNotNone(ed)
            self.assertIs(app._ventana_editor_video, ed)
            self.assertEqual(str(ed.ventana.title()), "Video editor")
            self.assertTrue(ed.viva())
            self.assertEqual(ed.boton_play.cget("text"), "Play")
            self.assertEqual(
                str(ed.etiqueta_corte.cget("text")),
                "Start 0 s · End 12 s · Cut 12 s",
            )
            self.assertEqual(str(ed.etiqueta_tiempo.cget("text")), "0 s / 12 s")
            self.assertEqual(
                (int(ed.lienzo_vista.cget("width")),
                 int(ed.lienzo_vista.cget("height"))),
                (234, 416),
            )
            self.assertEqual(
                (int(ed.lienzo_tira.cget("width")),
                 int(ed.lienzo_tira.cget("height"))),
                (768, 104),
            )
            self.assertTrue(ed.boton_pista.instate(["disabled"]))
            self.assertNotEqual(
                str(ed.escala_original.cget("state")), "disabled"
            )
            self.assertIsNotNone(ed._imagen_actual)
            self.assertTrue(self._esperar_hasta(lambda: ed._proxy is not None))
            self.assertEqual(
                ed.etiqueta_estado.cget("text"),
                "Preview ready · real mix (234 × 416)",
            )
            self.assertTrue(capturado)
            self.assertEqual(capturado[-1].get("tamano"), (234, 416))
            self.assertEqual(capturado[-1].get("fps"), 24)
            self.assertTrue(self._esperar_hasta(lambda: ed._foto_tira is not None))
            self.assertIs(app.abrir_editor_video(), ed)
            self.buscar(ed.ventana, ttk.Button, "Close").invoke()
            self.assertIsNone(app._ventana_editor_video)
            self.assertFalse(ed.viva())
            self.assertFalse(Path(ed._carpeta_trabajo).exists())

    def test_editor_video_pide_video_y_ffmpeg(self):
        app = self.app
        self.usar_fotos(self.poner_foto("foto_sin_video.jpg"))
        self.elegir(0)
        self.assertIsNone(app.abrir_editor_video())
        self.assertTrue(any(
            tipo == "showinfo" and "Choose a video" in str(args)
            for tipo, args in self.dialogos
        ))
        self.assertIsNone(app._ventana_editor_video)
        video = self.poner_foto("clip_sin_ffmpeg.mp4")
        self.usar_fotos(video)
        self.elegir(len(app.fotos) - 1)
        with mock.patch.object(pi, "disponible", return_value=False):
            self.assertIsNone(app.abrir_editor_video())
        self.assertTrue(any(
            tipo == "showinfo" and "needs ffmpeg" in str(args)
            for tipo, args in self.dialogos
        ))
        self.assertIsNone(app._ventana_editor_video)

    def test_editor_corte_largo_sin_audio_y_play(self):
        app = self.app
        video = self.poner_foto("clip_editor_largo.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        cuadro, tira = self._archivos_editor()
        self.assertTrue(video.exists())
        capturado = []

        def falso_preparar(ruta, carpeta, **kwargs):
            capturado.append(kwargs)
            destino = Path(carpeta) / "proxy.mp4"
            destino.write_bytes(b"proxy")
            return destino

        with mock.patch.object(
            pi, "datos_video", return_value={"duracion": 200.0}
        ), mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(pi, "tira_fotogramas", return_value=tira), \
                mock.patch.object(pi, "preparar_video", side_effect=falso_preparar), \
                mock.patch.object(pi, "ffplay", return_value=""), \
                mock.patch.object(pi, "disponible", return_value=True):
            ed = app.abrir_editor_video()
            self.assertIn(
                "(longer than 90 s)", str(ed.etiqueta_corte.cget("text"))
            )
            self.assertEqual(str(ed.etiqueta_corte.cget("fg")), pi.AVISO)
            self.assertEqual(
                str(ed.escala_original.cget("state")), "disabled"
            )
            self.assertEqual(
                str(ed.etiqueta_vol_original.cget("text")), "no sound"
            )
            with mock.patch.object(ed, "_iniciar_repro") as inicio:
                ed.alternar_reproduccion()
                self.assertTrue(ed._querer_play)
                self.assertEqual(
                    str(ed.etiqueta_estado.cget("text")),
                    "Preparing preview…",
                )
                self.assertTrue(self._esperar_hasta(lambda: inicio.called))
                self.assertFalse(ed._querer_play)
            ed._repro = True
            ed.boton_play.configure(text="Pause")
            ed._detener_repro()
            self.assertEqual(str(ed.boton_play.cget("text")), "Play")
            self.assertEqual(
                str(ed.etiqueta_estado.cget("text")),
                "Paused · preview ready",
            )
            ed._terminar_repro()
            self.assertEqual(
                str(ed.etiqueta_estado.cget("text")),
                "Preview ready · real mix (234 × 416)",
            )
            self.assertEqual(capturado[-1].get("volumen_original"), 0.5)
            app.var_video_inicio.set("0")
            app.var_video_fin.set("0")
            ed.cerrar()
            self.assertIsNone(app._ventana_editor_video)

    def test_editor_repro_muestra_fotogramas_a_tiempo(self):
        import queue
        app = self.app
        video = self.poner_foto("clip_editor_repro.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        cuadro, tira = self._archivos_editor()

        def falso_preparar(ruta, carpeta, **kwargs):
            destino = Path(carpeta) / "proxy.mp4"
            destino.write_bytes(b"proxy")
            return destino

        with mock.patch.object(
            pi, "datos_video", return_value={"duracion": 10.0, "audio": False}
        ), mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(pi, "tira_fotogramas", return_value=tira), \
                mock.patch.object(pi, "preparar_video", side_effect=falso_preparar), \
                mock.patch.object(pi, "ffplay", return_value=""), \
                mock.patch.object(pi, "disponible", return_value=True):
            ed = app.abrir_editor_video()
            self.assertTrue(self._esperar_hasta(lambda: ed._proxy is not None))
            mostrados = []

            def preparar_repro(con_final):
                ed._repro = True
                ed._token_repro = 5
                ed._t0 = 100.0
                ed._offset_repro = 0.0
                ed._indice_repro = -1
                ed._fps_proxy = 24.0
                ed._pendientes = pi.deque()
                ed._fin_video = False
                ed._cola_fotogramas = queue.Queue(maxsize=8)
                for indice in range(4):
                    ed._cola_fotogramas.put((5, indice, bytes([indice]) * 12))
                if con_final:
                    ed._cola_fotogramas.put((5, -1, None))

            def avanzar(indice):
                instante = 100.0 + indice / 24.0 + 0.001
                with mock.patch.object(
                    pi.time, "monotonic", return_value=instante
                ):
                    ed._avanzar_repro()

            with mock.patch.object(
                ed, "_mostrar_rgb",
                side_effect=lambda datos: mostrados.append(datos),
            ):
                preparar_repro(False)
                avanzar(0)
                self.assertEqual(mostrados, [bytes([0]) * 12])
                self.assertEqual(len(ed._pendientes), 3)
                ed._detener_repro()
                self.assertEqual(len(ed._pendientes), 0)

                mostrados.clear()
                preparar_repro(True)
                for indice in range(3):
                    avanzar(indice)
                self.assertEqual(
                    mostrados,
                    [bytes([i]) * 12 for i in range(3)],
                )
                self.assertTrue(ed._repro)
                avanzar(3)
                self.assertEqual(
                    mostrados,
                    [bytes([i]) * 12 for i in range(4)],
                )
                self.assertFalse(ed._repro)
                self.assertAlmostEqual(ed.tiempo, ed.fin, places=3)
            ed.cerrar()
            self.assertTrue(self._esperar_hasta(
                lambda: not Path(ed._carpeta_trabajo).exists()
            ))

    def test_editor_tiradores_y_atajos(self):
        app = self.app
        video = self.poner_foto("clip_editor_corte.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        cuadro, tira = self._archivos_editor()

        def falso_preparar(ruta, carpeta, **kwargs):
            destino = Path(carpeta) / "proxy.mp4"
            destino.write_bytes(b"proxy")
            return destino

        campo = SimpleNamespace(
            winfo_toplevel=lambda: SimpleNamespace(
                focus_get=lambda: SimpleNamespace(
                    winfo_class=lambda: "Entry"
                )
            )
        )
        evento_campo = SimpleNamespace(widget=campo)
        libre = SimpleNamespace(
            winfo_toplevel=lambda: SimpleNamespace(
                focus_get=lambda: None
            )
        )
        evento = SimpleNamespace(widget=libre)
        with mock.patch.object(
            pi, "datos_video", return_value={"duracion": 10.0, "audio": True}
        ), mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(pi, "tira_fotogramas", return_value=tira), \
                mock.patch.object(pi, "preparar_video", side_effect=falso_preparar), \
                mock.patch.object(pi, "ffplay", return_value=""), \
                mock.patch.object(pi, "disponible", return_value=True):
            ed = app.abrir_editor_video()
            self.assertTrue(ed.ventana.bind("<space>"))
            self.assertTrue(ed.ventana.bind("<Left>"))
            self.assertTrue(ed.ventana.bind("<Shift-Left>"))
            self.assertTrue(ed.ventana.bind("<KeyPress-i>"))
            self.assertTrue(ed.ventana.bind("<KeyPress-o>"))
            ed.tiempo = 3.0
            self.assertEqual(ed._atajo_mover(evento, 0.1), "break")
            self.assertAlmostEqual(ed.tiempo, 3.1, places=4)
            ed._atajo_mover(evento, -1.0)
            self.assertAlmostEqual(ed.tiempo, 2.1, places=4)
            ed.tiempo = 2.0
            self.assertEqual(ed._atajo_inicio(evento), "break")
            ed.tiempo = 6.5
            self.assertEqual(ed._atajo_fin(evento), "break")
            self.assertAlmostEqual(ed.inicio, 2.0, places=3)
            self.assertAlmostEqual(ed.fin, 6.5, places=3)
            self.assertEqual(app.var_video_inicio.get(), "2")
            self.assertEqual(app.var_video_fin.get(), "6.5")
            self.assertIn(
                "Start 2 s · End 6.5 s · Cut 4.5 s",
                str(ed.etiqueta_corte.cget("text")),
            )
            guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
            self.assertEqual(
                (guardado["video_inicio"], guardado["video_fin"]),
                ("2", "6.5"),
            )
            self.assertIsNone(ed._atajo_mover(evento_campo, 5.0))
            self.assertIsNone(ed._atajo_inicio(evento_campo))
            self.assertIsNone(ed._atajo_play(evento_campo))
            self.assertAlmostEqual(ed.tiempo, 6.5, places=3)
            self.assertAlmostEqual(ed.inicio, 2.0, places=3)
            xf = ed._x(ed.fin)
            ed._pulsar_tira(SimpleNamespace(x=int(xf), y=30))
            self.assertEqual(ed._arrastre, "fin")
            ed._mover_tira(SimpleNamespace(x=768, y=30))
            ed._soltar_tira(SimpleNamespace(x=768, y=30))
            self.assertEqual(app.var_video_fin.get(), "0")
            self.assertAlmostEqual(ed.fin, 10.0, places=3)
            xi = int(ed._x(ed.inicio))
            ed._pulsar_tira(SimpleNamespace(x=xi, y=30))
            self.assertEqual(ed._arrastre, "inicio")
            ed._mover_tira(SimpleNamespace(x=768, y=30))
            self.assertAlmostEqual(ed.inicio, 9.8, places=3)
            ed._mover_tira(SimpleNamespace(x=ed._x(4.0), y=30))
            ed._soltar_tira(SimpleNamespace(x=ed._x(4.0), y=30))
            self.assertEqual(app.var_video_inicio.get(), "4")
            self.assertAlmostEqual(ed.inicio, 4.0, places=2)
            ed._pulsar_tira(SimpleNamespace(x=ed._x(5.0), y=30))
            self.assertEqual(ed._arrastre, "cabezal")
            self.assertAlmostEqual(ed.tiempo, 5.0, places=2)
            ed._soltar_tira(SimpleNamespace(x=ed._x(5.0), y=30))
            ed.cerrar()
            self.assertIsNone(app._ventana_editor_video)
            self.assertTrue(self._esperar_hasta(
                lambda: not Path(ed._carpeta_trabajo).exists()
            ))

    def test_editor_volumenes_musica_y_pista(self):
        app = self.app
        video = self.poner_foto("clip_editor_vol.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        cuadro, tira = self._archivos_editor()
        nombres = [nombre for nombre, _ruta in pi.pistas_musica()]
        capturado = []

        def falso_preparar(ruta, carpeta, **kwargs):
            capturado.append(kwargs)
            destino = Path(carpeta) / "proxy.mp4"
            destino.write_bytes(b"proxy")
            return destino

        class FalsoProceso:
            def __init__(self, orden, **kwargs):
                self.orden = orden
                self.kwargs = kwargs
                self.terminado = False

            def poll(self):
                return 0 if self.terminado else None

            def terminate(self):
                self.terminado = True

        procesos = []

        def falso_popen(orden, **kwargs):
            proceso = FalsoProceso(orden, **kwargs)
            procesos.append(proceso)
            return proceso

        with mock.patch.object(
            pi, "datos_video", return_value={"duracion": 10.0, "audio": True}
        ), mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(pi, "tira_fotogramas", return_value=tira), \
                mock.patch.object(pi, "preparar_video", side_effect=falso_preparar), \
                mock.patch.object(pi, "ffplay", return_value=""), \
                mock.patch.object(pi, "disponible", return_value=True):
            ed = app.abrir_editor_video()
            self.assertTrue(
                self._esperar_hasta(lambda: ed._proxy is not None)
            )
            self.assertEqual(capturado[-1].get("volumen_musica"), 1.0)
            self.assertEqual(capturado[-1].get("volumen_original"), 0.5)
            ed.var_vol_musica.set(35)
            ed.var_vol_original.set(80)
            ed._mover_volumen()
            self.assertEqual(
                str(ed.etiqueta_vol_musica.cget("text")), "35%"
            )
            self.assertEqual(
                str(ed.etiqueta_vol_original.cget("text")), "80%"
            )
            self.assertEqual(app.var_vol_musica.get(), 100)
            self.assertTrue(self._esperar_hasta(
                lambda: app.var_vol_musica.get() == 35
            ))
            self.assertEqual(app.var_vol_original.get(), 80)
            guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
            self.assertEqual(
                (guardado["volumen_musica"], guardado["volumen_original"]),
                (35, 80),
            )
            self.assertTrue(self._esperar_hasta(lambda: (
                capturado[-1].get("volumen_musica") == 0.35
                and capturado[-1].get("volumen_original") == 0.8
            )))
            ed.var_musica.set(nombres[0])
            ed._cambiar_musica()
            self.assertEqual(app.var_musica.get(), nombres[0])
            self.assertFalse(ed.boton_pista.instate(["disabled"]))
            self.assertEqual(
                json.loads(
                    pi.AJUSTES_FILE.read_text(encoding="utf-8")
                )["musica"],
                nombres[0],
            )
            self.assertTrue(self._esperar_hasta(lambda: (
                capturado[-1].get("musica")
                and Path(str(capturado[-1]["musica"]))
                == Path(pi.ruta_musica(nombres[0]))
            )))
            ed.var_musica.set("None")
            ed._cambiar_musica()
            self.assertTrue(ed.boton_pista.instate(["disabled"]))
            self.assertTrue(self._esperar_hasta(
                lambda: capturado[-1].get("musica") == ""
            ))
            ed.var_musica.set(nombres[0])
            ed._cambiar_musica()
            with mock.patch.object(pi, "ffplay", return_value="ffplay.exe"), \
                    mock.patch.object(
                        pi.subprocess, "Popen", side_effect=falso_popen
                    ):
                ed.alternar_pista()
                self.assertEqual(len(procesos), 1)
                self.assertIn("-nodisp", procesos[0].orden)
                self.assertIn("-autoexit", procesos[0].orden)
                self.assertIn(
                    str(pi.ruta_musica(nombres[0])), procesos[0].orden
                )
                self.assertEqual(
                    str(ed.boton_pista.cget("text")), "Stop track"
                )
                ed.alternar_pista()
                self.assertTrue(procesos[0].terminado)
                self.assertEqual(
                    str(ed.boton_pista.cget("text")), "Play track"
                )
            ed.alternar_pista()
            self.assertTrue(any(
                tipo == "showinfo" and "ffplay" in str(args)
                for tipo, args in self.dialogos
            ))
            ed.var_vol_musica.set(20)
            ed._mover_volumen()
            ed.cerrar()
            self.assertEqual(app.var_vol_musica.get(), 20)
            guardado = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
            self.assertEqual(guardado["volumen_musica"], 20)
            self.assertIsNone(app._ventana_editor_video)
            self.assertTrue(self._esperar_hasta(
                lambda: not Path(ed._carpeta_trabajo).exists()
            ))

    def test_editor_export_y_errores(self):
        import threading
        app = self.app
        video = self.poner_foto("clip_editor_export.mp4")
        self.usar_fotos(video)
        self.elegir(0)
        cuadro, tira = self._archivos_editor()
        nombres = [nombre for nombre, _ruta in pi.pistas_musica()]
        app.var_video_inicio.set("1")
        app.var_video_fin.set("3")
        app.var_vol_musica.set(40)
        app.var_vol_original.set(25)
        app.var_musica.set(nombres[0])
        bloquear = threading.Event()
        visto = {}

        def falso_preparar(ruta, carpeta, **kwargs):
            if kwargs.get("tamano") is None:
                visto.update(kwargs)
                visto["ruta"] = ruta
                bloquear.wait(5)
                destino = Path(carpeta) / "final.mp4"
                destino.write_bytes(b"mp4-final")
                return destino
            destino = Path(carpeta) / "proxy.mp4"
            destino.write_bytes(b"proxy")
            return destino

        salida = self._tmp / "reel_exportado.mp4"
        with mock.patch.object(
            pi, "datos_video", return_value={"duracion": 10.0, "audio": True}
        ), mock.patch.object(pi, "fotograma", return_value=cuadro), \
                mock.patch.object(pi, "tira_fotogramas", return_value=tira), \
                mock.patch.object(pi, "preparar_video", side_effect=falso_preparar), \
                mock.patch.object(pi, "ffplay", return_value=""), \
                mock.patch.object(pi, "disponible", return_value=True), \
                mock.patch.object(
                    pi.filedialog, "asksaveasfilename",
                    return_value=str(salida),
                ):
            ed = app.abrir_editor_video()
            self.assertTrue(
                self._esperar_hasta(lambda: ed._proxy is not None)
            )
            ed.exportar()
            self.assertTrue(ed._exportando)
            self.assertTrue(ed.boton_export.instate(["disabled"]))
            self.assertEqual(
                str(ed.etiqueta_estado.cget("text")), "Exporting…"
            )
            self.assertFalse(salida.exists())
            bloquear.set()
            self.assertTrue(self._esperar_hasta(lambda: not ed._exportando))
            self.assertEqual(salida.read_bytes(), b"mp4-final")
            self.assertFalse(ed.boton_export.instate(["disabled"]))
            self.assertEqual(visto.get("desde"), 1.0)
            self.assertEqual(visto.get("hasta"), 3.0)
            self.assertEqual(visto.get("volumen_musica"), 0.4)
            self.assertEqual(visto.get("volumen_original"), 0.25)
            self.assertEqual(
                Path(str(visto.get("musica"))),
                Path(pi.ruta_musica(nombres[0])),
            )
            self.assertTrue(any(
                tipo == "showinfo" and any(
                    "Reel exported" in str(dato)
                    and str(salida) in str(dato)
                    for dato in args
                )
                for tipo, args in self.dialogos
            ))
            with mock.patch.object(
                pi.filedialog, "asksaveasfilename", return_value=""
            ):
                ed.exportar()
            self.assertFalse(ed._exportando)

            def falla(ruta, carpeta, **kwargs):
                if kwargs.get("tamano") is None:
                    raise RuntimeError("The Reel could not be made.")
                destino = Path(carpeta) / "proxy.mp4"
                destino.write_bytes(b"proxy")
                return destino

            with mock.patch.object(pi, "preparar_video", side_effect=falla):
                ed.exportar()
                self.assertTrue(
                    self._esperar_hasta(lambda: not ed._exportando)
                )
            self.assertTrue(any(
                tipo == "showerror" and "could not be made" in str(args)
                for tipo, args in self.dialogos
            ))
            self.assertFalse(ed.boton_export.instate(["disabled"]))
            ed.cerrar()

    def test_publicar_usa_los_volumenes_guardados(self):
        app = self.app
        nombres = [nombre for nombre, _ruta in pi.pistas_musica()]
        app.var_musica.set(nombres[0])
        app.var_vol_musica.set(40)
        app.var_vol_original.set(25)
        video = str(self.poner_foto("clip_vol_ok.mp4"))
        self.usar_fotos(video)
        visto = {}

        def falso_preparar(ruta, carpeta, **kwargs):
            visto.update(kwargs)
            destino = Path(carpeta) / "reel.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(pi, "preparar_video", side_effect=falso_preparar):
            self.publicar("Video con volumen", destino="separadas")
        self.assertEqual(len(self.cliente.reels), 1)
        self.assertEqual(visto.get("volumen_musica"), 0.4)
        self.assertEqual(visto.get("volumen_original"), 0.25)
        app.var_vol_musica.set(30)
        foto1 = str(self.poner_foto("reel_vol_a.jpg"))
        foto2 = str(self.poner_foto("reel_vol_b.jpg"))
        self.usar_fotos(foto1, foto2)
        visto2 = {}

        def falso_reel(imagenes, carpeta, **kwargs):
            visto2.update(kwargs)
            destino = Path(carpeta) / "reel_fotos.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(
            pi, "preparar_reel_fotos", side_effect=falso_reel
        ):
            self.publicar("Reel con volumen", destino="reel")
        self.assertEqual(visto2.get("volumen_musica"), 0.3)
        app.var_vol_musica.set(35)
        app.var_vol_original.set(65)
        app._guardar_ajustes()
        app.var_vol_musica.set(100)
        app.var_vol_original.set(50)
        app._cargar_ajustes()
        self.assertEqual(app.var_vol_musica.get(), 35)
        self.assertEqual(app.var_vol_original.get(), 65)
        self.assertEqual(app._volumen_musica(), 0.35)
        self.assertEqual(app._volumen_original(), 0.65)
        datos = json.loads(pi.AJUSTES_FILE.read_text(encoding="utf-8"))
        datos["volumen_musica"] = "raro"
        datos["volumen_original"] = 999
        pi.AJUSTES_FILE.write_text(json.dumps(datos), encoding="utf-8")
        app._cargar_ajustes()
        self.assertEqual(app.var_vol_musica.get(), 100)
        self.assertEqual(app.var_vol_original.get(), 100)
        self.assertEqual(pi.App._volumen_ajuste(-5, 50), 0)

    def test_calendario_fija_fotos_y_el_auto_las_usa_primero(self):
        app = self.app
        carpeta = self.carpeta_nueva("auto_cal")
        app.var_carpeta.set(str(carpeta))
        app.var_auto.set(True)
        for indice, clave in enumerate(pi.DIAS_AUTO):
            app.var_auto_dias[clave].set(indice == self.reloj.weekday())
        app.var_auto_hora.set("09:00")
        app.var_auto_destino.set("Feed post")
        self._cancelar_timers()
        self.crear_foto(f"{carpeta.name}/normal.jpg")
        apartado = self.carpeta_nueva("apartado")
        fijada = self.crear_foto(f"{apartado.name}/fijada.jpg")
        app.abrir_calendario()
        self.assertIsNotNone(app._ventana_calendario)
        self.assertEqual(str(app.etiqueta_cal.cget("text")), "December 2026")
        self.assertIn("2026-12-24", app._celdas_calendario)
        self.assertIn("09:00", app._texto_dia_cal(self.reloj.date()))
        app._elegir_dia_cal("2026-12-24")
        self.assertEqual(app._dia_cal_select, "2026-12-24")
        self.assertEqual(app._asignar_fotos_a_dia("2026-12-24", [str(fijada)]), 1)
        self.assertEqual(pi.leer_calendario(pi.CALENDARIO_FILE)["2026-12-24"], [str(fijada)])
        self.assertIn("Pin: fijada.jpg", app._texto_dia_cal(self.reloj.date()))
        self.assertEqual(app._proxima_foto_auto(str(carpeta)), str(fijada))
        app._auto_intentar(ahora=self.reloj)
        self.atender_cola()
        self.assertEqual(len(self.cliente.subidas), 1)
        self.assertEqual(Path(self.cliente.subidas[0][0]).name, "fijada.jpg")
        self.assertIn(app._clave_ruta(str(fijada)), app.publicadas)
        app._elegir_dia_cal("2026-12-24")
        app._quitar_dia_calendario()
        self.assertEqual(pi.leer_calendario(pi.CALENDARIO_FILE), {})
        app._cerrar_calendario()
        self.assertIsNone(app._ventana_calendario)

    def test_calendario_arrastra_varias_fotos_y_mueve_pines(self):
        app = self.app
        carpeta = self.carpeta_nueva("arr_cal")
        app.var_carpeta.set(str(carpeta))
        a = self.crear_foto(f"{carpeta.name}/arr1.jpg")
        b = self.crear_foto(f"{carpeta.name}/arr2.jpg")
        self.usar_fotos(a, b)
        app.abrir_calendario()
        self.assertIsNotNone(app._ventana_calendario)
        self.assertTrue(app._ventana_calendario.bind("<ButtonRelease-1>"))
        app.lista.selection_set((str(a), str(b)))
        evento = SimpleNamespace(y=10, x_root=1, y_root=1)
        with mock.patch.object(app.lista, "identify_row", return_value=str(a)):
            app._empezar_arrastre_cal(evento)
        self.assertEqual(app._arrastre_indices, [0, 1])
        celda = app._celdas_calendario["2026-12-29"]
        with mock.patch.object(app.raiz, "winfo_containing", return_value=celda):
            app._soltar_en_calendario(SimpleNamespace(x_root=5, y_root=5, state=0))
        self.assertEqual(
            pi.leer_calendario(pi.CALENDARIO_FILE)["2026-12-29"],
            ["arr1.jpg", "arr2.jpg"],
        )
        celda = app._celdas_calendario["2026-12-29"]
        pines = [w for w in self.hijos(celda) if getattr(w, "pin_cal", None)]
        self.assertEqual([w.pin_cal for w in pines], [("2026-12-29", 0), ("2026-12-29", 1)])
        app._empezar_arrastre_pin(SimpleNamespace(widget=pines[1]))
        with mock.patch.object(app.raiz, "winfo_containing", return_value=pines[0]):
            app._soltar_en_calendario(SimpleNamespace(x_root=5, y_root=5, state=0))
        self.assertEqual(
            pi.leer_calendario(pi.CALENDARIO_FILE)["2026-12-29"],
            ["arr2.jpg", "arr1.jpg"],
        )
        celda = app._celdas_calendario["2026-12-29"]
        pines = [w for w in self.hijos(celda) if getattr(w, "pin_cal", None)]
        app._empezar_arrastre_pin(SimpleNamespace(widget=pines[0]))
        celda28 = app._celdas_calendario["2026-12-28"]
        with mock.patch.object(app.raiz, "winfo_containing", return_value=celda28):
            app._soltar_en_calendario(SimpleNamespace(x_root=5, y_root=5, state=0))
        datos = pi.leer_calendario(pi.CALENDARIO_FILE)
        self.assertEqual(datos["2026-12-28"], ["arr2.jpg"])
        self.assertEqual(datos["2026-12-29"], ["arr1.jpg"])
        celda28 = app._celdas_calendario["2026-12-28"]
        pines28 = [w for w in self.hijos(celda28) if getattr(w, "pin_cal", None)]
        app._empezar_arrastre_pin(SimpleNamespace(widget=pines28[0]))
        celda29 = app._celdas_calendario["2026-12-29"]
        with mock.patch.object(app.raiz, "winfo_containing", return_value=celda29):
            app._soltar_en_calendario(SimpleNamespace(x_root=5, y_root=5, state=0x0004))
        datos = pi.leer_calendario(pi.CALENDARIO_FILE)
        self.assertEqual(datos["2026-12-28"], ["arr2.jpg"])
        self.assertEqual(datos["2026-12-29"], ["arr1.jpg", "arr2.jpg"])
        self.assertIn("copied from 2026-12-28 to 2026-12-29", app.registro.get("1.0", "end"))
        app._cerrar_calendario()

    def test_calendario_estado_publicado_fallido_y_limpiar_mes(self):
        app = self.app
        carpeta = self.carpeta_nueva("est_cal")
        app.var_carpeta.set(str(carpeta))
        foto = self.crear_foto(f"{carpeta.name}/est.jpg")
        self.usar_fotos(foto)
        pi.anotar_post(pi.HISTORIAL_POSTS_FILE, {
            "fecha": "2026-12-24 10:00:00", "ok": True, "fotos": ["x.jpg"],
            "destino": "Photo", "codigo": "X",
        })
        pi.anotar_post(pi.HISTORIAL_POSTS_FILE, {
            "fecha": "2026-12-25 11:00:00", "ok": False, "fotos": ["y.jpg"],
            "destino": "Photo", "motivo": "No internet",
        })
        app._asignar_fotos_a_dia("2026-12-24", [str(foto)])
        app._asignar_fotos_a_dia("2027-01-05", [str(foto)])
        app.abrir_calendario()
        self.assertEqual(app._estados_posts_cal.get("2026-12-24"), "ok")
        self.assertEqual(app._estados_posts_cal.get("2026-12-25"), "fallo")
        self.assertIn("✓ Posted", app._texto_dia_cal(self.reloj.date().replace(day=24)))
        self.assertIn("✗ Failed", app._texto_dia_cal(self.reloj.date().replace(day=25)))
        self.assertIn("Pin: est.jpg", app._texto_dia_cal(self.reloj.date().replace(day=24)))
        celda24 = app._celdas_calendario["2026-12-24"]
        textos = [str(w.cget("text")) for w in self.hijos(celda24) if isinstance(w, tk.Label)]
        self.assertIn("✓ Posted", textos)
        celda25 = app._celdas_calendario["2026-12-25"]
        textos = [str(w.cget("text")) for w in self.hijos(celda25) if isinstance(w, tk.Label)]
        self.assertIn("✗ Failed", textos)
        with mock.patch.object(pi.messagebox, "askyesno", return_value=False):
            app._quitar_mes_calendario()
        self.assertEqual(pi.leer_calendario(pi.CALENDARIO_FILE).get("2026-12-24"), ["est.jpg"])
        app._quitar_mes_calendario()
        datos = pi.leer_calendario(pi.CALENDARIO_FILE)
        self.assertNotIn("2026-12-24", datos)
        self.assertEqual(datos.get("2027-01-05"), ["est.jpg"])
        self.assertIn("removed from 1 day(s)", app.registro.get("1.0", "end"))
        app._cerrar_calendario()

    def test_botones_visibles_en_calendario_e_informe(self):
        app = self.app
        self.raiz.deiconify()
        self.raiz.update()
        try:
            for abrir, cerrar in (
                (app.abrir_calendario, app._cerrar_calendario),
                (app.abrir_informe_posts, app._cerrar_informe_posts),
            ):
                abrir()
                ventana = app._ventana_calendario or app._ventana_informe
                self.assertIsNotNone(ventana)
                ventana.update_idletasks()
                ventana.update()
                ancho, alto = ventana.winfo_width(), ventana.winfo_height()
                x0, y0 = ventana.winfo_rootx(), ventana.winfo_rooty()
                botones = [w for w in self.hijos(ventana) if isinstance(w, ttk.Button)]
                self.assertGreaterEqual(len(botones), 3)
                for boton in botones:
                    texto = str(boton.cget("text"))
                    self.assertTrue(boton.winfo_ismapped(), texto)
                    self.assertGreaterEqual(boton.winfo_rootx(), x0, texto)
                    self.assertLessEqual(
                        boton.winfo_rootx() + boton.winfo_width(),
                        x0 + ancho + 1, texto,
                    )
                    self.assertLessEqual(
                        boton.winfo_rooty() + boton.winfo_height(),
                        y0 + alto + 1, texto,
                    )
                cerrar()
        finally:
            self.raiz.withdraw()

    def test_tarea_auto_se_actualiza_al_cambiar(self):
        import time
        app = self.app
        app._tareas_auto_activo = True
        self.addCleanup(setattr, app, "_tareas_auto_activo", False)
        app.cuenta_activa = "ana"
        app.var_auto.set(True)
        app.var_auto_hora.set("9")
        for clave in pi.DIAS_AUTO:
            app.var_auto_dias[clave].set(True)
        llamadas = []

        def falso(cuenta, horas, dias):
            llamadas.append((cuenta, horas, dias))
            return True

        with mock.patch.object(pi, "sincronizar_tarea_auto", side_effect=falso):
            app._sincronizar_tarea_auto()
            for _ in range(150):
                if llamadas:
                    break
                time.sleep(0.02)
        self.assertEqual(llamadas, [("ana", [(9, None)], [0, 1, 2, 3, 4, 5, 6])])
        app.var_auto.set(False)
        with mock.patch.object(pi, "sincronizar_tarea_auto", return_value=True) as sincronizar:
            app._cambiar_auto()
            for _ in range(150):
                if sincronizar.called:
                    break
                time.sleep(0.02)
        self.assertEqual(sincronizar.call_args[0], ("ana", [], []))
        app._atender("tarea_auto", "Auto post: Windows did not accept the scheduled task.")
        self.assertIn("did not accept the scheduled task", app.registro.get("1.0", "end"))

    def test_ffmpeg_aviso_progreso_y_listo(self):
        app = self.app
        app.cuenta_activa = "ana"
        app._ffmpeg_bajando = False
        with mock.patch.object(pi, "disponible", return_value=False), \
                mock.patch.object(pi.messagebox, "askyesno", return_value=False):
            app._ofrecer_ffmpeg()
        self.assertIn("Press «Download ffmpeg»", app.registro.get("1.0", "end"))
        app._atender_ffmpeg(("progreso", 42))
        self.assertIn("42%", str(app.etiqueta_estado.cget("text")))
        falso = self._tmp / "ffmpeg.exe"
        falso.write_bytes(b"MZ")
        with mock.patch.object(pi, "disponible", return_value=False):
            app._atender_ffmpeg(("listo", str(falso)))
        self.assertIn("could not be installed", app.registro.get("1.0", "end"))
        with mock.patch.object(pi, "disponible", return_value=True):
            app._atender_ffmpeg(("listo", str(falso)))
        self.assertFalse(app._ffmpeg_bajando)
        self.assertIn("ffmpeg is ready", app.registro.get("1.0", "end"))
        self.assertIn("ffmpeg ready", str(app.etiqueta_estado.cget("text")))
        app._atender_ffmpeg(("error", "sin red"))
        self.assertTrue(any("sin red" in str(d[1]) for d in self.dialogos))

    def test_cambiar_de_cuenta_guarda_y_carga_sus_datos(self):
        app = self.app
        pi.POSTED_FILE.write_text("2026-12-24 09:00:00\tCOD\tC:/x/ana.jpg\n", encoding="utf-8")
        pi.SESSION_FILE.write_text('{"ana": true}', encoding="utf-8")
        app.cuentas = ["ana", "bea"]
        app.cuenta_activa = "ana"
        app._guardar_cuenta_actual()
        carpeta_ana = pi.CUENTAS_DIR / "ana"
        self.assertTrue((carpeta_ana / "publicadas.txt").exists())
        self.assertTrue((carpeta_ana / "sesion.json").exists())
        self.assertTrue((carpeta_ana / "auto.json").exists())
        carpeta_bea = pi.CUENTAS_DIR / "bea"
        carpeta_bea.mkdir(parents=True, exist_ok=True)
        (carpeta_bea / "publicadas.txt").write_text("2026-12-23 10:00:00\tCOD2\tC:/x/bea.jpg\n", encoding="utf-8")
        with mock.patch.object(app, "conectar") as conectar:
            app.cambiar_cuenta_a("bea")
        conectar.assert_not_called()
        self.assertEqual(app.cuenta_activa, "bea")
        self.assertEqual(pi.leer_cuentas(pi.CUENTAS_FILE), {"activa": "bea", "cuentas": ["ana", "bea"]})
        self.assertIn(app._clave_ruta("C:/x/bea.jpg"), app.publicadas)
        self.assertNotIn(app._clave_ruta("C:/x/ana.jpg"), app.publicadas)
        self.assertFalse(pi.SESSION_FILE.exists())
        self.assertEqual(app.var_cuenta_sel.get(), "bea")
        self.assertIn("@bea", app.registro.get("1.0", "end"))
        with mock.patch.object(app, "conectar") as conectar:
            app.cambiar_cuenta_a("ana")
        conectar.assert_called_once_with(solo_sesion=True)
        self.assertEqual(app.cuenta_activa, "ana")
        self.assertIn(app._clave_ruta("C:/x/ana.jpg"), app.publicadas)
        self.assertTrue(pi.SESSION_FILE.exists())

    def test_video_en_historia(self):
        app = self.app
        video = self.poner_foto("historia.mp4")
        self.usar_fotos(video)

        def falso_preparar(ruta, carpeta, *_args, **_kwargs):
            destino = Path(carpeta) / "historia_lista.mp4"
            destino.write_bytes(b"reel")
            return destino

        with mock.patch.object(app, "_preparar_video_archivo", side_effect=falso_preparar):
            self.publicar("Historia de prueba", destino="historia")
        self.assertEqual(len(self.cliente.videos_historia), 1)
        self.assertEqual(Path(self.cliente.videos_historia[0][0]).name, "historia_lista.mp4")
        self.assertEqual(self.cliente.videos_historia[0][1], "Historia de prueba")
        self.assertEqual(self.cliente.subidas, [])
        self.assertEqual(self.cliente.reels, [])
        posts = pi.leer_posts(pi.HISTORIAL_POSTS_FILE)
        self.assertEqual(posts[-1]["destino"], "Video story")
        self.assertTrue(posts[-1]["ok"])
        self.assertNotIn(str(video), app.fotos)

    def test_cuenta_nueva_no_hereda_el_auto_post(self):
        app = self.app
        app.cuentas = ["ana", "bea"]
        app.cuenta_activa = "ana"
        app.var_auto.set(True)
        app.var_carpeta.set(str(self._tmp))
        app._guardar_cuenta_actual()
        with mock.patch.object(app, "conectar"):
            app.cambiar_cuenta_a("bea")
        self.assertFalse(app.var_auto.get())
        self.assertEqual(app.var_carpeta.get(), "")
        with mock.patch.object(app, "conectar"):
            app.cambiar_cuenta_a("ana")
        self.assertTrue(app.var_auto.get())
        self.assertEqual(app.var_carpeta.get(), str(self._tmp))

    def test_conectar_otra_cuenta_sin_clave_pide_la_clave(self):
        app = self.app
        app.cuenta_activa = "ana"
        app.cuentas = ["ana"]
        app.entrada_usuario.delete(0, "end")
        app.entrada_usuario.insert(0, "bea")
        app.entrada_clave.delete(0, "end")
        app.conectar()
        self.assertFalse(app.ocupado)
        self.assertTrue(
            any(d[0] == "showinfo" and "password of @bea" in str(d[1])
                for d in self.dialogos)
        )

    def test_abrir_usa_la_sesion_guardada_sin_contrasena(self):
        app = self.app
        app.cuentas = ["ana"]
        app.cuenta_activa = "ana"
        pi.SESSION_FILE.write_text("{}", encoding="utf-8")
        app.entrada_usuario.delete(0, "end")
        app.entrada_usuario.insert(0, "ana")
        app.entrada_clave.delete(0, "end")
        app.entrada_clave.insert(0, "clave-guardada")
        app.var_recordar_clave.set(True)
        app.var_recordar.set(True)
        pi.PASSWORD_FILE.write_bytes(b"clave-guardada")
        falso = FalsoClienteSesion("ana")
        with mock.patch.object(app, "_nuevo_cliente", return_value=falso), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app.conectar(solo_sesion=True)
        self.assertEqual(falso.ingresos, [])
        self.assertEqual(falso.consultas, 1)
        self.assertIs(app.cliente, falso)
        self.assertEqual(app.cuenta, "ana")
        self.assertEqual(pi.PASSWORD_FILE.read_bytes(), b"clave-guardada")
        self.assertEqual(pi.USER_FILE.read_text(encoding="utf-8").strip(), "ana")
        mensajes = list(app.cola.queue)
        self.assertIn(("log", "Checking the saved session..."), mensajes)
        self.assertIn(("conectado", "ana"), mensajes)
        self.assertFalse(any(t == "error" for t, _d in mensajes))

    def test_sesion_caducada_no_prueba_la_contrasena_sola(self):
        app = self.app
        app.cuentas = ["ana"]
        app.cuenta_activa = "ana"
        pi.SESSION_FILE.write_text("{}", encoding="utf-8")
        app.entrada_usuario.delete(0, "end")
        app.entrada_usuario.insert(0, "ana")
        app.entrada_clave.delete(0, "end")
        app.entrada_clave.insert(0, "clave-guardada")
        app.var_recordar_clave.set(True)
        app.var_recordar.set(True)
        pi.PASSWORD_FILE.write_bytes(b"clave-guardada")
        falso = FalsoClienteSesion(
            "ana", error_sesion=pi.LoginRequired("sesion vieja")
        )
        with mock.patch.object(app, "_nuevo_cliente", return_value=falso), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app.conectar(solo_sesion=True)
        self.assertEqual(falso.ingresos, [])
        self.assertEqual(falso.consultas, 1)
        self.assertIs(app.cliente, self.cliente)
        self.assertEqual(pi.PASSWORD_FILE.read_bytes(), b"clave-guardada")
        mensajes = list(app.cola.queue)
        self.assertIn(("log", "Checking the saved session..."), mensajes)
        self.assertIn(("sesion_vencida", None), mensajes)
        self.assertFalse(any(t in ("error", "conectado") for t, _d in mensajes))

    def test_atender_sesion_vencida_muestra_el_formulario(self):
        app = self.app
        app._plegar_cuenta("ana")
        self.assertFalse(app.formulario_cuenta.winfo_manager())
        app.entrada_clave.delete(0, "end")
        app.entrada_clave.insert(0, "clave-guardada")
        app._atender("sesion_vencida", None)
        self.assertTrue(app.formulario_cuenta.winfo_manager())
        self.assertFalse(app.fila_cuenta_conectada.winfo_manager())
        self.assertIn(
            "Press «Connect» once", str(app.etiqueta_estado.cget("text"))
        )
        self.assertIn(
            "The saved session is no longer valid. Press «Connect» once",
            app.registro.get("1.0", "end"),
        )

    def test_conectar_con_la_contrasena_inicia_sesion(self):
        app = self.app
        app.cuentas = ["ana"]
        app.cuenta_activa = "ana"
        pi.SESSION_FILE.write_text("{}", encoding="utf-8")
        app.entrada_usuario.delete(0, "end")
        app.entrada_usuario.insert(0, "ana")
        app.entrada_clave.delete(0, "end")
        app.entrada_clave.insert(0, "nueva")
        app.var_recordar.set(True)
        app.var_recordar_clave.set(False)
        falso = FalsoClienteSesion("ana")
        with mock.patch.object(app, "_nuevo_cliente", return_value=falso), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea):
            app.conectar()
        self.assertEqual(falso.ingresos, [("ana", "nueva")])
        self.assertIs(app.cliente, falso)
        self.assertEqual(app.cuenta, "ana")
        self.assertIn(("conectado", "ana"), list(app.cola.queue))

    def test_conectar_ocupado_no_abre_otra_conexion(self):
        app = self.app
        app.ocupado = True
        with mock.patch.object(app, "_en_hilo") as hilo:
            app.conectar()
            app.conectar(solo_sesion=True)
        hilo.assert_not_called()

    def test_error_de_verificacion_bloquea_connect_un_tiempo(self):
        app = self.app
        app.cuentas = ["ana"]
        app.cuenta_activa = "ana"
        pi.SESSION_FILE.write_text("{}", encoding="utf-8")
        app.entrada_usuario.delete(0, "end")
        app.entrada_usuario.insert(0, "ana")
        app.entrada_clave.delete(0, "end")
        app.entrada_clave.insert(0, "clave")
        falso = FalsoClienteSesion(
            "ana", error_login=pi.ChallengeRequired("verifica")
        )
        with mock.patch.object(app, "_nuevo_cliente", return_value=falso), \
             mock.patch.object(pi.threading, "Thread", HiloEnLinea), \
             mock.patch.object(pi.messagebox, "showerror") as error_dialog:
            app.conectar()
            while not app.cola.empty():
                tipo, dato = app.cola.get_nowait()
                app._atender(tipo, dato)
        self.assertTrue(error_dialog.called)
        self.assertEqual(falso.ingresos, [("ana", "clave")])
        self.assertGreater(app._espera_conectar_restante(), 0)
        self.assertEqual(str(app.boton_conectar.cget("state")), "disabled")
        self.assertIn(
            "before you press «Connect» again",
            str(app.etiqueta_estado.cget("text")),
        )
        self.assertIn(
            "This protects your account", app.registro.get("1.0", "end")
        )
        # Otra pulsacion durante la espera no intenta entrar otra vez.
        with mock.patch.object(app, "_en_hilo") as hilo:
            app.conectar()
        hilo.assert_not_called()
        self.assertEqual(falso.ingresos, [("ana", "clave")])
        # Terminada la espera, Connect vuelve a estar activo.
        app._conectar_espera_hasta = 0.0
        app._actualizar_espera_conectar()
        self.assertEqual(str(app.boton_conectar.cget("state")), "normal")
        self.assertIn(
            "You can press «Connect» again", app.registro.get("1.0", "end")
        )
        with mock.patch.object(app, "_en_hilo") as hilo:
            app.conectar()
        hilo.assert_called_once()

    def test_conectar_otra_cuenta_recarga_sus_datos(self):
        app = self.app
        app.cuenta_activa = "ana"
        app.cuentas = ["ana", "bea"]
        app.publicadas = {app._clave_ruta("C:/x/ana.jpg"): "COD"}
        carpeta = pi.CUENTAS_DIR / "bea"
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "publicadas.txt").write_text(
            "2026-12-23 10:00:00\tCOD2\tC:/x/bea.jpg\n", encoding="utf-8"
        )
        foto = self.poner_foto("ana_foto.jpg")
        self.usar_fotos(foto)
        app._materializar_cuenta("bea")
        app._atender("conectado", "bea")
        self.assertEqual(app.cuenta_activa, "bea")
        self.assertEqual(app.cuenta, "bea")
        self.assertIs(app.cliente, self.cliente)
        self.assertEqual(app.fotos, [])
        self.assertEqual(
            str(app.etiqueta_conectada.cget("text")), "Connected as @bea"
        )
        self.assertIn(app._clave_ruta("C:/x/bea.jpg"), app.publicadas)
        self.assertNotIn(app._clave_ruta("C:/x/ana.jpg"), app.publicadas)

    def test_look_classic_apaga_el_polaroid_viejo(self):
        app = self.app
        app.var_polaroid.set(True)
        app.var_marco_tipo.set("Classic")
        self.assertEqual(app._parametros_borde()["marco_tipo"], "Polaroid")
        app._elegir_marco_tipo()
        self.assertFalse(app.var_polaroid.get())
        self.assertEqual(app._parametros_borde()["marco_tipo"], "Classic")
        app.var_marco_tipo.set("Polaroid")
        app._elegir_marco_tipo()
        self.assertTrue(app.var_polaroid.get())
        self.assertEqual(app._parametros_borde()["marco_tipo"], "Polaroid")

    def test_collage_y_cuadricula_del_feed(self):
        app = self.app
        a = self.poner_foto("col_a.jpg")
        b = self.crear_foto("col_b.jpg")
        c = self.crear_foto("col_c.jpg")
        self.usar_fotos(a, b, c)
        app.abrir_collage()
        ventana = app._ventana_collage
        self.assertIsNotNone(ventana)
        self.assertEqual(str(ventana.title()), "Collage")
        self.assertEqual(app.lista_collage.size(), 3)
        boton = self.buscar(ventana, ttk.Button, "Make collage")
        self.assertIsNotNone(boton)
        boton.invoke()
        self.assertIsNone(app._ventana_collage)
        self.assertEqual(len(app.fotos), 4)
        nueva = Path(app.fotos[-1])
        self.assertEqual(nueva.parent, pi.COLLAGES_DIR)
        self.assertTrue(nueva.exists())
        with Image.open(nueva) as imagen:
            self.assertEqual(imagen.size, (1080, 1080))
        self._cancelar_timers()
        app.abrir_cuadricula()
        self.assertIsNotNone(app._ventana_cuadricula)
        self.assertEqual(str(app._ventana_cuadricula.title()), "Feed grid")
        self.assertEqual(len(app._ventana_cuadricula.fotos_ref), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
