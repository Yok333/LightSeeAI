# -*- coding: utf-8 -*-
"""Publish photos to Instagram.

Small window to pick photos from your computer and post them
to the feed, as a carousel, or to a story.
"""

import colorsys
import copy
import ctypes
import hashlib
import io
import json
import math
import os
import platform
import queue
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import threading
import traceback
import urllib.parse
import webbrowser
import zipfile
from collections import deque
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

try:  # Arrastrar y soltar fotos desde el Explorador de Windows
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:  # noqa: BLE001 - si falta el paquete, la app funciona igual
    DND_FILES = None
    TkinterDnD = None

from PIL import (
    ExifTags, Image, ImageChops, ImageCms, ImageColor, ImageDraw,
    ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageTk,
    UnidentifiedImageError,
)

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_DISPONIBLE = True
except Exception:  # noqa: BLE001 - sin la libreria, el HEIC se rechaza como antes
    HEIF_DISPONIBLE = False

import requests

from motor_edicion import (
    _auto_luz, _banda_prisma, _canales, _capas_polvo, _color_hex,
    _curva_tono, _encuadrar, _filtro_guiado, _hex_color, _lineal_a_srgb,
    _lut_punto_color, _lut_vibrance, _mascara_fuga, _mascara_piel,
    _mascara_vineta, _medias_caja, _mover_banda_hsv, _numero_ajuste,
    _oklch_a_rgb, _oklch_a_srgb, _OKLCH_LUT, _OKLCH_MIN_CROMA, _rgb_a_oklch,
    _rgb_hex, _srgb_a_lineal, _srgb_a_oklch, _tabla_corte, _tabla_curva,
    _tono_local, abrir_para_vista, AJUSTES_DEFECTO, aplicar_ajustes,
    aplicar_efectos, aplicar_gradacion, aplicar_mezclador,
    aplicar_punto_color, BN_DEFECTO, COLORES_BORDE, COLORES_EFECTO,
    COLORES_MEZCLA, componer_preset, datos_histograma, DUO_CLARO_DEFECTO,
    DUO_NEGRO_DEFECTO, EFECTOS_DEFECTO, FILTROS, FONDOS_FOTO,
    FUENTES_DISPONIBLES, FUENTES_FIRMA, FUGA_COLOR_DEFECTO,
    GRADACION_COLORES, GRUPOS_PRESET, HISTOGRAMA_AVISO, HISTOGRAMA_LUCES,
    HISTOGRAMA_SOMBRAS, HISTORIAL_MAX, MEZCLA_CAMPOS, normalizar_edicion,
    parametros_sin_color, parametros_sin_edicion, POP_COLOR_DEFECTO,
    POSICION_TEXTO, POSICIONES, POSICIONES_VIEJAS, preset_valido, PRESETS,
    PRESETS_GRUPOS, RELACIONES, TAMANOS_FIRMA, texto_histograma,
    TITULOS_COLOR_EFECTO, TITULOS_GRADACION, TONO_GUIADO_LADO,
    TONO_LUCES_DEFECTO, TONO_SOMBRAS_DEFECTO, VISTA_ORIGEN, ZONAS_GRADACION,
)

from extras import (
    anotar_post, asignar_calendario, borrar_voz, crear_collage,
    estado_posts_por_dia, fotos_calendario, guardar_calendario,
    guardar_cuentas, guardar_voz, leer_calendario, leer_cuentas, leer_posts,
    leer_voz, mover_pin_calendario, nombre_carpeta_cuenta, quitar_calendario,
    resumen_posts,
)
from reels import (
    ALTO_REEL, ANCHO_REEL, BANDERA, EXTENSIONES_VIDEO, SEGUNDOS_FOTO_REEL,
    datos_video, disponible, es_video, ffmpeg as hallar_ffmpeg, ffplay,
    fotograma, instalar_ffmpeg, pistas_musica, preparar_reel_fotos,
    preparar_video, ruta_musica, tira_fotogramas,
)

try:  # Icono en la bandeja del sistema, junto al reloj
    import pystray
except Exception:  # noqa: BLE001 - sin la libreria, la app funciona igual
    pystray = None

try:  # Arranque con Windows, en el registro del usuario
    import winreg
except ImportError:  # prueba fuera de Windows
    winreg = None

from instagrapi import Client
from instagrapi import exceptions as errores_ig
from instagrapi.exceptions import (
    BadPassword,
    ChallengeRequired,
    LoginRequired,
    PleaseWaitFewMinutes,
    RateLimitError,
    TwoFactorRequired,
)


def carpeta_base():
    """Carpeta de la app.

    Si está empaquetada como .exe, la carpeta del programa; si no, la
    carpeta de este archivo.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = carpeta_base()
DATA_DIR = BASE_DIR / "datos"
BACKUPS_DIR = BASE_DIR / "copias"
COPIA_MAX = 3                 # copias automaticas que se conservan
COPIA_SEMANAL_DIAS = 7        # dias entre copias semanales
COPIA_REVISION_MS = 6 * 60 * 60 * 1000  # mira la copia semanal cada 6 h
# Archivos que no van en las copias automaticas: el modelo se descarga otra
# vez, los registros no hacen falta y la clave no debe salir de datos.
COPIA_EXCLUIR = (
    "ia/local_ai", "ia/logs", "actividad.txt", "actividad.old.txt",
    "clave.bin",
)
RUN_CLAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NOMBRE = "LightSeeAI"
LEMA = "SHOOT · SIGN · SHARE"
APP_ANTERIOR = "SnaplyAI"
RUN_NOMBRE = APP_NOMBRE
RUN_NOMBRE_ANTERIOR = APP_ANTERIOR
CLAVE_ANTERIOR = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SnaplyAI"
MARCADOR_ORIGEN = "origen_anterior.txt"
ARCHIVOS_APP_ANTERIOR = {
    "SnaplyAI.exe", "Uninstall SnaplyAI.exe", "SnaplyAI Setup.exe",
    "SnaplyAI-Setup.exe", "icono.ico", "logo.png", "README.txt",
}
# Ajustes e historial de los textos con IA, en la carpeta de datos de la app.
os.environ.setdefault("LIGHTSEEAI_DIR", str(DATA_DIR / "ia"))
SESSION_FILE = DATA_DIR / "sesion.json"
DEVICE_FILE = DATA_DIR / "dispositivo.json"
USER_FILE = DATA_DIR / "usuario.txt"
PASSWORD_FILE = DATA_DIR / "clave.bin"
AJUSTES_FILE = DATA_DIR / "ajustes.json"
POSTED_FILE = DATA_DIR / "publicadas.txt"
POSTS_FILE = DATA_DIR / "posts.txt"
HUELLAS_FILE = DATA_DIR / "huellas.txt"
BORRADOR_FILE = DATA_DIR / "borrador.json"
ESTILOS_FILE = DATA_DIR / "estilos.json"
TEXTOS_FILE = DATA_DIR / "textos.json"
ACTIVIDAD_FILE = DATA_DIR / "actividad.txt"
ERROR_LOG_FILE = DATA_DIR / "error.log"
ERROR_LOG_MAX = 200_000      # bytes antes de pasar el registro a error.old.log
INFORME_LINEAS = 30          # ultimas lineas de error.log en el informe
INFORME_MAX = 2500           # caracteres de error.log en el informe
ENTRADA_FILE = DATA_DIR / "entrada.txt"
CUENTAS_FILE = DATA_DIR / "cuentas.json"
CUENTAS_DIR = DATA_DIR / "cuentas"
CALENDARIO_FILE = DATA_DIR / "calendario.json"
HISTORIAL_POSTS_FILE = DATA_DIR / "historial_posts.jsonl"
VOZ_FILE = DATA_DIR / "voz.txt"
COLLAGES_DIR = DATA_DIR / "collages"
TAREAS_AUTO_FILE = DATA_DIR / "tareas_auto.json"
# Archivos que son de cada cuenta: al cambiar de cuenta se guardan y se
# cambian juntos. Los ajustes, los estilos y las copias son de la app.
ARCHIVOS_CUENTA = (
    "SESSION_FILE", "DEVICE_FILE", "USER_FILE", "PASSWORD_FILE",
    "POSTED_FILE", "POSTS_FILE", "HUELLAS_FILE", "BORRADOR_FILE",
    "TEXTOS_FILE", "CALENDARIO_FILE", "HISTORIAL_POSTS_FILE", "VOZ_FILE",
)


def _fijar_rutas_datos(datos, copias):
    """Apunta la app a la carpeta de datos y copias indicadas."""
    global DATA_DIR, BACKUPS_DIR, SESSION_FILE, DEVICE_FILE, USER_FILE
    global PASSWORD_FILE
    global AJUSTES_FILE, POSTED_FILE, POSTS_FILE, HUELLAS_FILE, BORRADOR_FILE
    global ESTILOS_FILE, TEXTOS_FILE, ACTIVIDAD_FILE, ERROR_LOG_FILE, ENTRADA_FILE
    global CUENTAS_FILE, CUENTAS_DIR, CALENDARIO_FILE, HISTORIAL_POSTS_FILE
    global VOZ_FILE, COLLAGES_DIR, TAREAS_AUTO_FILE
    DATA_DIR = Path(datos)
    BACKUPS_DIR = Path(copias)
    SESSION_FILE = DATA_DIR / "sesion.json"
    DEVICE_FILE = DATA_DIR / "dispositivo.json"
    USER_FILE = DATA_DIR / "usuario.txt"
    PASSWORD_FILE = DATA_DIR / "clave.bin"
    AJUSTES_FILE = DATA_DIR / "ajustes.json"
    POSTED_FILE = DATA_DIR / "publicadas.txt"
    POSTS_FILE = DATA_DIR / "posts.txt"
    HUELLAS_FILE = DATA_DIR / "huellas.txt"
    BORRADOR_FILE = DATA_DIR / "borrador.json"
    ESTILOS_FILE = DATA_DIR / "estilos.json"
    TEXTOS_FILE = DATA_DIR / "textos.json"
    ACTIVIDAD_FILE = DATA_DIR / "actividad.txt"
    ERROR_LOG_FILE = DATA_DIR / "error.log"
    ENTRADA_FILE = DATA_DIR / "entrada.txt"
    CUENTAS_FILE = DATA_DIR / "cuentas.json"
    CUENTAS_DIR = DATA_DIR / "cuentas"
    CALENDARIO_FILE = DATA_DIR / "calendario.json"
    HISTORIAL_POSTS_FILE = DATA_DIR / "historial_posts.jsonl"
    VOZ_FILE = DATA_DIR / "voz.txt"
    COLLAGES_DIR = DATA_DIR / "collages"
    TAREAS_AUTO_FILE = DATA_DIR / "tareas_auto.json"
    os.environ["LIGHTSEEAI_DIR"] = str(DATA_DIR / "ia")
MAX_POSTS_DIA = 20       # posts al día antes de esperar a mañana
DIAS_AUTO = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DESTINOS_AUTO = ("Feed post", "Story")
DESTINO_AUTO_CLAVE = {"Feed post": "feed", "Story": "historia"}
COLA_AUTO_VISIBLE = 4    # envíos del auto post que se ven en la cola
UNIDADES_PAUSA = ("minute(s)", "day(s)")

class _Blob(ctypes.Structure):
    """DATA_BLOB de Windows para cifrar datos con CryptProtectData."""

    _fields_ = [
        ("cbData", ctypes.c_uint32),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _blob(datos):
    """Prepara el buffer y su DATA_BLOB."""
    if not datos:
        return None, _Blob(0, None)
    bufer = ctypes.create_string_buffer(bytes(datos), len(datos))
    return bufer, _Blob(len(datos), ctypes.cast(bufer, ctypes.POINTER(ctypes.c_ubyte)))


def cifrar_clave(texto):
    """Cifra el texto para este usuario de Windows. Devuelve bytes o b"".

    Usa DPAPI: solo la misma cuenta de Windows puede leerlo, y el archivo
    no sirve en otro equipo ni con otra cuenta.
    """
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
    except AttributeError:  # no es Windows
        return b""
    bufer, entrada = _blob(texto.encode("utf-8"))
    salida = _Blob()
    try:
        correcto = crypt32.CryptProtectData(
            ctypes.byref(entrada), "LightSeeAI", None, None, None, 0x1,
            ctypes.byref(salida),
        )
    except (AttributeError, OSError):
        return b""
    del bufer
    if not correcto:
        return b""
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        kernel32.LocalFree(salida.pbData)


def descifrar_clave(datos):
    """Deshace lo que hizo cifrar_clave. Devuelve texto o ""."""
    if not datos:
        return ""
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
    except AttributeError:  # no es Windows
        return ""
    bufer, entrada = _blob(datos)
    salida = _Blob()
    try:
        correcto = crypt32.CryptUnprotectData(
            ctypes.byref(entrada), None, None, None, None, 0x1,
            ctypes.byref(salida),
        )
    except (AttributeError, OSError):
        return ""
    del bufer
    if not correcto:
        return ""
    try:
        return ctypes.string_at(salida.pbData, salida.cbData).decode("utf-8", "replace")
    finally:
        kernel32.LocalFree(salida.pbData)


NO_SOPORTADAS = (".heic", ".heif")
SUFIJOS_FOTO = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
SUFIJOS = SUFIJOS_FOTO + NO_SOPORTADAS + EXTENSIONES_VIDEO
EXTENSIONES = tuple(
    "*" + sufijo for sufijo in SUFIJOS
    if sufijo not in NO_SOPORTADAS or HEIF_DISPONIBLE
)
MAX_TEXTO = 2200
MAX_HASHTAGS = 30        # los que acepta Instagram en un pie de foto
MAX_CARRUSEL = 10        # fotos como máximo en un carrusel

# Motor de textos de CaptionAI, ya dentro de LightSeeAI.
MOTORES_CAPTION = {"Auto": "auto", "Local AI": "local", "Demo": "demo", "API": "api"}
IDIOMAS_CAPTION = {"English": "en", "Spanish": "es", "Swedish": "sv"}
TONOS_CAPTION = {
    "Artistic": "artistic",
    "Professional": "professional",
    "Emotional": "emotional",
    "Documentary": "documentary",
    "Funny": "funny",
}


def motor_caption():
    """Abre el motor de textos de LightSeeAI. Devuelve None si no esta."""
    try:
        from captionai import service as servicio
        from captionai.ai.api_check import check_api
        from captionai.config import (
            DEFAULT_API_BASE, DEFAULT_API_MODEL, load_settings, save_settings,
        )
        from captionai.local_ai import MODEL_NAME, local_ai
        from captionai.storage import HistoryStore
    except Exception:  # noqa: BLE001 - sin el motor la app funciona igual
        return None
    return {
        "servicio": servicio,
        "check_api": check_api,
        "base": DEFAULT_API_BASE,
        "modelo": DEFAULT_API_MODEL,
        "cargar": load_settings,
        "guardar": save_settings,
        "local_ai": local_ai,
        "modelo_local": MODEL_NAME,
        "HistoryStore": HistoryStore,
    }

# Hashtags de fotografía que pone la app. Van en inglés: son las que más
# gente busca en todo el mundo, y promueven la foto y al fotógrafo.
HASHTAGS_FOTOGRAFIA = (
    "#photography", "#photographer", "#photooftheday",
    "#photographylovers", "#photographyeveryday", "#ig_photography",
    "#instaphoto", "#picoftheday", "#visualsoflife", "#moodygrams",
    "#agameoftones", "#artofvisuals", "#visualambassadors", "#theimaged",
    "#framedinsquares", "#lensculture", "#photoartist", "#myphotography",
    "#photographerslife", "#travelphotography", "#portraitphotography",
    "#streetphotography", "#naturephotography",
    "#blackandwhitephotography", "#goldenhour", "#creativephotography",
    "#photographylife", "#shotdaily",
)


def limpiar_etiqueta(texto):
    """Devuelve el texto como un hashtag válido, o "" si no sirve."""
    limpio = re.sub(r"[^\w]", "", str(texto or "").strip().lstrip("#"))
    if len(limpio) < 2:
        return ""
    return "#" + limpio[:60]


def limpiar_lista(texto, maximo=MAX_HASHTAGS):
    """Devuelve los hashtags válidos de un texto, sin repetir, en orden."""
    vistos = set()
    salida = []
    for linea in str(texto or "").splitlines():
        for trozo in linea.split():
            etiqueta = limpiar_etiqueta(trozo)
            if len(etiqueta) < 3 or etiqueta.lower() in vistos:
                continue
            vistos.add(etiqueta.lower())
            salida.append(etiqueta)
            if len(salida) >= maximo:
                return salida
    return salida
LADO_MIN = 0.8      # 4:5, lo más alto que acepta el feed
LADO_MAX = 1.91     # 1.91:1, lo más ancho que acepta el feed

ESPERAS_RED = (20, 60, 120)      # segundos de espera si falla la red
ESPERAS_BLOQUEO = (300, 900)     # 5 y 15 minutos si Instagram pide esperar
AUTO_ESPERA_FALLO = 5            # minutos antes de reintentar el auto post
ESPERA_VERIFICACION = 120        # segundos de espera tras un error de verificacion

# Colores del tema: azul marino, cian y plata, como el logo
FONDO = "#05070f"
TARJETA = "#0a1424"
TARJETA_ALT = "#0f1e33"
BORDE = "#1d3d59"
TEXTO = "#eef7fb"
TEXTO_SUAVE = "#a6c1da"
ACENTO = "#1db9dd"
ACENTO_TEXTO = "#04111c"
PREFIJO_FALLO = "(failed) "
COLOR_FALLO = "#ff8a80"
FONDO_FALLO = "#2a1420"
AUMID = "LightSeeAI.Desktop"

VERSION = "2.9"
# Enlaces del proyecto en GitHub.
URL_WEB = "https://github.com/Yok333/LightSeeAI"
URL_RELEASES = URL_WEB + "/releases"
URL_ULTIMA_VERSION = "https://api.github.com/repos/Yok333/LightSeeAI/releases/latest"
URL_ISSUES = URL_WEB + "/issues/new"
ICONO = "icono.ico"
LOGO = "logo.png"
ACENTO_CLARO = "#5cd8f0"
CIAN = "#22d3ee"
AZUL = "#1674b8"
PLATA = "#c7dcee"
EXITO = "#3ddc97"
ERROR = "#ff5d6c"
AVISO = "#ffc857"
FUENTE = "Segoe UI"

VISTA_ANCHO = 420      # ancho de la caja de vista previa
VISTA_ALTO = 420       # alto cuando no hay foto
VISTA_ALTO_MAX = 460   # alto máximo con foto
VISTA_ALTO_MIN = 170   # alto mínimo con foto, en ventanas bajas
VISTA_CONTROLES_MIN = 190  # alto que se reserva para los controles
VISTA_PROCESO = 560    # lado mayor que se procesa para la caja de la vista previa

# Pasos de la columna izquierda: una seccion visible a la vez.
# Pasos de la columna izquierda: una seccion visible a la vez. La seccion
# 3 (POST TEXT) va dentro del paso 2, debajo de la lista de fotos.
PAGINAS = (
    ("cuenta", "1 Account"),
    ("fotos", "2 Photos"),
    ("borde", "4 Border"),
    ("publicar", "5 Publish"),
)
AYUDAS_SECCION = {
    "cuenta": "Sign in to Instagram. The session stays saved on this "
              "computer. LightSeeAI signs in as an Android phone (a "
              "Pixel 8 Pro). An email from Instagram about that new "
              "session, or a code, is the app. When the app opens, it uses "
              "the saved session; it never signs in with your password by "
              "itself. After a verification error, wait 2 minutes before "
              "pressing Connect again.",
    "fotos": "Add the photos for this post. Drag files here or choose a "
             "folder. Each photo shows if it has its own text or if it was "
             "posted before.",
    "texto": "Write the caption for the post. You can save your texts and "
             "write one with AI.",
    "borde": "Make the photo square with a border and add your signature "
             "on every photo.",
    "publicar": "Choose how to post and the pause between posts. Press "
                "Publish when the photo is ready.",
    "actividad": "What the app is doing and any error from the last action.",
    "vista": "This is how the photo will look. Double-click for a big view.",
    "edicion": "Turn, filter and zoom the photo. Undo goes back one step.",
}


def activar_dpi():
    """Pide a Windows la escala real, para que la ventana no salga borrosa."""
    if sys.platform != "win32":
        return False
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return True
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        return True
    except (AttributeError, OSError):
        return False


def escala_desde_dpi(dpi):
    """Cuanto agrandar la interfaz: 96 ppp es 1.0 y 144 ppp es 1.5."""
    try:
        dpi = float(dpi)
    except (TypeError, ValueError):
        return 1.0
    if dpi <= 0:
        return 1.0
    return max(1.0, dpi / 96.0)


def escala_dpi(raiz):
    """Escala de la pantalla segun Tk: 1.0 en 100 % y 1.5 en 150 %."""
    try:
        return escala_desde_dpi(raiz.winfo_fpixels("1i"))
    except (AttributeError, tk.TclError):
        return 1.0


def tamano_con_escala(ancho, alto, escala, pantalla_ancho, pantalla_alto):
    """Tamano de ventana en pixeles reales, sin pasarse de la pantalla."""
    ancho = round(ancho * escala)
    alto = round(alto * escala)
    if pantalla_ancho and pantalla_ancho > 0:
        ancho = min(ancho, pantalla_ancho)
    if pantalla_alto and pantalla_alto > 0:
        alto = min(alto, max(480, pantalla_alto - round(80 * escala)))
    return ancho, alto


def mezclar(color1, color2, t):
    """Mezcla dos colores hex. t va de 0 (color1) a 1 (color2)."""
    t = min(max(t, 0.0), 1.0)

    def canales(color):
        return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)

    r1, g1, b1 = canales(color1)
    r2, g2, b2 = canales(color2)
    return "#%02x%02x%02x" % (
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t),
    )


def color_degradado(t):
    """Color de la línea de luz: azul, cian y plata, como el logo."""
    t = min(max(t, 0.0), 1.0)
    if t < 0.5:
        return mezclar(AZUL, CIAN, t * 2)
    return mezclar(CIAN, PLATA, (t - 0.5) * 2)


MARCOS_FOTO = ("Classic", "Polaroid", "Film", "Magazine", "Postcard", "Gallery")


def marco_efectivo(marco_tipo="Classic", polaroid=False):
    """Marco en uso: el estilo nuevo, o Polaroid/Classic de archivos viejos."""
    tipo = str(marco_tipo or "Classic").strip()
    if tipo not in MARCOS_FOTO:
        tipo = "Classic"
    if tipo == "Classic" and polaroid:
        return "Polaroid"
    return tipo


def normalizar_marco(datos):
    """Marco, color de borde, fondo y firma de un estilo, con valores seguros."""
    datos = datos if isinstance(datos, dict) else {}
    tipo = str(datos.get("marco_tipo") or "").strip()
    if tipo not in MARCOS_FOTO:
        tipo = "Polaroid" if bool(datos.get("polaroid", False)) else "Classic"
    color = str(datos.get("borde_color") or "#ffffff").strip().lower()
    try:
        ImageColor.getrgb(color)
    except (ValueError, AttributeError, TypeError):
        color = "#ffffff"
    fondo = str(datos.get("fondo") or FONDOS_FOTO[0])
    if fondo not in FONDOS_FOTO:
        fondo = FONDOS_FOTO[0]
    posicion = str(datos.get("posicion") or "Bottom right")
    posicion = POSICIONES_VIEJAS.get(posicion, posicion)
    if posicion not in POSICIONES:
        posicion = "Bottom right"
    tamano = str(datos.get("firma_tamano") or "Normal")
    if tamano not in TAMANOS_FIRMA:
        tamano = "Normal"
    letra = str(datos.get("firma_letra") or "Segoe UI")
    if letra not in FUENTES_DISPONIBLES:
        letra = "Segoe UI"
    try:
        opacidad = float(datos.get("firma_opacidad", 0.85))
    except (TypeError, ValueError):
        opacidad = 0.85
    opacidad = round(min(max(opacidad, 0.2), 1.0), 2)
    return {
        "borde_blanco": bool(datos.get("borde_blanco", True)),
        "borde_color": color,
        "borde_grosor": _numero_ajuste(datos.get("borde_grosor", 0), 0, 100),
        "polaroid": tipo == "Polaroid",
        "marco_tipo": tipo,
        "fondo": fondo,
        "firma_activa": bool(datos.get("firma_activa", False)),
        "firma": str(datos.get("firma") or "").strip(),
        "posicion": posicion,
        "firma_tamano": tamano,
        "firma_letra": letra,
        "firma_opacidad": opacidad,
        "firma_logo_activo": bool(datos.get("firma_logo_activo", False)),
        "firma_logo": str(datos.get("firma_logo") or ""),
    }


def normalizar_estilo(estilo):
    """Un estilo guardado: la edición de la foto, su marco y su firma.

    Los estilos de versiones anteriores son solo la edición, sin las
    claves «edicion» y «marco». Se aceptan igual: solo cambian la edición
    y dejan el marco y la firma como están.
    """
    estilo = estilo if isinstance(estilo, dict) else {}
    if "edicion" in estilo or "marco" in estilo:
        marco = estilo.get("marco")
        return {
            "edicion": normalizar_edicion(estilo.get("edicion")),
            "marco": (
                normalizar_marco(marco) if isinstance(marco, dict) else None
            ),
        }
    return {"edicion": normalizar_edicion(estilo), "marco": None}


def _enderezar(imagen, grados=0):
    """Rota la foto unos grados y recorta al tamaño original, sin esquinas negras."""
    grados = _numero_ajuste(grados, -15, 15)
    if not grados:
        return imagen
    ancho, alto = imagen.size
    rotada = imagen.rotate(
        -grados, resample=Image.Resampling.BICUBIC, expand=True
    )
    rad = abs(grados) * 0.017453292519943295
    coseno, seno = math.cos(rad), math.sin(rad)
    escala = 1.04 * max(
        coseno + (alto / ancho) * seno, coseno + (ancho / alto) * seno
    )
    if escala > 1.0001:
        rotada = rotada.resize(
            (
                max(ancho, int(round(rotada.width * escala))),
                max(alto, int(round(rotada.height * escala))),
            ),
            Image.Resampling.BICUBIC,
        )
    izq = max(0, (rotada.width - ancho) // 2)
    arriba = max(0, (rotada.height - alto) // 2)
    return rotada.crop((izq, arriba, izq + ancho, arriba + alto))


def _perspectiva(imagen, valor=0):
    """Corrige la perspectiva: ensancha la parte de arriba o la de abajo.

    Un valor positivo junta las líneas hacia arriba (como un edificio
    tomado desde abajo); uno negativo hace lo contrario.
    """
    valor = _numero_ajuste(valor, -100, 100)
    if not valor:
        return imagen
    ancho, alto = imagen.size
    if ancho < 2 or alto < 2:
        return imagen
    d = abs(valor) / 100.0 * 0.16 * ancho
    if valor > 0:
        quad = (d, 0, 0, alto, ancho, alto, ancho - d, 0)
    else:
        quad = (0, 0, d, alto, ancho - d, alto, ancho, 0)
    return imagen.transform(
        (ancho, alto), Image.Transform.QUAD, quad,
        resample=Image.Resampling.BICUBIC,
    )


def _suavizar_piel(imagen, fuerza=0):
    """Suaviza los tonos de piel y respeta los bordes (retoque local)."""
    fuerza = _numero_ajuste(fuerza, 0, 100)
    if fuerza <= 0:
        return imagen
    suave = imagen.filter(ImageFilter.GaussianBlur(1.0 + fuerza / 18.0))
    mascara = _mascara_piel(imagen)
    if fuerza < 100:
        mascara = mascara.point(lambda v, f=fuerza: int(v * f / 100.0))
    detalle = ImageChops.difference(imagen, suave).convert("L")
    detalle = detalle.point(lambda v: max(0, 255 - v * 3))
    mascara = ImageChops.multiply(mascara, detalle)
    return Image.composite(suave, imagen, mascara)


def _bokeh(imagen, fuerza=0):
    """Desenfoca el fondo alrededor del centro y deja nítido el centro.

    Es un retoque local, sin internet: hace un desenfoque suave fuera de un
    óvalo en el centro de la foto, como el bokeh de un lente de retrato.
    Queda mejor cuando el sujeto está en el centro.
    """
    fuerza = _numero_ajuste(fuerza, 0, 100)
    if fuerza <= 0:
        return imagen
    ancho, alto = imagen.size
    lado = min(ancho, alto)
    radio = (1.0 + fuerza / 10.0) * max(1.0, lado / 700.0)
    fondo = imagen.filter(ImageFilter.GaussianBlur(radio))
    mascara = Image.new("L", (ancho, alto), 255)
    dibujo = ImageDraw.Draw(mascara)
    dibujo.ellipse(
        (ancho * 0.20, alto * 0.12, ancho * 0.80, alto * 0.88), fill=0
    )
    mascara = mascara.filter(
        ImageFilter.GaussianBlur(max(4.0, lado * 0.09))
    )
    return Image.composite(fondo, imagen, mascara)


def _gris_mezcla(imagen, rojo=0, azul=0):
    """Blanco y negro con mezclador: el rojo y el azul pesan mas o menos."""
    w_rojo = max(0.0, 0.2126 + rojo / 100.0 * 0.35)
    w_azul = max(0.0, 0.0722 + azul / 100.0 * 0.35)
    w_verde = max(0.0, 1.0 - w_rojo - w_azul)
    total = (w_rojo + w_verde + w_azul) or 1.0
    w_rojo, w_verde, w_azul = w_rojo / total, w_verde / total, w_azul / total
    canal_r, canal_g, canal_b = imagen.split()
    canal_r = canal_r.point(lambda v, w=w_rojo: min(255, int(round(v * w))))
    canal_g = canal_g.point(lambda v, w=w_verde: min(255, int(round(v * w))))
    canal_b = canal_b.point(lambda v, w=w_azul: min(255, int(round(v * w))))
    gris = ImageChops.add(ImageChops.add(canal_r, canal_g), canal_b)
    return Image.merge("RGB", (gris, gris, gris))


def _balance_desde_color(r, g, b):
    """Temperatura y tinte que vuelven gris neutro el color elegido."""
    # La temperatura iguala el rojo y el azul: suma al rojo lo que quita al
    # azul, o al contrario, hasta que los dos canales tienen el mismo valor.
    delta = (b - r) / 2.0
    temperatura = _numero_ajuste(delta / 0.35, -100, 100)
    paso = int(round(temperatura * 0.35))
    r2 = min(255, max(0, r + paso))
    b2 = min(255, max(0, b - paso))
    # El tinte suma a rojo y azul y quita 0.8 al verde, hasta igualarlos.
    delta = (g - (r2 + b2) / 2.0) / 1.8
    tinte = _numero_ajuste(delta / 0.3, -100, 100)
    return temperatura, tinte


def aplicar_filtro(imagen, filtro="None", bn_rojo=0, bn_azul=0, fuerza=1.0):
    """Devuelve la foto con el filtro creativo elegido.

    "None" o un nombre desconocido dejan la foto como está. El filtro se
    aplica antes del borde blanco y de la firma, para que los dos queden
    como siempre. bn_rojo y bn_azul son el mezclador de blanco y negro.
    fuerza mezcla el filtro con la foto original (1 = filtro completo).
    """
    try:
        fuerza = min(max(float(fuerza), 0.0), 1.0)
    except (TypeError, ValueError):
        fuerza = 1.0
    if filtro not in FILTROS or filtro == "None" or fuerza <= 0.0:
        return imagen
    bn_rojo = _numero_ajuste(bn_rojo, -100, 100)
    bn_azul = _numero_ajuste(bn_azul, -100, 100)
    mezcla = bool(bn_rojo or bn_azul)
    if filtro == "B&W":
        if mezcla:
            resultado = _gris_mezcla(imagen, bn_rojo, bn_azul)
        else:
            resultado = ImageOps.grayscale(imagen).convert("RGB")
        resultado = ImageEnhance.Contrast(resultado).enhance(1.08)
    elif filtro == "Noir":
        if mezcla:
            resultado = _gris_mezcla(imagen, bn_rojo, bn_azul)
        else:
            resultado = ImageOps.grayscale(imagen).convert("RGB")
        resultado = ImageEnhance.Brightness(resultado).enhance(0.95)
        resultado = ImageEnhance.Contrast(resultado).enhance(1.5)
    elif filtro == "Sepia":
        gris = ImageOps.grayscale(imagen)
        sepia = ImageOps.colorize(
            gris, black=(42, 28, 16), white=(255, 240, 214)
        ).convert("RGB")
        resultado = ImageEnhance.Contrast(sepia).enhance(1.05)
    elif filtro == "Warm":
        calida = _canales(imagen, 14, 5, -14)
        resultado = ImageEnhance.Color(calida).enhance(1.12)
    elif filtro == "Cool":
        fria = _canales(imagen, -10, 2, 16)
        resultado = ImageEnhance.Color(fria).enhance(1.05)
    elif filtro == "Vivid":
        viva = ImageEnhance.Color(imagen).enhance(1.5)
        viva = ImageEnhance.Contrast(viva).enhance(1.12)
        resultado = ImageEnhance.Sharpness(viva).enhance(1.15)
    elif filtro == "Fade":
        suave = ImageEnhance.Color(imagen).enhance(0.78)
        suave = ImageEnhance.Contrast(suave).enhance(0.82)
        resultado = _canales(suave, 20, 18, 22)
    elif filtro == "Drama":
        fuerte = ImageEnhance.Contrast(imagen).enhance(1.35)
        fuerte = ImageEnhance.Color(fuerte).enhance(0.9)
        resultado = ImageEnhance.Sharpness(fuerte).enhance(1.25)
    else:
        return imagen
    if fuerza < 0.999:
        return Image.blend(imagen, resultado, fuerza)
    return resultado


def _rgb_de(color, reserva=(255, 255, 255)):
    """Color of a name or hex as an (r, g, b) tuple."""
    try:
        return ImageColor.getrgb(str(color))[:3]
    except (ValueError, AttributeError, TypeError):
        return reserva


def _color_contraste(rgb):
    """Dark or light colour that reads well over the frame colour."""
    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    return (26, 26, 30) if lum > 140 else (240, 240, 240)


def _decorar_marco(lienzo, caja, tipo, rgb, margen, lado):
    """Lines and marks of the frame styles, around the photo box."""
    x1, y1, x2, y2 = caja
    dibujo = ImageDraw.Draw(lienzo)
    ancho = max(1, lado // 480)
    contraste = _color_contraste(rgb)
    if tipo == "Gallery":
        paso = max(3, margen // 3)
        dibujo.rectangle(
            (x1 - paso, y1 - paso, x2 + paso, y2 + paso),
            outline=contraste, width=ancho,
        )
    elif tipo == "Postcard":
        paso = max(3, margen // 4)
        dibujo.rounded_rectangle(
            (x1 - paso, y1 - paso, x2 + paso, y2 + paso),
            radius=max(4, lado // 90), outline=contraste, width=ancho,
        )
        if margen >= 8:
            cx = (x1 + x2) // 2
            borde = max(2, margen // 4)
            dibujo.line(
                (cx, y2 + paso + borde, cx, y2 + margen - borde),
                fill=contraste, width=ancho,
            )
    elif tipo == "Magazine":
        if margen >= 6:
            y = max(3, y1 // 2)
            dibujo.line((x1, y, x2, y), fill=contraste, width=max(2, ancho + 1))
            alto_barra = max(3, y // 2)
            dibujo.rectangle(
                (x1, y - alto_barra, x1 + (x2 - x1) // 4, y), fill=contraste
            )
            cuadro = max(4, y // 2)
            dibujo.rectangle((x2 - cuadro, y - cuadro, x2, y), fill=contraste)
    elif tipo == "Film":
        if margen >= 6:
            hueco_w = max(4, int(lado * 0.032))
            hueco_h = max(3, int(min(margen * 0.36, lado * 0.022)))
            paso_x = max(8, int(hueco_w * 1.75))
            relleno = (232, 232, 228)
            for base_y in (
                max(2, (y1 - hueco_h) // 2),
                y2 + max(2, (lienzo.height - y2 - hueco_h) // 2),
            ):
                x = x1
                while x + hueco_w <= x2:
                    dibujo.rounded_rectangle(
                        (x, base_y, x + hueco_w, base_y + hueco_h),
                        radius=max(1, hueco_h // 4), fill=relleno,
                    )
                    x += paso_x
            dibujo.rectangle((x1, y1, x2, y2), outline=(70, 70, 74), width=ancho)


def ajustar_imagen(imagen, borde_blanco=True, giro=0, voltear=False,
                   filtro="None", zoom=1.0, centro_x=0.5, centro_y=0.5,
                   ajustes=None, efectos=None, borde_color="#ffffff",
                   borde_grosor=0, polaroid=False, fondo="Border colour",
                   enderezar=0, bokeh=0, suavizar_piel=0,
                   perspectiva=0, relacion="Original",
                   tono_sombras=TONO_SOMBRAS_DEFECTO,
                   tono_luces=TONO_LUCES_DEFECTO,
                   duo_negro=DUO_NEGRO_DEFECTO,
                   duo_claro=DUO_CLARO_DEFECTO,
                   pop_color=POP_COLOR_DEFECTO,
                   fuga_color=FUGA_COLOR_DEFECTO,
                   preset="", intensidad_preset=100, bn_mezcla=None,
                   mezclador=None, gradacion=None, punto_color=None,
                   marco_tipo="Classic"):
    """Ajusta la foto a la medida que acepta el feed.

    Con borde, la foto queda en un marco del color elegido: cuadrado, o tipo
    Polaroid (con más espacio abajo). El marco puede ser Classic, Polaroid,
    Film, Magazine, Postcard o Gallery. Sin borde, recorta el centro a la
    relación del feed. El giro, el espejo, el filtro, los ajustes y los
    efectos van a la foto antes del marco. Después se aplica el encuadre
    (zoom y centro). Máximo 1440 px.
    """
    imagen = ImageOps.exif_transpose(imagen)
    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo_blanco = Image.new("RGB", imagen.size, (255, 255, 255))
        fondo_blanco.paste(imagen, mask=imagen.split()[-1])
        imagen = fondo_blanco
    else:
        imagen = imagen.convert("RGB")

    giro = int(giro or 0) % 360
    girar = getattr(Image, "Transpose", Image)
    if giro == 90:
        imagen = imagen.transpose(girar.ROTATE_270)
    elif giro == 180:
        imagen = imagen.transpose(girar.ROTATE_180)
    elif giro == 270:
        imagen = imagen.transpose(girar.ROTATE_90)
    if voltear:
        imagen = ImageOps.mirror(imagen)
    imagen = _enderezar(imagen, enderezar)
    imagen = _perspectiva(imagen, perspectiva)
    bn = bn_mezcla if isinstance(bn_mezcla, dict) else {}
    filtro, fuerza_filtro, ajustes, efectos, bn_rojo, bn_azul = componer_preset(
        ajustes, efectos, filtro, preset, intensidad_preset,
        bn.get("rojo", 0), bn.get("azul", 0),
    )
    imagen = aplicar_filtro(imagen, filtro, bn_rojo, bn_azul, fuerza_filtro)
    imagen = aplicar_ajustes(
        imagen, ajustes, mezclador=mezclador, gradacion=gradacion,
        punto_color=punto_color,
    )
    imagen = aplicar_efectos(
        imagen, efectos, tono_sombras=tono_sombras, tono_luces=tono_luces,
        duo_negro=duo_negro, duo_claro=duo_claro,
        pop_color=pop_color, fuga_color=fuga_color,
    )
    imagen = _suavizar_piel(imagen, suavizar_piel)
    imagen = _bokeh(imagen, bokeh)

    ancho, alto = imagen.size
    ratio = RELACIONES.get(str(relacion or "Original"))
    if borde_blanco:
        tipo = marco_efectivo(marco_tipo, polaroid)
        lado = max(ancho, alto)
        grosor = _numero_ajuste(borde_grosor, 0, 100)
        margen = int(round(lado * (grosor / 100.0) * 0.18))
        minimo = {
            "Film": 0.075, "Magazine": 0.055, "Postcard": 0.06,
            "Gallery": 0.07,
        }.get(tipo, 0.0)
        margen = max(margen, int(round(lado * minimo)))
        extra = int(round(lado * 0.16)) if tipo == "Polaroid" else 0
        ancho_marco = ancho + 2 * margen
        alto_marco = alto + 2 * margen + extra
        if tipo == "Polaroid":
            lienzo_w, lienzo_h = ancho_marco, alto_marco
        else:
            lienzo_w = lienzo_h = max(ancho_marco, alto_marco)
        if ratio:
            if lienzo_w / float(lienzo_h) > ratio:
                lienzo_h = max(lienzo_h, int(round(lienzo_w / ratio)))
            else:
                lienzo_w = max(lienzo_w, int(round(lienzo_h * ratio)))
        rgb = _rgb_de(borde_color)
        if tipo == "Film":
            rgb = (13, 13, 15)
        elif tipo == "Postcard" and rgb == (255, 255, 255):
            rgb = (244, 239, 230)
        opcion = str(fondo or "Border colour")
        if opcion == "Blurred photo":
            lienzo = ImageOps.fit(
                imagen, (lienzo_w, lienzo_h), Image.Resampling.LANCZOS
            )
            lienzo = lienzo.filter(ImageFilter.GaussianBlur(max(2, lado / 45)))
            lienzo = ImageEnhance.Brightness(lienzo).enhance(0.72)
        elif opcion == "Photo colour":
            color = imagen.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
            lienzo = Image.new("RGB", (lienzo_w, lienzo_h), color)
        else:
            lienzo = Image.new("RGB", (lienzo_w, lienzo_h), rgb)
        x = (lienzo_w - ancho) // 2
        if tipo == "Polaroid":
            y = margen
        else:
            y = (lienzo_h - alto) // 2
        lienzo.paste(imagen, (x, y))
        _decorar_marco(
            lienzo, (x, y, x + ancho, y + alto), tipo, rgb, margen, lado
        )
        imagen = lienzo
    else:
        proporcion = ancho / alto
        objetivo = min(max(proporcion, LADO_MIN), LADO_MAX)
        if ratio:
            objetivo = ratio
        if abs(objetivo - proporcion) > 1e-4:
            if objetivo < proporcion:
                ancho_recorte = max(1, int(round(alto * objetivo)))
                imagen = ImageOps.fit(
                    imagen, (ancho_recorte, alto), Image.Resampling.LANCZOS
                )
            else:
                alto_recorte = max(1, int(round(ancho / objetivo)))
                imagen = ImageOps.fit(
                    imagen, (ancho, alto_recorte), Image.Resampling.LANCZOS
                )

    if imagen.width > 1440:
        nuevo_alto = int(round(imagen.height * 1440 / imagen.width))
        imagen = imagen.resize((1440, max(1, nuevo_alto)), Image.Resampling.LANCZOS)
    return _encuadrar(imagen, zoom, centro_x, centro_y)


def editar_cuadro_video(imagen, parametros=None, **datos):
    """Aplica la edicion del panel (sin marco ni borde) a un cuadro de video.

    Usa el mismo giro, espejo, filtro, luz, color, efectos, preset, recorte
    y encuadre que las fotos. Sirve para la vista previa y para el reel.
    """
    fuente = {}
    if isinstance(parametros, dict):
        fuente.update(parametros)
    fuente.update(datos)
    d = normalizar_edicion(fuente)
    imagen = imagen.convert("RGB")
    giro = int(d["giro"] or 0) % 360
    girar = getattr(Image, "Transpose", Image)
    if giro == 90:
        imagen = imagen.transpose(girar.ROTATE_270)
    elif giro == 180:
        imagen = imagen.transpose(girar.ROTATE_180)
    elif giro == 270:
        imagen = imagen.transpose(girar.ROTATE_90)
    if d["voltear"]:
        imagen = ImageOps.mirror(imagen)
    imagen = _enderezar(imagen, d["enderezar"])
    imagen = _perspectiva(imagen, d["perspectiva"])
    bn = d["bn_mezcla"]
    filtro, fuerza_filtro, ajustes, efectos, bn_rojo, bn_azul = componer_preset(
        d["ajustes"], d["efectos"], d["filtro"], d["preset"],
        d["intensidad_preset"], bn.get("rojo", 0), bn.get("azul", 0),
    )
    imagen = aplicar_filtro(imagen, filtro, bn_rojo, bn_azul, fuerza_filtro)
    imagen = aplicar_ajustes(
        imagen, ajustes, mezclador=d["mezclador"], gradacion=d["gradacion"],
        punto_color=d["punto_color"],
    )
    imagen = aplicar_efectos(
        imagen, efectos, tono_sombras=d["tono_sombras"],
        tono_luces=d["tono_luces"], duo_negro=d["duo_negro"],
        duo_claro=d["duo_claro"], pop_color=d["pop_color"],
        fuga_color=d["fuga_color"],
    )
    imagen = _suavizar_piel(imagen, d["suavizar_piel"])
    imagen = _bokeh(imagen, d["bokeh"])
    ratio = RELACIONES.get(str(d["relacion"] or "Original"))
    if ratio:
        ancho, alto = imagen.size
        if ancho > 0 and alto > 0 and abs(ratio - ancho / float(alto)) > 1e-4:
            if ancho / float(alto) > ratio:
                ancho_recorte = max(2, int(round(alto * ratio)))
                imagen = ImageOps.fit(
                    imagen, (ancho_recorte, alto), Image.Resampling.LANCZOS
                )
            else:
                alto_recorte = max(2, int(round(ancho / ratio)))
                imagen = ImageOps.fit(
                    imagen, (ancho, alto_recorte), Image.Resampling.LANCZOS
                )
    return _encuadrar(imagen, d["zoom"], d["centro_x"], d["centro_y"])


def edicion_video_activa(parametros=None, **datos):
    """True si el panel de edicion cambia el aspecto de un video."""
    fuente = {}
    if isinstance(parametros, dict):
        fuente.update(parametros)
    fuente.update(datos)
    d = normalizar_edicion(fuente)
    if d["giro"] or d["voltear"] or d["zoom"] > 1.0001:
        return True
    if d["enderezar"] or d["perspectiva"] or d["bokeh"] or d["suavizar_piel"]:
        return True
    if d["relacion"] != "Original" or d["filtro"] != "None" or d["preset"]:
        return True
    if any(abs(float(v or 0)) > 1e-6 for v in d["ajustes"].values()):
        return True
    if any(abs(float(v or 0)) > 1e-6 for v in d["efectos"].values()):
        return True
    if any(
        abs(float(v or 0)) > 1e-6
        for zona in d["mezclador"].values()
        for v in zona.values()
    ):
        return True
    if any(
        abs(float(d["gradacion"].get("fuerza_" + zona, 0) or 0)) > 1e-6
        for zona in ("sombras", "medios", "luces")
    ):
        return True
    punto = d["punto_color"]
    if punto.get("color") or any(
        abs(float(punto.get(campo, 0) or 0)) > 1e-6
        for campo in ("tono", "saturacion", "luminancia")
    ):
        return True
    if d["filtro"] == "B&W" and (
        d["bn_mezcla"].get("rojo") or d["bn_mezcla"].get("azul")
    ):
        return True
    return False


def fuente_firma(tamano, letra="Segoe UI"):
    """Devuelve la letra pedida del sistema, o la de reserva si no hay."""
    archivos = FUENTES_DISPONIBLES.get(letra) or FUENTES_DISPONIBLES["Segoe UI"]
    for nombre in archivos:
        try:
            return ImageFont.truetype(nombre, tamano)
        except OSError:
            continue
    for nombre in FUENTES_FIRMA:
        try:
            return ImageFont.truetype(nombre, tamano)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=tamano)
    except TypeError:
        return ImageFont.load_default()


def _dibujar_logo(imagen, ruta, posicion="abajo_derecha", estilo=None):
    """Pega un logo PNG en una esquina, con la opacidad y el tamaño pedidos.

    Devuelve None si el archivo no se puede abrir, para usar el texto.
    """
    try:
        with Image.open(ruta) as abierto:
            logo = abierto.convert("RGBA")
    except (OSError, UnidentifiedImageError, ValueError):
        return None
    if logo.width < 1 or logo.height < 1:
        return None
    estilo = estilo or {}
    try:
        factor = float(estilo.get("tamano", 1.0))
    except (TypeError, ValueError):
        factor = 1.0
    opacidad = min(max(float(estilo.get("opacidad", 1.0)), 0.0), 1.0)
    ancho = max(8, int(round(imagen.width * 0.16 * factor)))
    alto = max(1, int(round(logo.height * ancho / logo.width)))
    logo = logo.resize((ancho, alto), Image.Resampling.LANCZOS)
    if opacidad < 0.999:
        alfa = logo.split()[-1].point(lambda a: int(round(a * opacidad)))
        logo.putalpha(alfa)
    margen = max(6, imagen.width // 32)
    if "derecha" in posicion:
        x = imagen.width - margen - ancho
    else:
        x = margen
    if "arriba" in posicion:
        y = margen
    else:
        y = imagen.height - margen - alto
    base = imagen.convert("RGBA")
    base.alpha_composite(logo, (max(0, x), max(0, y)))
    return base.convert("RGB")


def dibujar_firma(imagen, texto, posicion="abajo_derecha", estilo=None):
    """Escribe la firma (texto o logo) en una esquina de la foto."""
    estilo = estilo or {}
    logo = str(estilo.get("logo") or "").strip()
    if logo:
        con_logo = _dibujar_logo(imagen, logo, posicion, estilo)
        if con_logo is not None:
            return con_logo
    texto = (texto or "").strip()
    if not texto:
        return imagen
    factor = float(estilo.get("tamano", 1.0))
    opacidad = min(max(float(estilo.get("opacidad", 1.0)), 0.0), 1.0)
    letra = estilo.get("letra", "Segoe UI")
    if opacidad <= 0.02:
        return imagen

    tamano = max(8, int(imagen.width / 22 * factor))
    fuente = fuente_firma(tamano, letra)
    marco = max(1, tamano // 14)
    margen = max(6, imagen.width // 32)
    alfa = int(round(255 * opacidad))

    capa = Image.new("RGBA", imagen.size, (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(capa)

    caja = dibujo.textbbox((0, 0), texto, font=fuente, stroke_width=marco)
    ancho = caja[2] - caja[0]
    alto = caja[3] - caja[1]
    if "derecha" in posicion:
        x = imagen.width - margen - ancho - caja[0]
    else:
        x = margen - caja[0]
    if "arriba" in posicion:
        y = margen - caja[1]
    else:
        y = imagen.height - margen - alto - caja[1]

    dibujo.text(
        (x, y), texto, font=fuente, fill=(255, 255, 255, alfa),
        stroke_width=marco, stroke_fill=(0, 0, 0, alfa),
    )
    base = imagen.convert("RGBA")
    return Image.alpha_composite(base, capa).convert("RGB")


def convertir_heic(ruta):
    """Convierte una foto HEIC o HEIF a JPG y devuelve la ruta del JPG.

    El JPG va a la carpeta de datos, con un nombre fijo para cada foto, así al
    añadirla otra vez no se repite. Si no se puede abrir, devuelve None.
    """
    if not HEIF_DISPONIBLE:
        return None
    origen = Path(ruta)
    try:
        with Image.open(origen) as abierta:
            perfil = abierta.info.get("icc_profile")
            imagen = ImageOps.exif_transpose(abierta)
            if imagen.mode in ("RGBA", "LA", "P"):
                imagen = imagen.convert("RGBA")
                fondo = Image.new("RGB", imagen.size, (255, 255, 255))
                fondo.paste(imagen, mask=imagen.split()[-1])
                imagen = fondo
            else:
                imagen = imagen.convert("RGB")
            imagen, perfil = pasar_a_srgb(imagen, perfil)
            huella = hashlib.sha1(
                str(origen.resolve()).lower().encode("utf-8")
            ).hexdigest()[:8]
            carpeta = DATA_DIR / "convertidas"
            carpeta.mkdir(parents=True, exist_ok=True)
            destino = carpeta / f"{origen.stem}-{huella}.jpg"
            if (destino.exists()
                    and destino.stat().st_mtime >= origen.stat().st_mtime):
                return destino
            extras = {}
            if perfil:
                extras["icc_profile"] = perfil
            try:
                datos = abierta.getexif()
                # Los píxeles ya están derechos: la marca de giro sobra.
                datos.pop(0x0112, None)
                if datos:
                    extras["exif"] = datos.tobytes()
            except Exception:  # noqa: BLE001 - sin EXIF el JPG sirve igual
                pass
            imagen.save(destino, "JPEG", quality=92, **extras)
            return destino
    except (OSError, ValueError, UnidentifiedImageError):
        return None


def carpeta_convertidas():
    """Carpeta donde la app guarda los JPG que crea para las fotos HEIC."""
    return DATA_DIR / "convertidas"

_TAGS_EXIF = {nombre: numero for numero, nombre in ExifTags.TAGS.items()}


def _valor_exif(exif, nombre):
    numero = _TAGS_EXIF.get(nombre)
    return exif.get(numero) if numero is not None else None


def _numero_exif(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _nombre_camara(make, model):
    make, model = str(make or "").strip(), str(model or "").strip()
    if not model:
        return make
    if make and model.lower().startswith(make.split()[0].lower()):
        return model
    return f"{make} {model}".strip()


def _obturador_exif(valor):
    segundos = _numero_exif(valor)
    if not segundos or segundos <= 0:
        return ""
    if segundos >= 1:
        return f"{segundos:g}s"
    return f"1/{round(1 / segundos)}s"


_MESES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _fecha_exif(valor):
    """La fecha de la foto como «12 Dec 2026», o ""."""
    texto = str(valor or "").strip()
    if not texto:
        return ""
    for formato in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d"):
        try:
            fecha = datetime.strptime(texto, formato)
        except ValueError:
            continue
        return f"{fecha.day} {_MESES[fecha.month - 1]} {fecha.year}"
    return ""


def _coordenadas_gps(exif):
    """Las coordenadas de la foto como «4.7110, -74.0721», o ""."""
    try:
        gps = exif.get_ifd(0x8825) or {}
    except Exception:  # noqa: BLE001 - sin GPS la línea sigue igual
        return ""

    def grados(valor):
        try:
            entero, minutos, segundos = (float(x) for x in valor)
        except (TypeError, ValueError):
            return None
        return entero + minutos / 60 + segundos / 3600

    latitud = grados(gps.get(2))
    longitud = grados(gps.get(4))
    if latitud is None or longitud is None:
        return ""
    if str(gps.get(1, "N")).upper() == "S":
        latitud = -latitud
    if str(gps.get(3, "E")).upper() == "W":
        longitud = -longitud
    return f"{latitud:.4f}, {longitud:.4f}"


def datos_camara(ruta, gps=False):
    """La cámara, sus ajustes, la fecha y el GPS en una línea, o ""."""
    try:
        with Image.open(ruta) as imagen:
            exif = imagen.getexif()
    except Exception:  # noqa: BLE001 - una foto sin EXIF no rompe el texto
        return ""
    partes = []
    camara = _nombre_camara(
        _valor_exif(exif, "Make"), _valor_exif(exif, "Model")
    )
    if camara:
        partes.append(camara)
    lente = str(_valor_exif(exif, "LensModel") or "").strip()
    if lente and lente != camara:
        partes.append(lente)
    focal = _numero_exif(_valor_exif(exif, "FocalLength"))
    if focal:
        partes.append(f"{focal:g}mm")
    apertura = _numero_exif(_valor_exif(exif, "FNumber"))
    if apertura:
        partes.append(f"f/{apertura:g}")
    obturador = _obturador_exif(_valor_exif(exif, "ExposureTime"))
    if obturador:
        partes.append(obturador)
    iso = _numero_exif(
        _valor_exif(exif, "ISOSpeedRatings")
        or _valor_exif(exif, "PhotographicSensitivity")
    )
    if iso:
        partes.append(f"ISO {int(iso)}")
    fecha = _fecha_exif(
        _valor_exif(exif, "DateTimeOriginal") or _valor_exif(exif, "DateTime")
    )
    if fecha:
        partes.append(fecha)
    if gps:
        coordenadas = _coordenadas_gps(exif)
        if coordenadas:
            partes.append(coordenadas)
    return " · ".join(partes)


def es_convertida(ruta):
    """Dice si la foto es un JPG que la app creó para una foto HEIC."""
    try:
        return Path(ruta).resolve().parent == carpeta_convertidas().resolve()
    except OSError:
        return False


def borrar_convertida(ruta):
    """Borra el JPG creado para una foto HEIC. Si no está, no pasa nada."""
    if not es_convertida(ruta):
        return
    try:
        Path(ruta).unlink(missing_ok=True)
    except OSError:
        pass


def pasar_a_srgb(imagen, perfil):
    """Pasa la foto a sRGB para que el color se vea igual en todas partes.

    Muchas fotos de iPhone vienen en Display P3. Instagram quita el perfil al
    subir la foto, y sin perfil todos los programas suponen sRGB: los colores
    salen apagados. Con esto los números ya son sRGB y el perfil no hace falta.
    Devuelve (imagen, None) si cambió los colores; si no, (imagen, perfil).
    """
    if not perfil:
        return imagen, perfil
    try:
        origen = ImageCms.ImageCmsProfile(io.BytesIO(perfil))
        if "srgb" in ImageCms.getProfileDescription(origen).lower():
            return imagen, perfil
        destino = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
        convertida = ImageCms.profileToProfile(
            imagen.convert("RGB"), origen, destino,
            renderingIntent=0, outputMode="RGB",
        )
        return convertida, None
    except (OSError, ValueError, TypeError, ImageCms.PyCMSError):
        return imagen, perfil


def preparar_foto(origen, carpeta, borde_blanco=True, firma="",
                  posicion="abajo_derecha", estilo=None, giro=0,
                  voltear=False, filtro="None", zoom=1.0, centro_x=0.5,
                  centro_y=0.5, ajustes=None, efectos=None,
                  borde_color="#ffffff", borde_grosor=0, polaroid=False,
                  fondo="Border colour", enderezar=0, bokeh=0,
                  suavizar_piel=0, perspectiva=0, relacion="Original",
                  tono_sombras=TONO_SOMBRAS_DEFECTO,
                  tono_luces=TONO_LUCES_DEFECTO,
                  duo_negro=DUO_NEGRO_DEFECTO,
                  duo_claro=DUO_CLARO_DEFECTO,
                  pop_color=POP_COLOR_DEFECTO,
                  fuga_color=FUGA_COLOR_DEFECTO,
                  preset="", intensidad_preset=100, bn_mezcla=None,
                  mezclador=None, gradacion=None, punto_color=None,
                  calidad=92, marco_tipo="Classic"):
    """Copia la foto como JPEG, ajustada, editada y con la firma si se pidió."""
    with Image.open(origen) as original:
        perfil = original.info.get("icc_profile")
        imagen = ajustar_imagen(
            original, borde_blanco, giro, voltear, filtro,
            zoom=zoom, centro_x=centro_x, centro_y=centro_y,
            ajustes=ajustes, efectos=efectos, borde_color=borde_color,
            borde_grosor=borde_grosor, polaroid=polaroid, fondo=fondo,
            enderezar=enderezar, bokeh=bokeh,
            suavizar_piel=suavizar_piel,
            perspectiva=perspectiva, relacion=relacion,
            tono_sombras=tono_sombras, tono_luces=tono_luces,
            duo_negro=duo_negro, duo_claro=duo_claro,
            pop_color=pop_color, fuga_color=fuga_color,
            preset=preset, intensidad_preset=intensidad_preset,
            bn_mezcla=bn_mezcla, mezclador=mezclador,
            gradacion=gradacion, punto_color=punto_color,
            marco_tipo=marco_tipo,
        )
    imagen, perfil = pasar_a_srgb(imagen, perfil)
    imagen = dibujar_firma(imagen, firma, posicion, estilo)

    destino = Path(carpeta) / (Path(origen).stem + ".jpg")
    numero = 1
    while destino.exists():
        destino = Path(carpeta) / (Path(origen).stem + f"_{numero}.jpg")
        numero += 1
    calidad = _numero_ajuste(calidad, 1, 100, 92)
    if perfil:
        imagen.save(destino, "JPEG", quality=calidad, icc_profile=perfil)
    else:
        imagen.save(destino, "JPEG", quality=calidad)
    return destino


def leer_lineas(archivo):
    """Devuelve las líneas de un archivo de texto, o una lista vacía."""
    try:
        return archivo.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []


def escribir_lineas(archivo, lineas):
    """Escribe las líneas en un archivo de texto, una por renglón."""
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(
            "".join(str(linea) + "\n" for linea in lineas), encoding="utf-8"
        )
    except OSError:
        pass


def huella_archivo(ruta, limite=1 << 18):
    """Huella del principio del archivo y de su tamaño, o "".

    Con 256 KB basta para reconocer la misma foto en otra carpeta, y es
    rápido con fotos grandes.
    """
    try:
        tamano = Path(ruta).stat().st_size
        with open(ruta, "rb") as archivo:
            principio = archivo.read(limite)
    except (OSError, ValueError):
        return ""
    return f"{tamano}-{hashlib.md5(principio).hexdigest()}"


def _apuntar_actividad(texto):
    """Apunta una línea del registro en datos/actividad.txt."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if ACTIVIDAD_FILE.exists() and ACTIVIDAD_FILE.stat().st_size > 1_000_000:
            ACTIVIDAD_FILE.replace(ACTIVIDAD_FILE.with_name("actividad.old.txt"))
        with ACTIVIDAD_FILE.open("a", encoding="utf-8") as archivo:
            archivo.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {texto}\n")
    except OSError:
        pass


def registrar_error(origen, error=None):
    """Apunta un fallo en datos/error.log, con la version y la traza.

    Devuelve la ruta del archivo, o None si no se pudo escribir.
    """
    archivo = Path(ERROR_LOG_FILE)
    if isinstance(error, BaseException):
        traza = "".join(traceback.format_exception(
            type(error), error, error.__traceback__
        ))
    elif isinstance(error, tuple) and len(error) == 3:
        traza = "".join(traceback.format_exception(*error))
    else:
        traza = str(error or "unknown error")
    python = ".".join(str(parte) for parte in sys.version_info[:3])
    cabecera = (
        f"--- {time.strftime('%Y-%m-%d %H:%M:%S')}  LightSeeAI {VERSION}  "
        f"Python {python}  ({origen}) ---"
    )
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        if archivo.exists() and archivo.stat().st_size > ERROR_LOG_MAX:
            archivo.replace(archivo.with_name("error.old.log"))
        with archivo.open("a", encoding="utf-8", errors="replace") as salida:
            salida.write(cabecera + "\n" + traza.rstrip() + "\n\n")
    except OSError:
        return None
    return archivo


TITULO_INFORME = f"Problem with LightSeeAI {VERSION}"
_INFORME_SECRETO = re.compile(
    r"(?i)\b([a-z0-9_-]*(?:password|passwd|pwd|sessionid|session_id|"
    r"csrftoken|csrf|token|authorization|cookie|secret|api[_-]?key)[a-z0-9_-]*)"
    r"(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_INFORME_BEARER = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/-]+=*")
_INFORME_USUARIO = re.compile(r"(?i)([a-z]:\\users\\)[^\\\s]+")


def limpiar_informe(texto):
    """Quita del informe la contraseña, la sesión y el nombre de usuario."""
    limpio = _INFORME_BEARER.sub(r"\1 <hidden>", texto or "")
    limpio = _INFORME_SECRETO.sub(r"\1\2<hidden>", limpio)
    return _INFORME_USUARIO.sub(r"\1<user>", limpio)


def texto_informe_problema(ruta=None, sistema=None):
    """Informe para GitHub: version, sistema y ultimas lineas de error.log.

    No lleva la contraseña ni la sesión: los valores parecidos a secretos
    se cambian por <hidden> y el nombre de la carpeta de usuario por <user>.
    """
    ruta = Path(ruta) if ruta else Path(ERROR_LOG_FILE)
    if not sistema:
        sistema = (
            f"{platform.system()} {platform.release()} "
            f"({platform.version()})"
        )
    python = ".".join(str(parte) for parte in sys.version_info[:3])
    try:
        contenido = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:
        contenido = ""
    lineas = contenido.splitlines()[-INFORME_LINEAS:]
    errores = "\n".join(lineas).strip()
    recortado = False
    if len(errores) > INFORME_MAX:
        errores = errores[-INFORME_MAX:]
        recortado = True
    if errores:
        errores = limpiar_informe(errores)
        if recortado:
            errores = "[Earlier lines left out]\n" + errores
        bloque = f"```\n{errores}\n```"
    else:
        bloque = "No errors in error.log."
    return (
        "### What happened\n\n"
        "Describe what you did and what you expected.\n\n"
        "### Details\n\n"
        f"- LightSeeAI version: {VERSION}\n"
        f"- System: {sistema}\n"
        f"- Python: {python}\n\n"
        "### Last lines of error.log\n\n"
        f"{bloque}\n"
    )


def url_informe_github(titulo, cuerpo):
    """Direccion de GitHub para abrir un issue nuevo con el informe."""
    consulta = urllib.parse.urlencode({"title": titulo, "body": cuerpo})
    return f"{URL_ISSUES}?{consulta}"


def _avisar_error(titulo, texto, raiz=None):
    """Muestra un aviso de error en la ventana o con el cartel de Windows."""
    if raiz is not None:
        try:
            messagebox.showerror(titulo, texto, parent=raiz)
            return
        except Exception:  # noqa: BLE001 - sin ventana, va el cartel de Windows
            pass
    try:
        ctypes.windll.user32.MessageBoxW(None, texto, titulo, 0x10)
    except (OSError, AttributeError):
        pass


_ERROR_AVISADO = False


def instalar_registro_errores(raiz=None):
    """Apunta los fallos no controlados y avisa una vez en la ventana.

    Cambia los manejadores de errores de Python, de los hilos y de tkinter.
    Se llama una vez al abrir la app, con la ventana principal ya creada.
    """
    global _ERROR_AVISADO
    _ERROR_AVISADO = False

    def en_ventana(tipo, valor, traza):
        global _ERROR_AVISADO
        ruta = registrar_error("ventana", (tipo, valor, traza))
        if not _ERROR_AVISADO:
            _ERROR_AVISADO = True
            _avisar_error(
                "LightSeeAI",
                "LightSeeAI found an error and saved the details in:\n"
                f"{ruta or 'datos/error.log'}\n\n"
                "The app will keep running. If it does not work well, "
                "close it and open it again.",
                raiz,
            )

    def en_programa(tipo, valor, traza):
        registrar_error("programa", (tipo, valor, traza))
        try:
            sys.__excepthook__(tipo, valor, traza)
        except Exception:  # noqa: BLE001 - sin consola no hay donde escribir
            pass

    def en_hilo(datos):
        nombre = getattr(getattr(datos, "thread", None), "name", "")
        registrar_error(
            f"hilo {nombre}".strip(),
            (datos.exc_type, datos.exc_value, datos.exc_traceback),
        )

    sys.excepthook = en_programa
    threading.excepthook = en_hilo
    if raiz is not None:
        raiz.report_callback_exception = en_ventana


def segundos_hasta_manana(margen=120):
    """Segundos que faltan para pasada la medianoche, más un margen."""
    ahora = time.localtime()
    try:
        manana = time.mktime(
            (ahora.tm_year, ahora.tm_mon, ahora.tm_mday + 1, 0, 5, 0, 0, 0, -1)
        )
    except (OverflowError, ValueError):
        return 3600
    return max(60, int(manana - time.time()) + margen)


def _ahora():
    """Fecha y hora local. En las pruebas se cambia por un reloj falso."""
    return datetime.now()


class Detenido(Exception):
    """El usuario pulsó «Detener»."""


ERRORES_RED = (
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
    requests.exceptions.ChunkedEncodingError,
)
ERRORES_BLOQUEO = (
    PleaseWaitFewMinutes,
    RateLimitError,
    getattr(errores_ig, "ClientThrottledError", RateLimitError),
)
# El cliente de Instagram lanza su propio error cuando no hay conexion.
_ERROR_CONEXION_IG = () if "ClientConnectionError" not in dir(errores_ig) else (
    errores_ig.ClientConnectionError,
)
# Errores de Instagram que piden esperar antes de intentar entrar otra vez.
_ERRORES_ESPERA = (
    ChallengeRequired,
    PleaseWaitFewMinutes,
    RateLimitError,
)


def mensaje_claro(error):
    """Traduce los errores más comunes de instagrapi."""
    if isinstance(error, BadPassword):
        return "Instagram rejected the password. Check it and try again."
    if isinstance(error, TwoFactorRequired):
        return "The account asks for the two-step verification code."
    if isinstance(error, ChallengeRequired):
        return (
            "Instagram asked to verify the account. Open Instagram on your phone, "
            f"confirm it was you, and wait {ESPERA_VERIFICACION // 60} minutes "
            "before you press «Connect» again."
        )
    if isinstance(error, LoginRequired):
        return "The saved session is no longer valid. Press «Connect» again."
    if isinstance(error, PleaseWaitFewMinutes):
        return "Instagram blocked the account for a few minutes. Wait and try again."
    if isinstance(error, RateLimitError):
        return "Too many requests to Instagram. Wait a while."
    if isinstance(error, ERRORES_RED + _ERROR_CONEXION_IG):
        return (
            "No connection to Instagram. Check the internet and try again. "
            "Instagram can also block the request for a while."
        )
    return str(error)


def limpiar_hash(texto):
    """Devuelve un SHA256 de 64 digitos en minuscula, o una cadena vacia."""
    valor = str(texto or "").strip().strip("`").strip().lower()
    if valor.startswith("sha256:"):
        valor = valor[7:].strip()
    if re.fullmatch(r"[0-9a-f]{64}", valor):
        return valor
    return ""


def sha256_archivo(ruta):
    """SHA256 de un archivo, en hexadecimal minuscula."""
    resumen = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for parte in iter(lambda: archivo.read(1024 * 1024), b""):
            resumen.update(parte)
    return resumen.hexdigest()


def sha256_publicado(texto, nombre):
    """SHA256 de un archivo en las notas de la release o en SUMAS.txt."""
    buscado = Path(str(nombre or "")).name.lower()
    if not buscado:
        return ""
    for linea in str(texto or "").splitlines():
        limpia = linea.strip()
        partes = limpia.split()
        if len(partes) >= 2:
            valor = limpiar_hash(partes[0])
            archivo = partes[-1].lstrip("*").lower()
            if valor and Path(archivo).name == buscado:
                return valor
        if not (limpia.startswith("|") and limpia.endswith("|")):
            continue
        celdas = [
            celda.strip().strip("`").strip()
            for celda in limpia.strip("|").split("|")
        ]
        if len(celdas) < 2:
            continue
        if celdas[0].lstrip("*").lower() != buscado:
            continue
        for celda in celdas[1:]:
            valor = limpiar_hash(celda)
            if valor:
                return valor
    return ""


def _carpeta_app_anterior():
    """Carpeta donde se instalaba la version anterior de la app."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "Programs" / APP_ANTERIOR


def _carpetas_anteriores(base):
    """Carpetas de SnaplyAI que pueden tener los datos del usuario."""
    candidatos = []
    try:
        marcador = Path(base) / MARCADOR_ORIGEN
        if marcador.is_file():
            texto = marcador.read_text(encoding="utf-8").strip()
            if texto:
                candidatos.append(Path(texto))
    except OSError:
        pass
    if winreg is not None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE_ANTERIOR) as clave:
                valor, _tipo = winreg.QueryValueEx(clave, "InstallLocation")
            if str(valor or "").strip():
                candidatos.append(Path(str(valor).strip()))
        except OSError:
            pass
    candidatos.append(_carpeta_app_anterior())
    candidatos.append(Path(base).parent / APP_ANTERIOR)
    casa = Path.home()
    entorno = os.environ
    candidatos.extend([
        casa / APP_ANTERIOR,
        Path(entorno.get("LOCALAPPDATA") or casa) / APP_ANTERIOR,
        Path(entorno.get("APPDATA") or casa) / APP_ANTERIOR,
    ])
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        carpeta = entorno.get(variable)
        if carpeta:
            candidatos.append(Path(carpeta) / APP_ANTERIOR)
    vistos = set()
    salida = []
    try:
        base_normal = Path(base).resolve()
    except OSError:
        base_normal = Path(base)
    for ruta in candidatos:
        try:
            normal = ruta.resolve()
        except OSError:
            normal = ruta
        clave = str(normal).lower()
        if clave in vistos or normal == base_normal:
            continue
        vistos.add(clave)
        salida.append(ruta)
    return salida


def _tiene_datos_anteriores(carpeta):
    """True si la carpeta de SnaplyAI tiene datos que conservar."""
    try:
        if not carpeta.is_dir():
            return False
        if (carpeta / "datos").exists() or (carpeta / "copias").exists():
            return True
        for hijo in carpeta.iterdir():
            if (hijo.name not in ARCHIVOS_APP_ANTERIOR
                    and hijo.name != MARCADOR_ORIGEN):
                return True
    except OSError:
        return False
    return False


def _mapa_archivos(carpeta):
    """Tamano y SHA256 de cada archivo de una carpeta."""
    mapa = {}
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return mapa
    for ruta in sorted(carpeta.rglob("*")):
        if ruta.is_file():
            relativa = ruta.relative_to(carpeta).as_posix()
            mapa[relativa] = (ruta.stat().st_size, sha256_archivo(ruta))
    return mapa


def _copia_coincide(original, copia):
    """True si la copia tiene los mismos archivos, tamano y SHA256."""
    if original.is_dir():
        return _mapa_archivos(original) == _mapa_archivos(copia)
    return ((original.stat().st_size, sha256_archivo(original))
            == (copia.stat().st_size, sha256_archivo(copia)))


def _tiene_algo(ruta):
    """True si la ruta existe y tiene contenido."""
    try:
        ruta = Path(ruta)
        return ruta.exists() and (not ruta.is_dir() or any(ruta.iterdir()))
    except OSError:
        return True


def _reescribir_rutas_json(carpeta, viejas, nueva):
    """Cambia en los JSON las rutas guardadas de las carpetas viejas a la nueva."""
    prefijos = [str(Path(vieja)).rstrip("\\/") for vieja in viejas]
    nuevo = str(Path(nueva)).rstrip("\\/")

    def cambiar(valor):
        if isinstance(valor, dict):
            return {clave: cambiar(dato) for clave, dato in valor.items()}
        if isinstance(valor, list):
            return [cambiar(dato) for dato in valor]
        if isinstance(valor, str):
            minuscula = valor.lower()
            for viejo in prefijos:
                prefijo = viejo.lower()
                if minuscula == prefijo:
                    return nuevo
                if (minuscula.startswith(prefijo + "\\")
                        or minuscula.startswith(prefijo + "/")):
                    return nuevo + valor[len(viejo):]
        return valor

    for ruta in Path(carpeta).rglob("*.json"):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        cambiado = cambiar(datos)
        if cambiado != datos:
            try:
                ruta.write_text(
                    json.dumps(cambiado, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            except OSError:
                pass


def migrar_datos_legado(base=None, candidatos=None):
    """Copia los datos de SnaplyAI a la carpeta nueva y verifica la copia.

    Devuelve un diccionario con estado, datos, copias, origen y mensaje. Si la
    copia falla, no borra nada de la carpeta vieja y deja las rutas viejas para
    que la app siga funcionando con ellas.
    """
    base = Path(base) if base is not None else BASE_DIR
    destino_datos = base / "datos"
    destino_copias = base / "copias"
    resultado = {
        "estado": "sin_datos", "datos": destino_datos,
        "copias": destino_copias, "origen": None, "mensaje": "",
    }
    lista = (_carpetas_anteriores(base) if candidatos is None
             else [Path(ruta) for ruta in candidatos])
    origen = next((ruta for ruta in lista if _tiene_datos_anteriores(ruta)), None)
    if origen is None:
        return resultado
    resultado["origen"] = origen
    if _tiene_algo(destino_datos) or _tiene_algo(destino_copias):
        resultado["estado"] = "existente"
        return resultado
    stage = base / ".migracion_lightseeai"
    movidos = []
    try:
        base.mkdir(parents=True, exist_ok=True)
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        elementos = [
            hijo for hijo in sorted(origen.iterdir(), key=lambda p: p.name.lower())
            if hijo.name not in ARCHIVOS_APP_ANTERIOR
            and hijo.name != MARCADOR_ORIGEN
        ]
        if not elementos:
            shutil.rmtree(stage, ignore_errors=True)
            return resultado
        for hijo in elementos:
            destino_stage = stage / hijo.name
            if hijo.is_dir():
                shutil.copytree(hijo, destino_stage, copy_function=shutil.copy2)
            else:
                shutil.copy2(hijo, destino_stage)
        for hijo in elementos:
            if not _copia_coincide(hijo, stage / hijo.name):
                raise OSError(f"the copy of {hijo.name} does not match the original")
        for hijo in elementos:
            destino = base / hijo.name
            if destino.exists():
                if destino.is_dir() and not any(destino.iterdir()):
                    destino.rmdir()
                else:
                    raise OSError(f"the destination already exists: {destino}")
            (stage / hijo.name).replace(destino)
            movidos.append(destino)
        if (base / "datos").is_dir():
            _reescribir_rutas_json(base / "datos", [origen], base)
        # Solo ahora, con la copia verificada y movida, se borran los datos viejos.
        for hijo in elementos:
            try:
                if hijo.is_dir():
                    shutil.rmtree(hijo)
                else:
                    hijo.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            restos = list(origen.iterdir())
        except OSError:
            restos = [origen]
        if not restos:
            try:
                origen.rmdir()
            except OSError:
                pass
        try:
            (base / MARCADOR_ORIGEN).unlink(missing_ok=True)
        except OSError:
            pass
        shutil.rmtree(stage, ignore_errors=True)
        resultado["estado"] = "migrado"
        return resultado
    except Exception as error:  # noqa: BLE001 - se conserva todo y se usa lo viejo
        for destino in reversed(movidos):
            try:
                if destino.is_dir():
                    shutil.rmtree(destino)
                else:
                    destino.unlink(missing_ok=True)
            except OSError:
                pass
        shutil.rmtree(stage, ignore_errors=True)
        datos_viejos = origen / "datos"
        copias_viejas = origen / "copias"
        resultado["estado"] = "error"
        resultado["datos"] = (
            datos_viejos if datos_viejos.is_dir() else destino_datos
        )
        resultado["copias"] = (
            copias_viejas if copias_viejas.is_dir() else destino_copias
        )
        resultado["mensaje"] = (
            "LightSeeAI could not copy your SnaplyAI data automatically.\n\n"
            "Your settings, session and backups are safe. LightSeeAI will "
            "keep using the old data folder:\n"
            f"{resultado['datos']}\n\n"
            "It will try again the next time you open the app. If the problem "
            "continues, copy that folder to:\n"
            f"{destino_datos}\n\n"
            f"Details: {error}"
        )
        return resultado


def buscar_datos_snaplyai(base=None):
    """Carpetas de SnaplyAI con datos, en los sitios mas comunes."""
    base = Path(base) if base is not None else BASE_DIR
    return [
        ruta for ruta in _carpetas_anteriores(base)
        if _tiene_datos_anteriores(ruta)
    ]


_SECCIONES_IMPORTAR = ("publicadas.txt", "huellas.txt", "posts.txt")


def _fusionar_lista_lineas(destino, origen):
    """Suma al archivo de destino las lineas del origen que faltan."""
    try:
        viejas = origen.read_text(encoding="utf-8").splitlines()
        actuales = destino.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    vistas = {linea.strip() for linea in actuales if linea.strip()}
    nuevas = []
    for linea in viejas:
        if linea.strip() and linea.strip() not in vistas:
            vistas.add(linea.strip())
            nuevas.append(linea)
    if not nuevas:
        return False
    destino.write_text(
        "\n".join(actuales + nuevas).strip("\n") + "\n", encoding="utf-8"
    )
    return True


def _fusionar_ajustes(destino, origen):
    """Añade a los ajustes actuales las claves que faltan."""
    try:
        viejos = json.loads(origen.read_text(encoding="utf-8"))
        actuales = json.loads(destino.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(viejos, dict) or not isinstance(actuales, dict):
        return False
    cambiado = False
    for clave, valor in viejos.items():
        if clave not in actuales:
            actuales[clave] = valor
            cambiado = True
    if cambiado:
        destino.write_text(
            json.dumps(actuales, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return cambiado


def _fusionar_textos(destino, origen):
    """Añade a la lista de textos guardados los que faltan."""
    try:
        viejos = json.loads(origen.read_text(encoding="utf-8"))
        actuales = json.loads(destino.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(viejos, list) or not isinstance(actuales, list):
        return False
    vistos = {
        json.dumps(item, ensure_ascii=False, sort_keys=True)
        for item in actuales
    }
    cambiado = False
    for item in viejos:
        clave = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if clave not in vistos:
            vistos.add(clave)
            actuales.append(item)
            cambiado = True
    if cambiado:
        destino.write_text(
            json.dumps(actuales, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return cambiado


def importar_datos_snaplyai(origen, base=None):
    """Copia los datos de una carpeta de SnaplyAI dentro de LightSeeAI.

    No borra nada de SnaplyAI ni de LightSeeAI. Conserva la sesion, el
    usuario y la clave actuales si ya existen, y añade lo que falta:
    historial, textos, ajustes, textos guardados, copias y el resto de
    archivos de datos. Devuelve un diccionario con estado, origen,
    copiados y mensaje.
    """
    origen = Path(origen)
    base = Path(base) if base is not None else BASE_DIR
    datos_origen = origen / "datos"
    copias_origen = origen / "copias"
    destino_datos = base / "datos"
    destino_copias = base / "copias"
    resultado = {
        "estado": "sin_datos", "origen": origen, "copiados": 0,
        "mensaje": "",
    }
    if not datos_origen.is_dir() and not copias_origen.is_dir():
        resultado["mensaje"] = (
            "That folder has no datos or copias folder from SnaplyAI."
        )
        return resultado
    copiados = 0
    try:
        if datos_origen.is_dir():
            destino_datos.mkdir(parents=True, exist_ok=True)
            for archivo in sorted(datos_origen.rglob("*")):
                if not archivo.is_file():
                    continue
                relativa = archivo.relative_to(datos_origen)
                posix = relativa.as_posix()
                if (posix.startswith("ia/local_ai")
                        or archivo.name in ("error.log", "error.old.log")):
                    continue
                destino = destino_datos / relativa
                if not destino.exists():
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(archivo, destino)
                    copiados += 1
                    continue
                if archivo.name == "ajustes.json":
                    cambiado = _fusionar_ajustes(destino, archivo)
                elif archivo.name in _SECCIONES_IMPORTAR:
                    cambiado = _fusionar_lista_lineas(destino, archivo)
                elif archivo.name == "textos.json":
                    cambiado = _fusionar_textos(destino, archivo)
                else:
                    cambiado = False
                if cambiado:
                    copiados += 1
        if copias_origen.is_dir():
            destino_copias.mkdir(parents=True, exist_ok=True)
            for archivo in sorted(copias_origen.glob("*.zip")):
                destino = destino_copias / archivo.name
                if not destino.exists():
                    shutil.copy2(archivo, destino)
                    copiados += 1
    except OSError as error:
        resultado["estado"] = "error"
        resultado["copiados"] = copiados
        resultado["mensaje"] = (
            f"The SnaplyAI data could not be copied: {error}"
        )
        return resultado
    resultado["estado"] = "importado"
    resultado["copiados"] = copiados
    resultado["mensaje"] = (
        f"Imported {copiados} file(s) from SnaplyAI. "
        "Close LightSeeAI and open it again to use the imported data."
    )
    return resultado


def _aplicar_migracion(resultado):
    """Usa las rutas que devolvio la migracion (nuevas o viejas)."""
    _fijar_rutas_datos(resultado["datos"], resultado["copias"])


def _migracion_automatica():
    """Migra al abrir la app; las pruebas llaman a la migracion a mano."""
    return "unittest" not in sys.modules and "pytest" not in sys.modules


def ruta_recurso(nombre):
    """Archivo de la app (logo, icono), también dentro del .exe."""
    carpeta = Path(getattr(sys, "_MEIPASS", BASE_DIR))
    archivo = carpeta / nombre
    return archivo if archivo.exists() else BASE_DIR / nombre


def ruta_icono():
    return ruta_recurso(ICONO)


def imagen_logo(alto):
    """Logo de la app al alto que se pida, sin fondo."""
    try:
        with Image.open(ruta_recurso(LOGO)) as original:
            logo = original.convert("RGBA")
    except (OSError, UnidentifiedImageError):
        return None
    ancho = max(1, round(logo.width * alto / logo.height))
    return logo.resize((ancho, alto), Image.Resampling.LANCZOS)


MINIATURA_LADO = 38


def miniatura_foto(ruta, lado=MINIATURA_LADO, fondo=TARJETA_ALT):
    """Devuelve una miniatura cuadrada de la foto, o None si no se abre."""
    if es_video(ruta):
        cuadro = fotograma(ruta)
        if not cuadro:
            return None
        ruta = cuadro
    try:
        with Image.open(ruta) as abierta:
            try:
                abierta.draft("RGB", (lado * 2, lado * 2))
            except AttributeError:
                pass
            imagen = ImageOps.exif_transpose(abierta)
            con_alfa = imagen.mode in ("RGBA", "LA", "P")
            imagen = imagen.convert("RGBA" if con_alfa else "RGB")
            imagen.thumbnail((lado - 4, lado - 4), Image.Resampling.LANCZOS)
            caja = Image.new("RGB", (lado, lado), fondo)
            x = (lado - imagen.width) // 2
            y = (lado - imagen.height) // 2
            if con_alfa:
                caja.paste(imagen, (x, y), imagen.split()[-1])
            else:
                caja.paste(imagen, (x, y))
            return caja
    except (OSError, UnidentifiedImageError, ValueError):
        return None


def icono_fijo():
    """Copia el icono en la carpeta de datos y devuelve esa copia.

    Windows guarda la ruta, y la carpeta temporal del .exe se borra al cerrar.
    """
    destino = DATA_DIR / ICONO
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ruta_icono(), destino)
    except OSError:
        return ruta_icono()
    return destino


def _excluida_copia(relativa):
    """Dice si un archivo de datos queda fuera de las copias automaticas."""
    texto = relativa.as_posix()
    for patron in COPIA_EXCLUIR:
        if texto == patron or texto.startswith(patron + "/"):
            return True
    return False


def copiar_datos(destino, ligera=False):
    """Guarda la carpeta datos en un .zip y devuelve los nombres guardados."""
    destino = Path(destino)
    raiz = Path(DATA_DIR)
    guardados = []
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as copia:
        if not raiz.is_dir():
            return guardados
        destino_ruta = destino.resolve()
        for ruta in sorted(raiz.rglob("*")):
            if not ruta.is_file() or ruta.resolve() == destino_ruta:
                continue
            relativa = ruta.relative_to(raiz)
            if ligera and _excluida_copia(relativa):
                continue
            nombre = relativa.as_posix()
            copia.write(ruta, nombre)
            guardados.append(nombre)
    return guardados


def verificar_copia(ruta, esperados):
    """Abre el .zip y comprueba que se lee bien y que tiene sus archivos."""
    with zipfile.ZipFile(ruta) as copia:
        roto = copia.testzip()
        if roto is not None:
            raise zipfile.BadZipFile(f"damaged file: {roto}")
        nombres = set(copia.namelist())
    faltan = sorted(nombre for nombre in esperados if nombre not in nombres)
    if faltan:
        raise zipfile.BadZipFile(
            "missing files in the backup: " + ", ".join(faltan[:3])
        )


def _conservar_copias(carpeta):
    """Deja solo las ultimas COPIA_MAX copias automaticas."""
    copias = sorted(
        ruta for ruta in Path(carpeta).glob("datos-*.zip")
        if ruta.is_file()
    )
    for vieja in copias[:-COPIA_MAX]:
        try:
            vieja.unlink(missing_ok=True)
        except OSError:
            pass


def hacer_copia_automatica(ahora=None):
    """Hace una copia de datos y borra las viejas: quedan las ultimas 3."""
    ahora = ahora or _ahora()
    carpeta = Path(BACKUPS_DIR)
    carpeta.mkdir(parents=True, exist_ok=True)
    for sobrante in carpeta.glob("datos-*.zip.tmp"):
        try:
            sobrante.unlink(missing_ok=True)
        except OSError:
            pass
    base = "datos-" + ahora.strftime("%Y-%m-%d_%H%M%S")
    destino = carpeta / (base + ".zip")
    numero = 2
    while destino.exists():
        destino = carpeta / f"{base}-{numero}.zip"
        numero += 1
    temporal = destino.with_suffix(".zip.tmp")
    try:
        nombres = copiar_datos(temporal, ligera=True)
        verificar_copia(temporal, nombres)
        temporal.replace(destino)
    except Exception:
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    _conservar_copias(carpeta)
    return destino


def copiar_copia_a_carpeta(ruta, carpeta):
    """Copia una copia automatica a otra carpeta y deja las 3 mas nuevas."""
    origen = Path(ruta)
    destino_dir = Path(carpeta)
    if destino_dir.resolve() == origen.parent.resolve():
        raise OSError("the extra folder is the copias folder")
    destino_dir.mkdir(parents=True, exist_ok=True)
    destino = destino_dir / origen.name
    numero = 2
    while destino.exists():
        destino = destino_dir / f"{origen.stem}-{numero}.zip"
        numero += 1
    shutil.copy2(origen, destino)
    _conservar_copias(destino_dir)
    return destino


def fecha_copia(nombre):
    """Convierte datos-2026-12-24_090000.zip en '2026-12-24 09:00'."""
    texto = Path(nombre).stem
    if texto.startswith("datos-"):
        texto = texto[6:]
    texto = re.sub(r"-\d+$", "", texto)
    try:
        momento = datetime.strptime(texto, "%Y-%m-%d_%H%M%S")
    except ValueError:
        return texto
    return momento.strftime("%Y-%m-%d %H:%M")


def tamano_texto(tamano):
    """Pasa un tamano en bytes a un texto corto, como '1.2 MB'."""
    try:
        tamano = int(tamano)
    except (TypeError, ValueError):
        tamano = 0
    if tamano >= 1024 * 1024:
        return f"{tamano / (1024 * 1024):.1f} MB"
    if tamano >= 1024:
        return f"{tamano / 1024:.0f} KB"
    return f"{tamano} B"


def copias_automaticas():
    """Devuelve (ruta, fecha, tamano) de las copias, de la mas nueva atras."""
    try:
        rutas = sorted(
            (ruta for ruta in Path(BACKUPS_DIR).glob("datos-*.zip")
             if ruta.is_file()),
            reverse=True,
        )
    except OSError:
        return []
    salida = []
    for ruta in rutas:
        try:
            tamano = ruta.stat().st_size
        except OSError:
            tamano = 0
        salida.append((ruta, fecha_copia(ruta.name), tamano))
    return salida


def comando_inicio():
    """Comando para abrir LightSeeAI al iniciar Windows, en la bandeja."""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}" --tray'
    return (
        f'"{Path(sys.executable).resolve()}" '
        f'"{Path(__file__).resolve()}" --tray'
    )


def inicio_con_windows():
    """Devuelve True si LightSeeAI arranca con Windows."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_CLAVE) as clave:
            valor, _tipo = winreg.QueryValueEx(clave, RUN_NOMBRE)
    except OSError:
        return False
    return str(valor).strip().lower() == comando_inicio().lower()


def poner_inicio_windows(activo):
    """Activa o quita LightSeeAI del arranque de Windows. True si pudo."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_CLAVE, 0, winreg.KEY_SET_VALUE
        ) as clave:
            if activo:
                winreg.SetValueEx(
                    clave, RUN_NOMBRE, 0, winreg.REG_SZ, comando_inicio()
                )
            else:
                for nombre in (RUN_NOMBRE, RUN_NOMBRE_ANTERIOR):
                    try:
                        winreg.DeleteValue(clave, nombre)
                    except OSError:
                        pass
    except OSError:
        return False
    return True


def migrar_inicio_windows():
    """Pasa la entrada de arranque de SnaplyAI al nombre nuevo."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_CLAVE, 0,
            winreg.KEY_READ | winreg.KEY_SET_VALUE,
        ) as clave:
            try:
                viejo, _tipo = winreg.QueryValueEx(clave, RUN_NOMBRE_ANTERIOR)
            except OSError:
                viejo = None
            try:
                nuevo, _tipo = winreg.QueryValueEx(clave, RUN_NOMBRE)
            except OSError:
                nuevo = None
            if viejo is not None or nuevo is not None:
                winreg.SetValueEx(
                    clave, RUN_NOMBRE, 0, winreg.REG_SZ, comando_inicio()
                )
            if viejo is not None:
                winreg.DeleteValue(clave, RUN_NOMBRE_ANTERIOR)
    except OSError:
        return False
    return True


DIAS_TAREA = (
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday",
)
TAREA_AUTO_PREFIJO = "LightSeeAI AutoPost "


def _nombre_tarea_auto(cuenta):
    """Name of the Windows task that opens LightSeeAI for auto post."""
    seguro = re.sub(r"[^\w.-]", "_", str(cuenta or "").strip()) or "default"
    return TAREA_AUTO_PREFIJO + seguro


def _ejecutable_tarea_auto():
    """Command and arguments that open LightSeeAI minimized in the tray."""
    if getattr(sys, "frozen", False):
        return str(sys.executable), "--tray"
    python = Path(sys.executable)
    if os.name == "nt" and python.with_name("pythonw.exe").is_file():
        python = python.with_name("pythonw.exe")
    return str(python), f'"{Path(__file__).resolve()}" --tray'


def xml_tarea_auto(horas, dias, comando, argumentos, ahora=None):
    """XML of the Windows task that opens LightSeeAI at the auto post times.

    One weekly trigger per time. «StartWhenAvailable» makes Windows open the
    app after the computer was off, so the auto post catches up that day.
    """
    ahora = ahora or datetime.now()
    bloques = []
    dias_xml = "".join(
        f"<{DIAS_TAREA[d]}/>" for d in sorted(set(dias or [])) if 0 <= d <= 6
    )
    if not dias_xml:
        return ""
    for hora, minuto in horas or []:
        try:
            momento = (
                f"{int(hora):02d}:"
                f"{int(minuto if minuto is not None else 0):02d}:00"
            )
        except (TypeError, ValueError):
            continue
        bloques.append(
            "<CalendarTrigger>"
            f"<StartBoundary>{ahora.strftime('%Y-%m-%d')}T{momento}</StartBoundary>"
            "<Enabled>true</Enabled>"
            "<ScheduleByWeek>"
            f"<DaysOfWeek>{dias_xml}</DaysOfWeek>"
            "<WeeksInterval>1</WeeksInterval>"
            "</ScheduleByWeek>"
            "</CalendarTrigger>"
        )
    if not bloques:
        return ""

    def esc(valor):
        return (
            str(valor).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;")
        )

    return (
        '<?xml version="1.0" encoding="UTF-16"?>\n'
        '<Task version="1.2" '
        'xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
        "<RegistrationInfo><Author>LightSeeAI</Author>"
        "<Description>Opens LightSeeAI in the tray for auto post.</Description>"
        "</RegistrationInfo>"
        "<Triggers>" + "".join(bloques) + "</Triggers>"
        '<Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType>'
        "<RunLevel>LeastPrivilege</RunLevel></Principal></Principals>"
        "<Settings>"
        "<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>"
        "<DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>"
        "<StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>"
        "<AllowHardTerminate>true</AllowHardTerminate>"
        "<StartWhenAvailable>true</StartWhenAvailable>"
        "<RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>"
        "<IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd>"
        "<RestartOnIdle>false</RestartOnIdle></IdleSettings>"
        "<AllowStartOnDemand>true</AllowStartOnDemand>"
        "<Enabled>true</Enabled><Hidden>false</Hidden>"
        "<RunOnlyIfIdle>false</RunOnlyIfIdle>"
        "<WakeToRun>false</WakeToRun>"
        "<ExecutionTimeLimit>PT10M</ExecutionTimeLimit>"
        "<Priority>7</Priority>"
        "</Settings>"
        '<Actions Context="Author"><Exec>'
        f"<Command>{esc(comando)}</Command>"
        f"<Arguments>{esc(argumentos)}</Arguments>"
        "</Exec></Actions>"
        "</Task>\n"
    )


def _leer_tarea_auto(archivo):
    try:
        datos = json.loads(Path(archivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _guardar_tarea_auto(archivo, datos):
    try:
        archivo = Path(archivo)
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(
            json.dumps(datos or {}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def sincronizar_tarea_auto(cuenta, horas, dias, ahora=None, archivo=None,
                           correr=None, ejecutable=None):
    """Create, update or delete the Windows task for auto post.

    Returns True when the task matches the settings. Outside Windows it does
    nothing and returns False.
    """
    if os.name != "nt":
        return False
    archivo = Path(archivo) if archivo else TAREAS_AUTO_FILE
    correr = correr or subprocess.run
    datos = _leer_tarea_auto(archivo)
    anterior = str(datos.get("nombre") or "")
    comando, argumentos = ejecutable or _ejecutable_tarea_auto()
    dias = sorted(set(dias or []))
    horas = list(horas or [])
    deseado = _nombre_tarea_auto(cuenta) if (dias and horas) else ""
    firma = hashlib.sha1(
        f"{cuenta}|{comando}|{argumentos}|{horas}|{dias}|{ahora}"
        .encode("utf-8")
    ).hexdigest()[:20]
    firma_sin_ahora = hashlib.sha1(
        f"{cuenta}|{comando}|{argumentos}|{horas}|{dias}".encode("utf-8")
    ).hexdigest()[:20]

    def llamar(argumentos_schtasks):
        try:
            return correr(
                ["schtasks"] + argumentos_schtasks,
                capture_output=True, text=True, timeout=30,
                creationflags=0x08000000,
            )
        except (OSError, subprocess.SubprocessError):
            return None

    if anterior and anterior != deseado:
        llamar(["/Delete", "/TN", anterior, "/F"])
        anterior = ""
    if not deseado:
        _guardar_tarea_auto(archivo, {})
        return True
    if (anterior == deseado
            and str(datos.get("firma") or "") == firma_sin_ahora):
        return True
    xml = xml_tarea_auto(horas, dias, comando, argumentos, ahora=ahora)
    if not xml:
        if anterior:
            llamar(["/Delete", "/TN", anterior, "/F"])
        _guardar_tarea_auto(archivo, {})
        return False
    temporal = (
        Path(tempfile.gettempdir()) / f"lightseeai_tarea_{os.getpid()}.xml"
    )
    resultado = None
    try:
        temporal.write_bytes(xml.encode("utf-16"))
        resultado = llamar(
            ["/Create", "/TN", deseado, "/XML", str(temporal), "/F"]
        )
    except OSError:
        resultado = None
    finally:
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
    if resultado is None or getattr(resultado, "returncode", 1) != 0:
        _guardar_tarea_auto(archivo, {})
        return False
    _guardar_tarea_auto(
        archivo, {"nombre": deseado, "firma": firma_sin_ahora}
    )
    return True


def pedir_bandeja(argumentos):
    """Devuelve True si la app se abrió minimizada en la bandeja."""
    return "--tray" in [str(arg).lower() for arg in argumentos]


class _EditorVideo:
    """Video editor window: frame strip, player, volumes and Export."""

    ANCHO_VISTA = 234
    ALTO_VISTA = 416
    ANCHO_TIRA = 768
    ALTO_TIRA = 72
    ALTO_LIENZO = 104
    FOTOGRAMAS = 12
    MIN_CORTE = 0.2
    FPS_VISTA = 24
    CAMPOS_TEXTO = (
        "TEntry", "Entry", "TCombobox", "Combobox", "TScale", "Scale",
        "TSpinbox", "Spinbox", "Text", "Listbox",
    )
    CAMPOS_BOTON = ("TButton", "Button", "TCheckbutton", "Checkbutton")

    def __init__(self, app, ruta):
        self.app = app
        self.ruta = str(ruta)
        self.duracion = 0.0
        self.inicio = 0.0
        self.fin = 0.0
        self.tiempo = 0.0
        self._cerrado = False
        self._arrastre = ""
        self._repro = False
        self._querer_play = False
        self._token_repro = 0
        self._hilo_repro = None
        self._proxy_hilo = None
        self._hilo_tira = None
        self._proceso_video = None
        self._sonido_actual = None
        self._cola_fotogramas = queue.Queue(maxsize=4)
        self._t0 = 0.0
        self._offset_repro = 0.0
        self._indice_repro = -1
        self._pendientes = deque()
        self._fin_video = False
        self._fps_proxy = float(self.FPS_VISTA)
        self._proxy = None
        self._proxy_clave = None
        self._proxy_pedida = None
        self._proxy_token = 0
        self._proxy_carpeta = ""
        self._proxy_carpetas = []
        self._resultados = queue.Queue()
        self._pista = None
        self._exportando = False
        self._hilo_export = None
        self._id_latido = None
        self._id_volumen = None
        self._id_pintar = None
        self._foto_vista = None
        self._foto_tira = None
        self._imagen_actual = None

        datos = datos_video(self.ruta) or {}
        self.datos = datos
        try:
            self.duracion = max(0.0, float(datos.get("duracion") or 0.0))
        except (TypeError, ValueError):
            self.duracion = 0.0
        self.audio = bool(datos.get("audio"))
        self._minimo = (
            min(self.MIN_CORTE, self.duracion) if self.duracion > 0 else 0.0
        )
        inicio, fin = app._leer_corte_video()
        self.inicio, self.fin = self._normalizar_corte(inicio, fin)
        self.tiempo = self.inicio
        self._carpeta_trabajo = self._carpeta_nueva("lightseeai_editor_")

        self.ventana, marco = app._ventana_secundaria("Video editor")
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._construir(marco)
        self._atajos()
        self._pintar_timeline()
        self._actualizar_textos()
        self._pedir_tira()
        self._pedir_proxy()
        self._pintar_fotograma()
        try:
            self.ventana.grab_set()
        except tk.TclError:
            pass
        self._programar_latido()

    @staticmethod
    def _carpeta_nueva(prefijo, dentro=None):
        return str(Path(tempfile.mkdtemp(prefix=prefijo, dir=dentro)))

    def viva(self):
        """True si la ventana sigue abierta."""
        try:
            return bool(self.ventana.winfo_exists())
        except tk.TclError:
            return False

    def alzar(self):
        """Pone la ventana delante."""
        try:
            self.ventana.deiconify()
            self.ventana.lift()
            self.ventana.focus_force()
        except tk.TclError:
            pass

    @staticmethod
    def _texto_seg(valor):
        return f"{round(float(valor), 2):g}"

    @staticmethod
    def _formato_tiempo(seg):
        total = max(0, int(round(seg)))
        horas, resto = divmod(total, 3600)
        minutos, segundos = divmod(resto, 60)
        if horas:
            return f"{horas}:{minutos:02d}:{segundos:02d}"
        return f"{minutos}:{segundos:02d}"

    def _normalizar_corte(self, inicio, fin):
        dur = self.duracion
        if dur <= 0:
            return 0.0, 0.0
        minimo = self._minimo
        try:
            ini = float(inicio or 0.0)
        except (TypeError, ValueError):
            ini = 0.0
        ini = min(max(0.0, ini), dur)
        try:
            f = float(fin or 0.0)
        except (TypeError, ValueError):
            f = 0.0
        if f <= 0 or f >= dur or f <= ini:
            f = dur
        if f - ini < minimo:
            ini = max(0.0, min(ini, dur - minimo))
            f = min(dur, ini + minimo)
        return ini, f

    def _leer_vol(self, variable, defecto):
        try:
            valor = variable.get()
        except (tk.TclError, ValueError):
            valor = defecto
        return self.app._volumen_ajuste(valor, defecto)

    def _construir(self, marco):
        cuerpo = tk.Frame(marco, bg=TARJETA)
        cuerpo.grid(row=2, column=0, sticky="nsew")
        cuerpo.columnconfigure(1, weight=1)

        izq = tk.Frame(cuerpo, bg=TARJETA)
        izq.grid(row=0, column=0, sticky="n", padx=(0, 14))
        self.lienzo_vista = tk.Canvas(
            izq, width=self.ANCHO_VISTA, height=self.ALTO_VISTA,
            bg=TARJETA_ALT, highlightthickness=1, highlightbackground=BORDE,
            bd=0,
        )
        self.lienzo_vista.pack()
        self.etiqueta_tiempo = tk.Label(
            izq, text="", bg=TARJETA, fg=TEXTO, font=(FUENTE, 9), anchor="w",
        )
        self.etiqueta_tiempo.pack(fill="x", pady=(8, 0))
        fila_play = tk.Frame(izq, bg=TARJETA)
        fila_play.pack(fill="x", pady=(6, 0))
        self.boton_play = ttk.Button(
            fila_play, text="Play", style="Acento.TButton",
            command=self.alternar_reproduccion,
        )
        self.boton_play.pack(side="left")
        self.etiqueta_estado = tk.Label(
            fila_play, text="", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), anchor="w", justify="left", wraplength=150,
        )
        self.etiqueta_estado.pack(side="left", padx=(8, 0))
        tk.Label(
            izq,
            text="Space: play / pause · ← →: 0.1 s · Shift+← →: 1 s\n"
                 "I: cut start · O: cut end",
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8),
            justify="left", anchor="w",
        ).pack(fill="x", pady=(8, 0))

        der = tk.Frame(cuerpo, bg=TARJETA)
        der.grid(row=0, column=1, sticky="nw")
        self.lienzo_tira = tk.Canvas(
            der, width=self.ANCHO_TIRA, height=self.ALTO_LIENZO,
            bg=TARJETA_ALT, highlightthickness=1, highlightbackground=BORDE,
            bd=0, cursor="hand2",
        )
        self.lienzo_tira.pack(anchor="w")
        self.lienzo_tira.bind("<ButtonPress-1>", self._pulsar_tira)
        self.lienzo_tira.bind("<B1-Motion>", self._mover_tira)
        self.lienzo_tira.bind("<ButtonRelease-1>", self._soltar_tira)
        self.etiqueta_corte = tk.Label(
            der, text="", bg=TARJETA, fg=TEXTO, font=(FUENTE, 9), anchor="w",
        )
        self.etiqueta_corte.pack(fill="x", pady=(8, 0))

        nombres = ["None"] + [nombre for nombre, _ruta in pistas_musica()]
        fila_mus = tk.Frame(der, bg=TARJETA)
        fila_mus.pack(fill="x", pady=(10, 0))
        tk.Label(
            fila_mus, text="Music", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 9),
        ).pack(side="left")
        actual = str(self.app.var_musica.get() or "None")
        self.var_musica = tk.StringVar(
            value=actual if actual in nombres else "None"
        )
        self.combo_musica = ttk.Combobox(
            fila_mus, textvariable=self.var_musica, state="readonly",
            width=16, values=nombres,
        )
        self.combo_musica.pack(side="left", padx=(8, 0))
        self.combo_musica.bind("<<ComboboxSelected>>", self._cambiar_musica)
        self.boton_pista = ttk.Button(
            fila_mus, text="Play track", command=self.alternar_pista,
        )
        self.boton_pista.pack(side="left", padx=(8, 0))
        if not self._musica():
            self.boton_pista.state(["disabled"])

        fila_vol = tk.Frame(der, bg=TARJETA)
        fila_vol.pack(fill="x", pady=(10, 0))
        self.var_vol_musica = tk.IntVar(value=self._leer_vol(
            self.app.var_vol_musica, 100
        ))
        self.var_vol_original = tk.IntVar(value=self._leer_vol(
            self.app.var_vol_original, 50
        ))
        tk.Label(
            fila_vol, text="Music volume", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 9),
        ).pack(side="left")
        self.escala_musica = self._escala_volumen(
            fila_vol, self.var_vol_musica
        )
        self.escala_musica.pack(side="left", padx=(8, 6))
        self.etiqueta_vol_musica = tk.Label(
            fila_vol, text=f"{self.var_vol_musica.get()}%", bg=TARJETA,
            fg=TEXTO_SUAVE, width=5, anchor="w", font=(FUENTE, 8),
        )
        self.etiqueta_vol_musica.pack(side="left")
        tk.Label(
            fila_vol, text="Original volume", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 9),
        ).pack(side="left", padx=(14, 0))
        self.escala_original = self._escala_volumen(
            fila_vol, self.var_vol_original
        )
        self.escala_original.pack(side="left", padx=(8, 6))
        self.etiqueta_vol_original = tk.Label(
            fila_vol, text=(
                f"{self.var_vol_original.get()}%" if self.audio
                else "no sound"
            ),
            bg=TARJETA, fg=TEXTO_SUAVE, width=7, anchor="w",
            font=(FUENTE, 8),
        )
        self.etiqueta_vol_original.pack(side="left")
        if not self.audio:
            self.escala_original.configure(state="disabled")

        fila_exp = tk.Frame(der, bg=TARJETA)
        fila_exp.pack(fill="x", pady=(14, 0))
        self.boton_export = ttk.Button(
            fila_exp, text="Export", style="Acento.TButton",
            command=self.exportar,
        )
        self.boton_export.pack(side="left")
        ttk.Button(
            fila_exp, text="Close", command=self.cerrar,
        ).pack(side="right")
        tk.Label(
            fila_exp,
            text="Export saves a 1080 × 1920 Reel with this cut, "
                 "music and volumes.",
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8),
            justify="left", wraplength=380,
        ).pack(side="left", padx=(10, 0))

    def _escala_volumen(self, padre, variable):
        return tk.Scale(
            padre, from_=0, to=100, orient="horizontal", variable=variable,
            showvalue=0, length=150, width=12, sliderlength=18,
            sliderrelief="flat", bg=ACENTO_CLARO, fg=TEXTO,
            troughcolor="#060d18", bd=0, highlightthickness=0,
            activebackground=ACENTO_CLARO, command=self._mover_volumen,
        )

    def _atajos(self):
        ventana = self.ventana
        ventana.bind("<space>", self._atajo_play)
        ventana.bind("<Left>", lambda e: self._atajo_mover(e, -0.1))
        ventana.bind("<Right>", lambda e: self._atajo_mover(e, 0.1))
        ventana.bind("<Shift-Left>", lambda e: self._atajo_mover(e, -1.0))
        ventana.bind("<Shift-Right>", lambda e: self._atajo_mover(e, 1.0))
        for tecla in ("<KeyPress-i>", "<KeyPress-I>"):
            ventana.bind(tecla, self._atajo_inicio)
        for tecla in ("<KeyPress-o>", "<KeyPress-O>"):
            ventana.bind(tecla, self._atajo_fin)
        ventana.bind("<Escape>", self._atajo_cerrar)

    def _clase_foco(self, evento=None):
        try:
            if evento is not None and evento.widget is not None:
                foco = evento.widget.winfo_toplevel().focus_get()
            else:
                foco = self.ventana.focus_get()
            return str(foco.winfo_class()) if foco is not None else ""
        except (KeyError, tk.TclError):
            return ""

    def _atajo_play(self, evento=None):
        if self._clase_foco(evento) in (
            self.CAMPOS_TEXTO + self.CAMPOS_BOTON
        ):
            return None
        self.alternar_reproduccion()
        return "break"

    def _atajo_mover(self, evento, delta):
        if self._clase_foco(evento) in self.CAMPOS_TEXTO:
            return None
        self.mover(delta)
        return "break"

    def _atajo_inicio(self, evento=None):
        if self._clase_foco(evento) in self.CAMPOS_TEXTO:
            return None
        self.marcar_inicio()
        return "break"

    def _atajo_fin(self, evento=None):
        if self._clase_foco(evento) in self.CAMPOS_TEXTO:
            return None
        self.marcar_fin()
        return "break"

    def _atajo_cerrar(self, _evento=None):
        self.cerrar()
        return "break"

    def _x(self, tiempo):
        if self.duracion <= 0:
            return 0.0
        return max(
            0.0,
            min(self.ANCHO_TIRA, tiempo / self.duracion * self.ANCHO_TIRA),
        )

    def _t(self, x):
        if self.duracion <= 0:
            return 0.0
        return max(0.0, min(self.duracion, x / self.ANCHO_TIRA * self.duracion))

    def _pintar_timeline(self):
        if not self.viva():
            return
        lienzo = self.lienzo_tira
        lienzo.delete("all")
        alto = self.ALTO_TIRA
        if self._foto_tira is not None:
            lienzo.create_image(0, 0, image=self._foto_tira, anchor="nw")
        else:
            lienzo.create_text(
                self.ANCHO_TIRA // 2, alto // 2, text="Loading frames…",
                fill=TEXTO_SUAVE, font=(FUENTE, 8),
            )
        xi, xf = self._x(self.inicio), self._x(self.fin)
        for x0, x1 in ((0, xi), (xf, self.ANCHO_TIRA)):
            if x1 - x0 > 0.5:
                lienzo.create_rectangle(
                    x0, 0, x1, alto, fill="#000000", stipple="gray50",
                    outline="",
                )
        lienzo.create_rectangle(xi, 1, xf, alto - 1, outline=CIAN, width=2)
        for x in range(0, self.ANCHO_TIRA + 1, 48):
            lienzo.create_line(x, alto, x, alto + 4, fill=BORDE)
        for indice, fraccion in enumerate((0, 0.25, 0.5, 0.75, 1)):
            x = fraccion * self.ANCHO_TIRA
            tiempo = fraccion * self.duracion
            anclaje = (
                "nw" if indice == 0 else ("ne" if indice == 4 else "n")
            )
            dx = 2 if indice == 0 else (-2 if indice == 4 else 0)
            lienzo.create_text(
                x + dx, alto + 6, text=self._formato_tiempo(tiempo),
                fill=TEXTO_SUAVE, font=(FUENTE, 8), anchor=anclaje,
            )
        for posicion in (self.inicio, self.fin):
            cx = min(max(self._x(posicion), 5), self.ANCHO_TIRA - 5)
            lienzo.create_rectangle(
                cx - 4, 10, cx + 4, alto - 10, fill=CIAN, outline="",
            )
            lienzo.create_line(cx - 1, 16, cx - 1, alto - 16, fill=ACENTO_TEXTO)
            lienzo.create_line(cx + 2, 16, cx + 2, alto - 16, fill=ACENTO_TEXTO)
        xp = self._x(self.tiempo)
        lienzo.create_line(xp, 0, xp, alto + 4, fill="#ffd166", width=2)

    def _actualizar_textos(self):
        if not self.viva():
            return
        self.etiqueta_tiempo.configure(
            text=f"{self._texto_seg(self.tiempo)} s / "
                 f"{self._texto_seg(self.duracion)} s"
        )
        largo = max(0.0, self.fin - self.inicio)
        texto = (
            f"Start {self._texto_seg(self.inicio)} s · "
            f"End {self._texto_seg(self.fin)} s · "
            f"Cut {self._texto_seg(largo)} s"
        )
        if largo > 90:
            texto += "  (longer than 90 s)"
        self.etiqueta_corte.configure(
            text=texto, fg=AVISO if largo > 90 else TEXTO
        )
        self.boton_play.configure(text="Pause" if self._repro else "Play")

    def _pulsar_tira(self, evento):
        if self.duracion <= 0:
            return
        x = self.lienzo_tira.canvasx(evento.x)
        xi, xf = self._x(self.inicio), self._x(self.fin)
        dist_i, dist_f = abs(x - xi), abs(x - xf)
        if min(dist_i, dist_f) <= 10:
            if dist_i == dist_f:
                self._arrastre = "inicio" if x < (xi + xf) / 2 else "fin"
            else:
                self._arrastre = "inicio" if dist_i < dist_f else "fin"
        else:
            self._arrastre = "cabezal"
        self._detener_repro()
        if self._arrastre == "cabezal":
            self.tiempo = self._t(x)
            self._actualizar_textos()
            self._pintar_timeline()
            self._programar_pintar(0)

    def _mover_tira(self, evento):
        if not self._arrastre or self.duracion <= 0:
            return
        t = self._t(self.lienzo_tira.canvasx(evento.x))
        if self._arrastre == "inicio":
            self.inicio = max(0.0, min(t, self.fin - self._minimo))
        elif self._arrastre == "fin":
            self.fin = min(
                self.duracion, max(self.inicio + self._minimo, t)
            )
        else:
            self.tiempo = t
            self._programar_pintar(120)
        self._actualizar_textos()
        self._pintar_timeline()

    def _soltar_tira(self, _evento=None):
        if not self._arrastre:
            return
        cual = self._arrastre
        self._arrastre = ""
        if cual in ("inicio", "fin"):
            self._cambiar_corte()
        elif cual == "cabezal":
            self._programar_pintar(0)

    def _aplicar_corte_app(self):
        """Pasa el corte del editor a los campos de la ventana principal."""
        self.app.var_video_inicio.set(self._texto_seg(self.inicio))
        if self.duracion > 0 and self.fin >= self.duracion - 0.05:
            self.app.var_video_fin.set("0")
        else:
            self.app.var_video_fin.set(self._texto_seg(self.fin))
        self.app._guardar_ajustes()

    def _cambiar_corte(self):
        """Guarda el corte nuevo, redibuja y prepara la vista previa."""
        if self.tiempo < self.inicio or self.tiempo > self.fin:
            self.tiempo = self.inicio
        self._aplicar_corte_app()
        self._actualizar_textos()
        self._pintar_timeline()
        self._programar_pintar(0)
        self._pedir_proxy()

    def mover(self, delta):
        """Mueve el cabezal ``delta`` segundos."""
        if self.duracion <= 0:
            return
        self._detener_repro()
        self.tiempo = max(
            0.0, min(self.duracion, self.tiempo + float(delta))
        )
        self._actualizar_textos()
        self._pintar_timeline()
        self._programar_pintar(0)

    def marcar_inicio(self):
        """Tecla I: el corte empieza en el cabezal."""
        self._detener_repro()
        self.inicio = max(0.0, min(self.tiempo, self.fin - self._minimo))
        self._cambiar_corte()

    def marcar_fin(self):
        """Tecla O: el corte termina en el cabezal."""
        self._detener_repro()
        self.fin = min(
            self.duracion, max(self.inicio + self._minimo, self.tiempo)
        )
        self._cambiar_corte()

    def _musica(self):
        nombre = str(self.var_musica.get() or "None")
        return nombre if ruta_musica(nombre) else ""

    def _cambiar_musica(self, _evento=None):
        self._parar_pista()
        self._detener_repro()
        nombre = str(self.var_musica.get() or "None")
        if not ruta_musica(nombre):
            nombre = "None"
        self.var_musica.set(nombre)
        self.app.var_musica.set(nombre)
        self.app._guardar_ajustes()
        self.app._refrescar_vista_video()
        if self._musica():
            self.boton_pista.state(["!disabled"])
        else:
            self.boton_pista.state(["disabled"])
        self._pedir_proxy()

    def alternar_pista(self):
        """Play track: suena la pista libre sola; otra vez, se para."""
        if self._pista is not None:
            self._parar_pista()
            return
        nombre = self._musica()
        ruta = ruta_musica(nombre) if nombre else ""
        if not ruta:
            return
        programa = ffplay()
        if not programa:
            messagebox.showinfo(
                "Play track",
                "Sound needs ffplay. Press «Download ffmpeg» in LightSeeAI, "
                "or install ffmpeg or put ffplay.exe on the PATH.",
            )
            return
        try:
            self._pista = subprocess.Popen(
                [programa, "-nodisp", "-autoexit", "-loglevel", "quiet", ruta],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=BANDERA if os.name == "nt" else 0,
            )
        except OSError:
            self._pista = None
            messagebox.showinfo(
                "Play track", "The track could not be played."
            )
            return
        self.boton_pista.configure(text="Stop track")

    def _parar_pista(self):
        proceso = self._pista
        self._pista = None
        if proceso is not None:
            try:
                if proceso.poll() is None:
                    proceso.terminate()
            except OSError:
                pass
        if self.viva():
            self.boton_pista.configure(text="Play track")

    def _mover_volumen(self, _valor=None):
        if not self.viva():
            return
        self.etiqueta_vol_musica.configure(
            text=f"{self._leer_vol(self.var_vol_musica, 100)}%"
        )
        if self.audio:
            self.etiqueta_vol_original.configure(
                text=f"{self._leer_vol(self.var_vol_original, 50)}%"
            )
        if self._id_volumen is not None:
            try:
                self.app.raiz.after_cancel(self._id_volumen)
            except tk.TclError:
                pass
        self._id_volumen = self.app.raiz.after(350, self._aplicar_volumen)

    def _aplicar_volumen(self):
        """Pasa los volúmenes a la ventana principal y rehace la mezcla."""
        self._id_volumen = None
        if self._cerrado:
            return
        vol_m = self._leer_vol(self.var_vol_musica, 100)
        vol_o = self._leer_vol(self.var_vol_original, 50)
        self.app.var_vol_musica.set(vol_m)
        if self.audio:
            self.app.var_vol_original.set(vol_o)
        self.app._guardar_ajustes()
        self._pedir_proxy()

    def _aspecto(self):
        app = self.app
        try:
            borde = bool(app.var_borde.get())
        except tk.TclError:
            borde = False
        try:
            firma = (
                app.entrada_firma.get().strip() if app.var_firma.get() else ""
            )
        except tk.TclError:
            firma = ""
        try:
            posicion = app._posicion()
        except tk.TclError:
            posicion = "abajo_derecha"
        try:
            estilo = dict(app._estilo_firma())
        except tk.TclError:
            estilo = {}
        try:
            marco = {
                "tipo": marco_efectivo(
                    app.var_marco_tipo.get(), app.var_polaroid.get()
                ),
                "grosor": app._grosor_marco(),
                "color": app._color_borde(),
            }
        except tk.TclError:
            marco = {}
        try:
            parametros = copy.deepcopy(app._transformacion(self.ruta))
        except Exception:  # noqa: BLE001 - sin edición si falla
            parametros = normalizar_edicion({})
        return {
            "borde": borde, "firma": firma, "posicion": posicion,
            "estilo": estilo, "marco": marco, "parametros": parametros,
        }

    def _clave_proxy(self):
        aspecto = self._aspecto()
        try:
            sello = Path(self.ruta).stat().st_mtime_ns
        except OSError:
            sello = 0
        return (
            self.ruta, sello, round(self.inicio, 3), round(self.fin, 3),
            self._musica(), self._leer_vol(self.var_vol_musica, 100),
            self._leer_vol(self.var_vol_original, 50),
            json.dumps(aspecto, sort_keys=True, default=str),
        )

    def _limpiar_trabajo(self):
        """Borra la carpeta de trabajo si el editor ya se cerró."""
        if self._cerrado:
            shutil.rmtree(self._carpeta_trabajo, ignore_errors=True)

    def _pedir_proxy(self):
        if self._cerrado or self.duracion <= 0:
            return
        clave = self._clave_proxy()
        if clave == self._proxy_pedida:
            return
        self._proxy_pedida = clave
        self._proxy_token += 1
        token = self._proxy_token
        aspecto = self._aspecto()
        datos = {
            "ruta": self.ruta, "inicio": self.inicio, "fin": self.fin,
            "musica": self._musica(),
            "vol_musica": self._leer_vol(self.var_vol_musica, 100) / 100.0,
            "vol_original": (
                self._leer_vol(self.var_vol_original, 50) / 100.0
                if self.audio else 0.5
            ),
            "aspecto": aspecto,
        }
        self.etiqueta_estado.configure(text="Preparing preview…")
        hilo = threading.Thread(
            target=self._hilo_proxy, args=(token, clave, datos), daemon=True,
        )
        self._proxy_hilo = hilo
        hilo.start()

    def _hilo_proxy(self, token, clave, datos):
        carpeta = None
        try:
            carpeta = Path(self._carpeta_nueva(
                "lightseeai_proxy_", dentro=self._carpeta_trabajo
            ))
            self._proxy_carpetas.append(str(carpeta))
            aspecto = datos["aspecto"]
            overlay, color = self.app._overlay_video(
                aspecto["borde"], aspecto["firma"], aspecto["posicion"],
                aspecto["estilo"], carpeta, marco=aspecto["marco"],
            )
            parametros = aspecto["parametros"] or {}
            cuadro = None
            giro = 0
            if edicion_video_activa(parametros):
                giro = (
                    int(normalizar_edicion(parametros).get("giro") or 0) % 360
                )
                cuadro = (
                    lambda imagen, p=parametros: editar_cuadro_video(imagen, p)
                )
            musica = ruta_musica(datos["musica"]) or ""
            archivo = preparar_video(
                datos["ruta"], carpeta, overlay=overlay, fondo=color,
                desde=datos["inicio"], hasta=datos["fin"], cuadro=cuadro,
                giro=giro, musica=musica,
                volumen_musica=datos["vol_musica"],
                volumen_original=datos["vol_original"],
                tamano=(self.ANCHO_VISTA, self.ALTO_VISTA),
                fps=self.FPS_VISTA,
            )
            if self._cerrado or token != self._proxy_token:
                shutil.rmtree(carpeta, ignore_errors=True)
                self._limpiar_trabajo()
                return
            self._resultados.put(
                ("proxy", token, clave, str(archivo), str(carpeta))
            )
        except Exception as error:  # noqa: BLE001 - se muestra en el editor
            if carpeta is not None:
                shutil.rmtree(carpeta, ignore_errors=True)
            self._limpiar_trabajo()
            if not self._cerrado and token == self._proxy_token:
                self._resultados.put(
                    ("error_proxy", token, clave, mensaje_claro(error))
                )

    def _pedir_tira(self):
        def tarea():
            try:
                ruta = tira_fotogramas(
                    self.ruta, self.FOTOGRAMAS, self.ALTO_TIRA,
                    self.ANCHO_TIRA // self.FOTOGRAMAS,
                )
            except Exception:  # noqa: BLE001 - la tira es opcional
                ruta = None
            if not self._cerrado:
                self._resultados.put(("tira", str(ruta) if ruta else ""))
        hilo = threading.Thread(target=tarea, daemon=True)
        self._hilo_tira = hilo
        hilo.start()

    def _cargar_tira(self, ruta):
        if not ruta:
            return
        try:
            with Image.open(ruta) as abierta:
                imagen = abierta.convert("RGB")
        except (OSError, UnidentifiedImageError):
            return
        self._foto_tira = ImageTk.PhotoImage(imagen)
        self._pintar_timeline()

    def _atender_resultado(self):
        while True:
            try:
                resultado = self._resultados.get_nowait()
            except queue.Empty:
                break
            if not isinstance(resultado, tuple) or not resultado:
                continue
            tipo = resultado[0]
            if tipo == "tira":
                self._cargar_tira(resultado[1])
            elif tipo == "proxy":
                _, token, clave, archivo, carpeta = resultado
                if (self._cerrado or token != self._proxy_token
                        or clave != self._proxy_pedida):
                    shutil.rmtree(carpeta, ignore_errors=True)
                    continue
                self._usar_proxy(clave, archivo, carpeta)
            elif tipo == "error_proxy":
                _, token, clave, error = resultado
                if self._cerrado or token != self._proxy_token:
                    continue
                self._proxy = None
                self._proxy_clave = None
                if self._proxy_pedida == clave:
                    self._proxy_pedida = None
                self.etiqueta_estado.configure(
                    text="Preview failed: " + str(error)[:80]
                )
                self._querer_play = False
            elif tipo == "exportado":
                self._export_terminado(resultado[1], resultado[2])

    def _usar_proxy(self, clave, archivo, carpeta):
        seguir = self._repro or self._querer_play
        if self._repro:
            self._detener_repro()
        vieja = self._proxy_carpeta
        self._proxy = Path(archivo)
        self._proxy_clave = clave
        self._proxy_carpeta = carpeta
        if vieja and vieja != carpeta:
            shutil.rmtree(vieja, ignore_errors=True)
        self.etiqueta_estado.configure(
            text="Preview ready · real mix (234 × 416)"
        )
        if seguir:
            self._querer_play = False
            self._iniciar_repro()
        else:
            self._programar_pintar(0)

    def _programar_latido(self):
        if self._cerrado and not self._exportando:
            return
        try:
            self._id_latido = self.app.raiz.after(50, self._latido)
        except tk.TclError:
            self._id_latido = None

    def _latido(self):
        self._id_latido = None
        if self._cerrado and not self._exportando:
            return
        if not self.viva():
            self._cerrado = True
            self._detener_repro()
            self._parar_pista()
            self._proxy_token += 1
            return
        self._programar_latido()
        self._atender_resultado()
        if not self.viva():
            return
        if self._pista is not None and self._pista.poll() is not None:
            self._pista = None
            self.boton_pista.configure(text="Play track")
        if self._repro:
            self._avanzar_repro()

    def _programar_pintar(self, retraso=0):
        if self._cerrado:
            return
        if self._id_pintar is not None:
            try:
                self.app.raiz.after_cancel(self._id_pintar)
            except tk.TclError:
                pass
        try:
            self._id_pintar = self.app.raiz.after(
                max(0, int(retraso)), self._pintar_ahora
            )
        except tk.TclError:
            self._id_pintar = None

    def _pintar_ahora(self):
        self._id_pintar = None
        self._pintar_fotograma()

    def _pintar_fotograma(self):
        if self._cerrado or self._repro or self.duracion <= 0:
            return
        ruta_img = None
        proxy = self._proxy
        if (
            proxy is not None and Path(proxy).is_file()
            and self._proxy_clave == self._clave_proxy()
            and self.inicio - 0.001 <= self.tiempo <= self.fin + 0.001
        ):
            largo = max(0.0, self.fin - self.inicio)
            offset = min(
                max(0.0, self.tiempo - self.inicio), max(0.0, largo - 0.05)
            )
            ruta_img = fotograma(proxy, offset)
        if not ruta_img:
            ruta_img = fotograma(self.ruta, self.tiempo)
        if not ruta_img:
            return
        try:
            with Image.open(ruta_img) as abierta:
                imagen = abierta.convert("RGB")
        except (OSError, UnidentifiedImageError):
            return
        if imagen.size != (self.ANCHO_VISTA, self.ALTO_VISTA):
            imagen = ImageOps.fit(
                imagen, (self.ANCHO_VISTA, self.ALTO_VISTA),
                Image.Resampling.LANCZOS,
            )
        self._mostrar_imagen(imagen)

    def _mostrar_imagen(self, imagen):
        self._imagen_actual = imagen
        self._foto_vista = ImageTk.PhotoImage(imagen)
        self.lienzo_vista.delete("all")
        self.lienzo_vista.create_image(
            0, 0, image=self._foto_vista, anchor="nw"
        )

    def _mostrar_rgb(self, datos):
        try:
            imagen = Image.frombytes(
                "RGB", (self.ANCHO_VISTA, self.ALTO_VISTA), datos
            )
        except ValueError:
            return
        self._mostrar_imagen(imagen)

    def alternar_reproduccion(self):
        """Play / Pause: reproduce el corte con la mezcla real."""
        if self._repro:
            self._detener_repro()
            self._programar_pintar(0)
            return
        if self.duracion <= 0:
            return
        self._detener_repro()
        self._parar_pista()
        clave = self._clave_proxy()
        if self._proxy is None or self._proxy_clave != clave:
            self._querer_play = True
            self.etiqueta_estado.configure(text="Preparing preview…")
            if self._proxy_pedida != clave:
                self._pedir_proxy()
            return
        self._iniciar_repro()

    def _iniciar_repro(self):
        self._querer_play = False
        if self._proxy is None or not Path(self._proxy).is_file():
            return
        if self.tiempo < self.inicio or self.tiempo >= self.fin - 0.02:
            self.tiempo = self.inicio
        proxy = Path(self._proxy)
        largo = max(0.0, self.fin - self.inicio)
        offset = min(
            max(0.0, self.tiempo - self.inicio), max(0.0, largo - 0.02)
        )
        self._parar_pista()
        self._repro = True
        self._token_repro += 1
        token = self._token_repro
        self._t0 = time.monotonic()
        self._offset_repro = offset
        self._indice_repro = -1
        self._pendientes = deque()
        self._fin_video = False
        self._fps_proxy = float(self.FPS_VISTA)
        self._cola_fotogramas = queue.Queue(maxsize=4)
        hilo = threading.Thread(
            target=self._hilo_leer,
            args=(token, str(proxy), offset, self._cola_fotogramas),
            daemon=True,
        )
        self._hilo_repro = hilo
        hilo.start()
        self._sonido_actual = self._lanzar_sonido(proxy, offset)
        if self.viva():
            self.boton_play.configure(text="Pause")
            if not (self.audio or self._musica()):
                texto = "Playing"
            elif self._sonido_actual is not None:
                texto = "Playing (real mix)"
            else:
                texto = "Playing without sound (ffplay not found)"
            self.etiqueta_estado.configure(text=texto)

    def _lanzar_sonido(self, proxy, offset):
        programa = ffplay()
        if not programa or not (self.audio or self._musica()):
            return None
        orden = [programa, "-nodisp", "-autoexit", "-loglevel", "quiet"]
        if offset > 0.01:
            orden += ["-ss", f"{offset:.3f}"]
        orden += [str(proxy)]
        try:
            return subprocess.Popen(
                orden, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=BANDERA if os.name == "nt" else 0,
            )
        except OSError:
            return None

    def _hilo_leer(self, token, ruta, offset, cola):
        programa = hallar_ffmpeg()
        if not programa:
            try:
                cola.put((token, -1, None), timeout=0.2)
            except queue.Full:
                pass
            return
        tamano = self.ANCHO_VISTA * self.ALTO_VISTA * 3
        orden = [programa, "-hide_banner", "-loglevel", "error"]
        if offset > 0.01:
            orden += ["-ss", f"{offset:.3f}"]
        orden += ["-i", ruta, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        proceso = None
        try:
            proceso = subprocess.Popen(
                orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=BANDERA if os.name == "nt" else 0,
            )
            self._proceso_video = proceso
            indice = 0
            while True:
                datos = proceso.stdout.read(tamano)
                if not datos or len(datos) < tamano:
                    break
                while (not self._cerrado and self._repro
                       and self._token_repro == token):
                    try:
                        cola.put((token, indice, datos), timeout=0.2)
                        break
                    except queue.Full:
                        continue
                if (self._cerrado or not self._repro
                        or self._token_repro != token):
                    break
                indice += 1
        except (OSError, ValueError):
            pass
        finally:
            if proceso is not None:
                try:
                    if proceso.poll() is None:
                        proceso.terminate()
                except OSError:
                    pass
                try:
                    proceso.stdout.close()
                except (OSError, AttributeError):
                    pass
            try:
                cola.put_nowait((token, -1, None))
            except queue.Full:
                pass

    def _detener_repro(self):
        estaba = self._repro
        self._repro = False
        self._token_repro += 1
        self._querer_play = False
        self._pendientes.clear()
        self._fin_video = False
        proceso = self._proceso_video
        self._proceso_video = None
        if proceso is not None:
            try:
                if proceso.poll() is None:
                    proceso.terminate()
            except OSError:
                pass
        sonido = self._sonido_actual
        self._sonido_actual = None
        if sonido is not None:
            try:
                if sonido.poll() is None:
                    sonido.terminate()
            except OSError:
                pass
        if self.viva():
            try:
                self.boton_play.configure(text="Play")
                if estaba:
                    self.etiqueta_estado.configure(
                        text="Paused · preview ready"
                    )
            except tk.TclError:
                pass

    def _avanzar_repro(self):
        transcurrido = time.monotonic() - self._t0
        largo = max(0.0, self.fin - self.inicio)
        offset = self._offset_repro + transcurrido
        if offset >= largo - 0.0001:
            self._terminar_repro()
            return
        self.tiempo = min(self.fin, self.inicio + offset)
        deseado = int(transcurrido * self._fps_proxy)
        # Keep the frames that are ahead: they are shown when their time
        # comes. Only the frames up to «deseado» leave the buffer.
        while len(self._pendientes) < self.FOTOGRAMAS and not self._fin_video:
            try:
                token, indice, datos = self._cola_fotogramas.get_nowait()
            except queue.Empty:
                break
            if token != self._token_repro:
                continue
            if datos is None:
                self._fin_video = True
                break
            self._pendientes.append((indice, datos))
        ultimo = None
        while self._pendientes and self._pendientes[0][0] <= deseado:
            ultimo = self._pendientes.popleft()
        if ultimo is not None and ultimo[0] != self._indice_repro:
            self._indice_repro = ultimo[0]
            self._mostrar_rgb(ultimo[1])
        self._actualizar_textos()
        self._pintar_timeline()
        if self._fin_video and not self._pendientes:
            self._terminar_repro()

    def _terminar_repro(self):
        self.tiempo = self.fin
        self._detener_repro()
        if self.viva():
            self.etiqueta_estado.configure(
                text="Preview ready · real mix (234 × 416)"
            )
        self._actualizar_textos()
        self._pintar_timeline()
        self._programar_pintar(0)

    def exportar(self):
        """Export: pide el archivo y hace el Reel final de 1080 × 1920."""
        if self._exportando or self.duracion <= 0:
            return
        self._detener_repro()
        self._parar_pista()
        if self._id_volumen is not None:
            try:
                self.app.raiz.after_cancel(self._id_volumen)
            except tk.TclError:
                pass
            self._id_volumen = None
        self._aplicar_volumen()
        self._aplicar_corte_app()
        nombre = Path(self.ruta).stem + "_reel.mp4"
        destino = filedialog.asksaveasfilename(
            parent=self.ventana, title="Export Reel", defaultextension=".mp4",
            initialfile=nombre, filetypes=[["MP4 video", "*.mp4"]],
        )
        if not destino:
            return
        destino = str(destino)
        if not destino.lower().endswith(".mp4"):
            destino += ".mp4"
        aspecto = self._aspecto()
        datos = {
            "ruta": self.ruta, "inicio": self.inicio, "fin": self.fin,
            "duracion": self.duracion, "musica": self._musica(),
            "vol_musica": self._leer_vol(self.var_vol_musica, 100) / 100.0,
            "vol_original": (
                self._leer_vol(self.var_vol_original, 50) / 100.0
                if self.audio else 0.5
            ),
            "aspecto": aspecto, "destino": destino,
        }
        try:
            carpeta = Path(self._carpeta_nueva(
                "lightseeai_export_", dentro=self._carpeta_trabajo
            ))
        except OSError:
            messagebox.showerror("Export", "The Reel could not be exported.")
            return
        try:
            overlay, color = self.app._overlay_video(
                aspecto["borde"], aspecto["firma"], aspecto["posicion"],
                aspecto["estilo"], carpeta, marco=aspecto["marco"],
            )
        except Exception:  # noqa: BLE001 - el video sale sin marco
            overlay, color = None, "#000000"
        datos["overlay"] = overlay
        datos["color"] = color
        datos["carpeta"] = str(carpeta)
        self._exportando = True
        self.boton_export.state(["disabled"])
        self.etiqueta_estado.configure(text="Exporting…")
        hilo = threading.Thread(
            target=self._hilo_exportar, args=(datos,), daemon=True
        )
        self._hilo_export = hilo
        hilo.start()

    def _hilo_exportar(self, datos):
        carpeta = Path(datos["carpeta"])
        destino = ""
        error = ""
        try:
            aspecto = datos["aspecto"]
            parametros = aspecto.get("parametros") or {}
            cuadro = None
            giro = 0
            if edicion_video_activa(parametros):
                giro = (
                    int(normalizar_edicion(parametros).get("giro") or 0) % 360
                )
                cuadro = (
                    lambda imagen, p=parametros: editar_cuadro_video(imagen, p)
                )
            musica = ruta_musica(datos["musica"]) or ""
            archivo = preparar_video(
                datos["ruta"], carpeta, overlay=datos.get("overlay"),
                fondo=datos.get("color") or "#000000",
                desde=datos["inicio"], hasta=datos["fin"],
                cuadro=cuadro, giro=giro, musica=musica,
                volumen_musica=datos["vol_musica"],
                volumen_original=datos["vol_original"],
            )
            final = Path(datos["destino"])
            final.parent.mkdir(parents=True, exist_ok=True)
            if final.exists():
                final.unlink()
            shutil.move(str(archivo), str(final))
            destino = str(final)
        except Exception as exc:  # noqa: BLE001 - se muestra al terminar
            error = mensaje_claro(exc) or str(exc)
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)
            self._limpiar_trabajo()
        self._resultados.put(("exportado", destino, error))

    def _export_terminado(self, destino, error):
        self._exportando = False
        self._hilo_export = None
        if self.viva():
            self.boton_export.state(["!disabled"])
            self.etiqueta_estado.configure(
                text="Exported" if destino and not error else "Preview ready"
            )
        if error:
            messagebox.showerror("Export", error)
        elif destino:
            messagebox.showinfo("Export", f"Reel exported:\n{destino}")

    def cerrar(self):
        """Cierra el editor: aplica corte y volúmenes y refresca la vista."""
        if self._cerrado:
            return
        self._aplicar_corte_app()
        if self._id_volumen is not None:
            try:
                self.app.raiz.after_cancel(self._id_volumen)
            except tk.TclError:
                pass
            self._id_volumen = None
            self.app.var_vol_musica.set(
                self._leer_vol(self.var_vol_musica, 100)
            )
            if self.audio:
                self.app.var_vol_original.set(
                    self._leer_vol(self.var_vol_original, 50)
                )
        self._detener_repro()
        self._parar_pista()
        if self._id_pintar is not None:
            try:
                self.app.raiz.after_cancel(self._id_pintar)
            except tk.TclError:
                pass
            self._id_pintar = None
        self._cerrado = True
        self._proxy_token += 1
        self._proxy_pedida = None
        if self._id_latido is not None and not self._exportando:
            try:
                self.app.raiz.after_cancel(self._id_latido)
            except tk.TclError:
                pass
            self._id_latido = None
        for carpeta in list(self._proxy_carpetas) + [self._carpeta_trabajo]:
            shutil.rmtree(carpeta, ignore_errors=True)
        self._proxy_carpetas = []
        try:
            self.ventana.grab_release()
        except tk.TclError:
            pass
        try:
            self.ventana.destroy()
        except tk.TclError:
            pass
        if getattr(self.app, "_ventana_editor_video", None) is self:
            self.app._ventana_editor_video = None
        self.app._guardar_ajustes()
        self.app._refrescar_vista_video()
        if self._exportando:
            self._programar_latido()
        try:
            if self._hilos_vivos():
                self.app.raiz.after(100, self._soltar_cuando_terminen)
        except tk.TclError:
            pass

    def _hilos_vivos(self):
        return any(
            hilo is not None and hilo.is_alive()
            for hilo in (
                self._proxy_hilo, self._hilo_repro, self._hilo_tira,
                self._hilo_export,
            )
        )

    def _soltar_cuando_terminen(self):
        """Mantiene vivo el editor hasta que sus hilos acaban (en el hilo Tk)."""
        if self._hilos_vivos():
            try:
                self.app.raiz.after(100, self._soltar_cuando_terminen)
            except tk.TclError:
                pass
        elif self._cerrado:
            shutil.rmtree(self._carpeta_trabajo, ignore_errors=True)


class App:
    def __init__(self, raiz, fotos_iniciales=None):
        self.raiz = raiz
        self._escala = escala_dpi(raiz)
        self._registrar_identidad()
        self.cliente = None
        self.cuenta = ""
        self.fotos = []
        self._miniaturas = {}
        self.ignoradas = set()
        self.publicadas = {}
        self.huellas = set()
        self._cache_huellas = {}
        self.textos_fotos = {}
        self.texto_comun = ""
        self._foto_texto = ""
        self._cargando_texto = False
        self.fallidas = set()
        self._textos_fallidos = set()
        self._reconexion_pendiente = False
        self.ultimo_post = None
        self.posts_dia = 0
        self.tope_dia = MAX_POSTS_DIA
        self.textos_guardados = []
        self._ventana_textos = None
        self._ventana_caption = None
        self._ventana_textos_fotos = None
        self._ventana_efectos = None
        self._panel_grande = None
        self._histograma_actual = None
        self._foto_vista_grande = None
        self._botones_grande = None
        self._zoom_grande = False
        self._grande_base = None
        self._grande_ruta = None
        self._grande_tam = (0, 0)
        self._grande_mirando = False
        self._grande_pan = None
        self._grande_dibujo = None
        self._arrastrando_grande = False
        self._arrastre_grande_inicio = None
        self._item_grande = None
        self._texto_grande = None
        self._tam_caja_grande = (0, 0)
        self._lienzo_panel_grande = None
        self._dentro_panel_grande = None
        self._ajustar_panel_grande = None
        self.avisadas = set()
        self.rechazadas = 0
        self.cola = queue.Queue()
        self.ocupado = False
        self._actualizando = False
        self._ffmpeg_bajando = False
        self._tareas_auto_activo = bool(
            getattr(sys, "frozen", False)
            or os.environ.get("LIGHTSEEAI_TAREAS") == "1"
        )
        self._arrastre_pin = None
        self._arrastre_indices = []
        self._estados_posts_cal = {}
        self._version_nueva = ""
        self._url_version = ""
        self._url_instalador = ""
        self._tamano_instalador = 0
        self._hash_instalador = ""
        self._desde = time.time()
        self._ventana_normal = ""
        self.var_vigilar = tk.BooleanVar(value=False)
        self.var_auto = tk.BooleanVar(value=False)
        self.var_auto_hora = tk.StringVar(value="10")
        self.var_auto_destino = tk.StringVar(value=DESTINOS_AUTO[0])
        self.var_auto_dias = {
            clave: tk.BooleanVar(value=False) for clave in DIAS_AUTO
        }
        self._auto_hecho = ""
        self._auto_hechos = set()
        self._auto_saltados = set()
        self._auto_aviso = ""
        self._auto_fallido = ""
        self._auto_fallido_slot = ""
        self._motivo_auto = ""
        self._auto_intento = None
        self._auto_reintento = None
        self._auto_avisado = ""
        self._auto_conectando = False
        self._auto_conexion_espera = None
        self._cola_auto_actual = []
        self._motivo_lote = ""
        self._id_auto = None
        self._id_copia = None
        self._copia_auto = ""
        self._carpeta_copia_extra = ""
        self._copia_haciendo = False
        self._copia_pendiente = None
        self._cargando_ajustes = False
        self._asistente_visto = False
        self._ventana_asistente = None
        self._asistente_paso = 0
        self._asistente_en_revision = False
        self.etiquetas_asistente_check = {}
        self._asistente_datos = {}
        self.var_tray = tk.BooleanVar(value=False)
        self.var_inicio = tk.BooleanVar(value=bool(inicio_con_windows()))
        self._icono_tray = None
        self._saliendo = False
        self.var_carpeta = tk.StringVar(value="")
        self.var_subcarpetas = tk.BooleanVar(value=False)
        self.var_borde = tk.BooleanVar(value=True)
        self.var_firma = tk.BooleanVar(value=False)
        self.var_posicion = tk.StringVar(value="Bottom right")
        self.var_tamano = tk.StringVar(value="Small")
        self.var_letra = tk.StringVar(value="Segoe UI")
        self.var_opacidad = tk.DoubleVar(value=0.85)
        self.var_pausa = tk.IntVar(value=5)
        self.var_pausa_unidad = tk.StringVar(value="minute(s)")
        self.var_pausa_hora = tk.StringVar(value="10")
        self.var_reintentar = tk.BooleanVar(value=True)
        self.var_motor_caption = tk.StringVar(value="Auto")
        self.var_idioma_caption = tk.StringVar(value="English")
        self.var_tono_caption = tk.StringVar(value="Artistic")
        self.var_cantidades_ia = tk.StringVar(value="1")
        self.var_etiquetas_ia = tk.StringVar(value="12")
        self.transformaciones = {}
        self.var_filtro = tk.StringVar(value="None")
        self._mirando_antes = False
        self.var_zoom = tk.DoubleVar(value=1.0)
        self.var_ajustes = {
            clave: tk.DoubleVar(value=0) for clave in AJUSTES_DEFECTO
        }
        self.var_efectos = {
            clave: tk.DoubleVar(value=0) for clave in EFECTOS_DEFECTO
        }
        self.var_colores_efecto = {
            clave: tk.StringVar(value=valor)
            for clave, valor in COLORES_EFECTO.items()
        }
        self.var_preset = tk.StringVar(value="None")
        self.var_intensidad_preset = tk.DoubleVar(value=100)
        self.var_grupo_presets = tk.StringVar(value=GRUPOS_PRESET[0])
        self.var_favorito_preset = tk.BooleanVar(value=False)
        self.preset_favoritos = []
        self.var_mezcla = {
            campo: tk.DoubleVar(value=0) for campo, _texto in MEZCLA_CAMPOS
        }
        self.var_mezcla_color = tk.StringVar(value=COLORES_MEZCLA[0][1])
        self.var_gradacion = {
            "sombras": tk.StringVar(value=GRADACION_COLORES["sombras"]),
            "medios": tk.StringVar(value=GRADACION_COLORES["medios"]),
            "luces": tk.StringVar(value=GRADACION_COLORES["luces"]),
        }
        for _zona, _texto, _fuerza in ZONAS_GRADACION:
            self.var_gradacion[_fuerza] = tk.DoubleVar(value=0)
        self.var_punto_color = {
            "color": tk.StringVar(value=""),
            "tono": tk.DoubleVar(value=0),
            "saturacion": tk.DoubleVar(value=0),
            "luminancia": tk.DoubleVar(value=0),
            "rango": tk.DoubleVar(value=40),
        }
        self.var_bn = {
            campo: tk.DoubleVar(value=0) for campo in BN_DEFECTO
        }
        self._cuentagotas = ""
        self._portapapeles_edicion = None
        self.var_enderezar = tk.DoubleVar(value=0)
        self.var_perspectiva = tk.DoubleVar(value=0)
        self.var_relacion = tk.StringVar(value="Original")
        self.var_bokeh = tk.DoubleVar(value=0)
        self.var_suavizar_piel = tk.DoubleVar(value=0)
        self.var_fondo = tk.StringVar(value="Border colour")
        self.var_borde_color = tk.StringVar(value="White")
        self._borde_hex = "#ffffff"
        self.var_borde_grosor = tk.DoubleVar(value=0)
        self.var_polaroid = tk.BooleanVar(value=False)
        self.var_marco_tipo = tk.StringVar(value="Classic")
        self.var_primer_comentario = tk.StringVar(value="")
        self.var_hashtags_comentario = tk.BooleanVar(value=False)
        self.var_voz_ia = tk.BooleanVar(value=True)
        self.var_video_inicio = tk.StringVar(value="0")
        self.var_video_fin = tk.StringVar(value="0")
        self.var_musica = tk.StringVar(value="None")
        self.var_vol_musica = tk.IntVar(value=100)
        self.var_vol_original = tk.IntVar(value=50)
        self.var_cuenta_sel = tk.StringVar(value="")
        self.var_firma_logo = tk.BooleanVar(value=False)
        self.ruta_logo_firma = ""
        # Historial de Deshacer: estados completos de las fotos, el marco y la firma.
        self.historial_pila = []
        self.historial_pos = -1
        self._look_antes = None
        self._historial_fusion = None
        self._restaurando_historial = False
        self._sin_historial = 0
        self.estilos = {}
        self.estilo_defecto = ""
        self._actualizando_estilo = False
        self._actualizando_controles = False
        self._id_vista = None
        self._arrastrando_vista = False
        self._arrastre_inicio = None
        self._deslizando = False
        self._desliz_widget = None
        self._cierre_desliz = None
        self._vista_tam = None
        self._vista_base = None
        self._vista_base_pequena = None
        self._id_ajuste_vista = None
        self._alto_vista_actual = 0
        self.var_hashtags = tk.BooleanVar(value=False)
        self.var_camara = tk.BooleanVar(value=False)
        self.var_gps = tk.BooleanVar(value=False)
        self.camara_puesta = ""
        self.var_texto_ia = tk.BooleanVar(value=False)
        self._ia_lote_hilo = None
        self._ia_lote_parar = threading.Event()
        self._ia_foto_hilo = None
        self._auto_ia_cola = queue.Queue()
        self._auto_ia_pendientes = set()
        self._auto_ia_hilo = None
        self.hashtags_puestos = []
        self.var_tope = tk.StringVar(value=str(MAX_POSTS_DIA))
        self.hashtags = list(HASHTAGS_FOTOGRAFIA)
        self.nombre_hashtag = ""
        self.hashtags_por_post = 15
        self.hashtags_turno = 0
        self.export_calidad = 92
        self._ventana_hashtags = None
        self._ventana_problema = None
        self._ventana_revision = None
        self._ventana_calendario = None
        self._ventana_informe = None
        self._ventana_collage = None
        self._ventana_cuadricula = None
        self._ventana_voz = None
        self._ventana_editor_video = None
        self._cal_actual = None
        self._dia_cal_select = ""
        self._celdas_calendario = {}
        self._arrastre_cal = False
        self.cuentas = []
        self.cuenta_activa = ""
        self._destino_tanda = ""
        self._comentario_tanda = ""
        self._video_corte = (0.0, 0.0)
        self._video_marco = {}
        self._video_edicion = {}
        self._video_musica = ""
        self._video_vol_musica = None
        self._video_vol_original = None
        self._reel_parametros = {}
        self._reel_fondo = "#000000"
        self._voz_cache = ""
        self._calendario = {}
        self.detener = threading.Event()
        self._transporte_simple = False
        self._reto_espera = None
        self._conectar_espera_hasta = 0.0
        self._id_espera_conectar = None

        raiz.title("LightSeeAI")
        pantalla_ancho = raiz.winfo_screenwidth()
        pantalla_alto = raiz.winfo_screenheight()
        ancho, alto = tamano_con_escala(
            1240, 1020, self._escala, pantalla_ancho, pantalla_alto
        )
        raiz.geometry(f"{ancho}x{alto}")
        ancho_min, alto_min = tamano_con_escala(
            1150, 700, self._escala, pantalla_ancho, pantalla_alto
        )
        raiz.minsize(min(ancho_min, ancho), min(alto_min, alto))
        try:
            raiz.iconbitmap(default=str(ruta_icono()))
        except tk.TclError:
            pass

        self._crear_widgets()
        self._cargar_usuario_guardado()
        self._cargar_cuentas()
        self._cargar_ajustes()
        self._cargar_publicadas()
        self._cargar_huellas()
        self._cargar_posts()
        self._cargar_textos()
        self._cargar_borrador()
        self._cargar_estilos()
        self._cargar_calendario()
        if fotos_iniciales:
            self._agregar_rutas(fotos_iniciales)
        self._reiniciar_historial()
        self._sincronizar_tarea_auto()
        raiz.protocol("WM_DELETE_WINDOW", self._cerrar)
        raiz.bind("<Configure>", self._recordar_ventana)
        raiz.bind("<Unmap>", self._al_minimizar, add="+")
        self._id_cola = raiz.after(150, self._revisar_cola)
        self._id_carpeta = raiz.after(2000, self._revisar_carpeta)
        self._id_auto = raiz.after(15000, self._revisar_auto)
        self._id_copia = raiz.after(8000, self._revisar_copia_automatica)
        if SESSION_FILE.exists():
            raiz.after(900, lambda: self.conectar(solo_sesion=True))
        raiz.after(2500, self._revisar_version)
        self._escuchar_mostrar()

    def _px(self, valor):
        """Pixeles de diseno pasados a la escala de la pantalla."""
        return max(1, round(valor * self._escala))

    def _escuchar_mostrar(self):
        """Muestra la ventana cuando se abre otra copia de la app."""
        if not EVENTO:
            return

        def esperar():
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel32.WaitForSingleObject.argtypes = [
                    ctypes.c_void_p, ctypes.c_uint
                ]
                kernel32.WaitForSingleObject.restype = ctypes.c_uint
                while kernel32.WaitForSingleObject(EVENTO, 0xFFFFFFFF) == 0:
                    self.cola.put(("mostrar", None))
            except (OSError, AttributeError):
                pass

        threading.Thread(target=esperar, daemon=True).start()

    # ------------------------------------------------------------------ vista
    def _crear_estilos(self):
        estilo = ttk.Style(self.raiz)
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass
        estilo.configure(".", background=TARJETA, foreground=TEXTO, font=(FUENTE, 9))
        estilo.configure("TButton", background=TARJETA_ALT, foreground=TEXTO,
                         borderwidth=0, focusthickness=0, padding=(12, 7))
        estilo.map(
            "TButton",
            background=[("active", "#16324d"), ("pressed", "#1c4162"),
                        ("disabled", "#0b1828")],
            foreground=[("disabled", "#6f8da8")],
        )
        estilo.configure("Acento.TButton", background=ACENTO, foreground=ACENTO_TEXTO,
                         font=(FUENTE, 10, "bold"), padding=(18, 9))
        estilo.map(
            "Acento.TButton",
            background=[("active", ACENTO_CLARO), ("pressed", ACENTO_CLARO),
                        ("disabled", "#123847")],
            foreground=[("disabled", "#557b8c")],
        )
        # Boton grande para empezar: solo se usa cuando no hay fotos.
        estilo.configure("Grande.TButton", background=ACENTO,
                         foreground=ACENTO_TEXTO, font=(FUENTE, 12, "bold"),
                         padding=(28, 14), borderwidth=0)
        estilo.map(
            "Grande.TButton",
            background=[("active", ACENTO_CLARO), ("pressed", ACENTO_CLARO),
                        ("disabled", "#123847")],
            foreground=[("disabled", "#557b8c")],
        )
        # Botones secundarios: borde fino, sin color de accion.
        estilo.configure("Secundario.TButton", background=TARJETA, foreground=TEXTO,
                         borderwidth=1, bordercolor=BORDE, lightcolor=TARJETA,
                         darkcolor=TARJETA, padding=(12, 7), font=(FUENTE, 9))
        estilo.map(
            "Secundario.TButton",
            background=[("active", TARJETA_ALT), ("pressed", TARJETA_ALT),
                        ("disabled", "#0b1828")],
            foreground=[("disabled", "#6f8da8")],
            bordercolor=[("active", ACENTO), ("disabled", BORDE)],
        )
        # Boton de parar: solo se usa mientras la app trabaja.
        estilo.configure("Peligro.TButton", background="#2a1420",
                         foreground="#ff8a80", borderwidth=1,
                         bordercolor="#5c2a38", lightcolor="#2a1420",
                         darkcolor="#2a1420", padding=(12, 7), font=(FUENTE, 9))
        estilo.map(
            "Peligro.TButton",
            background=[("active", "#3d1c2b"), ("pressed", "#3d1c2b"),
                        ("disabled", "#1a1218")],
            foreground=[("disabled", "#6f5a62")],
        )
        estilo.configure("TEntry", fieldbackground=TARJETA_ALT, foreground=TEXTO,
                         insertcolor=TEXTO, bordercolor=BORDE, lightcolor=TARJETA_ALT,
                         darkcolor=TARJETA_ALT, padding=6)
        estilo.map("TEntry", bordercolor=[("focus", ACENTO)], lightcolor=[("focus", ACENTO)],
                   darkcolor=[("focus", ACENTO)])
        estilo.configure("TCombobox", fieldbackground=TARJETA_ALT, background=TARJETA_ALT,
                         foreground=TEXTO, arrowcolor=TEXTO_SUAVE, bordercolor=BORDE,
                         lightcolor=TARJETA_ALT, darkcolor=TARJETA_ALT, padding=4)
        estilo.map("TCombobox", fieldbackground=[("readonly", TARJETA_ALT)],
                   foreground=[("readonly", TEXTO)], bordercolor=[("focus", ACENTO)])
        estilo.configure("Pausa.TSpinbox", fieldbackground=TARJETA_ALT, background=TARJETA_ALT,
                         foreground=TEXTO, insertcolor=TEXTO, arrowcolor=TEXTO_SUAVE,
                         bordercolor=BORDE, lightcolor=TARJETA_ALT, darkcolor=TARJETA_ALT,
                         padding=4, arrowsize=10)
        estilo.map("Pausa.TSpinbox",
                   fieldbackground=[("disabled", TARJETA), ("readonly", TARJETA_ALT)],
                   foreground=[("disabled", "#4b6478")],
                   arrowcolor=[("disabled", "#334c5f")],
                   bordercolor=[("focus", ACENTO)])
        estilo.configure("Acento.Horizontal.TProgressbar", background=CIAN,
                         troughcolor="#060d18", bordercolor="#060d18",
                         borderwidth=0, thickness=6, lightcolor=CIAN,
                         darkcolor=CIAN)

        estilo.configure("Vertical.TScrollbar", background="#27587a", darkcolor=TARJETA,
                         lightcolor=TARJETA, troughcolor="#060d18",
                         bordercolor="#060d18", arrowcolor=TEXTO_SUAVE,
                         arrowsize=11, width=13, gripcount=0, relief="flat")
        estilo.map("Vertical.TScrollbar",
                   background=[("active", CIAN), ("pressed", CIAN)],
                   arrowcolor=[("active", FONDO)])

        estilo.configure("Fotos.Treeview", background=TARJETA_ALT,
                         fieldbackground=TARJETA_ALT, foreground=TEXTO,
                         bordercolor=TARJETA_ALT, lightcolor=TARJETA_ALT,
                         darkcolor=TARJETA_ALT, borderwidth=0, relief="flat",
                         rowheight=44, font=(FUENTE, 9))
        estilo.map("Fotos.Treeview",
                   background=[("selected", ACENTO)],
                   foreground=[("selected", "#ffffff")])
        estilo.layout("Fotos.Treeview", [
            ("Fotos.Treeview.treearea", {"sticky": "nswe"}),
        ])

        self.raiz.option_add("*TCombobox*Listbox.background", TARJETA_ALT)
        self.raiz.option_add("*TCombobox*Listbox.foreground", TEXTO)
        self.raiz.option_add("*TCombobox*Listbox.selectBackground", ACENTO)
        self.raiz.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    def _linea_degradada(self, padre, alto=2):
        """Línea de neón que se estira con el ancho del marco."""
        lienzo = tk.Canvas(padre, bg=padre["bg"], height=alto,
                           highlightthickness=0, bd=0)

        def dibujar(_evento=None):
            lienzo.delete("neon")
            ancho = max(lienzo.winfo_width(), 40)
            pasos = max(24, ancho // 6)
            for i in range(pasos):
                x1 = i * ancho / pasos
                x2 = (i + 1) * ancho / pasos + 1
                lienzo.create_line(
                    x1, alto / 2, x2, alto / 2, width=alto, tags="neon",
                    fill=color_degradado(i / max(1, pasos - 1)),
                )

        lienzo.bind("<Configure>", dibujar)
        return lienzo

    def _tarjeta(self, padre, titulo, expandir=False, ayuda=""):
        tarjeta = tk.Frame(padre, bg=TARJETA, highlightthickness=1,
                           highlightbackground=BORDE, bd=0)
        tarjeta.pack(fill="both" if expandir else "x", expand=expandir, pady=(0, 12))
        fila_titulo = tk.Frame(tarjeta, bg=TARJETA)
        fila_titulo.pack(fill="x", padx=18, pady=(14, 0))
        tk.Label(fila_titulo, text=titulo, bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold")).pack(side="left")
        if ayuda:
            signo = tk.Label(
                fila_titulo, text="?", bg=TARJETA_ALT, fg=TEXTO_SUAVE,
                font=(FUENTE, 8, "bold"), padx=5, cursor="hand2",
            )
            signo.pack(side="right")
            texto_ayuda = tk.Label(
                tarjeta, text=ayuda, bg=TARJETA, fg=TEXTO, font=(FUENTE, 8),
                anchor="w", justify="left", wraplength=430,
            )
            signo.bind(
                "<Button-1>",
                lambda _e, t=texto_ayuda: self._alternar_ayuda(t),
            )
        self._linea_degradada(tarjeta).pack(fill="x", padx=18, pady=(6, 0))
        cuerpo = tk.Frame(tarjeta, bg=TARJETA)
        cuerpo.pack(fill="both", expand=True, padx=18, pady=(8, 16))
        return tarjeta, cuerpo

    @staticmethod
    def _alternar_ayuda(texto_ayuda):
        """Muestra u oculta la frase corta que explica una seccion."""
        try:
            if texto_ayuda.winfo_manager():
                texto_ayuda.pack_forget()
            else:
                texto_ayuda.pack(fill="x", padx=18, pady=(6, 0))
        except tk.TclError:
            pass

    def _casilla(self, padre, texto, variable):
        return tk.Checkbutton(
            padre, text=texto, variable=variable, bg=TARJETA, fg=TEXTO,
            activebackground=TARJETA, activeforeground=CIAN, selectcolor="#081526",
            bd=0, highlightthickness=0, anchor="w", font=(FUENTE, 9), cursor="hand2",
        )

    def _opcion(self, padre, texto, valor):
        return tk.Radiobutton(
            padre, text=texto, value=valor, variable=self.var_destino, bg=TARJETA,
            fg=TEXTO, activebackground=TARJETA, activeforeground=CIAN,
            selectcolor="#081526", bd=0, highlightthickness=0, anchor="w",
            font=(FUENTE, 9), cursor="hand2",
        )

    def _columna(self, padre, ancho=0, padx=(0, 0)):
        """Crea una columna con barra de desplazamiento y devuelve su marco."""
        caja = tk.Frame(padre, bg=FONDO)
        caja.pack(side="right" if ancho else "left", fill="both",
                  expand=not ancho, padx=padx)
        lienzo = tk.Canvas(caja, bg=FONDO, highlightthickness=0, bd=0,
                           width=ancho)
        barra = ttk.Scrollbar(caja, orient="vertical", command=lienzo.yview)
        lienzo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)
        marco = tk.Frame(lienzo, bg=FONDO)
        ventana = lienzo.create_window((0, 0), window=marco, anchor="nw")

        def ajustar(_evento=None):
            ancho_actual = max(self._px(340), lienzo.winfo_width())
            alto = max(marco.winfo_reqheight(), lienzo.winfo_height())
            lienzo.itemconfigure(ventana, width=ancho_actual, height=alto)
            lienzo.configure(scrollregion=(0, 0, ancho_actual, alto))

        lienzo.bind("<Configure>", ajustar)
        marco.bind("<Configure>", ajustar)
        self.lienzo_izquierda = lienzo
        self.marco_izquierda = marco
        return marco

    def _columna_vista(self, padre, ancho=0, padx=(0, 0)):
        """Columna derecha: la foto fija arriba y los controles con barra.

        Devuelve (marco_fijo, marco_con_barra). La tarjeta de la foto
        queda fuera de la barra, para verla siempre mientras se baja por
        los ajustes.
        """
        caja = tk.Frame(padre, bg=FONDO)
        caja.pack(side="right", fill="both", padx=padx)
        fija = tk.Frame(caja, bg=FONDO)
        fija.pack(side="top", fill="x")
        self.pie_derecha = tk.Frame(caja, bg=FONDO)
        self.pie_derecha.pack(side="bottom", fill="x")
        resto = tk.Frame(caja, bg=FONDO)
        resto.pack(side="top", fill="both", expand=True)
        lienzo = tk.Canvas(resto, bg=FONDO, highlightthickness=0, bd=0,
                           width=ancho)
        barra = ttk.Scrollbar(resto, orient="vertical",
                              command=lienzo.yview)
        lienzo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)
        marco = tk.Frame(lienzo, bg=FONDO)
        ventana = lienzo.create_window((0, 0), window=marco, anchor="nw")

        def ajustar(_evento=None):
            ancho_actual = max(self._px(340), lienzo.winfo_width())
            alto = max(marco.winfo_reqheight(), lienzo.winfo_height())
            lienzo.itemconfigure(ventana, width=ancho_actual, height=alto)
            lienzo.configure(scrollregion=(0, 0, ancho_actual, alto))
            # La tarjeta fija termina donde la zona con barra, no sobre
            # la barra.
            fija.pack_configure(padx=(0, barra.winfo_width()))
            self.pie_derecha.pack_configure(padx=(0, barra.winfo_width()))

        lienzo.bind("<Configure>", ajustar)
        marco.bind("<Configure>", ajustar)
        caja.bind("<Configure>", self._al_redimensionar_vista)
        self.caja_derecha = caja
        self.marco_vista_fija = fija
        self._ajustar_derecha = ajustar
        self.lienzo_derecha = lienzo
        self.marco_derecha = marco
        self.raiz.bind("<MouseWheel>", self._rueda_columna_derecha, add="+")
        return fija, marco

    def _ventana_secundaria(self, titulo):
        """Crea una ventana con el marco de la app: título y línea."""
        ventana = tk.Toplevel(self.raiz)
        ventana.title(titulo)
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.resizable(False, False)
        marco = tk.Frame(ventana, bg=TARJETA, padx=20, pady=16)
        marco.pack(padx=14, pady=14, fill="both", expand=True)
        marco.columnconfigure(0, weight=1)
        tk.Label(marco, text=titulo.upper(), bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold")).grid(row=0, column=0, sticky="w")
        self._linea_degradada(marco).grid(
            row=1, column=0, sticky="ew", pady=(6, 12)
        )
        barra_titulo_oscuro(ventana)
        try:
            ventana.iconbitmap(default=str(ruta_icono()))
        except tk.TclError:
            pass
        return ventana, marco

    def _menu_de_texto(self, area, al_cambiar=None):
        """Pega, copia y corta con el botón derecho en una caja de texto."""
        menu = None

        def crear():
            nuevo = tk.Menu(
                area, tearoff=0, bg=TARJETA_ALT, fg=TEXTO, bd=0,
                activebackground=ACENTO, activeforeground=ACENTO_TEXTO,
                font=(FUENTE, 9),
            )
            for etiqueta, orden in (("Paste", "<<Paste>>"),
                                    ("Copy", "<<Copy>>"),
                                    ("Cut", "<<Cut>>")):
                nuevo.add_command(
                    label=etiqueta,
                    command=lambda o=orden: (area.event_generate(o),
                                             al_cambiar and area.after(60, al_cambiar)),
                )
            nuevo.add_separator()
            nuevo.add_command(
                label="Select all",
                command=lambda: area.tag_add("sel", "1.0", "end"),
            )
            return nuevo

        def abrir(evento):
            nonlocal menu
            if menu is None:
                menu = crear()
            area.focus_set()
            try:
                menu.tk_popup(evento.x_root, evento.y_root)
            finally:
                menu.grab_release()
            return "break"

        area.bind("<Button-3>", abrir)
        return area

    def _crear_pestanas(self, izquierda):
        """Panel de inicio, botones de paso y marcos de cada sección."""
        self.marco_inicio = tk.Frame(
            izquierda, bg=TARJETA, highlightthickness=1,
            highlightbackground=mezclar(ACENTO, TARJETA, 0.45), bd=0,
        )
        self.marco_inicio.pack(fill="x", pady=(0, 12))
        tk.Label(
            self.marco_inicio, text="START HERE", bg=TARJETA, fg=CIAN,
            font=(FUENTE, 8, "bold"),
        ).pack(anchor="w", padx=18, pady=(14, 0))
        tk.Label(
            self.marco_inicio,
            text="Add your photos and make them ready to post.",
            bg=TARJETA, fg=TEXTO, font=(FUENTE, 10),
        ).pack(anchor="w", padx=18, pady=(6, 0))
        ttk.Button(
            self.marco_inicio, text="Add photos", style="Grande.TButton",
            command=self.agregar_fotos,
        ).pack(anchor="w", padx=18, pady=(12, 4))
        ttk.Button(
            self.marco_inicio, text="Add folder", command=self.agregar_carpeta,
        ).pack(anchor="w", padx=18, pady=(0, 14))

        self.barra_pestanas = tk.Frame(izquierda, bg=FONDO)
        self.barra_pestanas.pack(fill="x", pady=(0, 10))
        self.botones_pestana = {}
        for clave, texto in PAGINAS:
            boton = tk.Button(
                self.barra_pestanas, text=texto,
                command=lambda c=clave: self._mostrar_pagina(c),
                bg=FONDO, fg=TEXTO_SUAVE, activebackground=TARJETA_ALT,
                activeforeground=CIAN, relief="flat", bd=0,
                highlightthickness=0, padx=12, pady=7, cursor="hand2",
                font=(FUENTE, 9),
            )
            boton.pack(side="left", padx=(0, 2))
            self.botones_pestana[clave] = boton

        self.marco_paginas = tk.Frame(izquierda, bg=FONDO)
        self.marco_paginas.pack(fill="x")
        self.paginas = {}
        for clave, _ in PAGINAS:
            self.paginas[clave] = tk.Frame(self.marco_paginas, bg=FONDO)
        self._pagina_actual = ""

        fila_pasos = tk.Frame(izquierda, bg=FONDO)
        fila_pasos.pack(fill="x", pady=(0, 12))
        self.boton_pagina_atras = ttk.Button(
            fila_pasos, text="◂ Back",
            command=lambda: self._mover_pagina(-1),
        )
        self.boton_pagina_atras.pack(side="left")
        self.boton_pagina_adelante = ttk.Button(
            fila_pasos, text="Next ▸",
            command=lambda: self._mover_pagina(1),
        )
        self.boton_pagina_adelante.pack(side="right")
        self.etiqueta_pagina = tk.Label(
            fila_pasos, text="", bg=FONDO, fg=TEXTO_SUAVE,
            font=(FUENTE, 8),
        )
        self.etiqueta_pagina.pack(side="left", expand=True)

    def _mostrar_pagina(self, clave):
        """Muestra una sola sección de la columna izquierda."""
        if clave not in getattr(self, "paginas", {}):
            return
        for nombre, pagina in self.paginas.items():
            if nombre != clave:
                pagina.pack_forget()
        pagina = self.paginas[clave]
        if not pagina.winfo_manager():
            pagina.pack(fill="x")
        self._pagina_actual = clave
        claves = [c for c, _ in PAGINAS]
        indice = claves.index(clave)
        for nombre, boton in self.botones_pestana.items():
            activo = nombre == clave
            boton.configure(
                bg=TARJETA_ALT if activo else FONDO,
                fg=CIAN if activo else TEXTO_SUAVE,
                font=(FUENTE, 9, "bold") if activo else (FUENTE, 9),
            )
        self.etiqueta_pagina.configure(
            text=f"Step {indice + 1} of {len(claves)}"
        )
        self.boton_pagina_atras.configure(
            state="normal" if indice > 0 else "disabled"
        )
        self.boton_pagina_adelante.configure(
            state="normal" if indice < len(claves) - 1 else "disabled"
        )
        try:
            self.lienzo_izquierda.yview_moveto(0.0)
        except tk.TclError:
            pass

    def _mover_pagina(self, paso):
        """Pasa al paso anterior o siguiente."""
        claves = [c for c, _ in PAGINAS]
        actual = getattr(self, "_pagina_actual", "")
        indice = claves.index(actual) if actual in claves else 0
        nuevo = min(max(indice + int(paso), 0), len(claves) - 1)
        self._mostrar_pagina(claves[nuevo])

    def _rueda_columna_izquierda(self, evento):
        """Sube o baja la columna izquierda con la rueda del ratón."""
        return self._desplazar_con_rueda(
            evento,
            getattr(self, "lienzo_izquierda", None),
            getattr(self, "marco_izquierda", None),
        )

    def _crear_widgets(self):
        self.raiz.configure(bg=FONDO)
        self._crear_estilos()

        marco = tk.Frame(self.raiz, bg=FONDO)
        marco.pack(fill="both", expand=True, padx=18, pady=14)

        cabecera = tk.Frame(marco, bg=FONDO)
        cabecera.pack(fill="x")
        self._logo = None
        alto_logo = imagen_logo(64)
        if alto_logo is not None:
            self._logo = ImageTk.PhotoImage(alto_logo)
            tk.Label(cabecera, image=self._logo, bg=FONDO).pack(
                side="left", padx=(0, 14)
            )
        else:
            tk.Label(cabecera, text="LightSeeAI", bg=FONDO, fg=TEXTO,
                     font=(FUENTE, 17, "bold")).pack(side="left")
        tk.Label(cabecera, text=LEMA, bg=FONDO, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.etiqueta_version = tk.Label(
            cabecera, text=f"v{VERSION}", bg=FONDO, fg=TEXTO_SUAVE,
            font=(FUENTE, 9),
        )
        self.etiqueta_version.pack(side="left", padx=(10, 0))
        self.boton_asistente = ttk.Button(
            cabecera, text="Setup guide", command=self.abrir_asistente,
        )
        self.boton_asistente.pack(side="left", padx=(14, 0))
        self.boton_problema = ttk.Button(
            cabecera, text="Report a problem",
            command=self.abrir_informe_problema,
        )
        self.boton_problema.pack(side="left", padx=(8, 0))
        self.boton_actualizar = ttk.Button(
            cabecera, text="Update", style="Acento.TButton",
            command=self.instalar_actualizacion,
        )
        self.boton_ffmpeg = ttk.Button(
            cabecera, text="Download ffmpeg",
            command=self._descargar_ffmpeg,
        )
        if not disponible():
            self.boton_ffmpeg.pack(side="left", padx=(8, 0))
        self.etiqueta_cuenta = tk.Label(
            cabecera, text="Not connected", bg="#10263d", fg=CIAN,
            padx=12, pady=4, font=(FUENTE, 9),
        )
        self.etiqueta_cuenta.pack(side="right")
        self.etiqueta_posts = tk.Label(
            cabecera, text="", bg=FONDO, fg=TEXTO_SUAVE, font=(FUENTE, 9),
        )
        self.etiqueta_posts.pack(side="right", padx=(0, 14))
        ttk.Button(
            cabecera, text="Restore", command=self.restaurar_copia
        ).pack(side="right", padx=(0, 8))
        ttk.Button(
            cabecera, text="Backup", command=self.copiar_seguridad
        ).pack(side="right")

        self._linea_degradada(marco, alto=3).pack(fill="x", pady=(5, 6))

        self.raiz.bind("<Control-p>", lambda _e: self.publicar())
        self.raiz.bind("<Control-o>", lambda _e: self.agregar_fotos())
        self.raiz.bind("<Delete>", self._atajo_quitar)
        self._atajos_edicion(self.raiz)

        fila_estado = tk.Frame(marco, bg=FONDO)
        fila_estado.pack(fill="x", pady=(0, 8))
        self.etiqueta_estado = tk.Label(
            fila_estado, text="Connect your account to start.", bg=FONDO,
            fg=TEXTO_SUAVE, font=(FUENTE, 9), anchor="w",
        )
        self.etiqueta_estado.pack(side="left")
        casilla_tray = self._casilla(
            fila_estado, "Minimize to the tray",
            self.var_tray,
        )
        casilla_tray.configure(command=self._cambiar_tray)
        casilla_tray.pack(side="right")
        casilla_inicio = self._casilla(
            fila_estado, "Start with Windows (minimized to tray)",
            self.var_inicio,
        )
        casilla_inicio.configure(command=self._cambiar_inicio)
        casilla_inicio.pack(side="right", padx=(0, 10))

        fila_resumen = tk.Frame(
            marco, bg=TARJETA, highlightthickness=1, highlightbackground=BORDE,
        )
        fila_resumen.pack(fill="x", pady=(0, 10))
        self.punto_estado = tk.Label(
            fila_resumen, text="●", bg=TARJETA, fg=AVISO,
            font=(FUENTE, 10),
        )
        self.punto_estado.pack(side="left", padx=(12, 4), pady=5)
        self.etiqueta_resumen = tk.Label(
            fila_resumen, text="", bg=TARJETA, fg=TEXTO, font=(FUENTE, 9),
            anchor="w",
        )
        self.etiqueta_resumen.pack(side="left", pady=5)
        self.etiqueta_siguiente = tk.Label(
            fila_resumen, text="", bg=TARJETA, fg=AVISO,
            font=(FUENTE, 9, "bold"), anchor="e",
        )
        self.etiqueta_siguiente.pack(side="right", padx=(8, 12), pady=5)

        self.barra_fallos = tk.Frame(
            marco, bg=FONDO_FALLO, highlightbackground=COLOR_FALLO,
            highlightthickness=1,
        )
        self.etiqueta_fallos = tk.Label(
            self.barra_fallos, text="", bg=FONDO_FALLO, fg=COLOR_FALLO,
            font=(FUENTE, 9), anchor="w", justify="left", wraplength=760,
        )
        self.etiqueta_fallos.pack(
            side="left", fill="x", expand=True, padx=(10, 8), pady=7
        )
        ttk.Button(
            self.barra_fallos, text="Dismiss", command=self.descartar_fallos
        ).pack(side="right", padx=(0, 8), pady=5)
        ttk.Button(
            self.barra_fallos, text="Retry failed",
            command=self.reintentar_fallidos, style="Acento.TButton",
        ).pack(side="right", padx=(0, 6), pady=5)

        cuerpo = tk.Frame(marco, bg=FONDO)
        self.cuerpo = cuerpo
        cuerpo.pack(fill="both", expand=True)

        derecha_fija, derecha = self._columna_vista(
            cuerpo, ancho=self._px(475), padx=(16, 0)
        )

        izquierda = self._columna(cuerpo)
        self.raiz.bind(
            "<MouseWheel>", self._rueda_columna_izquierda, add="+"
        )
        self._crear_pestanas(izquierda)

        # --- Cuenta ---
        _, cuenta = self._tarjeta(
            self.paginas["cuenta"], "1 · YOUR ACCOUNT",
            ayuda=AYUDAS_SECCION["cuenta"],
        )

        self.fila_cuentas = tk.Frame(cuenta, bg=TARJETA)
        self.fila_cuentas.pack(fill="x", pady=(0, 6))
        tk.Label(self.fila_cuentas, text="Accounts", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 9)).pack(side="left")
        self.combo_cuentas = ttk.Combobox(
            self.fila_cuentas, textvariable=self.var_cuenta_sel,
            state="readonly", width=20, values=[],
        )
        self.combo_cuentas.pack(side="left", padx=(8, 8))
        self.combo_cuentas.bind("<<ComboboxSelected>>", self._elegir_cuenta)
        ttk.Button(
            self.fila_cuentas, text="Switch account",
            command=self._elegir_cuenta,
        ).pack(side="left")
        tk.Label(
            cuenta,
            text=(
                "Each account keeps its own session, photos, texts, auto "
                "post queue and calendar. To add another account, press "
                "«Change account», type its username and password and press "
                "«Connect»."
            ),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
            justify="left", wraplength=560,
        ).pack(fill="x", pady=(0, 10))

        self.fila_cuenta_conectada = tk.Frame(cuenta, bg=TARJETA)
        self.etiqueta_conectada = tk.Label(
            self.fila_cuenta_conectada, text="", bg=TARJETA, fg=EXITO,
            font=(FUENTE, 10, "bold"), anchor="w",
        )
        self.etiqueta_conectada.pack(side="left")
        ttk.Button(
            self.fila_cuenta_conectada, text="Change account",
            command=self._cambiar_cuenta,
        ).pack(side="right")

        self.formulario_cuenta = tk.Frame(cuenta, bg=TARJETA)
        self.formulario_cuenta.pack(fill="x")
        formulario = self.formulario_cuenta

        tk.Label(formulario, text="Username", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).grid(row=0, column=0, sticky="w")
        self.entrada_usuario = ttk.Entry(formulario, width=18)
        self.entrada_usuario.grid(row=0, column=1, padx=(8, 16), sticky="w")

        tk.Label(formulario, text="Password", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).grid(row=0, column=2, sticky="w")
        self.entrada_clave = ttk.Entry(formulario, width=18, show="\u2022")
        self.entrada_clave.grid(row=0, column=3, padx=(8, 16), sticky="w")
        self.entrada_clave.bind("<Return>", lambda _e: self.conectar())

        self.boton_conectar = ttk.Button(
            formulario, text="Connect", command=self.conectar,
            style="Acento.TButton",
        )
        self.boton_conectar.grid(row=0, column=4, sticky="w")

        self.var_recordar = tk.BooleanVar(value=True)
        self._casilla(formulario, "Remember username", self.var_recordar).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(10, 0)
        )
        self.var_recordar_clave = tk.BooleanVar(value=False)
        self._casilla(
            formulario, "Remember password", self.var_recordar_clave
        ).grid(row=1, column=2, columnspan=3, sticky="w", pady=(10, 0))
        self.var_recordar.trace_add("write", self._olvidar_clave_si_toca)
        self.var_recordar_clave.trace_add("write", self._olvidar_clave_si_toca)
        tk.Label(
            cuenta,
            text=(
                "Instagram sees LightSeeAI as a Pixel 8 Pro phone. If "
                "Instagram emails you about a new session or asks for a "
                "code, it is the app, not another person."
            ),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
            justify="left", wraplength=560,
        ).pack(fill="x", pady=(10, 0))

        # --- Fotos ---
        _, fotos = self._tarjeta(
            self.paginas["fotos"], "2 · PHOTOS",
            ayuda=AYUDAS_SECCION["fotos"],
        )
        self.etiqueta_fotos = tk.Label(
            fotos, text="0 of 0 ready · 0 of 0 texts", bg=TARJETA,
            fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_fotos.pack(fill="x", pady=(0, 6))

        self._fila_vista = None
        fila_lista = tk.Frame(fotos, bg=TARJETA)
        fila_lista.pack(fill="both", expand=True)

        self.lista = ttk.Treeview(
            fila_lista, show="tree", columns=(), height=4,
            selectmode="extended", style="Fotos.Treeview",
        )
        self.lista.column("#0", width=260, minwidth=140, stretch=True)
        self.lista.pack(side="left", fill="both", expand=True)
        self.lista.tag_configure("fallo", foreground=COLOR_FALLO)
        self.lista.bind("<<TreeviewSelect>>", self._al_seleccionar_lista)
        self.lista.bind("<Button-1>", self._recordar_fila, add="+")
        self.lista.bind("<ButtonPress-1>", self._empezar_arrastre_cal, add="+")
        self.raiz.bind("<ButtonRelease-1>", self._soltar_en_calendario, add="+")
        self.lista.bind("<Left>", self._atajo_foto_anterior)
        self.lista.bind("<Right>", self._atajo_foto_siguiente)
        barra = ttk.Scrollbar(fila_lista, orient="vertical", command=self.lista.yview)
        barra.pack(side="left", fill="y", padx=(6, 0))
        self.lista.configure(yscrollcommand=barra.set)
        self._permitir_soltar(self.lista)

        botones = tk.Frame(fila_lista, bg=TARJETA)
        botones.pack(side="left", fill="y", padx=(14, 0))
        ttk.Button(botones, text="Add photos", command=self.agregar_fotos,
                   style="Acento.TButton").pack(fill="x")
        ttk.Button(botones, text="Add folder", command=self.agregar_carpeta).pack(
            fill="x", pady=(6, 0)
        )
        ttk.Button(botones, text="Remove photos", command=self.quitar_foto).pack(
            fill="x", pady=6
        )
        ttk.Button(botones, text="Remove all", command=self.limpiar_fotos).pack(fill="x")

        fila_crear = tk.Frame(botones, bg=TARJETA)
        fila_crear.pack(fill="x", pady=(8, 0))
        fila_crear.columnconfigure(0, weight=1, uniform="crear")
        fila_crear.columnconfigure(1, weight=1, uniform="crear")
        ttk.Button(
            fila_crear, text="Collage…", command=self.abrir_collage
        ).grid(row=0, column=0, sticky="ew")
        ttk.Button(
            fila_crear, text="Feed grid", command=self.abrir_cuadricula
        ).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        fila_orden = tk.Frame(botones, bg=TARJETA)
        fila_orden.pack(fill="x", pady=(6, 0))
        fila_orden.columnconfigure(0, weight=1, uniform="orden")
        fila_orden.columnconfigure(1, weight=1, uniform="orden")
        ttk.Button(fila_orden, text="Up", command=self.subir_foto).grid(
            row=0, column=0, sticky="ew"
        )
        ttk.Button(fila_orden, text="Down", command=self.bajar_foto).grid(
            row=0, column=1, sticky="ew", padx=(6, 0)
        )

        fila_carpeta = tk.Frame(fotos, bg=TARJETA)
        fila_carpeta.pack(fill="x", pady=(10, 0))
        self._casilla(
            fila_carpeta, "Watch folder for new photos", self.var_vigilar
        ).pack(side="left")
        ttk.Button(
            fila_carpeta, text="Choose folder", command=self.elegir_carpeta
        ).pack(side="left", padx=10)
        self.etiqueta_carpeta = tk.Label(
            fila_carpeta, text="No folder", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_carpeta.pack(side="left", padx=4)

        fila_subcarpetas = tk.Frame(fotos, bg=TARJETA)
        fila_subcarpetas.pack(fill="x", pady=(2, 0))
        self._casilla(
            fila_subcarpetas, "Include subfolders", self.var_subcarpetas
        ).pack(side="left")

        # --- Texto: debajo de las fotos, para ver el texto de cada foto ---
        tarjeta_texto, texto = self._tarjeta(
            self.paginas["fotos"], "3 · POST TEXT",
            ayuda=AYUDAS_SECCION["texto"],
        )
        fila_caja_texto = tk.Frame(texto, bg=TARJETA)
        fila_caja_texto.pack(fill="both", expand=True)
        self.texto = tk.Text(
            fila_caja_texto, height=4, wrap="word", bg=TARJETA_ALT, fg=TEXTO,
            insertbackground=TEXTO, relief="flat", bd=0, font=(FUENTE, 10),
            padx=10, pady=8, highlightthickness=1, highlightbackground=BORDE,
            highlightcolor=ACENTO,
        )
        self.texto.pack(side="left", fill="both", expand=True)
        barra_texto = ttk.Scrollbar(
            fila_caja_texto, orient="vertical", command=self.texto.yview
        )
        barra_texto.pack(side="right", fill="y", padx=(6, 0))
        self.texto.configure(yscrollcommand=barra_texto.set)
        self.texto.bind("<KeyRelease>", self._contar_texto)
        self.texto.bind("<<Paste>>", lambda _e: self.raiz.after(50, self._contar_texto))
        self._menu_de_texto(self.texto, self._contar_texto)
        fila_ia = tk.Frame(texto, bg=TARJETA)
        fila_ia.pack(fill="x", pady=(7, 0))
        self.casilla_hashtags = self._casilla(
            fila_ia, "Add photo hashtags", self.var_hashtags
        )
        self.casilla_hashtags.configure(command=self.poner_hashtags)
        self.casilla_hashtags.pack(side="left")
        ttk.Button(
            fila_ia, text="Edit hashtags", command=self.editar_hashtags
        ).pack(side="left", padx=(10, 0))
        self.casilla_camara = self._casilla(
            fila_ia, "Add camera + EXIF", self.var_camara
        )
        self.casilla_camara.configure(command=self.poner_camara)
        self.casilla_camara.pack(side="left", padx=(12, 0))
        self.casilla_gps = self._casilla(fila_ia, "Add GPS", self.var_gps)
        self.casilla_gps.configure(command=self.poner_camara)
        self.casilla_gps.pack(side="left", padx=(12, 0))
        fila_ajustes_ia = tk.Frame(texto, bg=TARJETA)
        fila_ajustes_ia.pack(fill="x", pady=(7, 0))
        tk.Label(fila_ajustes_ia, text="AI", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold")).pack(side="left")
        ttk.Combobox(
            fila_ajustes_ia, textvariable=self.var_motor_caption,
            state="readonly", width=9, values=list(MOTORES_CAPTION),
        ).pack(side="left", padx=(6, 0))
        tk.Label(fila_ajustes_ia, text="Text in", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(10, 0))
        ttk.Combobox(
            fila_ajustes_ia, textvariable=self.var_idioma_caption,
            state="readonly", width=8, values=list(IDIOMAS_CAPTION),
        ).pack(side="left", padx=(6, 0))
        tk.Label(fila_ajustes_ia, text="Tone", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(10, 0))
        ttk.Combobox(
            fila_ajustes_ia, textvariable=self.var_tono_caption,
            state="readonly", width=12, values=list(TONOS_CAPTION),
        ).pack(side="left", padx=(6, 0))
        tk.Label(fila_ajustes_ia, text="Captions", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(10, 0))
        ttk.Spinbox(
            fila_ajustes_ia, from_=1, to=5, width=3,
            textvariable=self.var_cantidades_ia, style="Pausa.TSpinbox",
        ).pack(side="left", padx=(6, 0))
        tk.Label(fila_ajustes_ia, text="Hashtags", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(10, 0))
        ttk.Spinbox(
            fila_ajustes_ia, from_=5, to=30, width=3,
            textvariable=self.var_etiquetas_ia, style="Pausa.TSpinbox",
        ).pack(side="left", padx=(6, 0))
        self.etiqueta_contador = tk.Label(
            fila_ia, text=f"0 / {MAX_TEXTO}", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8),
        )
        self.etiqueta_contador.pack(side="right", padx=(8, 8))

        # Texto con IA para cada foto, en lote.
        fila_texto_ia = tk.Frame(texto, bg=TARJETA)
        fila_texto_ia.pack(fill="x", pady=(7, 0))
        casilla_ia = self._casilla(
            fila_texto_ia, "AI text for each photo", self.var_texto_ia
        )
        casilla_ia.configure(command=self._cambiar_texto_ia)
        casilla_ia.pack(side="left")
        self.boton_ia_lote = ttk.Button(
            fila_texto_ia, text="Write all with AI", command=self.escribir_ia_lote
        )
        self.boton_ia_lote.pack(side="left", padx=(8, 0))
        self.boton_ia_foto = ttk.Button(
            fila_texto_ia, text="Write with AI", command=self.escribir_ia_foto
        )
        self.boton_ia_foto.pack(side="left", padx=(6, 0))
        self.etiqueta_ia_lote = tk.Label(
            fila_texto_ia, text="Ready for «One photo per post». Press once for all.",
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
            justify="left", wraplength=230,
        )
        self.etiqueta_ia_lote.pack(side="left", padx=(8, 0))

        fila_voz = tk.Frame(texto, bg=TARJETA)
        fila_voz.pack(fill="x", pady=(7, 0))
        self._casilla(
            fila_voz, "Write in my voice (learn from my past posts)",
            self.var_voz_ia,
        ).pack(side="left")
        self.etiqueta_voz = tk.Label(
            fila_voz, text="0 past texts", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8),
        )
        self.etiqueta_voz.pack(side="left", padx=(8, 0))
        ttk.Button(
            fila_voz, text="My voice", command=self.abrir_voz
        ).pack(side="right")

        cabecera_texto = tk.Frame(tarjeta_texto, bg=TARJETA)
        cabecera_texto.place(relx=1.0, x=-42, y=10, anchor="ne")

        def boton_cabecera(padre, texto, comando, color):
            return tk.Button(
                padre, text=texto, command=comando, bg="#0f2035", fg=color,
                activebackground="#17364f", activeforeground=CIAN, bd=0,
                highlightthickness=0, font=(FUENTE, 8), cursor="hand2",
                padx=8, pady=1,
            )

        self.boton_textos = boton_cabecera(
            cabecera_texto, "My texts", self.abrir_textos, CIAN
        )
        self.boton_textos.pack(side="right")
        boton_cabecera(
            cabecera_texto, "Save text", self.guardar_texto, TEXTO_SUAVE
        ).pack(side="right", padx=(0, 6))
        boton_cabecera(
            cabecera_texto, "Text for each photo", self.abrir_textos_fotos,
            TEXTO_SUAVE,
        ).pack(side="right", padx=(0, 6))
        boton_cabecera(
            cabecera_texto, "AI caption options", self.abrir_caption, ACENTO_CLARO
        ).pack(side="right", padx=(0, 6))

        # --- Borde y firma ---
        _, ajustes = self._tarjeta(
            self.paginas["borde"], "4 · BORDER AND SIGNATURE",
            ayuda=AYUDAS_SECCION["borde"],
        )

        self._casilla(
            ajustes,
            "White border: makes the photo square (turn it off to crop)",
            self.var_borde,
        ).grid(row=0, column=0, columnspan=4, sticky="w")

        self._casilla(ajustes, "Signature on every photo", self.var_firma).grid(
            row=1, column=0, sticky="w", pady=(10, 0)
        )

        self.entrada_firma = ttk.Entry(ajustes, width=22)
        self.entrada_firma.grid(row=1, column=1, padx=(10, 14), pady=(10, 0), sticky="w")

        tk.Label(ajustes, text="Position", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).grid(row=1, column=2, sticky="e", pady=(10, 0))
        self.combo_posicion = ttk.Combobox(
            ajustes, textvariable=self.var_posicion, state="readonly",
            width=16, values=list(POSICIONES),
        )
        self.combo_posicion.grid(row=1, column=3, padx=(8, 0), pady=(10, 0), sticky="w")

        fila_logo = tk.Frame(ajustes, bg=TARJETA)
        fila_logo.grid(row=2, column=0, columnspan=4, sticky="w", pady=(10, 0))
        self._casilla(
            fila_logo, "Use my own image as signature", self.var_firma_logo
        ).pack(side="left")
        ttk.Button(
            fila_logo, text="Upload image…", width=14,
            command=self.elegir_logo,
        ).pack(side="left", padx=(10, 8))
        self.etiqueta_logo = tk.Label(
            fila_logo, text="No image", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_logo.pack(side="left")

        opciones = tk.Frame(ajustes, bg=TARJETA)
        opciones.grid(row=3, column=0, columnspan=4, sticky="w", pady=(10, 0))

        tk.Label(opciones, text="Size", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.combo_tamano = ttk.Combobox(
            opciones, textvariable=self.var_tamano, state="readonly",
            width=9, values=list(TAMANOS_FIRMA),
        )
        self.combo_tamano.pack(side="left", padx=(8, 16))

        tk.Label(opciones, text="Font", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.combo_letra = ttk.Combobox(
            opciones, textvariable=self.var_letra, state="readonly",
            width=15, values=list(FUENTES_DISPONIBLES),
        )
        self.combo_letra.pack(side="left", padx=(8, 16))
        self.combo_tamano.bind(
            "<<ComboboxSelected>>", lambda _e: self._guardar_ajustes()
        )
        self.combo_letra.bind(
            "<<ComboboxSelected>>", lambda _e: self._guardar_ajustes()
        )

        tk.Label(opciones, text="Opacity", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.escala_opacidad = tk.Scale(
            opciones, from_=0.2, to=1.0, resolution=0.05,
            orient="horizontal", variable=self.var_opacidad, showvalue=0,
            length=120, width=12, sliderlength=18, sliderrelief="flat",
            bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
            highlightthickness=0, activebackground=ACENTO_CLARO,
            command=self._cambiar_opacidad,
        )
        self.escala_opacidad.pack(side="left", padx=(8, 6))
        self.etiqueta_opacidad = tk.Label(
            opciones, text="85%", bg=TARJETA, fg=TEXTO_SUAVE, width=4,
            font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_opacidad.pack(side="left")
        self.escala_opacidad.bind("<ButtonPress-1>", self._empezar_marco)
        self.escala_opacidad.bind("<ButtonRelease-1>", self._terminar_marco)

        self.var_tamano.trace_add("write", self._cambiar_marco_usuario)
        self.var_letra.trace_add("write", self._cambiar_marco_usuario)
        self.var_borde.trace_add("write", self._cambiar_marco_usuario)
        self.var_firma.trace_add("write", self._cambiar_marco_usuario)
        self.var_posicion.trace_add("write", self._cambiar_marco_usuario)
        self.var_opacidad.trace_add("write", self._cambiar_opacidad_usuario)
        self.entrada_firma.bind("<KeyRelease>", self._escribir_firma)
        self.entrada_firma.bind("<FocusOut>", self._soltar_firma)

        fila_marco = tk.Frame(ajustes, bg=TARJETA)
        fila_marco.grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))
        tk.Label(fila_marco, text="Border colour", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.combo_color_borde = ttk.Combobox(
            fila_marco, textvariable=self.var_borde_color, state="readonly",
            width=8, values=list(COLORES_BORDE) + ["Custom…"],
        )
        self.combo_color_borde.pack(side="left", padx=(8, 12))
        self.combo_color_borde.bind("<<ComboboxSelected>>", self._elegir_color_borde)
        tk.Label(fila_marco, text="Frame", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.escala_marco = tk.Scale(
            fila_marco, from_=0, to=100, resolution=5, orient="horizontal",
            variable=self.var_borde_grosor, showvalue=0, length=80, width=12,
            sliderlength=18, sliderrelief="flat", bg=ACENTO_CLARO, fg=TEXTO,
            troughcolor="#060d18", bd=0, highlightthickness=0,
            activebackground=ACENTO_CLARO, command=self._cambiar_marco,
        )
        self.escala_marco.pack(side="left", padx=(8, 6))
        self.etiqueta_marco = tk.Label(
            fila_marco, text="0%", bg=TARJETA, fg=TEXTO_SUAVE, width=4,
            font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_marco.pack(side="left")
        self.escala_marco.bind("<ButtonPress-1>", self._empezar_marco)
        self.escala_marco.bind("<ButtonRelease-1>", self._terminar_marco)

        fila_fondo = tk.Frame(ajustes, bg=TARJETA)
        fila_fondo.grid(row=5, column=0, columnspan=4, sticky="w", pady=(10, 0))
        tk.Label(fila_fondo, text="Background", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.combo_fondo = ttk.Combobox(
            fila_fondo, textvariable=self.var_fondo, state="readonly",
            width=14, values=list(FONDOS_FOTO),
        )
        self.combo_fondo.pack(side="left", padx=(8, 14))
        self.combo_fondo.bind(
            "<<ComboboxSelected>>", lambda _e: self._guardar_ajustes()
        )
        tk.Label(fila_fondo, text="Look", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.combo_marco_tipo = ttk.Combobox(
            fila_fondo, textvariable=self.var_marco_tipo, state="readonly",
            width=10, values=list(MARCOS_FOTO),
        )
        self.combo_marco_tipo.pack(side="left", padx=(8, 0))
        self.combo_marco_tipo.bind("<<ComboboxSelected>>", self._elegir_marco_tipo)
        self.var_borde_grosor.trace_add("write", lambda *_: self._cambiar_marco())
        self.var_polaroid.trace_add("write", self._cambiar_marco_usuario)
        self.var_marco_tipo.trace_add("write", self._cambiar_marco_usuario)
        self.var_fondo.trace_add("write", self._cambiar_marco_usuario)
        self.var_firma_logo.trace_add("write", self._cambiar_marco_usuario)

        # --- Actividad ---
        _, registro = self._tarjeta(
            izquierda, "ACTIVITY", expandir=True,
            ayuda=AYUDAS_SECCION["actividad"],
        )
        self.registro = ScrolledText(
            registro, height=2, state="disabled", wrap="word", bg=TARJETA_ALT,
            fg=TEXTO_SUAVE, relief="flat", bd=0, font=("Consolas", 9),
            padx=8, pady=6, insertbackground=TEXTO,
        )
        self.registro.pack(fill="both", expand=True)
        self.registro.vbar.destroy()
        self.registro.vbar = ttk.Scrollbar(
            registro, orient="vertical", command=self.registro.yview
        )
        self.registro.vbar.pack(side="right", fill="y")
        self.registro.configure(yscrollcommand=self.registro.vbar.set)

        # --- Vista previa: la foto queda fija y los controles bajan ---
        _, vista = self._tarjeta(
            derecha_fija, "PREVIEW", ayuda=AYUDAS_SECCION["vista"]
        )
        self.caja_vista = tk.Frame(
            vista, bg=TARJETA_ALT, width=self._px(VISTA_ANCHO),
            height=self._px(VISTA_ALTO),
            highlightthickness=1, bd=0,
            highlightbackground=mezclar(CIAN, FONDO, 0.55),
        )
        self.caja_vista.pack(fill="x")
        self.caja_vista.pack_propagate(False)

        self.lienzo_vista = tk.Label(
            self.caja_vista, bg=TARJETA_ALT, fg=TEXTO_SUAVE, justify="center",
            text="Choose a photo\nto see it here", font=(FUENTE, 10),
        )
        self.lienzo_vista.pack(fill="both", expand=True)
        self._permitir_soltar(self.lienzo_vista)
        self.lienzo_vista.bind("<ButtonPress-1>", self._apretar_vista)
        self.lienzo_vista.bind("<B1-Motion>", self._arrastrar_vista)
        self.lienzo_vista.bind("<ButtonRelease-1>", self._soltar_arrastre)
        self.lienzo_vista.bind("<Double-Button-1>", self._encajar_evento)
        self._foto_vista = None

        self.etiqueta_vista = tk.Label(
            vista, text="No photo", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), anchor="w", justify="left",
            wraplength=self._px(370),
        )
        self.etiqueta_vista.pack(fill="x", pady=(8, 0))

        _, controles = self._tarjeta(
            derecha, "EDIT PHOTO", ayuda=AYUDAS_SECCION["edicion"]
        )
        fila_giro = tk.Frame(controles, bg=TARJETA)
        fila_giro.pack(fill="x", pady=(8, 0))
        tk.Label(fila_giro, text="Rotate", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left")
        ttk.Button(fila_giro, text="Left", width=6,
                   command=lambda: self.girar_foto(-90)).pack(
            side="left", padx=(6, 0)
        )
        ttk.Button(fila_giro, text="Right", width=6,
                   command=lambda: self.girar_foto(90)).pack(
            side="left", padx=(4, 0)
        )
        ttk.Button(fila_giro, text="Flip", width=6,
                   command=self.voltear_foto).pack(side="left", padx=(10, 0))
        ttk.Button(fila_giro, text="Reset", width=6,
                   command=self.enderezar_foto).pack(side="left", padx=(4, 0))

        fila_filtro = tk.Frame(controles, bg=TARJETA)
        fila_filtro.pack(fill="x", pady=(6, 0))
        tk.Label(fila_filtro, text="Filter", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left")
        self.combo_filtro = ttk.Combobox(
            fila_filtro, textvariable=self.var_filtro, state="readonly",
            width=12, values=list(FILTROS),
        )
        self.combo_filtro.pack(side="left", padx=(6, 0))
        self.combo_filtro.bind("<<ComboboxSelected>>", self._cambiar_filtro)
        self.boton_comparar = ttk.Button(
            fila_filtro, text="Before / After", style="TButton",
        )
        self.boton_comparar.pack(side="left", padx=(10, 0))
        self.boton_comparar.bind("<ButtonPress-1>", self._apretar_antes)
        self.boton_comparar.bind("<ButtonRelease-1>", self._soltar_antes)
        self.boton_comparar.bind("<FocusOut>", self._soltar_antes)

        fila_zoom = tk.Frame(controles, bg=TARJETA)
        fila_zoom.pack(fill="x", pady=(6, 0))
        tk.Label(fila_zoom, text="Zoom", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left")
        self.escala_zoom = tk.Scale(
            fila_zoom, from_=1.0, to=3.0, resolution=0.05, orient="horizontal",
            variable=self.var_zoom, showvalue=0, length=210, width=12,
            sliderlength=18, sliderrelief="flat", bg=ACENTO_CLARO, fg=TEXTO,
            troughcolor="#060d18", bd=0, highlightthickness=0,
            activebackground=ACENTO_CLARO, command=self._cambiar_zoom,
        )
        self.escala_zoom.pack(side="left", padx=(8, 6))
        self.etiqueta_zoom = tk.Label(
            fila_zoom, text="1.00×", bg=TARJETA, fg=TEXTO_SUAVE, width=5,
            font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_zoom.pack(side="left")
        self.escala_zoom.bind("<ButtonPress-1>", self._empezar_deslizador)
        self.escala_zoom.bind("<ButtonRelease-1>", self._terminar_deslizador)

        fila_edicion = tk.Frame(controles, bg=TARJETA)
        fila_edicion.pack(fill="x", pady=(6, 0))
        self.boton_deshacer = ttk.Button(
            fila_edicion, text="Undo", width=6, state="disabled",
            command=self.deshacer_foto,
        )
        self.boton_deshacer.pack(side="left")
        self.boton_rehacer = ttk.Button(
            fila_edicion, text="Redo", width=6, state="disabled",
            command=self.rehacer_foto,
        )
        self.boton_rehacer.pack(side="left", padx=(4, 0))
        ttk.Button(
            fila_edicion, text="Fit", width=4, command=self.encajar_foto
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            fila_edicion, text="Apply to all", command=self.aplicar_a_todas
        ).pack(side="left", padx=(10, 0))

        fila_estilo = tk.Frame(controles, bg=TARJETA)
        fila_estilo.pack(fill="x", pady=(6, 0))
        tk.Label(fila_estilo, text="Style", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left")
        self.combo_estilo = ttk.Combobox(
            fila_estilo, state="readonly", width=11, values=[],
        )
        self.combo_estilo.pack(side="left", padx=(6, 0))
        self.combo_estilo.bind("<<ComboboxSelected>>", self._aplicar_estilo)
        ttk.Button(
            fila_estilo, text="Save style", command=self.guardar_estilo
        ).pack(side="left", padx=(6, 0))

        fila_estilo_acciones = tk.Frame(controles, bg=TARJETA)
        fila_estilo_acciones.pack(fill="x", pady=(4, 0))
        ttk.Button(
            fila_estilo_acciones, text="Rename",
            command=self.renombrar_estilo,
        ).pack(side="left")
        ttk.Button(
            fila_estilo_acciones, text="Delete", command=self.borrar_estilo
        ).pack(side="left", padx=(6, 0))
        self.var_estilo_defecto = tk.BooleanVar(value=False)
        casilla_defecto = self._casilla(
            fila_estilo_acciones, "Default for new photos",
            self.var_estilo_defecto,
        )
        casilla_defecto.configure(command=self._cambiar_estilo_defecto)
        casilla_defecto.pack(side="left", padx=(10, 0))

        fila_ajustes_copia = tk.Frame(controles, bg=TARJETA)
        fila_ajustes_copia.pack(fill="x", pady=(4, 0))
        ttk.Button(
            fila_ajustes_copia, text="Copy adjustments",
            command=self.copiar_ajustes,
        ).pack(side="left")
        ttk.Button(
            fila_ajustes_copia, text="Paste adjustments",
            command=self.pegar_ajustes,
        ).pack(side="left", padx=(6, 0))

        fila_efectos = tk.Frame(controles, bg=TARJETA)
        fila_efectos.pack(fill="x", pady=(4, 0))
        self.boton_efectos = ttk.Button(
            fila_efectos, text="Adjust & effects ▸",
            command=self._plegar_efectos,
        )
        self.boton_efectos.pack(side="left")
        self.boton_efectos_grande = ttk.Button(
            fila_efectos, text="Big preview",
            command=self.abrir_ventana_efectos,
        )
        self.boton_efectos_grande.pack(side="left", padx=(8, 0))

        self.paneles_efecto = []
        principal = self._crear_panel_efectos(controles, empaquetar=False)
        self.panel_efectos = principal["frame"]
        self.etiquetas_ajustes = principal["etiquetas_ajustes"]
        self.etiquetas_efectos = principal["etiquetas_efectos"]
        self.botones_colores_efecto = principal["botones_colores"]
        self.etiqueta_enderezar = principal["etiquetas"]["enderezar"]
        self.etiqueta_perspectiva = principal["etiquetas"]["perspectiva"]
        self.etiqueta_bokeh = principal["etiquetas"]["bokeh"]
        self.etiqueta_piel = principal["etiquetas"]["piel"]
        self._panel_efectos_abierto = False

        # --- Destino y acción, en el paso 5 de la columna izquierda ---
        _, accion = self._tarjeta(
            self.paginas["publicar"], "5 · PUBLISH",
            ayuda=AYUDAS_SECCION["publicar"],
        )

        self.var_destino = tk.StringVar(value="feed")
        self._opcion(accion, "Carousel: all photos in one post", "feed").pack(anchor="w")
        self._opcion(accion, "One photo per post", "separadas").pack(
            anchor="w", pady=(6, 0)
        )
        self._opcion(accion, "Story: only the first photo", "historia").pack(
            anchor="w", pady=(6, 0)
        )
        self._opcion(accion, "Reel: all photos in one video", "reel").pack(
            anchor="w", pady=(6, 0)
        )

        fila_pausa = tk.Frame(accion, bg=TARJETA)
        fila_pausa.pack(fill="x", pady=(10, 0))
        tk.Label(fila_pausa, text="Pause", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.spin_pausa = ttk.Spinbox(
            fila_pausa, from_=1, to=60, width=4, textvariable=self.var_pausa,
            style="Pausa.TSpinbox",
        )
        self.spin_pausa.pack(side="left", padx=8)
        ttk.Combobox(
            fila_pausa, textvariable=self.var_pausa_unidad, state="readonly",
            width=9, values=list(UNIDADES_PAUSA),
        ).pack(side="left", padx=(8, 0))
        tk.Label(fila_pausa, text="between posts", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left", padx=(6, 0))

        self.fila_pausa_hora = tk.Frame(accion, bg=TARJETA)
        tk.Label(self.fila_pausa_hora, text="One post each day at",
                 bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.spin_pausa_hora = ttk.Spinbox(
            self.fila_pausa_hora, from_=0, to=23, width=3,
            textvariable=self.var_pausa_hora, style="Pausa.TSpinbox",
            command=self._cambiar_pausa_unidad,
        )
        self.spin_pausa_hora.pack(side="left", padx=6)
        tk.Label(self.fila_pausa_hora, text="h", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.var_pausa_unidad.trace_add("write", lambda *_: self._cambiar_pausa_unidad())
        self.var_pausa_hora.trace_add("write", lambda *_: self._guardar_ajustes())

        self.casilla_reintentar = self._casilla(
            accion, "Retry if the network fails or Instagram asks to wait",
            self.var_reintentar,
        )
        self.casilla_reintentar.pack(anchor="w", pady=(10, 0))

        fila_tope = tk.Frame(accion, bg=TARJETA)
        fila_tope.pack(fill="x", pady=(10, 0))
        tk.Label(fila_tope, text="Max posts a day", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.spin_tope = ttk.Spinbox(
            fila_tope, from_=1, to=60, width=4, textvariable=self.var_tope,
            style="Pausa.TSpinbox", command=self._cambiar_tope,
        )
        self.spin_tope.pack(side="left", padx=8)
        self.var_tope.trace_add("write", lambda *_: self._cambiar_tope())
        tk.Label(fila_tope, text="then it waits for the next day", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 8)).pack(side="left")

        fila_comentario = tk.Frame(accion, bg=TARJETA)
        fila_comentario.pack(fill="x", pady=(10, 0))
        tk.Label(fila_comentario, text="First comment", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 9)).pack(side="left")
        self.entrada_comentario = ttk.Entry(
            fila_comentario, width=24, textvariable=self.var_primer_comentario
        )
        self.entrada_comentario.pack(side="left", padx=8)
        self._casilla(
            fila_comentario, "Hashtags in the comment",
            self.var_hashtags_comentario,
        ).pack(side="left")
        self.var_primer_comentario.trace_add(
            "write", lambda *_: self._guardar_ajustes()
        )

        fila_video = tk.Frame(accion, bg=TARJETA)
        fila_video.pack(fill="x", pady=(6, 0))
        tk.Label(fila_video, text="Video cut (seconds)", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 9)).pack(side="left")
        tk.Label(fila_video, text="from", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(8, 0))
        self.spin_video_inicio = ttk.Spinbox(
            fila_video, from_=0, to=600, width=4,
            textvariable=self.var_video_inicio, style="Pausa.TSpinbox",
        )
        self.spin_video_inicio.pack(side="left", padx=4)
        tk.Label(fila_video, text="to", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(4, 0))
        self.spin_video_fin = ttk.Spinbox(
            fila_video, from_=0, to=600, width=4,
            textvariable=self.var_video_fin, style="Pausa.TSpinbox",
        )
        self.spin_video_fin.pack(side="left", padx=4)
        tk.Label(fila_video, text="0 = to the end · Reels or Stories",
                 bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(4, 0))
        ttk.Button(
            fila_video, text="Video editor…", command=self.abrir_editor_video,
            style="Acento.TButton",
        ).pack(side="right")
        self.var_video_inicio.trace_add("write", lambda *_: self._cambiar_corte_video())
        self.var_video_fin.trace_add("write", lambda *_: self._cambiar_corte_video())

        fila_musica = tk.Frame(accion, bg=TARJETA)
        fila_musica.pack(fill="x", pady=(6, 0))
        tk.Label(fila_musica, text="Music", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        self.combo_musica = ttk.Combobox(
            fila_musica, textvariable=self.var_musica, state="readonly",
            width=14, values=["None"] + [
                nombre for nombre, _ruta in pistas_musica()
            ],
        )
        self.combo_musica.pack(side="left", padx=(8, 0))
        self.combo_musica.bind("<<ComboboxSelected>>", self._cambiar_musica)
        tk.Label(fila_musica, text="free tracks · for videos and the photo reel",
                 bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(8, 0))

        fila_auto = tk.Frame(accion, bg=TARJETA)
        fila_auto.pack(fill="x", pady=(10, 0))
        self.casilla_auto = self._casilla(
            fila_auto, "Auto post", self.var_auto
        )
        self.casilla_auto.configure(command=self._cambiar_auto)
        self.casilla_auto.pack(side="left")
        tk.Label(fila_auto, text="Times:", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left", padx=(10, 0))
        self.entrada_auto_horas = ttk.Entry(
            fila_auto, width=15, textvariable=self.var_auto_hora,
        )
        self.entrada_auto_horas.pack(side="left", padx=6)
        tk.Label(fila_auto, text="e.g. 9, 14:30, 20", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 8)).pack(side="left")

        fila_dias = tk.Frame(accion, bg=TARJETA)
        fila_dias.pack(fill="x", pady=(4, 0))
        for clave in DIAS_AUTO:
            casilla_dia = self._casilla(
                fila_dias, clave, self.var_auto_dias[clave]
            )
            casilla_dia.configure(command=self._cambiar_auto, padx=2)
            casilla_dia.pack(side="left", padx=(0, 4))

        fila_destino_auto = tk.Frame(accion, bg=TARJETA)
        fila_destino_auto.pack(fill="x", pady=(4, 0))
        tk.Label(fila_destino_auto, text="Auto post to", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 9)).pack(side="left")
        self.combo_auto_destino = ttk.Combobox(
            fila_destino_auto, textvariable=self.var_auto_destino,
            state="readonly", width=11, values=list(DESTINOS_AUTO),
        )
        self.combo_auto_destino.pack(side="left", padx=(8, 0))

        self.etiqueta_auto = tk.Label(
            accion, text="", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), anchor="w", justify="left", wraplength=380,
        )
        self.etiqueta_auto.pack(fill="x", pady=(2, 0))

        tk.Label(accion, text="Auto post queue", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8), anchor="w").pack(fill="x", pady=(6, 0))
        self.lista_auto = tk.Listbox(
            accion, height=COLA_AUTO_VISIBLE, bg=TARJETA_ALT, fg=TEXTO,
            selectbackground=ACENTO, selectforeground=ACENTO_TEXTO,
            highlightthickness=1, highlightbackground=BORDE,
            bd=0, font=(FUENTE, 8), activestyle="none",
            exportselection=False,
        )
        self.lista_auto.pack(fill="x", pady=(2, 0))
        fila_saltar_auto = tk.Frame(accion, bg=TARJETA)
        fila_saltar_auto.pack(fill="x", pady=(4, 0))
        self.boton_saltar_auto = ttk.Button(
            fila_saltar_auto, text="Skip selected send",
            command=self._saltar_auto, state="disabled",
        )
        self.boton_saltar_auto.pack(side="left")
        tk.Label(fila_saltar_auto, text="Select a send to skip it",
                 bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 8)).pack(side="left", padx=(8, 0))
        fila_extra = tk.Frame(accion, bg=TARJETA)
        fila_extra.pack(fill="x", pady=(8, 0))
        ttk.Button(
            fila_extra, text="Calendar…", command=self.abrir_calendario
        ).pack(side="left")
        ttk.Button(
            fila_extra, text="Post report…", command=self.abrir_informe_posts
        ).pack(side="left", padx=(8, 0))
        self.var_auto_hora.trace_add("write", lambda *_: self._cambiar_auto())
        self.var_auto_destino.trace_add(
            "write", lambda *_: self._cambiar_auto()
        )

        self.boton_borrar = ttk.Button(
            accion, text="Delete last post", command=self.borrar_ultimo,
            state="disabled",
        )
        self.boton_borrar.pack(anchor="w", pady=(10, 0))

        self.progreso = ttk.Progressbar(
            accion, mode="determinate", maximum=100, value=0,
            style="Acento.Horizontal.TProgressbar",
        )
        self.progreso.pack(fill="x", pady=(14, 10))

        pie = tk.Frame(
            self.pie_derecha, bg=TARJETA, highlightthickness=1,
            highlightbackground=BORDE, bd=0,
        )
        pie.pack(fill="x", pady=(8, 0))
        fila_botones = tk.Frame(pie, bg=TARJETA)
        fila_botones.pack(fill="x", padx=14, pady=9)
        self.boton_publicar = ttk.Button(
            fila_botones, text="Publish", command=self.publicar,
            state="disabled", style="Acento.TButton",
        )
        self.boton_publicar.pack(side="right")
        self.boton_detener = ttk.Button(
            fila_botones, text="Stop", command=self.detener_tanda,
            state="disabled", style="Peligro.TButton",
        )
        self.boton_detener.pack(side="right", padx=(0, 8))
        self.boton_exportar = ttk.Button(
            fila_botones, text="Export JPG…", command=self.exportar_fotos,
            style="Secundario.TButton",
        )
        self.boton_exportar.pack(side="left")

        self.var_destino.trace_add("write", lambda *_: self._actualizar_destino())
        self._actualizar_destino()
        self._mostrar_pagina("cuenta")
        self._refrescar_estado()

    # ------------------------------------------------------------- utilidades
    def escribir(self, texto):
        self.registro.configure(state="normal")
        self.registro.insert("end", texto + "\n")
        self.registro.see("end")
        self.registro.configure(state="disabled")
        _apuntar_actividad(str(texto))

    def _cambiar_tope(self, _evento=None):
        self.tope_dia = self._tope_caja()
        self._mostrar_posts()

    def _tope_caja(self):
        try:
            tope = int(float(str(self.var_tope.get()).replace(",", ".")))
        except (ValueError, tk.TclError):
            tope = MAX_POSTS_DIA
        return max(1, min(60, tope))

    # ------------------------------------------------------------ auto post
    @staticmethod
    def _leer_horas_auto(texto):
        """Horas del auto post: «9», «14:30», separadas por comas."""
        horas = []
        vistos = set()
        for trozo in re.split(r"[,;\s]+", str(texto or "").strip()):
            if not trozo:
                continue
            partes = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", trozo)
            if not partes:
                continue
            hora = int(partes.group(1))
            minuto = partes.group(2)
            if minuto is not None:
                minuto = int(minuto)
                if minuto > 59:
                    continue
            if hora > 23:
                continue
            clave = (hora, minuto)
            if clave in vistos:
                continue
            vistos.add(clave)
            horas.append(clave)
            if len(horas) >= 12:
                break
        if not horas:
            return [(10, None)]
        horas.sort(key=lambda h: (h[0], -1 if h[1] is None else h[1]))
        return horas

    @staticmethod
    def _texto_horas_auto(horas):
        """Texto de las horas del auto post: «9, 14:30, 20»."""
        partes = []
        for hora, minuto in horas:
            if minuto is None:
                partes.append(str(hora))
            else:
                partes.append(f"{hora}:{minuto:02d}")
        return ", ".join(partes)

    def _horas_auto(self):
        return self._leer_horas_auto(self.var_auto_hora.get())

    def _hora_auto(self):
        return self._horas_auto()[0][0]

    @staticmethod
    def _minuto_auto(fecha, indice=0):
        """Minuto al azar de ese turno, siempre el mismo aunque reinicies."""
        semilla = "auto-" + str(fecha)
        if indice:
            semilla += "-" + str(indice)
        return random.Random(semilla).randrange(60)

    def _dias_auto(self):
        return [
            indice for indice, clave in enumerate(DIAS_AUTO)
            if self.var_auto_dias[clave].get()
        ]

    def _destino_auto(self):
        """Destino de los envios automaticos: feed o historia."""
        return DESTINO_AUTO_CLAVE.get(self.var_auto_destino.get(), "feed")

    def _momentos_auto(self, fecha):
        """Todos los momentos del auto post de ese dia, en orden."""
        momentos = []
        for indice, (hora, minuto) in enumerate(self._horas_auto()):
            if minuto is None:
                minuto = self._minuto_auto(fecha.strftime("%Y-%m-%d"), indice)
            momentos.append(datetime(
                fecha.year, fecha.month, fecha.day, hora, minuto
            ))
        return sorted(set(momentos))

    def _momento_auto(self, fecha):
        return self._momentos_auto(fecha)[0]

    @staticmethod
    def _clave_slot(momento):
        return momento.strftime("%Y-%m-%d %H:%M")

    def _slot_hecho(self, momento):
        """True si ese turno ya se publico o viene hecho de una version vieja."""
        clave = self._clave_slot(momento)
        if clave in self._auto_hechos:
            return True
        if self._auto_hecho == momento.strftime("%Y-%m-%d"):
            momentos = self._momentos_auto(momento.date())
            if momentos and momento == momentos[0]:
                return True
        return False

    def _auto_resuelto(self, momento):
        return (
            self._slot_hecho(momento)
            or self._clave_slot(momento) in self._auto_saltados
        )

    def _slot_activo_auto(self, ahora=None):
        """El ultimo turno de hoy ya llegado y sin hacer, o None."""
        if not self.var_auto.get():
            return None
        ahora = ahora or _ahora()
        if ahora.weekday() not in self._dias_auto():
            return None
        pasados = [
            momento for momento in self._momentos_auto(ahora.date())
            if momento <= ahora and not self._auto_resuelto(momento)
        ]
        return max(pasados) if pasados else None

    def _auto_pendiente_hoy(self, ahora=None):
        """True si el auto post de hoy ya llego a su hora y no se hizo."""
        return self._slot_activo_auto(ahora) is not None

    def _proxima_auto(self, ahora=None):
        """El proximo dia y hora en que va a publicar, o None."""
        if not self.var_auto.get():
            return None
        dias = self._dias_auto()
        if not dias:
            return None
        ahora = ahora or _ahora()
        for salto in range(8):
            dia = ahora.date() + timedelta(days=salto)
            if dia.weekday() not in dias:
                continue
            for momento in self._momentos_auto(dia):
                if momento > ahora and not self._auto_resuelto(momento):
                    return momento
        return None

    def _cola_auto(self, ahora=None, limite=COLA_AUTO_VISIBLE):
        """Proximos envios del auto post: momento, destino y estado."""
        if not self.var_auto.get() or not self._dias_auto():
            return []
        ahora = ahora or _ahora()
        cola = []
        activo = self._slot_activo_auto(ahora)
        if activo is not None:
            clave_activo = self._clave_slot(activo)
            fallido = bool(self._auto_fallido) and (
                not self._auto_fallido_slot
                or self._auto_fallido_slot == clave_activo
            )
            cola.append({
                "clave": clave_activo,
                "momento": activo,
                "estado": "failed" if fallido else "waiting",
                "activo": True,
            })
        for salto in range(8):
            dia = ahora.date() + timedelta(days=salto)
            if dia.weekday() not in self._dias_auto():
                continue
            for momento in self._momentos_auto(dia):
                if activo is not None and momento == activo:
                    continue
                if momento <= ahora or self._auto_resuelto(momento):
                    continue
                cola.append({
                    "clave": self._clave_slot(momento),
                    "momento": momento,
                    "estado": "next" if not cola else "scheduled",
                    "activo": False,
                })
                if len(cola) >= limite:
                    return cola
        return cola

    def _cambiar_auto(self, *_args):
        """Guarda la casilla, los dias, las horas y el destino del auto post."""
        if self._cargando_ajustes:
            return
        self._actualizar_etiqueta_auto()
        self._guardar_ajustes()
        self._sincronizar_tarea_auto()

    def _sincronizar_tarea_auto(self):
        """Keeps the Windows task that opens LightSeeAI for auto post."""
        if not getattr(self, "_tareas_auto_activo", False):
            return
        cuenta = self.cuenta_activa or self.cuenta or ""
        activo = bool(self.var_auto.get())
        horas = self._horas_auto() if activo else []
        dias = self._dias_auto() if activo else []

        def tarea():
            try:
                listo = sincronizar_tarea_auto(cuenta, horas, dias)
            except Exception as error:  # noqa: BLE001 - no corta la app
                self.cola.put((
                    "tarea_auto",
                    "Auto post: the Windows task could not be updated: "
                    + mensaje_claro(error),
                ))
                return
            if not listo and activo and dias:
                self.cola.put((
                    "tarea_auto",
                    "Auto post: Windows did not accept the scheduled task. "
                    "The auto post still works while LightSeeAI is open or "
                    "in the tray.",
                ))

        threading.Thread(target=tarea, daemon=True).start()

    def _actualizar_etiqueta_auto(self):
        if not hasattr(self, "etiqueta_auto"):
            return
        if not self.var_auto.get():
            self.etiqueta_auto.configure(
                text="One photo from the watched folder, at the times and "
                "days you pick."
            )
            self._actualizar_cola_auto()
            return
        if self._auto_pendiente_hoy():
            texto = "Auto post: waiting to post today"
        else:
            proxima = self._proxima_auto()
            if proxima is None:
                texto = "Choose at least one day."
            else:
                texto = (
                    "Next auto post: " + proxima.strftime("%a %d %b, %H:%M")
                )
        self.etiqueta_auto.configure(text=texto)
        self._actualizar_cola_auto()

    def _texto_elemento_auto(self, elemento):
        momento = elemento["momento"]
        destino = "Story" if self._destino_auto() == "historia" else "Feed"
        return (
            f"{momento.strftime('%a %d %b, %H:%M')} - {destino} - "
            f"{elemento['estado']}"
        )

    def _actualizar_cola_auto(self):
        """Pinta la cola visible de proximos envios del auto post."""
        if not hasattr(self, "lista_auto"):
            return
        try:
            seleccion = None
            elegidos = self.lista_auto.curselection()
            if elegidos and elegidos[0] < len(self._cola_auto_actual):
                seleccion = self._cola_auto_actual[elegidos[0]]["clave"]
            self.lista_auto.delete(0, "end")
            self._cola_auto_actual = []
            if not self.var_auto.get():
                self.lista_auto.insert("end", "Auto post is off.")
            elif not self._dias_auto():
                self.lista_auto.insert("end", "Choose at least one day.")
            else:
                self._cola_auto_actual = self._cola_auto()
                for elemento in self._cola_auto_actual:
                    self.lista_auto.insert(
                        "end", self._texto_elemento_auto(elemento)
                    )
                if not self._cola_auto_actual:
                    self.lista_auto.insert("end", "No upcoming auto posts.")
            indice = 0
            if seleccion is not None:
                for posicion, elemento in enumerate(self._cola_auto_actual):
                    if elemento["clave"] == seleccion:
                        indice = posicion
                        break
            if self._cola_auto_actual:
                self.lista_auto.selection_set(indice)
                self.lista_auto.activate(indice)
            libre = bool(self._cola_auto_actual) and not self.ocupado
            self.boton_saltar_auto.configure(
                state="normal" if libre else "disabled"
            )
        except tk.TclError:
            pass

    def _saltar_auto(self):
        """Salta el envio elegido en la cola (o el proximo), sin publicarlo."""
        if self.ocupado or not self._cola_auto_actual:
            return
        elegidos = self.lista_auto.curselection()
        indice = elegidos[0] if elegidos else 0
        if indice >= len(self._cola_auto_actual):
            return
        objetivo = self._cola_auto_actual[indice]
        ahora = _ahora()
        saltar = {objetivo["clave"]}
        activo = self._slot_activo_auto(ahora)
        if (activo is not None
                and objetivo["clave"] == self._clave_slot(activo)):
            # Al saltar el turno de ahora, los turnos vencidos anteriores
            # de hoy tampoco se publican.
            for momento in self._momentos_auto(ahora.date()):
                if momento <= activo and not self._auto_resuelto(momento):
                    saltar.add(self._clave_slot(momento))
            if self._auto_fallido or self._auto_intento:
                self._auto_fallido = ""
                self._motivo_auto = ""
                self._auto_fallido_slot = ""
                self._auto_reintento = None
                self._auto_avisado = ""
                self._auto_intento = None
                self._auto_aviso = ""
                self._actualizar_barra_fallos()
        self._auto_saltados.update(saltar)
        self._auto_purgar()
        self._guardar_ajustes()
        self.escribir(
            "Auto post skipped: "
            + objetivo["momento"].strftime("%a %d %b, %H:%M") + "."
        )
        self._actualizar_etiqueta_auto()

    def _auto_purgar(self):
        """Guarda solo los turnos hechos y saltados mas recientes."""
        self._auto_hechos = set(sorted(self._auto_hechos)[-80:])
        self._auto_saltados = set(sorted(self._auto_saltados)[-80:])

    # ------------------------------------------------------------- asistente
    def _pasos_asistente(self):
        """Los cuatro pasos del repaso de primera vez."""
        return (
            {
                "clave": "cuenta",
                "claves": ("cuenta",),
                "titulo": "1. Connect your account",
                "texto": "LightSeeAI posts to Instagram as you. Press «Connect» "
                "in YOUR ACCOUNT. You can change the account later.",
                "destino": "cuenta",
            },
            {
                "clave": "carpeta",
                "claves": ("carpeta",),
                "titulo": "2. Choose your photo folder",
                "texto": "LightSeeAI watches this folder and adds new photos by "
                "itself. Press «Choose folder» in PHOTOS. You can still add "
                "photos by hand.",
                "destino": "carpeta",
            },
            {
                "clave": "firma",
                "claves": ("firma",),
                "titulo": "3. Set border and signature",
                "texto": "The white border makes the photo square. The "
                "signature adds your name or logo to every photo. Both are "
                "optional.",
                "destino": "firma",
            },
            {
                "clave": "auto",
                "claves": ("horario", "avisos"),
                "titulo": "4. Plan auto post and notices",
                "texto": "Auto post publishes one photo at the times and days "
                "you pick. Keep LightSeeAI in the tray or start it with Windows "
                "so it can post and notify you when the window is closed.",
                "destino": "auto",
            },
        )

    def _hay_hora_auto_valida(self):
        """True si el campo de horas tiene al menos una hora valida."""
        texto = str(self.var_auto_hora.get() or "").strip()
        if not texto:
            return False
        for trozo in re.split(r"[,;\s]+", texto):
            partes = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", trozo)
            if not partes:
                continue
            if int(partes.group(1)) > 23:
                continue
            if partes.group(2) is not None and int(partes.group(2)) > 59:
                continue
            return True
        return False

    def _revisar_configuracion(self):
        """Estado de cuenta, carpeta, firma, horario y notificaciones."""
        datos = []

        def agregar(clave, titulo, estado, texto):
            datos.append({
                "clave": clave, "titulo": titulo, "estado": estado,
                "texto": texto,
            })

        if self.cliente is not None:
            cuenta = str(self.cuenta or self.entrada_usuario.get()).strip()
            agregar(
                "cuenta", "Account", "ok",
                f"Connected as @{cuenta}." if cuenta
                else "Connected to Instagram.",
            )
        else:
            agregar(
                "cuenta", "Account", "falta",
                "Connect your Instagram account (YOUR ACCOUNT).",
            )
        carpeta = str(self.var_carpeta.get() or "").strip()
        if not carpeta:
            agregar(
                "carpeta", "Photos folder", "falta",
                "Choose the folder with your photos (PHOTOS, Choose folder).",
            )
        elif not Path(carpeta).is_dir():
            agregar(
                "carpeta", "Photos folder", "falta",
                "The photo folder is missing. Choose it again in PHOTOS.",
            )
        elif not self.var_vigilar.get():
            agregar(
                "carpeta", "Photos folder", "falta",
                "Folder is set. Turn on «Watch folder for new photos» in "
                "PHOTOS so new photos load by themselves.",
            )
        else:
            corta = carpeta if len(carpeta) <= 52 else "..." + carpeta[-49:]
            agregar("carpeta", "Photos folder", "ok", f"Folder: {corta}.")
        if not self.var_firma.get():
            agregar(
                "firma", "Signature", "opcional",
                "Signature is off. Turn it on in BORDER AND SIGNATURE if you "
                "want your name or logo on the photo.",
            )
        else:
            firma = self.entrada_firma.get().strip()
            logo = self._logo_firma()
            if not firma and not logo:
                agregar(
                    "firma", "Signature", "falta",
                    "Signature is on but has no name or image. Write your "
                    "name or turn it off in BORDER AND SIGNATURE.",
                )
            else:
                partes = []
                if firma:
                    partes.append(f"«{firma}»")
                if logo:
                    partes.append("your image")
                agregar(
                    "firma", "Signature", "ok",
                    "Signature on every photo: " + " and ".join(partes) + ".",
                )
        if not self.var_auto.get():
            agregar(
                "horario", "Auto post time", "opcional",
                "Auto post is off. Turn it on in PUBLISH to post at the "
                "times and days you pick.",
            )
        elif not self._dias_auto():
            agregar(
                "horario", "Auto post time", "falta",
                "Auto post is on but has no day selected (PUBLISH).",
            )
        elif not self._hay_hora_auto_valida():
            agregar(
                "horario", "Auto post time", "falta",
                "Times is empty or not valid. Write hours like 9, 14:30, 20 "
                "(PUBLISH).",
            )
        else:
            dias = ", ".join(DIAS_AUTO[i] for i in self._dias_auto())
            horas = self._texto_horas_auto(self._horas_auto())
            destino = "Story" if self._destino_auto() == "historia" else "Feed"
            agregar(
                "horario", "Auto post time", "ok",
                f"Auto post: {horas} on {dias}, to {destino}.",
            )
        if self.var_tray.get() or self.var_inicio.get():
            agregar(
                "avisos", "Notifications", "ok",
                "Notifications are on. Windows shows a notice when a post "
                "ends or fails.",
            )
        else:
            agregar(
                "avisos", "Notifications", "falta",
                "Turn on «Minimize to the tray» or «Start with Windows "
                "(minimized to tray)» so auto post and notifications keep "
                "working when the window is closed.",
            )
        return datos

    def _asistente_visible(self):
        if self._ventana_asistente is None:
            return False
        try:
            return bool(self._ventana_asistente.winfo_exists())
        except tk.TclError:
            return False

    def _abrir_asistente_primera_vez(self):
        """Abre el asistente al arrancar si es la primera vez y hay ventana."""
        if self._asistente_visto or self._ventana_asistente is not None:
            return
        try:
            if self.raiz.state() == "withdrawn" or not self.raiz.winfo_viewable():
                return
        except tk.TclError:
            return
        self.abrir_asistente(0)

    def abrir_informe_problema(self):
        """Ventana para ver el informe de un fallo y abrir un issue en GitHub."""
        if self._ventana_problema is not None:
            try:
                if self._ventana_problema.winfo_exists():
                    self._ventana_problema.deiconify()
                    self._ventana_problema.lift()
                    self._ventana_problema.focus_force()
                    return
            except tk.TclError:
                pass
        ventana, marco = self._ventana_secundaria("Report a problem")
        self._ventana_problema = ventana
        aviso = tk.Label(
            marco,
            text=(
                "LightSeeAI puts the app version, your Windows version and the "
                "last lines of error.log here. Read the report and remove "
                "anything you do not want to share. It has no password and "
                "no session."
            ),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 9), justify="left",
            wraplength=540, anchor="w",
        )
        aviso.grid(row=2, column=0, sticky="w", pady=(0, 10))
        tk.Label(marco, text="Title", bg=TARJETA, fg=TEXTO,
                 font=(FUENTE, 9, "bold")).grid(row=3, column=0, sticky="w")
        var_titulo = tk.StringVar(value=TITULO_INFORME)
        ttk.Entry(marco, textvariable=var_titulo).grid(
            row=4, column=0, sticky="ew", pady=(3, 10)
        )
        area = ScrolledText(
            marco, height=15, width=66, wrap="word", bg=TARJETA_ALT,
            fg=TEXTO, relief="flat", bd=0, font=(FUENTE, 10), padx=8, pady=6,
        )
        area.grid(row=5, column=0, sticky="nsew")
        area.insert("1.0", texto_informe_problema())
        self._menu_de_texto(area)
        etiqueta_aviso = tk.Label(
            marco, text="", bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8),
            justify="left", wraplength=540, anchor="w",
        )
        etiqueta_aviso.grid(row=6, column=0, sticky="w", pady=(8, 0))
        botones = tk.Frame(marco, bg=TARJETA)
        botones.grid(row=7, column=0, sticky="ew", pady=(10, 0))

        def cerrar():
            self._ventana_problema = None
            ventana.destroy()

        def copiar():
            titulo = var_titulo.get().strip() or TITULO_INFORME
            cuerpo = area.get("1.0", "end").strip()
            self.raiz.clipboard_clear()
            self.raiz.clipboard_append(f"{titulo}\n\n{cuerpo}")
            self.raiz.update()
            etiqueta_aviso.configure(
                text="Report copied. Paste it in a new issue on GitHub."
            )

        def abrir():
            titulo = var_titulo.get().strip() or TITULO_INFORME
            cuerpo = area.get("1.0", "end").strip()
            url = url_informe_github(titulo, cuerpo)
            if len(url) > 7000:
                etiqueta_aviso.configure(
                    text=(
                        "The report is too long for a link. Press «Copy report» "
                        "and paste it in a new issue on GitHub."
                    )
                )
                return
            try:
                abierto = webbrowser.open(url)
            except Exception:  # noqa: BLE001 - sin navegador, se copia el texto
                abierto = False
            if abierto:
                etiqueta_aviso.configure(
                    text=(
                        "Your browser opens the GitHub issue page. Check the "
                        "text and press «Submit new issue»."
                    )
                )
            else:
                etiqueta_aviso.configure(
                    text=(
                        "The browser could not open. Press «Copy report» and "
                        "paste it in a new issue on GitHub."
                    )
                )

        ttk.Button(botones, text="Copy report", command=copiar).pack(
            side="left"
        )
        ttk.Button(botones, text="Close", command=cerrar).pack(side="right")
        ttk.Button(
            botones, text="Open GitHub issue", command=abrir,
            style="Acento.TButton",
        ).pack(side="right", padx=(0, 8))
        ventana.protocol("WM_DELETE_WINDOW", cerrar)
        ventana.bind("<Escape>", lambda _e: cerrar())

    def abrir_asistente(self, paso=0):
        """Abre el repaso de primera vez, o lo trae al frente si ya esta."""
        if self._asistente_visible():
            try:
                self._ventana_asistente.deiconify()
                self._ventana_asistente.lift()
                self._ventana_asistente.focus_force()
            except tk.TclError:
                pass
            self._asistente_mostrar_paso(paso)
            return
        ventana, marco = self._ventana_secundaria("First-time setup")
        self._ventana_asistente = ventana
        ventana.protocol("WM_DELETE_WINDOW", self.cerrar_asistente)
        ventana.bind("<Escape>", lambda _e: self.cerrar_asistente())
        contenido = tk.Frame(marco, bg=TARJETA)
        contenido.grid(row=2, column=0, sticky="nsew")

        self.marco_asistente_pasos = tk.Frame(contenido, bg=TARJETA)
        self.etiqueta_asistente_paso = tk.Label(
            self.marco_asistente_pasos, text="", bg=TARJETA, fg=CIAN,
            font=(FUENTE, 8, "bold"), anchor="w",
        )
        self.etiqueta_asistente_paso.pack(fill="x")
        self.etiqueta_asistente_titulo = tk.Label(
            self.marco_asistente_pasos, text="", bg=TARJETA, fg=TEXTO,
            font=(FUENTE, 12, "bold"), anchor="w",
        )
        self.etiqueta_asistente_titulo.pack(fill="x", pady=(2, 0))
        self.etiqueta_asistente_texto = tk.Label(
            self.marco_asistente_pasos, text="", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 9), anchor="w", justify="left",
            wraplength=self._px(450),
        )
        self.etiqueta_asistente_texto.pack(fill="x", pady=(6, 0))
        self.etiqueta_asistente_estado = tk.Label(
            self.marco_asistente_pasos, text="", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 9), anchor="w", justify="left",
            wraplength=self._px(450),
        )
        self.etiqueta_asistente_estado.pack(fill="x", pady=(10, 0))
        self.marco_asistente_acciones = tk.Frame(
            self.marco_asistente_pasos, bg=TARJETA
        )
        self.marco_asistente_acciones.pack(fill="x", pady=(12, 0))

        self.marco_asistente_revision = tk.Frame(contenido, bg=TARJETA)
        tk.Label(
            self.marco_asistente_revision, text="What is missing",
            bg=TARJETA, fg=TEXTO, font=(FUENTE, 12, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 8))
        self.marco_asistente_revision_lista = tk.Frame(
            self.marco_asistente_revision, bg=TARJETA
        )
        self.marco_asistente_revision_lista.pack(fill="both", expand=True)

        pie = tk.Frame(contenido, bg=TARJETA)
        pie.pack(side="bottom", fill="x", pady=(14, 0))
        self.boton_asistente_check = ttk.Button(
            pie, text="Check everything", command=self._asistente_check,
            style="Acento.TButton",
        )
        self.boton_asistente_check.pack(side="left")
        self.boton_asistente_volver = ttk.Button(
            pie, text="Back to steps", command=self._asistente_volver,
        )
        self.boton_asistente_cerrar = ttk.Button(
            pie, text="Close", command=self.cerrar_asistente
        )
        self.boton_asistente_cerrar.pack(side="right")
        self.marco_asistente_nav = tk.Frame(pie, bg=TARJETA)
        self.marco_asistente_nav.pack(side="right", padx=(0, 8))
        self.boton_asistente_atras = ttk.Button(
            self.marco_asistente_nav, text="Back",
            command=self._asistente_atras,
        )
        self.boton_asistente_atras.pack(side="left")
        self.boton_asistente_siguiente = ttk.Button(
            self.marco_asistente_nav, text="Next",
            command=self._asistente_siguiente,
        )
        self.boton_asistente_siguiente.pack(side="left", padx=(8, 0))
        self._asistente_mostrar_paso(paso)
        try:
            ventana.lift()
            ventana.focus_set()
        except tk.TclError:
            pass

    def cerrar_asistente(self, marcar=True):
        """Cierra el asistente y anota que ya se vio."""
        ventana = self._ventana_asistente
        self._ventana_asistente = None
        self._asistente_en_revision = False
        if ventana is not None:
            try:
                ventana.destroy()
            except tk.TclError:
                pass
        if marcar and not self._asistente_visto:
            self._asistente_visto = True
            self._guardar_ajustes()

    def _asistente_atras(self):
        if self._asistente_paso > 0:
            self._asistente_mostrar_paso(self._asistente_paso - 1)

    def _asistente_volver(self):
        self._asistente_mostrar_paso(self._asistente_paso)

    def _asistente_siguiente(self):
        if self._asistente_paso >= len(self._pasos_asistente()) - 1:
            self.cerrar_asistente()
            return
        self._asistente_mostrar_paso(self._asistente_paso + 1)

    def _asistente_crear_acciones(self, indice):
        marco = self.marco_asistente_acciones
        for hijo in marco.winfo_children():
            hijo.destroy()
        self.boton_asistente_accion = None

        def casilla(texto, variable, comando):
            control = self._casilla(marco, texto, variable)
            control.configure(command=comando)
            control.pack(anchor="w", pady=(0, 2))
            return control

        def boton(texto, destino):
            self.boton_asistente_accion = ttk.Button(
                marco, text=texto,
                command=lambda: self._asistente_ir(destino),
            )
            self.boton_asistente_accion.pack(anchor="w", pady=(8, 0))

        if indice == 0:
            boton("Go to account", "cuenta")
        elif indice == 1:
            casilla(
                "Watch folder for new photos", self.var_vigilar,
                self._asistente_cambio,
            )
            carpeta = str(self.var_carpeta.get() or "").strip()
            texto = ("Change folder…" if carpeta and Path(carpeta).is_dir()
                     else "Choose folder…")
            boton(texto, "carpeta")
        elif indice == 2:
            casilla(
                "White border: makes the photo square", self.var_borde,
                self._asistente_cambio,
            )
            casilla(
                "Signature on every photo", self.var_firma,
                self._asistente_cambio,
            )
            boton("Edit signature", "firma")
        else:
            casilla(
                "Minimize to the tray", self.var_tray,
                self._asistente_cambiar_tray,
            )
            casilla(
                "Start with Windows (minimized to tray)", self.var_inicio,
                self._asistente_cambiar_inicio,
            )
            boton("Open auto post", "auto")

    def _asistente_mostrar_paso(self, indice):
        if not self._asistente_visible():
            return
        pasos = self._pasos_asistente()
        indice = max(0, min(len(pasos) - 1, int(indice)))
        self._asistente_paso = indice
        self._asistente_en_revision = False
        self.marco_asistente_revision.pack_forget()
        self.boton_asistente_volver.pack_forget()
        self.marco_asistente_pasos.pack(fill="both", expand=True)
        if not self.boton_asistente_check.winfo_manager():
            self.boton_asistente_check.pack(side="left")
        if not self.marco_asistente_nav.winfo_manager():
            self.marco_asistente_nav.pack(side="right", padx=(0, 8))
        paso = pasos[indice]
        self.etiqueta_asistente_paso.configure(
            text=f"Step {indice + 1} of {len(pasos)}"
        )
        self.etiqueta_asistente_titulo.configure(text=paso["titulo"])
        self.etiqueta_asistente_texto.configure(text=paso["texto"])
        self._asistente_crear_acciones(indice)
        self.boton_asistente_atras.configure(
            state="normal" if indice > 0 else "disabled"
        )
        self.boton_asistente_siguiente.configure(
            text="Finish" if indice == len(pasos) - 1 else "Next"
        )
        self._asistente_actualizar_panel()
        self._centrar_asistente()

    def _asistente_actualizar_panel(self):
        if not self._asistente_visible() or self._asistente_en_revision:
            return
        pasos = self._pasos_asistente()
        if self._asistente_paso >= len(pasos):
            return
        datos = {d["clave"]: d for d in self._revisar_configuracion()}
        self._asistente_datos = datos
        paso = pasos[self._asistente_paso]
        prefijos = {"ok": "Ready", "falta": "To do", "opcional": "Optional"}
        lineas = []
        estados = []
        for clave in paso["claves"]:
            item = datos[clave]
            lineas.append(f"{prefijos[item['estado']]}: {item['texto']}")
            estados.append(item["estado"])
        if "falta" in estados:
            color = COLOR_FALLO
        elif all(estado == "ok" for estado in estados):
            color = EXITO
        else:
            color = TEXTO_SUAVE
        self.etiqueta_asistente_estado.configure(
            text="\n".join(lineas), fg=color
        )

    def _asistente_cambio(self):
        self._guardar_ajustes()
        self._asistente_actualizar_panel()

    def _asistente_cambiar_tray(self):
        self._cambiar_tray()
        self._asistente_actualizar_panel()

    def _asistente_cambiar_inicio(self):
        self._cambiar_inicio()
        self._asistente_actualizar_panel()

    def _asistente_check(self):
        """Muestra el repaso: que esta listo, que falta y que es opcional."""
        if not self._asistente_visible():
            return
        self._asistente_en_revision = True
        self.marco_asistente_pasos.pack_forget()
        self.boton_asistente_check.pack_forget()
        self.marco_asistente_nav.pack_forget()
        if not self.boton_asistente_volver.winfo_manager():
            self.boton_asistente_volver.pack(side="left")
        lista = self.marco_asistente_revision_lista
        for hijo in lista.winfo_children():
            hijo.destroy()
        datos = self._revisar_configuracion()
        faltan = [d for d in datos if d["estado"] == "falta"]
        if faltan:
            resumen = (
                "Still to do: 1 item." if len(faltan) == 1
                else f"Still to do: {len(faltan)} items."
            )
        else:
            resumen = "All set. Nothing is missing."
        self.etiqueta_asistente_resumen = tk.Label(
            lista, text=resumen, bg=TARJETA,
            fg=COLOR_FALLO if faltan else EXITO,
            font=(FUENTE, 10, "bold"), anchor="w", justify="left",
            wraplength=self._px(450),
        )
        self.etiqueta_asistente_resumen.pack(fill="x", pady=(0, 8))
        prefijos = {"ok": "OK", "falta": "TO DO", "opcional": "OPTIONAL"}
        colores = {
            "ok": EXITO, "falta": COLOR_FALLO, "opcional": TEXTO_SUAVE,
        }
        self.etiquetas_asistente_check = {}
        for item in datos:
            etiqueta = tk.Label(
                lista,
                text=f"{prefijos[item['estado']]} — {item['titulo']}: "
                f"{item['texto']}",
                bg=TARJETA, fg=colores[item["estado"]], font=(FUENTE, 9),
                anchor="w", justify="left", wraplength=self._px(450),
            )
            etiqueta.pack(fill="x", pady=(0, 6))
            self.etiquetas_asistente_check[item["clave"]] = etiqueta
        self.marco_asistente_revision.pack(fill="both", expand=True)
        self._centrar_asistente()

    def _asistente_ir(self, destino):
        """Cierra el asistente y lleva a la parte de la ventana que toca."""
        self.cerrar_asistente()
        try:
            self.raiz.deiconify()
            self.raiz.lift()
            self.raiz.attributes("-topmost", True)
            self.raiz.update_idletasks()
            self.raiz.attributes("-topmost", False)
        except tk.TclError:
            pass
        if destino == "cuenta":
            self._mostrar_pagina("cuenta")
            self._cambiar_cuenta()
            self.entrada_usuario.focus_set()
        elif destino == "carpeta":
            self.elegir_carpeta()
        elif destino == "firma":
            self._mostrar_pagina("borde")
            self._desplazar_columna(
                self.lienzo_izquierda, self.marco_izquierda,
                self.entrada_firma, margen=160,
            )
            self.entrada_firma.focus_set()
        elif destino == "auto":
            self._mostrar_pagina("publicar")
            self._desplazar_columna(
                self.lienzo_izquierda, self.marco_izquierda,
                self.casilla_auto, margen=160,
            )
            self.entrada_auto_horas.focus_set()

    @staticmethod
    def _y_en_marco(widget, marco):
        y = 0
        actual = widget
        while actual is not None and actual is not marco:
            y += actual.winfo_y()
            actual = actual.master
        return y

    def _desplazar_columna(self, lienzo, marco, widget, margen=80):
        try:
            total = max(1, marco.winfo_reqheight())
            y = max(0, self._y_en_marco(widget, marco) - margen)
            lienzo.yview_moveto(min(1.0, y / total))
        except (tk.TclError, AttributeError):
            pass

    def _centrar_asistente(self):
        ventana = self._ventana_asistente
        if ventana is None:
            return
        try:
            ventana.update_idletasks()
            ancho = ventana.winfo_reqwidth()
            alto = ventana.winfo_reqheight()
            x = self.raiz.winfo_rootx() + max(
                0, (self.raiz.winfo_width() - ancho) // 2
            )
            y = self.raiz.winfo_rooty() + max(
                0, (self.raiz.winfo_height() - alto) // 3
            )
            x = min(max(0, x), max(0, self.raiz.winfo_screenwidth() - ancho))
            y = min(max(0, y), max(
                0, self.raiz.winfo_screenheight() - alto - 40
            ))
            ventana.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def _revisar_auto(self):
        """Cada medio minuto mira si toca publicar solo."""
        try:
            self._auto_intentar()
        except Exception as error:  # noqa: BLE001 - no corta el reloj
            self.escribir(f"Auto post: {mensaje_claro(error)}")
        finally:
            self._actualizar_etiqueta_auto()
            self._id_auto = self.raiz.after(30000, self._revisar_auto)

    def _auto_intentar(self, ahora=None):
        """Publica una foto si hoy toca y ya llego la hora."""
        if not self.var_auto.get() or self.ocupado:
            return
        if self._ventana_revision is not None:
            return
        ahora = ahora or _ahora()
        activo = self._slot_activo_auto(ahora)
        if activo is None:
            return
        fecha = ahora.strftime("%Y-%m-%d")
        clave_slot = self._clave_slot(activo)
        if self.cliente is None:
            self._auto_recuperar_sesion(ahora)
            return
        if self._auto_reintento and ahora < self._auto_reintento:
            # Fallo de hoy: espera antes de volver a intentarlo solo.
            return
        if (self.var_firma.get() and not self.entrada_firma.get().strip()
                and not self._logo_firma()):
            self._auto_avisar(
                "firma",
                "Auto post: the signature is on but its text and logo are empty.",
            )
            return
        carpeta = self.var_carpeta.get()
        if not carpeta or not Path(carpeta).is_dir():
            self._auto_avisar("carpeta", "Auto post: choose a folder first.")
            return
        ruta = self._proxima_foto_auto(carpeta)
        if not ruta:
            self._auto_avisar(
                fecha,
                "Auto post: there is no new photo in the watched folder.",
            )
            return
        self._auto_intento = (fecha, ruta, clave_slot)
        self._auto_publicar(ruta)

    def _auto_recuperar_sesion(self, ahora):
        """Prueba la sesion guardada en segundo plano si fallo la red."""
        if not SESSION_FILE.exists() or self._auto_conectando:
            return
        if (self._auto_conexion_espera
                and ahora < self._auto_conexion_espera):
            return
        self._auto_conectando = True
        self._auto_conexion_espera = ahora + timedelta(
            minutes=AUTO_ESPERA_FALLO
        )

        def tarea():
            try:
                self._tarea_conectar("", "", "")
            except Exception as error:  # noqa: BLE001 - se reintenta
                if isinstance(error, ERRORES_RED + _ERROR_CONEXION_IG):
                    texto = (
                        "Auto post: no internet to check the saved session. "
                        "It will try again later today."
                    )
                else:
                    texto = (
                        "Auto post: the saved session is not ready. "
                        + mensaje_claro(error)
                    )
                self.cola.put(("auto_conexion", texto))
            finally:
                self._auto_conectando = False

        threading.Thread(target=tarea, daemon=True).start()

    def _auto_avisar(self, clave, texto):
        """Anota un aviso del auto post una sola vez por clave."""
        if self._auto_aviso != clave:
            self._auto_aviso = clave
            self.escribir(texto)

    def _proxima_foto_auto(self, carpeta):
        """La foto apuntada para hoy o la primera de la carpeta sin publicar."""
        hoy = _ahora().strftime("%Y-%m-%d")
        for ruta in fotos_calendario(self._calendario, hoy, carpeta):
            if not Path(ruta).is_file():
                continue
            if self._clave_ruta(ruta) in self.publicadas:
                continue
            huella = self._huella_de(ruta)
            if huella and huella in self.huellas:
                continue
            return ruta
        for ruta in self._fotos_de_carpeta(carpeta, self.var_subcarpetas.get()):
            if self._clave_ruta(ruta) in self.publicadas:
                continue
            huella = self._huella_de(ruta)
            if huella and huella in self.huellas:
                continue
            return ruta
        return ""

    def _texto_auto(self, ruta):
        """El texto de la foto automatica: los ajustes del panel."""
        if self.var_texto_ia.get():
            texto = self.textos_fotos.get(ruta) or self.texto_comun
        else:
            texto = self._texto()
        if self.var_camara.get():
            datos = datos_camara(ruta, self.var_gps.get())
            if datos and datos not in texto:
                texto = f"{texto}\n\n{datos}".strip()
        if (self.var_hashtags.get() and texto
                and not self.var_hashtags_comentario.get()):
            ya = {
                etiqueta.lower()
                for etiqueta in re.findall(r"#[^\s#]+", texto)
            }
            nuevas = [
                etiqueta for etiqueta in self._lista_hashtags()
                if etiqueta.lower() not in ya
            ][:max(0, MAX_HASHTAGS - len(ya))]
            while nuevas and len(texto + "\n\n" + " ".join(nuevas)) > MAX_TEXTO:
                nuevas.pop()
            if nuevas:
                texto = texto + "\n\n" + " ".join(nuevas)
                self._avanzar_turno()
                self._guardar_ajustes()
        return texto.strip()[:MAX_TEXTO]

    def _auto_publicar(self, ruta):
        """Publica la foto sin pasar por la ventana de revision."""
        texto = self._texto_auto(ruta)
        destino = self._destino_auto()
        borde = self.var_borde.get()
        firma = self.entrada_firma.get().strip() if self.var_firma.get() else ""
        self.escribir(f"Auto post: {Path(ruta).name}")
        self.estado("Auto post: publishing...", "#555")
        self._auto_fallido = ""
        self._auto_fallido_slot = ""
        self._motivo_auto = ""
        self._auto_reintento = None
        self._actualizar_barra_fallos()
        self._enviar(
            destino, [ruta], texto, borde, firma, self._posicion(),
            self._estilo_firma(), self._leer_pausa(), auto=True,
        )

    # --------------------------------------------------------------- bandeja
    def _cambiar_tray(self):
        """Guarda la casilla de la bandeja."""
        self._guardar_ajustes()
        if not self.var_tray.get():
            self._detener_tray()

    def _cambiar_inicio(self):
        """Pone o quita LightSeeAI del arranque de Windows."""
        activo = self.var_inicio.get()
        if not poner_inicio_windows(activo):
            self.var_inicio.set(not activo)
            self.escribir(
                "LightSeeAI could not change the Windows startup option."
            )
            self.estado(
                "The Windows startup option could not be changed.", "#a33"
            )
            return
        if activo:
            self.escribir(
                "LightSeeAI will start with Windows, minimized to the tray."
            )
            self.estado(
                "LightSeeAI will start with Windows in the tray.", "#2a7"
            )
        else:
            self.escribir("LightSeeAI will not start with Windows.")
            self.estado("LightSeeAI will not start with Windows.", "#2a7")

    def _imagen_tray(self):
        """El icono de la app para la bandeja, en cuadrado y transparente."""
        try:
            with Image.open(ruta_icono()) as original:
                icono = original.convert("RGBA")
        except (OSError, UnidentifiedImageError):
            return None
        lado = max(icono.size)
        fondo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
        fondo.paste(icono, ((lado - icono.width) // 2,
                            (lado - icono.height) // 2))
        return fondo.resize((64, 64), Image.Resampling.LANCZOS)

    def _iniciar_tray(self):
        """Pone el icono junto al reloj."""
        if pystray is None or self._icono_tray is not None:
            return
        imagen = self._imagen_tray()
        if imagen is None:
            return
        menu = pystray.Menu(
            pystray.MenuItem(
                "Open LightSeeAI",
                lambda *_: self.cola.put(("tray", "abrir")),
                default=True,
            ),
            pystray.MenuItem(
                "Exit", lambda *_: self.cola.put(("tray", "salir"))
            ),
        )
        self._icono_tray = pystray.Icon(
            "LightSeeAI", imagen, f"LightSeeAI {VERSION}", menu
        )
        self._icono_tray.run_detached()

    def _detener_tray(self):
        """Quita el icono de la bandeja."""
        icono = self._icono_tray
        self._icono_tray = None
        if icono is not None:
            try:
                icono.stop()
            except Exception:  # noqa: BLE001 - la bandeja no rompe el cierre
                pass

    def _a_tray(self):
        """Esconde la ventana y deja la app corriendo en la bandeja."""
        self._iniciar_tray()
        if self._icono_tray is None:
            # Sin icono no habría forma de volver a la ventana.
            self.escribir(
                "The tray icon could not be added. The window stays open."
            )
            return
        self._guardar_ajustes()
        self.raiz.withdraw()
        self.escribir(
            "LightSeeAI keeps running in the tray, next to the clock. "
            "Open it from the icon or close it from its menu."
        )
        try:
            self._icono_tray.notify(
                "Still running here. Auto post keeps working.", "LightSeeAI"
            )
        except Exception:  # noqa: BLE001 - el aviso es opcional
            pass

    def _mostrar_ventana(self):
        """Muestra la ventana otra vez, aunque esté minimizada o en la bandeja."""
        self._detener_tray()
        try:
            self.raiz.deiconify()
            self.raiz.state("normal")
            self.raiz.lift()
            self.raiz.attributes("-topmost", True)
            self.raiz.after(
                300, lambda: self.raiz.attributes("-topmost", False)
            )
            self.raiz.focus_force()
        except tk.TclError:
            pass
        if getattr(self, "_reconexion_pendiente", False):
            try:
                self.raiz.after(300, self._pedir_reconectar)
            except tk.TclError:
                pass

    def _pedir_reconectar(self):
        """Guia al usuario a conectar otra vez si la sesion caduco."""
        if not self._reconexion_pendiente:
            return
        self._reconexion_pendiente = False
        self._mostrar_pagina("cuenta")
        try:
            self.entrada_clave.focus_set()
        except tk.TclError:
            pass
        messagebox.showwarning(
            "Session",
            "Instagram closed the session while the app was in the tray. "
            "Type your password if it is empty, press «Connect» and, if "
            "Instagram asks, type the code it sends you. Then press "
            "«Publish» or wait for the next auto post.",
            parent=self.raiz,
        )

    def _salir_desde_tray(self):
        """Cierra la app desde el menu de la bandeja."""
        self.raiz.deiconify()
        self._saliendo = True
        try:
            self._cerrar()
        finally:
            self._saliendo = False

    def _al_minimizar(self, evento=None):
        """Si la opcion esta puesta, minimizar manda la app a la bandeja."""
        if evento is not None and evento.widget is not self.raiz:
            return
        if not self.var_tray.get() or pystray is None or self._saliendo:
            return
        try:
            if self.raiz.state() == "iconic":
                self._a_tray()
        except tk.TclError:
            pass

    def _mostrar_posts(self):
        if not hasattr(self, "etiqueta_posts"):
            return
        self.etiqueta_posts.configure(
            text=f"Today: {self.posts_dia} / {self.tope_dia} posts",
            fg=AVISO if self.posts_dia >= self.tope_dia else TEXTO_SUAVE,
        )
        if hasattr(self, "boton_borrar"):
            libre = not self.ocupado and self.ultimo_post is not None
            self.boton_borrar.configure(state="normal" if libre else "disabled")

    def _foco_actual(self, evento=None):
        """El control con el foco en la ventana del evento, o None."""
        try:
            if evento is not None and evento.widget is not None:
                return evento.widget.winfo_toplevel().focus_get()
            return self.raiz.focus_get()
        except (KeyError, tk.TclError):
            return None

    def _campo_de_texto(self, evento=None):
        """True si el foco está en una caja donde se escribe."""
        foco = self._foco_actual(evento)
        return isinstance(
            foco, (tk.Text, tk.Entry, ttk.Entry, ttk.Spinbox, ttk.Combobox)
        )

    def _campo_con_flechas(self, evento=None):
        """True si el foco usa las flechas para su propio valor."""
        foco = self._foco_actual(evento)
        return isinstance(
            foco,
            (tk.Scale, ttk.Scale, tk.Text, tk.Entry, ttk.Entry,
             tk.Spinbox, ttk.Spinbox, ttk.Combobox, tk.Listbox),
        )

    def _atajo_quitar(self, evento=None):
        if self._campo_de_texto(evento):
            return None
        self.quitar_foto()
        return "break"

    def _atajos_edicion(self, ventana):
        """Atajos de teclado para editar, en la ventana principal o grande."""
        ventana.bind("<Control-z>", self._atajo_deshacer)
        ventana.bind("<Control-y>", self._atajo_rehacer)
        ventana.bind("<Left>", self._atajo_foto_anterior)
        ventana.bind("<Right>", self._atajo_foto_siguiente)
        for tecla in ("<KeyPress-b>", "<KeyPress-B>"):
            ventana.bind(tecla, self._atajo_apretar_antes)
        for tecla in ("<KeyRelease-b>", "<KeyRelease-B>"):
            ventana.bind(tecla, self._atajo_soltar_antes)
        ventana.bind("<FocusOut>", self._soltar_antes)

    def _atajo_deshacer(self, evento=None):
        """Ctrl+Z: deshace el último cambio."""
        if self._campo_de_texto(evento):
            return None
        self.deshacer_foto()
        return "break"

    def _atajo_rehacer(self, evento=None):
        """Ctrl+Y: rehace el último cambio deshecho."""
        if self._campo_de_texto(evento):
            return None
        self.rehacer_foto()
        return "break"

    def _atajo_foto_anterior(self, evento=None):
        """Flecha izquierda: muestra la foto anterior de la lista."""
        if self._campo_con_flechas(evento):
            return None
        self._cambiar_foto(-1)
        return "break"

    def _atajo_foto_siguiente(self, evento=None):
        """Flecha derecha: muestra la foto siguiente de la lista."""
        if self._campo_con_flechas(evento):
            return None
        self._cambiar_foto(1)
        return "break"

    def _atajo_apretar_antes(self, evento=None):
        """Tecla B mantenida: muestra la foto original."""
        if self._campo_de_texto(evento):
            return None
        if self._mirando_antes:
            return "break"
        self._apretar_antes()
        return "break"

    def _atajo_soltar_antes(self, _evento=None):
        """Al soltar la tecla B, vuelve la foto editada."""
        if self._mirando_antes:
            self._soltar_antes()
        return None

    def _cambiar_foto(self, salto):
        """Muestra la foto anterior o siguiente de la lista."""
        if not self.fotos:
            return
        seleccion = self._indices_lista()
        if not seleccion:
            indice = 0 if salto >= 0 else len(self.fotos) - 1
        else:
            indice = self._indice_vista()
            if indice is None:
                indice = seleccion[0]
            nuevo = indice + int(salto)
            if nuevo < 0 or nuevo >= len(self.fotos):
                return
            indice = nuevo
        ruta = self.fotos[indice]
        self._fila_vista = indice
        self.lista.selection_set(())
        self.lista.selection_set(ruta)
        self.lista.see(ruta)
        self.lista.focus(ruta)
        self._pintar_fallos()
        self._mostrar_vista()

    def estado(self, texto, color="#333"):
        tonos = {
            "#333": TEXTO, "#555": TEXTO_SUAVE, "#2a7": EXITO,
            "#a33": ERROR, "#a55": AVISO,
        }
        self.etiqueta_estado.configure(text=texto, fg=tonos.get(color, color or TEXTO_SUAVE))
        self._refrescar_estado()

    def _hay_texto(self):
        """True si hay texto para el post, común o propio de alguna foto."""
        try:
            if self._texto():
                return True
        except tk.TclError:
            return False
        if (getattr(self, "texto_comun", "") or "").strip():
            return True
        return any(
            (texto or "").strip()
            for texto in getattr(self, "textos_fotos", {}).values()
        )

    def _listo_publicar(self):
        """True si hay cuenta, fotos y texto: Publish se puede apretar."""
        if getattr(self, "cliente", None) is None:
            return False
        if getattr(self, "ocupado", False) or not getattr(self, "fotos", None):
            return False
        if not self._hay_texto():
            return False
        try:
            return len(self._texto()) <= MAX_TEXTO
        except tk.TclError:
            return False

    def _actualizar_boton_publicar(self):
        boton = getattr(self, "boton_publicar", None)
        if boton is None:
            return
        try:
            boton.configure(
                state="normal" if self._listo_publicar() else "disabled"
            )
        except tk.TclError:
            pass

    def _foto_con_texto(self, ruta):
        """True si la foto tiene texto propio o si el texto común la cubre."""
        if (self.textos_fotos.get(ruta) or "").strip():
            return True
        if not self._texto():
            return False
        if not self.var_texto_ia.get():
            return True
        return self._foto_texto == ruta

    def _fotos_listas(self):
        """Cuántas fotos tienen texto y cuántas hay en total."""
        total = len(self.fotos)
        listas = sum(1 for ruta in self.fotos if self._foto_con_texto(ruta))
        return listas, total

    def _textos_listos(self):
        """Cuántas fotos tienen su propio texto."""
        return sum(
            1 for ruta in self.fotos
            if (self.textos_fotos.get(ruta) or "").strip()
        )

    def _publicada(self, ruta):
        """True si la foto ya se publicó antes."""
        if self._clave_ruta(ruta) in getattr(self, "publicadas", {}):
            return True
        huella = self._huella_de(ruta)
        return bool(huella) and huella in getattr(self, "huellas", set())

    def _refrescar_estado(self):
        """Pone al día la línea de estado, Publish y la lista de fotos."""
        if not hasattr(self, "etiqueta_resumen"):
            return
        conectado = getattr(self, "cliente", None) is not None
        cuenta = getattr(self, "cuenta", "") or ""
        total = len(self.fotos)
        hay_texto = self._hay_texto()
        partes = [
            f"{total} photo(s) ready" if total else "No photos",
            "text ready" if hay_texto else "text empty",
            f"@{cuenta} connected" if conectado else "not connected",
        ]
        try:
            largo = len(self._texto())
        except tk.TclError:
            largo = 0
        if conectado and total and hay_texto and largo <= MAX_TEXTO:
            siguiente, color = "Ready to publish.", EXITO
        elif not conectado:
            siguiente, color = "Next: connect your account.", AVISO
        elif not total:
            siguiente, color = "Next: add your photos.", AVISO
        elif largo > MAX_TEXTO:
            siguiente, color = "Next: shorten the post text.", ERROR
        else:
            siguiente, color = "Next: write the post text.", AVISO
        self.etiqueta_resumen.configure(text=" · ".join(partes))
        self.etiqueta_siguiente.configure(text=siguiente, fg=color)
        self.punto_estado.configure(fg=color)
        inicio = getattr(self, "marco_inicio", None)
        if inicio is not None:
            try:
                if total:
                    if inicio.winfo_manager():
                        inicio.pack_forget()
                elif not inicio.winfo_manager():
                    inicio.pack(
                        fill="x", pady=(0, 12), before=self.barra_pestanas
                    )
            except tk.TclError:
                pass
        self._actualizar_boton_publicar()
        self._pintar_fallos()
        etiqueta_fotos = getattr(self, "etiqueta_fotos", None)
        if etiqueta_fotos is not None:
            listas, total = self._fotos_listas()
            con_texto = self._textos_listos()
            etiqueta_fotos.configure(
                text=(
                    f"{listas} of {total} ready · "
                    f"{con_texto} of {total} texts"
                )
            )

    def _cargar_usuario_guardado(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if USER_FILE.exists():
            try:
                usuario = USER_FILE.read_text(encoding="utf-8").strip()
            except OSError:
                usuario = ""
            if usuario:
                self.entrada_usuario.insert(0, usuario)
            else:
                PASSWORD_FILE.unlink(missing_ok=True)
        if self.entrada_usuario.get().strip() and PASSWORD_FILE.exists():
            try:
                clave = descifrar_clave(PASSWORD_FILE.read_bytes())
            except OSError:
                clave = ""
            if clave:
                self.entrada_clave.insert(0, clave)
                self.var_recordar_clave.set(True)
            else:
                PASSWORD_FILE.unlink(missing_ok=True)


    def _cargar_ajustes(self):
        if not AJUSTES_FILE.exists():
            return
        try:
            ajustes = json.loads(AJUSTES_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self._cargando_ajustes = True
        # Un archivo viejo no trae la marca: no es un usuario nuevo.
        self._asistente_visto = bool(
            ajustes.get("asistente_visto", True)
        )
        self.estilo_defecto = str(ajustes.get("estilo_defecto", "") or "")
        favoritos = ajustes.get("preset_favoritos")
        self.preset_favoritos = (
            [nombre for nombre in favoritos
             if isinstance(nombre, str) and nombre in PRESETS]
            if isinstance(favoritos, list) else []
        )
        try:
            calidad = int(ajustes.get("export_calidad", 92))
        except (TypeError, ValueError):
            calidad = 92
        self.export_calidad = max(50, min(100, calidad))
        self.var_borde.set(bool(ajustes.get("borde_blanco", True)))
        self.var_firma.set(bool(ajustes.get("firma_activa", False)))
        posicion = str(ajustes.get("posicion", "Bottom right"))
        posicion = POSICIONES_VIEJAS.get(posicion, posicion)
        if posicion in POSICIONES:
            self.var_posicion.set(posicion)
        firma = str(ajustes.get("firma", ""))
        if firma:
            self.entrada_firma.insert(0, firma)
        letra = str(ajustes.get("firma_letra", "Segoe UI"))
        if letra in FUENTES_DISPONIBLES:
            self.var_letra.set(letra)
        self.var_hashtags.set(bool(ajustes.get("hashtags", False)))
        self.var_camara.set(bool(ajustes.get("camara", False)))
        self.var_gps.set(bool(ajustes.get("gps", False)))
        self._estado_gps()
        self.var_texto_ia.set(bool(ajustes.get("texto_ia", False)))
        try:
            tope = int(ajustes.get("max_posts_dia", MAX_POSTS_DIA))
        except (TypeError, ValueError):
            tope = MAX_POSTS_DIA
        self.tope_dia = max(1, min(60, tope))
        self.var_tope.set(str(self.tope_dia))
        guardadas = ajustes.get("hashtags_lista")
        if isinstance(guardadas, list):
            lista = limpiar_lista("\n".join(str(x) for x in guardadas))
            if lista:
                self.hashtags = lista
        self.nombre_hashtag = str(ajustes.get("hashtags_nombre", ""))
        try:
            self.hashtags_por_post = max(
                1, min(MAX_HASHTAGS, int(ajustes.get("hashtags_por_post", 15)))
            )
        except (TypeError, ValueError):
            self.hashtags_por_post = 15
        try:
            self.hashtags_turno = max(0, int(ajustes.get("hashtags_turno", 0)))
        except (TypeError, ValueError):
            self.hashtags_turno = 0
        motor = motor_caption()
        if motor is not None:
            try:
                self._poner_controles_ia(motor["cargar"]())
            except Exception:  # noqa: BLE001 - quedan los de reserva
                pass
        try:
            guardada = float(ajustes.get("firma_opacidad", 0.85))
            self.var_opacidad.set(min(max(guardada, 0.2), 1.0))
        except (TypeError, ValueError):
            pass
        self._cambiar_opacidad()
        try:
            self.var_pausa.set(max(1, min(60, int(ajustes.get("pausa_minutos", 5)))))
        except (TypeError, ValueError):
            pass
        unidad = str(ajustes.get("pausa_unidad", "minute(s)"))
        if unidad in UNIDADES_PAUSA:
            self.var_pausa_unidad.set(unidad)
        try:
            hora = int(ajustes.get("pausa_hora", 10))
        except (TypeError, ValueError):
            hora = 10
        self.var_pausa_hora.set(str(max(0, min(23, hora))))
        destino = ajustes.get("destino", "feed")
        if destino in ("feed", "separadas", "historia", "reel"):
            self.var_destino.set(destino)
        self.var_reintentar.set(bool(ajustes.get("reintentar", True)))
        self.var_vigilar.set(bool(ajustes.get("vigilar", False)))
        self.var_subcarpetas.set(bool(ajustes.get("subcarpetas", False)))
        self.var_carpeta.set(str(ajustes.get("carpeta", "")))
        self._mostrar_carpeta()
        self._aplicar_ventana(ajustes.get("ventana", ""))
        if ajustes.get("maximizada"):
            try:
                self.raiz.state("zoomed")
            except tk.TclError:
                pass
        self.var_auto.set(bool(ajustes.get("auto_post", False)))
        auto_horas = ajustes.get("auto_horas")
        if isinstance(auto_horas, str) and auto_horas.strip():
            self.var_auto_hora.set(
                self._texto_horas_auto(self._leer_horas_auto(auto_horas))
            )
        else:
            try:
                hora = int(ajustes.get("auto_hora", 10))
            except (TypeError, ValueError):
                hora = 10
            self.var_auto_hora.set(str(max(0, min(23, hora))))
        dias = ajustes.get("auto_dias", [])
        if not isinstance(dias, list):
            dias = []
        elegidos = {int(d) for d in dias if isinstance(d, (int, float))}
        for indice, clave in enumerate(DIAS_AUTO):
            self.var_auto_dias[clave].set(indice in elegidos)
        auto_destino = str(ajustes.get("auto_destino") or "")
        if auto_destino not in DESTINO_AUTO_CLAVE.values():
            auto_destino = (
                "historia" if str(ajustes.get("destino")) == "historia"
                else "feed"
            )
        self.var_auto_destino.set(
            "Story" if auto_destino == "historia" else "Feed post"
        )
        hechos = ajustes.get("auto_hechos", [])
        self._auto_hechos = (
            {str(clave) for clave in hechos if isinstance(clave, str)}
            if isinstance(hechos, list) else set()
        )
        saltados = ajustes.get("auto_saltados", [])
        self._auto_saltados = (
            {str(clave) for clave in saltados if isinstance(clave, str)}
            if isinstance(saltados, list) else set()
        )
        self._auto_purgar()
        self._auto_hecho = str(ajustes.get("auto_hecho", ""))
        self._copia_auto = str(ajustes.get("copia_auto", "") or "")
        self._carpeta_copia_extra = str(ajustes.get("copia_extra", "") or "")
        self.var_tray.set(bool(ajustes.get("tray", False)))
        self._auto_fallido = str(ajustes.get("auto_fallido", "") or "")
        self._auto_fallido_slot = str(
            ajustes.get("auto_fallido_slot", "") or ""
        )
        self._motivo_auto = str(ajustes.get("motivo_auto", "") or "")
        if self._auto_fallido and not Path(self._auto_fallido).is_file():
            self._auto_fallido = ""
            self._auto_fallido_slot = ""
            self._motivo_auto = ""
        self._auto_avisado = self._auto_fallido
        color = str(ajustes.get("borde_color", "#ffffff") or "#ffffff")
        try:
            ImageColor.getrgb(color)
        except (ValueError, AttributeError, TypeError):
            color = "#ffffff"
        self._borde_hex = color
        self.var_borde_color.set("")
        self.var_borde_color.set(self._nombre_color_borde())
        self.var_borde_grosor.set(float(
            _numero_ajuste(ajustes.get("borde_grosor", 0), 0, 100)
        ))
        self.var_polaroid.set(bool(ajustes.get("polaroid", False)))
        tipo_marco = str(ajustes.get("marco_tipo") or "").strip()
        if tipo_marco not in MARCOS_FOTO:
            tipo_marco = (
                "Polaroid" if bool(ajustes.get("polaroid", False)) else "Classic"
            )
        self.var_marco_tipo.set(tipo_marco)
        self.var_primer_comentario.set(
            str(ajustes.get("primer_comentario", "") or "")
        )
        self.var_hashtags_comentario.set(
            bool(ajustes.get("hashtags_comentario", False))
        )
        self.var_voz_ia.set(bool(ajustes.get("voz_ia", True)))
        self.var_video_inicio.set(str(ajustes.get("video_inicio", "0")))
        self.var_video_fin.set(str(ajustes.get("video_fin", "0")))
        musica = str(ajustes.get("musica", "None") or "None")
        if musica not in [nombre for nombre, _ruta in pistas_musica()]:
            musica = "None"
        self.var_musica.set(musica)
        self.var_vol_musica.set(
            self._volumen_ajuste(ajustes.get("volumen_musica", 100), 100)
        )
        self.var_vol_original.set(
            self._volumen_ajuste(ajustes.get("volumen_original", 50), 50)
        )
        fondo = str(ajustes.get("fondo", FONDOS_FOTO[0]))
        if fondo in FONDOS_FOTO:
            self.var_fondo.set(fondo)
        self.var_firma_logo.set(bool(ajustes.get("firma_logo_activo", False)))
        self.ruta_logo_firma = str(ajustes.get("firma_logo", "") or "")
        self._actualizar_etiqueta_logo()
        self._cargando_ajustes = False
        self._actualizar_destino()
        self._actualizar_etiqueta_auto()
        self._actualizar_barra_fallos()
        self._cargar_auto_cuenta()
        self._actualizar_etiqueta_voz()

    def _recordar_ventana(self, evento=None):
        """Anota el tamaño y la posición cuando la ventana no está maximizada."""
        if evento is not None and evento.widget is not self.raiz:
            return
        try:
            if self.raiz.state() != "normal":
                return
            if self.raiz.winfo_width() < 300 or self.raiz.winfo_height() < 300:
                return
            self._ventana_normal = self.raiz.geometry()
        except tk.TclError:
            pass

    def _ventana_actual(self):
        """Tamaño y posición para guardar; nunca un valor de ventana escondida."""
        try:
            if (self.raiz.state() == "normal"
                    and self.raiz.winfo_width() >= 300
                    and self.raiz.winfo_height() >= 300):
                return self.raiz.geometry()
        except tk.TclError:
            pass
        return self._ventana_normal

    def _aplicar_ventana(self, texto):
        """Devuelve la ventana a su tamaño y posición guardados, si se puede."""
        if not isinstance(texto, str):
            return
        partes = re.match(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$", texto.strip())
        if not partes:
            return

        ancho, alto, x, y = (int(valor) for valor in partes.groups())
        ancho_min, alto_min = self.raiz.minsize()
        if ancho < ancho_min or alto < alto_min:
            # Un tamaño imposible (por ejemplo 1x1): queda el tamaño normal.
            return
        pantalla_ancho = self.raiz.winfo_screenwidth()
        pantalla_alto = self.raiz.winfo_screenheight()

        # Si la ventana quedaría fuera de la pantalla, se centra.
        if (x < 0 or y < 0 or x + 200 > pantalla_ancho
                or y + 100 > pantalla_alto
                or x + ancho > pantalla_ancho + 2
                or y + alto > pantalla_alto + 30):
            x = max(0, (pantalla_ancho - ancho) // 2)
            y = max(0, (pantalla_alto - alto) // 3)

        ancho = min(ancho, pantalla_ancho)
        alto = min(alto, pantalla_alto)
        self.raiz.geometry(f"{ancho}x{alto}+{x}+{y}")
        self._ventana_normal = f"{ancho}x{alto}+{x}+{y}"

    def _olvidar_clave_si_toca(self, *_args):
        """Borra la contraseña guardada si quitas las casillas."""
        if self.var_recordar.get() and self.var_recordar_clave.get():
            return
        try:
            PASSWORD_FILE.unlink(missing_ok=True)
        except OSError:
            pass

    def _guardar_clave(self, clave):
        """Guarda la contraseña cifrada para la cuenta de Windows."""
        datos = cifrar_clave(clave)
        if not datos:
            self._avisar("log", "Windows could not save the password. It is not kept.")
            return
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            PASSWORD_FILE.write_bytes(datos)
            self._avisar("log", "Password saved for this Windows user.")
        except OSError:
            self._avisar("log", "The password file could not be written.")

    def _guardar_ajustes(self):
        if getattr(self, "_cargando_ajustes", False):
            return
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        ajustes = {
            "borde_blanco": self.var_borde.get(),
            "firma_activa": self.var_firma.get(),
            "firma": self.entrada_firma.get().strip(),
            "posicion": self.var_posicion.get(),
            "firma_letra": self.var_letra.get(),
            "firma_opacidad": round(self._estilo_firma()["opacidad"], 2),
            "firma_logo_activo": self.var_firma_logo.get(),
            "firma_logo": self.ruta_logo_firma,
            "borde_color": self._color_borde(),
            "borde_grosor": self._grosor_marco(),
            "polaroid": marco_efectivo(
                self.var_marco_tipo.get(), self.var_polaroid.get()
            ) == "Polaroid",
            "marco_tipo": marco_efectivo(
                self.var_marco_tipo.get(), self.var_polaroid.get()
            ),
            "fondo": self.var_fondo.get(),
            "primer_comentario": self.var_primer_comentario.get().strip(),
            "hashtags_comentario": bool(self.var_hashtags_comentario.get()),
            "voz_ia": bool(self.var_voz_ia.get()),
            "video_inicio": str(self.var_video_inicio.get()).strip(),
            "video_fin": str(self.var_video_fin.get()).strip(),
            "musica": self.var_musica.get(),
            "volumen_musica": self._volumen_actual(self.var_vol_musica, 100),
            "volumen_original": self._volumen_actual(
                self.var_vol_original, 50
            ),
            "estilo_defecto": self.estilo_defecto,
            "preset_favoritos": list(self.preset_favoritos),
            "export_calidad": self.export_calidad,
            "pausa_minutos": self._minutos_pausa(),
            "pausa_unidad": self.var_pausa_unidad.get(),
            "pausa_hora": self._hora_pausa(),
            "destino": self.var_destino.get(),
            "reintentar": self.var_reintentar.get(),
            "vigilar": self.var_vigilar.get(),
            "hashtags": self.var_hashtags.get(),
            "camara": self.var_camara.get(),
            "gps": self.var_gps.get(),
            "texto_ia": self.var_texto_ia.get(),
            "max_posts_dia": self._tope_caja(),
            "hashtags_lista": list(self.hashtags),
            "hashtags_nombre": self.nombre_hashtag,
            "hashtags_por_post": self.hashtags_por_post,
            "hashtags_turno": self.hashtags_turno,
            "subcarpetas": self.var_subcarpetas.get(),
            "carpeta": self.var_carpeta.get(),
            "auto_post": self.var_auto.get(),
            "auto_hora": self._hora_auto(),
            "auto_horas": self._texto_horas_auto(self._horas_auto()),
            "auto_destino": self._destino_auto(),
            "auto_dias": [
                indice for indice, clave in enumerate(DIAS_AUTO)
                if self.var_auto_dias[clave].get()
            ],
            "auto_hecho": self._auto_hecho,
            "auto_hechos": sorted(self._auto_hechos),
            "auto_saltados": sorted(self._auto_saltados),
            "auto_fallido": self._auto_fallido,
            "auto_fallido_slot": self._auto_fallido_slot,
            "copia_auto": self._copia_auto,
            "copia_extra": self._carpeta_copia_extra,
            "motivo_auto": self._motivo_auto,
            "tray": self.var_tray.get(),
            "asistente_visto": self._asistente_visto,
            "ventana": self._ventana_actual(),
            "maximizada": self.raiz.state() == "zoomed"
            if self.raiz.winfo_exists() else False,
        }
        try:
            AJUSTES_FILE.write_text(
                json.dumps(ajustes, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass
        if self.cuenta_activa:
            self._guardar_auto_cuenta()

    def _guardar_borrador(self):
        """Guarda el texto y las fotos para seguir la próxima vez."""
        borrador = {
            "texto": self._texto_del_post(),
            "fotos": list(self.fotos),
            "textos_fotos": dict(self.textos_fotos),
            "transformaciones": copy.deepcopy(self.transformaciones),
        }
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            BORRADOR_FILE.write_text(
                json.dumps(borrador, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _cargar_borrador(self):
        """Devuelve a la ventana el texto y las fotos de la última vez."""
        try:
            borrador = json.loads(BORRADOR_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        fotos = [str(ruta) for ruta in borrador.get("fotos", [])
                 if Path(str(ruta)).is_file()]
        if fotos:
            self._agregar_rutas(fotos, fijar_carpeta=False)
        textos = borrador.get("textos_fotos", {})
        self.textos_fotos = {
            ruta: str(textos[ruta]) for ruta in self.fotos if textos.get(ruta)
        }
        giros = borrador.get("transformaciones", {})
        if isinstance(giros, dict):
            for ruta in self.fotos:
                datos = giros.get(ruta)
                if isinstance(datos, dict):
                    self.transformaciones[ruta] = normalizar_edicion(datos)
        texto = str(borrador.get("texto", "")).strip()
        if texto:
            self._poner_texto(texto)
        if self.var_texto_ia.get() and self.fotos:
            self._foto_texto = ""
            self._mostrar_texto_foto(self.fotos[0])
        if fotos or texto:
            self.escribir(
                f"Draft from last time: {len(fotos)} photo(s) and the text."
            )

    def _confirmar_cierre(self):
        """Pregunta antes de cerrar si el lote todavía va o espera."""
        texto = (
            "The app is still working: a post, the connection or a pause of "
            "the batch is in progress.\n\nIf you close it now, the work stops. "
            "The photos that are left are not posted."
        )
        if self.fotos:
            texto += (
                f"\n\n{len(self.fotos)} photo(s) are still in the list. They "
                "stay in the draft for the next time."
            )
        texto += "\n\nClose the app completely and stop the work?"
        return messagebox.askyesno("Close", texto, parent=self.raiz)

    def _preguntar_cierre(self):
        """Al apretar la X: cerrar del todo o dejar la app en la bandeja."""
        if pystray is None:
            return "cerrar"
        ventana = tk.Toplevel(self.raiz)
        ventana.title("Close LightSeeAI")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.resizable(False, False)
        marco = tk.Frame(ventana, bg=TARJETA, padx=20, pady=16)
        marco.pack(padx=14, pady=14)
        tk.Label(marco, text="Close LightSeeAI?", bg=TARJETA, fg=TEXTO,
                 font=(FUENTE, 12, "bold")).pack(anchor="w")
        tk.Label(
            marco,
            text=("Keep it running in the background, in the tray next to the "
                  "clock: the auto post and the folder watch go on.\n\n"
                  "Or close it completely: nothing posts until you open "
                  "it again."),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 9), justify="left",
            wraplength=440,
        ).pack(anchor="w", pady=(8, 14))
        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(fill="x")
        resultado = {"valor": "cancelar"}

        def elegir(valor):
            resultado["valor"] = valor
            ventana.destroy()

        for texto_boton, valor, estilo_boton in (
            ("Keep running in the background", "tray", "Acento.TButton"),
            ("Close completely", "cerrar", "TButton"),
            ("Cancel", "cancelar", "TButton"),
        ):
            ttk.Button(
                botones, text=texto_boton, style=estilo_boton,
                command=lambda v=valor: elegir(v),
            ).pack(side="left", padx=(0, 8))
        ventana.protocol("WM_DELETE_WINDOW", lambda: elegir("cancelar"))
        barra_titulo_oscuro(ventana)
        try:
            ventana.grab_set()
        except tk.TclError:
            pass
        self.raiz.wait_window(ventana)
        return resultado["valor"]

    def _cerrar(self):
        if not self._saliendo:
            eleccion = self._preguntar_cierre()
            if eleccion == "cancelar":
                return
            if eleccion == "tray":
                self._a_tray()
                return
        if self.ocupado:
            if not self._confirmar_cierre():
                return
            self.detener.set()
        self._detener_tray()
        self._guardar_ajustes()
        self._guardar_borrador()
        self._guardar_cuenta_actual()
        self._auto_ia_cola.put(None)
        for identificador in (getattr(self, "_id_cola", None),
                              getattr(self, "_id_carpeta", None),
                              getattr(self, "_id_auto", None),
                              getattr(self, "_id_copia", None),
                              getattr(self, "_id_espera_conectar", None)):
            if identificador:
                try:
                    self.raiz.after_cancel(identificador)
                except tk.TclError:
                    pass
        self.raiz.destroy()

    # --------------------------------------------------------------- cuentas
    def _archivos_cuenta(self):
        return [globals()[nombre] for nombre in ARCHIVOS_CUENTA]

    def _carpeta_cuenta(self, usuario=None):
        usuario = (usuario or self.cuenta_activa or "").strip()
        if not usuario:
            return None
        return CUENTAS_DIR / nombre_carpeta_cuenta(usuario)

    def _refrescar_combo_cuentas(self):
        if not hasattr(self, "combo_cuentas"):
            return
        try:
            self.combo_cuentas.configure(values=list(self.cuentas))
            self.var_cuenta_sel.set(self.cuenta_activa or "")
        except tk.TclError:
            pass

    def _cargar_cuentas(self):
        """Lee las cuentas guardadas y elige la activa."""
        datos = leer_cuentas(CUENTAS_FILE)
        cuentas = list(datos.get("cuentas") or [])
        activa = str(datos.get("activa") or "")
        usuario = ""
        try:
            if USER_FILE.exists():
                usuario = USER_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            usuario = ""
        if not cuentas and usuario:
            cuentas = [usuario]
            activa = usuario
        if activa not in cuentas:
            activa = cuentas[0] if cuentas else ""
        if not usuario and activa:
            try:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                USER_FILE.write_text(activa, encoding="utf-8")
            except OSError:
                pass
        self.cuentas = cuentas
        self.cuenta_activa = activa
        self._refrescar_combo_cuentas()

    def _guardar_cuenta_actual(self):
        """Guarda los archivos de la cuenta activa en su carpeta."""
        carpeta = self._carpeta_cuenta()
        if carpeta is None:
            return
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
        except OSError:
            return
        for ruta in self._archivos_cuenta():
            try:
                if ruta.exists():
                    shutil.copy2(ruta, carpeta / ruta.name)
            except OSError:
                pass
        self._guardar_auto_cuenta(carpeta)

    def _materializar_cuenta(self, usuario, conservar_sesion=False):
        """Pone en la carpeta de datos los archivos de una cuenta."""
        carpeta = CUENTAS_DIR / nombre_carpeta_cuenta(usuario)
        conservar = (
            {SESSION_FILE.name, DEVICE_FILE.name, USER_FILE.name,
             PASSWORD_FILE.name}
            if conservar_sesion else set()
        )
        for ruta in self._archivos_cuenta():
            if ruta.name in conservar:
                continue
            origen = carpeta / ruta.name
            try:
                if origen.is_file():
                    shutil.copy2(origen, ruta)
                else:
                    ruta.unlink(missing_ok=True)
            except OSError:
                pass

    def _registrar_cuenta(self, usuario):
        """Apunta la cuenta que se conectó y guarda sus archivos."""
        usuario = str(usuario or "").strip()
        if not usuario:
            return
        anterior = self.cuenta_activa
        if usuario not in self.cuentas:
            self.cuentas.append(usuario)
        self.cuenta_activa = usuario
        guardar_cuentas(
            CUENTAS_FILE, {"activa": usuario, "cuentas": list(self.cuentas)}
        )
        self._refrescar_combo_cuentas()
        if (anterior and anterior != usuario
                and not (self._carpeta_cuenta() / "auto.json").is_file()):
            self._auto_por_defecto()
        self._cargar_auto_cuenta()
        self._guardar_cuenta_actual()
        self._actualizar_etiqueta_voz()

    def _elegir_cuenta(self, _evento=None):
        """Botón y lista para cambiar de cuenta."""
        usuario = self.var_cuenta_sel.get().strip()
        if not usuario or usuario == self.cuenta_activa:
            return
        self.cambiar_cuenta_a(usuario)

    def cambiar_cuenta_a(self, usuario):
        """Cambia a otra cuenta guardada: archivos, datos, auto post y sesión."""
        usuario = str(usuario or "").strip()
        if not usuario or usuario == self.cuenta_activa:
            return
        if self.ocupado:
            messagebox.showinfo(
                "Accounts",
                "Wait for the app to finish its work before changing the "
                "account.",
                parent=self.raiz,
            )
            self._refrescar_combo_cuentas()
            return
        self._guardar_cuenta_actual()
        self._materializar_cuenta(usuario, conservar_sesion=False)
        self.cuenta_activa = usuario
        guardar_cuentas(
            CUENTAS_FILE, {"activa": usuario, "cuentas": list(self.cuentas)}
        )
        self._refrescar_combo_cuentas()
        if not (self._carpeta_cuenta() / "auto.json").is_file():
            self._auto_por_defecto()
        self._recargar_cuenta()
        self.escribir(f"Account changed to @{usuario}.")
        if SESSION_FILE.exists():
            self.estado(f"Checking the saved session of @{usuario}...", "#555")
            self.conectar(solo_sesion=True)
        else:
            self.estado(
                f"Type the password of @{usuario} and press «Connect».", AVISO
            )
        self._mostrar_pagina("cuenta")

    def _recargar_cuenta(self):
        """Carga en la ventana las fotos, textos e historial de la cuenta activa."""
        self.cliente = None
        self.cuenta = ""
        self._reconexion_pendiente = False
        self.etiqueta_cuenta.configure(
            text="Not connected", fg=CIAN, bg="#10263d"
        )
        self.fila_cuenta_conectada.pack_forget()
        self.formulario_cuenta.pack(fill="x")
        self.entrada_clave.delete(0, "end")
        self.entrada_usuario.delete(0, "end")
        if self.cuenta_activa:
            self.entrada_usuario.insert(0, self.cuenta_activa)
        self.fotos.clear()
        self.lista.delete(*self.lista.get_children())
        self._miniaturas.clear()
        self.transformaciones.clear()
        self.fallidas.clear()
        self._textos_fallidos.clear()
        self.textos_fotos.clear()
        self.texto_comun = ""
        self._foto_texto = ""
        self._auto_hechos = set()
        self._auto_saltados = set()
        self._auto_hecho = ""
        self._auto_fallido = ""
        self._auto_fallido_slot = ""
        self._motivo_auto = ""
        self._auto_intento = None
        self._auto_reintento = None
        self._auto_avisado = ""
        self._auto_aviso = ""
        self._cargar_publicadas()
        self._cargar_huellas()
        self._cargar_posts()
        self._cargar_textos()
        self._cargar_calendario()
        self._cargar_borrador()
        self._cargar_auto_cuenta()
        self._cargar_clave_guardada()
        self._reiniciar_historial()
        self._refrescar_estado()
        self._mostrar_vista()
        self._actualizar_etiqueta_auto()
        self._actualizar_etiqueta_voz()
        self._pintar_calendario()
        self._sincronizar_tarea_auto()

    def _cargar_clave_guardada(self):
        """Pone la clave guardada de la cuenta activa en el formulario."""
        if not self.entrada_usuario.get().strip() or not PASSWORD_FILE.exists():
            return
        try:
            clave = descifrar_clave(PASSWORD_FILE.read_bytes())
        except OSError:
            clave = ""
        if clave:
            self.entrada_clave.delete(0, "end")
            self.entrada_clave.insert(0, clave)
            self.var_recordar_clave.set(True)

    def _auto_para_cuenta(self):
        return {
            "auto_post": self.var_auto.get(),
            "auto_hora": self._hora_auto(),
            "auto_horas": self._texto_horas_auto(self._horas_auto()),
            "auto_destino": self._destino_auto(),
            "auto_dias": [
                indice for indice, clave in enumerate(DIAS_AUTO)
                if self.var_auto_dias[clave].get()
            ],
            "auto_hecho": self._auto_hecho,
            "auto_hechos": sorted(self._auto_hechos),
            "auto_saltados": sorted(self._auto_saltados),
            "auto_fallido": self._auto_fallido,
            "auto_fallido_slot": self._auto_fallido_slot,
            "motivo_auto": self._motivo_auto,
            "carpeta": self.var_carpeta.get(),
            "vigilar": self.var_vigilar.get(),
            "subcarpetas": self.var_subcarpetas.get(),
        }

    def _guardar_auto_cuenta(self, carpeta=None):
        """Guarda el auto post y su cola de la cuenta activa."""
        carpeta = carpeta or self._carpeta_cuenta()
        if carpeta is None:
            return
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / "auto.json").write_text(
                json.dumps(
                    self._auto_para_cuenta(), ensure_ascii=False, indent=2
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _auto_por_defecto(self):
        """Auto post of a new account: off and with no folder."""
        self._cargando_ajustes = True
        try:
            self.var_auto.set(False)
            self.var_auto_hora.set("10")
            self.var_auto_destino.set("Feed post")
            for clave in DIAS_AUTO:
                self.var_auto_dias[clave].set(False)
            self.var_carpeta.set("")
            self.var_vigilar.set(False)
            self.var_subcarpetas.set(False)
        finally:
            self._cargando_ajustes = False
        self._mostrar_carpeta()

    def _cargar_auto_cuenta(self):
        """Lee el auto post y su cola de la cuenta activa."""
        carpeta = self._carpeta_cuenta()
        if carpeta is None:
            return
        try:
            datos = json.loads(
                (carpeta / "auto.json").read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            return
        if not isinstance(datos, dict):
            return
        self._cargando_ajustes = True
        try:
            self.var_auto.set(bool(datos.get("auto_post", False)))
            horas = datos.get("auto_horas")
            if isinstance(horas, str) and horas.strip():
                self.var_auto_hora.set(
                    self._texto_horas_auto(self._leer_horas_auto(horas))
                )
            self.var_auto_destino.set(
                "Story" if str(datos.get("auto_destino") or "") == "historia"
                else "Feed post"
            )
            dias = datos.get("auto_dias", [])
            elegidos = (
                {int(d) for d in dias if isinstance(d, (int, float))}
                if isinstance(dias, list) else set()
            )
            for indice, clave in enumerate(DIAS_AUTO):
                self.var_auto_dias[clave].set(indice in elegidos)
            self._auto_hechos = {
                str(c) for c in datos.get("auto_hechos", [])
                if isinstance(c, str)
            }
            self._auto_saltados = {
                str(c) for c in datos.get("auto_saltados", [])
                if isinstance(c, str)
            }
            self._auto_hecho = str(datos.get("auto_hecho", "") or "")
            self._auto_fallido = str(datos.get("auto_fallido", "") or "")
            self._auto_fallido_slot = str(
                datos.get("auto_fallido_slot", "") or ""
            )
            self._motivo_auto = str(datos.get("motivo_auto", "") or "")
            self._auto_avisado = self._auto_fallido
            self.var_carpeta.set(str(datos.get("carpeta", "") or ""))
            self.var_vigilar.set(bool(datos.get("vigilar", False)))
            self.var_subcarpetas.set(bool(datos.get("subcarpetas", False)))
            self._mostrar_carpeta()
            self._auto_purgar()
        finally:
            self._cargando_ajustes = False
        self._actualizar_destino()
        self._actualizar_etiqueta_auto()
        self._actualizar_cola_auto()
        self._actualizar_barra_fallos()

    def _leer_corte_video(self):
        """Inicio y fin en segundos del corte del reel. 0 en el fin es todo."""
        def numero(valor):
            try:
                return max(0.0, float(str(valor).replace(",", ".")))
            except (TypeError, ValueError):
                return 0.0
        return (
            numero(self.var_video_inicio.get()),
            numero(self.var_video_fin.get()),
        )

    def _cambiar_corte_video(self):
        """Guarda el corte y muestra en la vista previa su cuadro de inicio."""
        self._guardar_ajustes()
        self._refrescar_vista_video()

    def _musica_elegida(self):
        """Nombre de la pista libre elegida, o "" si es «None»."""
        nombre = str(self.var_musica.get() or "None")
        return nombre if ruta_musica(nombre) else ""

    @staticmethod
    def _volumen_ajuste(valor, defecto=100):
        """Porcentaje de volumen 0..100; ``defecto`` si no es un número."""
        try:
            return int(round(min(100.0, max(0.0, float(valor)))))
        except (TypeError, ValueError):
            return int(defecto)

    def _volumen_actual(self, variable, defecto):
        """Valor 0..100 de una variable de volumen, sin fallar si está vacía."""
        try:
            valor = variable.get()
        except (tk.TclError, ValueError):
            valor = defecto
        return self._volumen_ajuste(valor, defecto)

    def _volumen_musica(self):
        """Volumen de la música para ffmpeg: 0..1 (100 % = 1.0)."""
        return self._volumen_actual(self.var_vol_musica, 100) / 100.0

    def _volumen_original(self):
        """Volumen del sonido original para ffmpeg: 0..1 (50 % = 0.5)."""
        return self._volumen_actual(self.var_vol_original, 50) / 100.0

    def abrir_editor_video(self):
        """Abre el editor de video para el video de la vista previa."""
        ruta = self._ruta_en_vista()
        if not ruta or not es_video(ruta) or not Path(ruta).is_file():
            messagebox.showinfo(
                "Video editor",
                "Choose a video in the list first. The editor works on the "
                "video in the preview.",
            )
            return None
        actual = self._ventana_editor_video
        if actual is not None:
            try:
                if actual.viva():
                    actual.alzar()
                    return actual
            except tk.TclError:
                pass
            self._ventana_editor_video = None
        if not disponible():
            messagebox.showinfo(
                "Video editor",
                "The video editor needs ffmpeg. Press «Download ffmpeg» in "
                "LightSeeAI, or install ffmpeg or put ffmpeg.exe on the PATH.",
            )
            return None
        if getattr(self, "ocupado", False):
            messagebox.showinfo(
                "Video editor", "Wait until the current task ends."
            )
            return None
        if not datos_video(ruta).get("duracion"):
            messagebox.showinfo(
                "Video editor", "The video length could not be read."
            )
            return None
        editor = _EditorVideo(self, ruta)
        self._ventana_editor_video = editor
        return editor

    def _cambiar_musica(self, _evento=None):
        """Guarda la música y actualiza la vista previa del video."""
        self._guardar_ajustes()
        self._refrescar_vista_video()

    def _refrescar_vista_video(self):
        """Redibuja la vista previa si lo que se ve es un video."""
        if getattr(self, "_cargando_ajustes", False):
            return
        try:
            indice = self._indice_vista()
        except (tk.TclError, AttributeError):
            return
        if indice is None or indice >= len(self.fotos):
            return
        if es_video(self.fotos[indice]):
            self._mostrar_vista()

    # ------------------------------------------------------------ comentario
    def _comentario_post(self):
        """Primer comentario: el texto de la caja y, si se pide, los hashtags."""
        partes = []
        base = self.var_primer_comentario.get().strip()
        if base:
            partes.append(base)
        if self.var_hashtags_comentario.get() and self.var_hashtags.get():
            etiquetas = " ".join(self._lista_hashtags())
            if etiquetas:
                partes.append(etiquetas)
        return "\n".join(partes).strip()[:MAX_TEXTO]

    def _comentar_post(self, resultado):
        """Añade el primer comentario. Si falla, el post ya está publicado."""
        comentario = getattr(self, "_comentario_tanda", "")
        if not comentario or resultado is None or self.cliente is None:
            return
        media_id = str(getattr(resultado, "pk", "") or "")
        if not media_id:
            return
        try:
            self.cliente.media_comment(media_id, comentario)
            self._avisar("log", "First comment added to the post.")
        except Exception as error:  # noqa: BLE001 - el post ya salió
            self._avisar(
                "log",
                "The post is up, but the first comment failed: "
                + mensaje_claro(error),
            )

    # --------------------------------------------------------------- mi voz
    def _texto_voz(self):
        """Ejemplos de los textos publicados para la IA, o ""."""
        try:
            activo = bool(self.var_voz_ia.get())
        except tk.TclError:
            activo = False
        if not activo:
            return ""
        return "\n".join(leer_voz(VOZ_FILE, limite=8))

    def _actualizar_etiqueta_voz(self):
        if not hasattr(self, "etiqueta_voz"):
            return
        cuantos = len(leer_voz(VOZ_FILE, limite=0))
        texto = "1 past text" if cuantos == 1 else f"{cuantos} past texts"
        try:
            self.etiqueta_voz.configure(text=texto)
        except tk.TclError:
            pass

    def _guardar_ejemplo_voz(self, texto):
        """Guarda un texto publicado como ejemplo de la voz del usuario."""
        if str(texto or "").strip():
            guardar_voz(VOZ_FILE, texto, 30)

    def abrir_voz(self):
        """Ventana con los textos que la IA usa para escribir como tú."""
        if self._ventana_voz is not None:
            try:
                if self._ventana_voz.winfo_exists():
                    self._ventana_voz.deiconify()
                    self._ventana_voz.lift()
                    self._ventana_voz.focus_force()
                    return
            except tk.TclError:
                pass
        ventana = tk.Toplevel(self.raiz)
        self._ventana_voz = ventana
        ventana.title("My voice")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        marco = tk.Frame(ventana, bg=TARJETA, padx=18, pady=14)
        marco.pack(fill="both", expand=True, padx=12, pady=12)
        tk.Label(marco, text="MY VOICE", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 9, "bold"), anchor="w").pack(fill="x")
        self._linea_degradada(marco).pack(fill="x", pady=(6, 8))
        tk.Label(
            marco,
            text="These are your published captions. With «Write in my "
                 "voice» on, the AI copies their tone, rhythm and length "
                 "for new photos. The hashtags are not kept.",
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
            justify="left", wraplength=460,
        ).pack(fill="x", pady=(0, 8))
        caja = tk.Listbox(
            marco, height=10, bg=TARJETA_ALT, fg=TEXTO,
            selectbackground=ACENTO, selectforeground=ACENTO_TEXTO,
            highlightthickness=1, highlightbackground=BORDE, bd=0,
            font=(FUENTE, 9), activestyle="none",
        )
        caja.pack(fill="both", expand=True)
        self.lista_voz = caja

        def refrescar():
            caja.delete(0, "end")
            for ejemplo in leer_voz(VOZ_FILE, limite=0):
                caja.insert("end", ejemplo)
            if caja.size() == 0:
                caja.insert("end", "No past texts yet. Publish or auto post once.")

        def borrar():
            if not messagebox.askyesno(
                "My voice", "Remove all saved examples?", parent=ventana
            ):
                return
            borrar_voz(VOZ_FILE)
            refrescar()
            self._actualizar_etiqueta_voz()
            self.escribir("My voice: examples removed.")

        def cerrar():
            self._ventana_voz = None
            try:
                ventana.destroy()
            except tk.TclError:
                pass

        refrescar()
        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(fill="x", pady=(10, 0))
        ttk.Button(botones, text="Remove all", command=borrar).pack(side="left")
        ttk.Button(botones, text="Close", command=cerrar).pack(side="right")
        ventana.protocol("WM_DELETE_WINDOW", cerrar)

    # ----------------------------------------------------------- informe
    def _destino_reporte(self, rutas=()):
        destino = str(self._destino_tanda or self.var_destino.get() or "")
        etiqueta = {
            "feed": "Carousel", "separadas": "Photo", "historia": "Story",
            "reel": "Photo reel",
        }.get(destino, destino or "Post")
        if any(es_video(r) for r in rutas):
            etiqueta = "Video story" if destino == "historia" else "Reel"
        elif etiqueta == "Carousel" and len(list(rutas)) <= 1:
            etiqueta = "Photo"
        if self.var_auto.get() and self._auto_intento:
            etiqueta = "Auto " + etiqueta.lower()
        return etiqueta

    def _anotar_reporte(self, ok, rutas=(), codigo="", motivo="", destino=""):
        """Apunta una línea del informe: foto, destino, fecha y resultado."""
        datos = {
            "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
            "cuenta": self.cuenta or self.cuenta_activa or "",
            "destino": str(destino or self._destino_reporte(rutas) or ""),
            "ok": bool(ok),
            "fotos": [Path(str(r)).name for r in rutas if r],
            "codigo": str(codigo or ""),
            "motivo": str(motivo or ""),
        }
        anotar_post(HISTORIAL_POSTS_FILE, datos)
        ventana = self._ventana_informe
        if ventana is not None:
            try:
                if ventana.winfo_exists():
                    self._pintar_informe()
            except tk.TclError:
                pass

    def abrir_informe_posts(self):
        """Ventana con el conteo de posts, los fallidos y el botón de reintento."""
        if self._ventana_informe is not None:
            try:
                if self._ventana_informe.winfo_exists():
                    self._ventana_informe.deiconify()
                    self._ventana_informe.lift()
                    self._ventana_informe.focus_force()
                    self._pintar_informe()
                    return
            except tk.TclError:
                pass
        ventana = tk.Toplevel(self.raiz)
        self._ventana_informe = ventana
        ventana.title("Post report")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.geometry("760x540")
        marco = tk.Frame(ventana, bg=TARJETA, padx=18, pady=14)
        marco.pack(fill="both", expand=True, padx=12, pady=12)
        tk.Label(marco, text="POST REPORT", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 9, "bold"), anchor="w").pack(fill="x")
        self._linea_degradada(marco).pack(fill="x", pady=(6, 8))
        self.etiqueta_informe = tk.Label(
            marco, text="", bg=TARJETA, fg=TEXTO, font=(FUENTE, 10),
            anchor="w", justify="left",
        )
        self.etiqueta_informe.pack(fill="x")
        self.etiqueta_informe_fallos = tk.Label(
            marco, text="", bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8),
            anchor="w", justify="left", wraplength=700,
        )
        self.etiqueta_informe_fallos.pack(fill="x", pady=(4, 8))
        caja = tk.Frame(marco, bg=TARJETA)
        self.tabla_informe = ttk.Treeview(
            caja,
            columns=("fecha", "foto", "destino", "estado", "detalle"),
            show="headings", height=10, style="Fotos.Treeview",
        )
        for columna, titulo, ancho in (
            ("fecha", "Date", 140), ("foto", "Photo", 170),
            ("destino", "Where", 100), ("estado", "Result", 80),
            ("detalle", "Detail", 220),
        ):
            self.tabla_informe.heading(columna, text=titulo)
            self.tabla_informe.column(
                columna, width=ancho, anchor="w", stretch=(columna == "detalle")
            )
        self.tabla_informe.pack(side="left", fill="both", expand=True)
        barra = ttk.Scrollbar(
            caja, orient="vertical", command=self.tabla_informe.yview
        )
        barra.pack(side="right", fill="y", padx=(6, 0))
        self.tabla_informe.configure(yscrollcommand=barra.set)
        self.tabla_informe.tag_configure("fallo", foreground=COLOR_FALLO)
        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(side="bottom", fill="x", pady=(10, 0))
        self.boton_informe_reintentar = ttk.Button(
            botones, text="Retry failed", command=self._reintentar_desde_informe
        )
        self.boton_informe_reintentar.pack(side="left")
        ttk.Button(
            botones, text="Refresh", command=self._pintar_informe
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            botones, text="Close", command=self._cerrar_informe_posts
        ).pack(side="right")
        caja.pack(fill="both", expand=True)
        self._pintar_informe()
        ventana.protocol("WM_DELETE_WINDOW", self._cerrar_informe_posts)

    def _cerrar_informe_posts(self):
        ventana = self._ventana_informe
        self._ventana_informe = None
        if ventana is not None:
            try:
                ventana.destroy()
            except tk.TclError:
                pass

    def _pintar_informe(self):
        ventana = self._ventana_informe
        if ventana is None:
            return
        try:
            if not ventana.winfo_exists():
                return
        except tk.TclError:
            return
        posts = leer_posts(HISTORIAL_POSTS_FILE, limite=0)
        resumen = resumen_posts(posts)
        self.etiqueta_informe.configure(
            text=(
                f"Published: {resumen['ok']}  ·  "
                f"Failed: {resumen['fallidas']}  ·  "
                f"Last 7 days: {resumen['semana']}  ·  "
                f"Total: {resumen['total']}"
            )
        )
        if resumen["ultima"]:
            self.etiqueta_informe_fallos.configure(
                text=(
                    f"Last post: {resumen['ultima']}  ·  Account: "
                    f"@{self.cuenta or self.cuenta_activa or 'none'}"
                )
            )
        else:
            self.etiqueta_informe_fallos.configure(
                text=(
                    "No posts yet. Publish or auto post once and they "
                    "show here."
                )
            )
        tabla = self.tabla_informe
        tabla.delete(*tabla.get_children())
        for post in reversed(posts[-300:]):
            fecha = str(post.get("fecha") or "")
            lista = post.get("fotos") or []
            fotos = ", ".join(str(f) for f in lista[:3])
            if len(lista) > 3:
                fotos += "…"
            estado = "Posted" if post.get("ok") else "Failed"
            detalle = (
                str(post.get("codigo") or "") if post.get("ok")
                else str(post.get("motivo") or "")
            )
            tabla.insert(
                "", "end",
                values=(fecha, fotos, str(post.get("destino") or ""),
                        estado, detalle),
                tags=() if post.get("ok") else ("fallo",),
            )
        pendientes = self._cuenta_fallidas() + (1 if self._auto_fallido else 0)
        try:
            self.boton_informe_reintentar.configure(
                state="normal" if pendientes and not self.ocupado else "disabled",
                text=(f"Retry failed ({pendientes})" if pendientes
                      else "Retry failed"),
            )
        except tk.TclError:
            pass

    def _reintentar_desde_informe(self):
        self._cerrar_informe_posts()
        self.reintentar_fallidos()

    # ------------------------------------------------------ collage y rejilla
    def abrir_collage(self):
        """Ventana para unir varias fotos en un collage cuadrado."""
        fotos = [r for r in self.fotos if not es_video(r)]
        if len(fotos) < 2:
            messagebox.showinfo(
                "Collage", "Add at least two photos to make a collage.",
                parent=self.raiz,
            )
            return
        if self._ventana_collage is not None:
            try:
                if self._ventana_collage.winfo_exists():
                    self._ventana_collage.deiconify()
                    self._ventana_collage.lift()
                    self._ventana_collage.focus_force()
                    return
            except tk.TclError:
                pass
        ventana = tk.Toplevel(self.raiz)
        self._ventana_collage = ventana
        ventana.title("Collage")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        marco = tk.Frame(ventana, bg=TARJETA, padx=18, pady=14)
        marco.pack(fill="both", expand=True, padx=12, pady=12)
        tk.Label(marco, text="COLLAGE", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 9, "bold"), anchor="w").pack(fill="x")
        self._linea_degradada(marco).pack(fill="x", pady=(6, 8))
        tk.Label(
            marco,
            text="Choose two or more photos. The collage is saved in the "
                 "list as a new photo, with no edits.",
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
            justify="left", wraplength=460,
        ).pack(fill="x")
        lista = tk.Listbox(
            marco, selectmode="extended", height=8, bg=TARJETA_ALT, fg=TEXTO,
            selectbackground=ACENTO, selectforeground=ACENTO_TEXTO,
            highlightthickness=1, highlightbackground=BORDE, bd=0,
            font=(FUENTE, 9), exportselection=False, activestyle="none",
        )
        lista.pack(fill="both", expand=True, pady=(8, 8))
        for ruta in fotos:
            lista.insert("end", Path(ruta).name)
        marcadas = set(self.lista.selection())
        elegidas = [i for i, r in enumerate(fotos) if r in marcadas]
        if len(elegidas) < 2:
            elegidas = list(range(min(4, len(fotos))))
        for indice in elegidas:
            lista.selection_set(indice)
        self.lista_collage = lista
        self._fotos_collage = fotos
        fila = tk.Frame(marco, bg=TARJETA)
        fila.pack(fill="x")
        tk.Label(fila, text="Columns", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        var_cols = tk.StringVar(value="2")
        ttk.Combobox(
            fila, textvariable=var_cols, state="readonly", width=4,
            values=["1", "2", "3"],
        ).pack(side="left", padx=(6, 14))
        tk.Label(fila, text="Gap", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        var_gap = tk.DoubleVar(value=16)
        tk.Scale(
            fila, from_=0, to=80, resolution=2, orient="horizontal",
            variable=var_gap, showvalue=0, length=110, width=12,
            sliderlength=18, sliderrelief="flat", bg=ACENTO_CLARO, fg=TEXTO,
            troughcolor="#060d18", bd=0, highlightthickness=0,
            activebackground=ACENTO_CLARO,
        ).pack(side="left", padx=(6, 14))
        tk.Label(fila, text="Background", bg=TARJETA, fg=TEXTO_SUAVE,
                 font=(FUENTE, 9)).pack(side="left")
        var_fondo = tk.StringVar(value="White")
        ttk.Combobox(
            fila, textvariable=var_fondo, state="readonly", width=10,
            values=list(COLORES_BORDE),
        ).pack(side="left", padx=(6, 0))

        def cerrar():
            self._ventana_collage = None
            try:
                ventana.destroy()
            except tk.TclError:
                pass

        def hacer():
            seleccion = [
                self._fotos_collage[i]
                for i in lista.curselection()
                if i < len(self._fotos_collage)
            ]
            if len(seleccion) < 2:
                messagebox.showinfo(
                    "Collage", "Choose at least two photos.", parent=ventana
                )
                return
            try:
                columnas = int(var_cols.get())
            except ValueError:
                columnas = 2
            color = COLORES_BORDE.get(var_fondo.get(), "#ffffff")
            try:
                COLLAGES_DIR.mkdir(parents=True, exist_ok=True)
                destino = COLLAGES_DIR / (
                    "collage_" + time.strftime("%Y%m%d_%H%M%S") + ".jpg"
                )
                ruta = crear_collage(
                    seleccion, destino, columnas=columnas, tamano=1080,
                    margen=int(var_gap.get()), fondo=color,
                    calidad=self.export_calidad,
                )
            except (ValueError, OSError) as error:
                messagebox.showerror("Collage", str(error), parent=ventana)
                return
            self._agregar_rutas([str(ruta)])
            self.escribir(
                f"Collage ready: {Path(ruta).name} ({len(seleccion)} photos)."
            )
            self.estado("Collage added to the list.", "#2a7")
            cerrar()

        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(fill="x", pady=(10, 0))
        ttk.Button(
            botones, text="Make collage", command=hacer, style="Acento.TButton"
        ).pack(side="right")
        ttk.Button(botones, text="Close", command=cerrar).pack(
            side="right", padx=(0, 8)
        )
        ventana.protocol("WM_DELETE_WINDOW", cerrar)

    def abrir_cuadricula(self):
        """Vista previa del perfil como una rejilla de 3 columnas."""
        if not self.fotos:
            messagebox.showinfo("Feed grid", "Add photos first.", parent=self.raiz)
            return
        if self._ventana_cuadricula is not None:
            try:
                if self._ventana_cuadricula.winfo_exists():
                    self._ventana_cuadricula.destroy()
            except tk.TclError:
                pass
        ventana = tk.Toplevel(self.raiz)
        self._ventana_cuadricula = ventana
        ventana.title("Feed grid")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        marco = tk.Frame(ventana, bg=TARJETA, padx=16, pady=14)
        marco.pack(fill="both", expand=True, padx=12, pady=12)
        tk.Label(marco, text="FEED GRID", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 9, "bold"), anchor="w").pack(fill="x")
        self._linea_degradada(marco).pack(fill="x", pady=(6, 8))
        orden = list(reversed(self.fotos))[:12]
        tk.Label(
            marco,
            text=(
                "How your profile shows the list, newest first. "
                f"{len(orden)} of {len(self.fotos)} photo(s)."
            ),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
            justify="left", wraplength=480,
        ).pack(fill="x", pady=(0, 8))
        rejilla = tk.Frame(marco, bg=TARJETA)
        rejilla.pack()
        lado = 148
        refs = []
        for indice, ruta in enumerate(orden):
            miniatura = miniatura_foto(ruta, lado=lado, fondo=TARJETA_ALT)
            celda = tk.Frame(rejilla, bg=TARJETA)
            celda.grid(row=indice // 3, column=indice % 3, padx=2, pady=2)
            if miniatura is not None:
                foto = ImageTk.PhotoImage(miniatura)
                refs.append(foto)
                tk.Label(celda, image=foto, bg=TARJETA_ALT, bd=0).pack()
            else:
                tk.Label(
                    celda, text=Path(ruta).name, bg=TARJETA_ALT,
                    fg=TEXTO_SUAVE, width=20, height=8, font=(FUENTE, 8),
                    wraplength=lado - 8,
                ).pack()
        ventana.fotos_ref = refs

        def cerrar():
            self._ventana_cuadricula = None
            try:
                ventana.destroy()
            except tk.TclError:
                pass

        ttk.Button(marco, text="Close", command=cerrar).pack(pady=(10, 0))
        ventana.protocol("WM_DELETE_WINDOW", cerrar)

    # --------------------------------------------------------------- videos
    @staticmethod
    def _firma_en_capa(capa, firma, posicion, estilo):
        """Dibuja la firma (texto o logo) sobre una capa transparente."""
        estilo = estilo or {}
        try:
            opacidad = min(max(float(estilo.get("opacidad", 1.0)), 0.0), 1.0)
            factor = float(estilo.get("tamano", 1.0))
        except (TypeError, ValueError):
            opacidad, factor = 0.85, 1.0
        logo = str(estilo.get("logo") or "").strip()
        if logo:
            try:
                with Image.open(logo) as abierta:
                    imagen = abierta.convert("RGBA")
                ancho = max(8, int(round(capa.width * 0.16 * factor)))
                alto = max(1, int(round(imagen.height * ancho / imagen.width)))
                imagen = imagen.resize((ancho, alto), Image.Resampling.LANCZOS)
                if opacidad < 0.999:
                    alfa = imagen.split()[-1].point(
                        lambda a: int(round(a * opacidad))
                    )
                    imagen.putalpha(alfa)
                margen = max(6, capa.width // 32)
                x = (capa.width - margen - ancho if "derecha" in posicion
                     else margen)
                y = (margen if "arriba" in posicion
                     else capa.height - margen - alto)
                capa.alpha_composite(imagen, (max(0, x), max(0, y)))
                return
            except (OSError, UnidentifiedImageError, ValueError):
                pass
        texto = (firma or "").strip()
        if not texto or opacidad <= 0.02:
            return
        letra = estilo.get("letra", "Segoe UI")
        tamano = max(8, int(capa.width / 22 * factor))
        fuente = fuente_firma(tamano, letra)
        marco = max(1, tamano // 14)
        margen = max(6, capa.width // 32)
        alfa = int(round(255 * opacidad))
        dibujo = ImageDraw.Draw(capa)
        caja = dibujo.textbbox((0, 0), texto, font=fuente, stroke_width=marco)
        ancho = caja[2] - caja[0]
        alto = caja[3] - caja[1]
        x = (capa.width - margen - ancho - caja[0] if "derecha" in posicion
             else margen - caja[0])
        y = (margen - caja[1] if "arriba" in posicion
             else capa.height - margen - alto - caja[1])
        dibujo.text(
            (x, y), texto, font=fuente, fill=(255, 255, 255, alfa),
            stroke_width=marco, stroke_fill=(0, 0, 0, alfa),
        )

    def _overlay_video(self, borde, firma, posicion, estilo, carpeta,
                       marco=None):
        """Marco y firma para un reel, en un PNG transparente de 1080x1920."""
        ancho, alto = ANCHO_REEL, ALTO_REEL
        if not borde:
            return None, "#000000"
        if marco is None:
            marco = getattr(self, "_video_marco", {}) or {}
        tipo = marco_efectivo(str(marco.get("tipo") or "Classic"), False)
        rgb = _rgb_de(str(marco.get("color") or "#ffffff"))
        if tipo == "Film":
            rgb = (13, 13, 15)
        elif tipo == "Postcard" and rgb == (255, 255, 255):
            rgb = (244, 239, 230)
        hexa = "#%02x%02x%02x" % rgb
        grosor = _numero_ajuste(marco.get("grosor", 0), 0, 100)
        lado = ancho
        margen = int(round(lado * (grosor / 100.0) * 0.18))
        minimo = {
            "Film": 84, "Magazine": 60, "Postcard": 64, "Gallery": 72,
        }.get(tipo, 0)
        margen = max(margen, minimo, 24)
        capa = Image.new("RGBA", (ancho, alto), rgb + (255,))
        _decorar_marco(
            capa, (margen, margen, ancho - margen, alto - margen),
            tipo, rgb, margen, lado,
        )
        agujero = ImageDraw.Draw(capa)
        agujero.rectangle(
            (margen, margen, ancho - margen, alto - margen),
            fill=(0, 0, 0, 0),
        )
        self._firma_en_capa(capa, firma, posicion, estilo)
        ruta = Path(carpeta) / "marco_video.png"
        try:
            capa.save(ruta, "PNG")
        except OSError:
            return None, hexa
        return ruta, hexa

    def _preparar_video_archivo(self, ruta, carpeta, borde, firma, posicion,
                                estilo):
        """Deja el reel listo: corte, edición, marco, firma y tamaño vertical."""
        inicio, fin = getattr(self, "_video_corte", (0.0, 0.0))
        overlay, color = self._overlay_video(
            borde, firma, posicion, estilo, carpeta
        )
        parametros = (getattr(self, "_video_edicion", {}) or {}).get(ruta) or {}
        cuadro = None
        giro = 0
        if edicion_video_activa(parametros):
            giro = int(normalizar_edicion(parametros).get("giro") or 0) % 360
            cuadro = lambda imagen, p=parametros: editar_cuadro_video(imagen, p)
        musica = ruta_musica(getattr(self, "_video_musica", "")) or ""
        volumen_musica = getattr(self, "_video_vol_musica", None)
        if volumen_musica is None:
            volumen_musica = self._volumen_musica()
        volumen_original = getattr(self, "_video_vol_original", None)
        if volumen_original is None:
            volumen_original = self._volumen_original()
        return preparar_video(
            ruta, carpeta, overlay=overlay, fondo=color,
            desde=inicio, hasta=fin, cuadro=cuadro, giro=giro,
            musica=musica, volumen_musica=volumen_musica,
            volumen_original=volumen_original,
        )

    def _fondo_reel(self, borde):
        """Color de fondo del reel de fotos: el del marco, o negro."""
        if not borde:
            return "#000000"
        marco = getattr(self, "_video_marco", {}) or {}
        tipo = marco_efectivo(str(marco.get("tipo") or "Classic"), False)
        rgb = _rgb_de(str(marco.get("color") or "#ffffff"))
        if tipo == "Film":
            rgb = (13, 13, 15)
        elif tipo == "Postcard" and rgb == (255, 255, 255):
            rgb = (244, 239, 230)
        return "#%02x%02x%02x" % rgb

    def _publicar_reel_fotos(self, fotos, texto, borde, firma, posicion,
                             pausa, carpeta, estilo=None):
        """Une las fotos en un video vertical con música y lo publica como Reel."""
        if not self._esperar_tope():
            raise Detenido()
        total = len(fotos)
        parametros = getattr(self, "_reel_parametros", {}) or {}
        sub = Path(carpeta) / "reel_fotos"
        sub.mkdir(parents=True, exist_ok=True)
        listas = []
        for numero, ruta in enumerate(fotos, start=1):
            if self.detener.is_set():
                raise Detenido()
            self._avisar(
                "avance", f"Photo reel: photo {numero} of {total}..."
            )
            self._avisar("log", f"Preparing {Path(ruta).name}...")
            datos = parametros.get(ruta) or self._parametros_foto(ruta)
            listas.append(
                preparar_foto(
                    ruta, sub, borde, firma, posicion, estilo, **datos
                )
            )
        self._avisar("avance", f"Photo reel: joining {total} photo(s)...")
        self._avisar(
            "log", f"Making the photo reel with {total} photo(s)..."
        )
        musica = ruta_musica(getattr(self, "_video_musica", ""))
        volumen_musica = getattr(self, "_video_vol_musica", None)
        if volumen_musica is None:
            volumen_musica = self._volumen_musica()
        archivo = preparar_reel_fotos(
            listas, carpeta, musica=musica,
            fondo=getattr(self, "_reel_fondo", "#000000"),
            segundos=SEGUNDOS_FOTO_REEL, volumen_musica=volumen_musica,
        )
        if self.detener.is_set():
            raise Detenido()
        self._avisar("log", "Posting the photo reel...")
        resultado = self._intentar(
            lambda: self.cliente.clip_upload(archivo, texto),
            "Photo reel upload",
        )
        codigo = str(getattr(resultado, "code", "") or "")
        pk = str(getattr(resultado, "pk", "") or "")
        enlace = codigo or pk
        self._avisar("log", f"Photo reel posted. Code: {enlace}")
        self._avisar("publicadas", (fotos, enlace))
        self._avisar("posthecho", (codigo, pk, total))
        self._comentar_post(resultado)
        self._guardar_ejemplo_voz(texto)
        archivo.unlink(missing_ok=True)
        self._avisar("publicado", str(enlace))

    def _publicar_videos(self, videos, texto, borde, firma, posicion, pausa,
                         carpeta, estilo=None):
        """Publica cada video como una Reel, con la pausa elegida."""
        total = len(videos)
        hechas = 0
        fallidas = 0
        rutas_fallidas = []
        motivo = ""
        segundos_post = 0.0
        for numero, ruta in enumerate(videos, start=1):
            if self.detener.is_set():
                self._avisar("log", "Batch stopped by you.")
                break
            if not self._esperar_tope():
                self._avisar("log", "Batch stopped by you.")
                break
            nombre = Path(ruta).name
            propia = self.textos_fotos.get(ruta)
            texto_foto = propia if propia is not None else texto
            if self.var_camara.get():
                datos = datos_camara(ruta, self.var_gps.get())
                if datos and datos not in (texto_foto or ""):
                    texto_foto = f"{texto_foto}\n\n{datos}".strip()[:MAX_TEXTO]
            promedio = segundos_post / (numero - 1) if numero > 1 else 0.0
            self._aviso_avance(
                f"Reel {numero} of {total}: {nombre}",
                pausa, total - numero, promedio,
            )
            antes = time.time()
            try:
                archivo = self._preparar_video_archivo(
                    ruta, carpeta, borde, firma, posicion, estilo
                )
                self._avisar("log", f"Posting {nombre} as a Reel...")
                resultado = self._intentar(
                    lambda: self.cliente.clip_upload(archivo, texto_foto),
                    f"Reel {numero} of {total}",
                )
                codigo = str(getattr(resultado, "code", "") or "")
                pk = str(getattr(resultado, "pk", "") or "")
                hechas += 1
                self._avisar(
                    "log", f"Reel {numero} posted. Code: {codigo or pk}"
                )
                self._avisar("publicada", (ruta, codigo or pk))
                self._avisar("posthecho", (codigo, pk, 1))
                self._comentar_post(resultado)
                self._guardar_ejemplo_voz(texto_foto)
                archivo.unlink(missing_ok=True)
            except Detenido:
                self._avisar("log", "Batch stopped by you.")
                break
            except Exception as error:  # noqa: BLE001 - sigue con el siguiente
                fallidas += 1
                rutas_fallidas.append(ruta)
                motivo = self._motivo_fallo(error)
                self._avisar(
                    "log", f"Could not post {nombre}: {mensaje_claro(error)}"
                )
            segundos_post += time.time() - antes
            if numero >= total:
                break
            if self.detener.is_set():
                self._avisar("log", "Batch stopped by you.")
                break
            if not self._pausa_entre(
                "reel", numero, total, pausa, total - numero,
                segundos_post / numero,
            ):
                break
        if rutas_fallidas:
            self._avisar(
                "fallo", {"rutas": rutas_fallidas, "motivo": motivo}
            )
        return hechas, total, fallidas

    # ------------------------------------------------------------- calendario
    def _cargar_calendario(self):
        """Lee las fotos apuntadas a cada día."""
        self._calendario = leer_calendario(CALENDARIO_FILE)

    def abrir_calendario(self):
        """Calendario del mes con los envíos del auto post y las fotos fijadas."""
        if self._ventana_calendario is not None:
            try:
                if self._ventana_calendario.winfo_exists():
                    self._ventana_calendario.deiconify()
                    self._ventana_calendario.lift()
                    self._ventana_calendario.focus_force()
                    self._pintar_calendario()
                    return
            except tk.TclError:
                pass
        ahora = _ahora()
        self._cal_actual = datetime(ahora.year, ahora.month, 1)
        self._dia_cal_select = ""
        self._celdas_calendario = {}
        ventana = tk.Toplevel(self.raiz)
        self._ventana_calendario = ventana
        ventana.title("Post calendar")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.geometry("880x640")
        marco = tk.Frame(ventana, bg=FONDO, padx=12, pady=10)
        marco.pack(fill="both", expand=True)
        cabecera = tk.Frame(marco, bg=TARJETA)
        cabecera.pack(fill="x")
        ttk.Button(
            cabecera, text="◀", width=4,
            command=lambda: self._mover_calendario(-1),
        ).pack(side="left", padx=8, pady=8)
        self.etiqueta_cal = tk.Label(
            cabecera, text="", bg=TARJETA, fg=TEXTO,
            font=(FUENTE, 12, "bold"),
        )
        self.etiqueta_cal.pack(side="left", padx=10)
        ttk.Button(
            cabecera, text="▶", width=4,
            command=lambda: self._mover_calendario(1),
        ).pack(side="left")
        ttk.Button(
            cabecera, text="Today", command=self._hoy_calendario
        ).pack(side="left", padx=(10, 0))
        self.etiqueta_cal_ayuda = tk.Label(
            cabecera, text="", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), justify="right", anchor="e",
        )
        self.etiqueta_cal_ayuda.pack(side="right", padx=10)
        dias_semana = tk.Frame(marco, bg=FONDO)
        dias_semana.pack(fill="x", pady=(6, 2))
        for indice, nombre in enumerate(
            ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        ):
            tk.Label(
                dias_semana, text=nombre, bg=FONDO, fg=TEXTO_SUAVE,
                font=(FUENTE, 8, "bold"), width=12,
            ).grid(row=0, column=indice, sticky="ew")
            dias_semana.columnconfigure(indice, weight=1, uniform="dia")
        self.rejilla_cal = tk.Frame(marco, bg=FONDO)
        for indice in range(7):
            self.rejilla_cal.columnconfigure(indice, weight=1, uniform="dia")
        fila_botones = tk.Frame(marco, bg=FONDO)
        fila_botones.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Label(
            fila_botones,
            text="Drag photos to a day. Drag a pin to move it; Ctrl copies.",
            bg=FONDO, fg=TEXTO_SUAVE, font=(FUENTE, 8),
        ).pack(side="left")
        ttk.Button(
            fila_botones, text="Close", command=self._cerrar_calendario
        ).pack(side="right")
        ttk.Button(
            fila_botones, text="Clear month",
            command=self._quitar_mes_calendario,
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            fila_botones, text="Clear day", command=self._quitar_dia_calendario
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            fila_botones, text="Pin selected photos",
            command=self._asignar_dia_calendario,
        ).pack(side="right", padx=(0, 6))
        self.rejilla_cal.pack(fill="both", expand=True)
        self._pintar_calendario()
        ventana.bind("<ButtonRelease-1>", self._soltar_en_calendario, add="+")
        ventana.protocol("WM_DELETE_WINDOW", self._cerrar_calendario)

    def _cerrar_calendario(self):
        ventana = self._ventana_calendario
        self._ventana_calendario = None
        self._celdas_calendario = {}
        if ventana is not None:
            try:
                ventana.destroy()
            except tk.TclError:
                pass

    def _mover_calendario(self, meses):
        if self._cal_actual is None:
            return
        total = self._cal_actual.year * 12 + (self._cal_actual.month - 1) + meses
        self._cal_actual = datetime(total // 12, total % 12 + 1, 1)
        self._pintar_calendario()

    def _hoy_calendario(self):
        ahora = _ahora()
        self._cal_actual = datetime(ahora.year, ahora.month, 1)
        self._dia_cal_select = ahora.strftime("%Y-%m-%d")
        self._pintar_calendario()

    def _lineas_auto_dia(self, dia, del_mes=True):
        """Lines of the auto post sends of a day, for the calendar."""
        if not del_mes:
            return []
        lineas = []
        if self.var_auto.get() and dia.weekday() in self._dias_auto():
            destino = (
                "Story" if self._destino_auto() == "historia" else "Feed"
            )
            for momento in self._momentos_auto(dia):
                marca = ""
                if self._slot_hecho(momento):
                    marca = " ✓"
                elif self._clave_slot(momento) in self._auto_saltados:
                    marca = " –"
                lineas.append(f"{momento.strftime('%H:%M')} {destino}{marca}")
        return lineas

    def _Pines_dia_cal(self, iso):
        """Pinned photos of a day: list of (shown name, full path)."""
        carpeta = self.var_carpeta.get()
        salida = []
        for ruta in fotos_calendario(self._calendario, iso, carpeta):
            nombre = Path(ruta).name
            if len(nombre) > 20:
                nombre = nombre[:17] + "…"
            salida.append((nombre, ruta))
        return salida

    def _texto_dia_cal(self, dia, del_mes=True):
        if not del_mes:
            return ""
        iso = dia.strftime("%Y-%m-%d")
        lineas = self._lineas_auto_dia(dia, del_mes)
        estado = getattr(self, "_estados_posts_cal", {}).get(iso)
        if estado == "ok":
            lineas.append("✓ Posted")
        elif estado == "fallo":
            lineas.append("✗ Failed")
        for nombre, _ruta in self._Pines_dia_cal(iso):
            lineas.append("Pin: " + nombre)
        return "\n".join(lineas[:6])

    def _pintar_calendario(self):
        ventana = self._ventana_calendario
        if ventana is None or self._cal_actual is None:
            return
        try:
            if not ventana.winfo_exists():
                return
        except tk.TclError:
            return
        import calendar as calendario_py
        anio, mes = self._cal_actual.year, self._cal_actual.month
        self.etiqueta_cal.configure(text=self._cal_actual.strftime("%B %Y"))
        auto = "on" if self.var_auto.get() else "off"
        self.etiqueta_cal_ayuda.configure(
            text=(
                f"Auto post: {auto} · "
                f"{len(self._calendario)} day(s) with pinned photos"
            )
        )
        for hijo in self.rejilla_cal.winfo_children():
            hijo.destroy()
        self._celdas_calendario = {}
        self._estados_posts_cal = estado_posts_por_dia(
            leer_posts(HISTORIAL_POSTS_FILE, limite=600)
        )
        hoy_iso = _ahora().strftime("%Y-%m-%d")
        semanas = calendario_py.Calendar(firstweekday=0).monthdatescalendar(anio, mes)
        usadas = semanas[:6]
        for fila in range(6):
            if fila < len(usadas):
                self.rejilla_cal.rowconfigure(
                    fila, weight=1, uniform="semana"
                )
            else:
                self.rejilla_cal.rowconfigure(fila, weight=0, uniform="")
        for fila, semana in enumerate(usadas):
            for columna, dia in enumerate(semana):
                iso = dia.strftime("%Y-%m-%d")
                del_mes = dia.month == mes
                sel = iso == self._dia_cal_seleccionado()
                fondo = "#16324d" if sel else (TARJETA if del_mes else "#070d18")
                borde_celda = ACENTO if sel else (CIAN if iso == hoy_iso else BORDE)
                celda = tk.Frame(
                    self.rejilla_cal, bg=fondo, highlightthickness=1,
                    highlightbackground=borde_celda, bd=0,
                )
                celda.grid(row=fila, column=columna, sticky="nsew", padx=2, pady=2)
                celda.fecha_cal = iso
                etiqueta_dia = tk.Label(
                    celda, text=str(dia.day), bg=fondo,
                    fg=TEXTO if del_mes else "#47617a",
                    font=(FUENTE, 8, "bold"), anchor="w",
                )
                etiqueta_dia.pack(fill="x", padx=4, pady=(2, 0))
                label_mes = lambda _e, f=iso: self._elegir_dia_cal(f)
                celda.bind("<Button-1>", label_mes)
                etiqueta_dia.bind("<Button-1>", label_mes)
                lineas = self._lineas_auto_dia(dia, del_mes)
                if lineas:
                    etiqueta_auto = tk.Label(
                        celda, text="\n".join(lineas[:3]), bg=fondo,
                        fg=TEXTO_SUAVE, font=(FUENTE, 7), anchor="nw",
                        justify="left", wraplength=100,
                    )
                    etiqueta_auto.pack(fill="x", padx=4)
                    etiqueta_auto.bind("<Button-1>", label_mes)
                estado = (
                    self._estados_posts_cal.get(iso) if del_mes else ""
                )
                if estado:
                    etiqueta_estado = tk.Label(
                        celda,
                        text="✓ Posted" if estado == "ok" else "✗ Failed",
                        bg=fondo,
                        fg=EXITO if estado == "ok" else COLOR_FALLO,
                        font=(FUENTE, 7, "bold"), anchor="w",
                    )
                    etiqueta_estado.pack(fill="x", padx=4)
                    etiqueta_estado.bind("<Button-1>", label_mes)
                pines = self._Pines_dia_cal(iso) if del_mes else []
                for indice, (nombre, _ruta) in enumerate(pines[:4]):
                    etiqueta_pin = tk.Label(
                        celda, text="Pin: " + nombre, bg=fondo,
                        fg=TEXTO_SUAVE, font=(FUENTE, 7), anchor="nw",
                        justify="left", wraplength=100,
                    )
                    etiqueta_pin.pin_cal = (iso, indice)
                    etiqueta_pin.pack(fill="x", padx=4)
                    etiqueta_pin.bind(
                        "<ButtonPress-1>", self._empezar_arrastre_pin
                    )
                self._celdas_calendario[iso] = celda

    def _dia_cal_seleccionado(self):
        return getattr(self, "_dia_cal_select", "")

    def _elegir_dia_cal(self, fecha):
        self._dia_cal_select = fecha
        self._pintar_calendario()

    def _asignar_fotos_a_dia(self, fecha, rutas):
        """Fija fotos en un día del calendario y lo guarda."""
        carpeta = self.var_carpeta.get() or None
        nuevo, anadidas = asignar_calendario(
            self._calendario, fecha, rutas, carpeta
        )
        if not anadidas:
            return 0
        self._calendario = nuevo
        guardar_calendario(CALENDARIO_FILE, self._calendario)
        self._pintar_calendario()
        self.escribir(
            f"Calendar: {anadidas} photo(s) pinned on {fecha}. The auto "
            "post uses them first that day."
        )
        return anadidas

    def _asignar_dia_calendario(self):
        if not self._dia_cal_seleccionado():
            messagebox.showinfo(
                "Calendar", "Click a day first.", parent=self._ventana_calendario
            )
            return
        rutas = [self.fotos[i] for i in self._indices_lista()]
        if not rutas:
            messagebox.showinfo(
                "Calendar",
                "Select one or more photos in the list first.",
                parent=self._ventana_calendario,
            )
            return
        if not self._asignar_fotos_a_dia(self._dia_cal_seleccionado(), rutas):
            self.escribir("Calendar: those photos are already on that day.")

    def _quitar_dia_calendario(self):
        fecha = self._dia_cal_seleccionado()
        if not fecha:
            return
        if fecha not in self._calendario:
            return
        self._calendario = quitar_calendario(self._calendario, fecha)
        guardar_calendario(CALENDARIO_FILE, self._calendario)
        self._pintar_calendario()
        self.escribir(f"Calendar: photos of {fecha} removed.")

    def _quitar_mes_calendario(self):
        """Quita todas las fotos fijadas de los días que se ven."""
        if self._cal_actual is None:
            return
        prefijo = self._cal_actual.strftime("%Y-%m")
        fechas = [f for f in self._calendario if f.startswith(prefijo)]
        nombre = self._cal_actual.strftime("%B %Y")
        if not fechas:
            self.escribir(f"Calendar: no pinned photos in {nombre}.")
            return
        if not messagebox.askyesno(
            "Calendar",
            f"Remove all pinned photos in {nombre}?",
            parent=self._ventana_calendario,
        ):
            return
        self._calendario = {
            f: list(v) for f, v in self._calendario.items()
            if not f.startswith(prefijo)
        }
        guardar_calendario(CALENDARIO_FILE, self._calendario)
        self._pintar_calendario()
        self.escribir(
            f"Calendar: pinned photos removed from {len(fechas)} day(s) "
            f"in {nombre}."
        )

    def _empezar_arrastre_cal(self, evento=None):
        """Empieza a arrastrar las fotos marcadas hacia el calendario."""
        self._arrastre_cal = False
        self._arrastre_pin = None
        self._arrastre_indices = []
        if self._ventana_calendario is None:
            return
        try:
            if not self._ventana_calendario.winfo_exists():
                return
        except tk.TclError:
            return
        indices = []
        if evento is not None:
            try:
                fila = self.lista.identify_row(evento.y)
                marcadas = set(self.lista.selection())
                if fila and fila in marcadas:
                    indices = list(self._indices_lista())
                elif fila and fila in self.fotos:
                    indices = [self.fotos.index(fila)]
            except (tk.TclError, AttributeError):
                indices = []
        if not indices:
            indices = list(self._indices_lista())
        self._arrastre_indices = indices
        self._arrastre_cal = True

    def _empezar_arrastre_pin(self, evento):
        """Empieza a arrastrar una foto fijada de un día a otro."""
        self._arrastre_cal = False
        self._arrastre_pin = None
        self._arrastre_indices = []
        pin = getattr(getattr(evento, "widget", None), "pin_cal", None)
        if not pin or self._ventana_calendario is None:
            return
        try:
            if not self._ventana_calendario.winfo_exists():
                return
        except tk.TclError:
            return
        self._arrastre_pin = pin
        self._arrastre_cal = True

    def _mover_pin_calendario(self, origen, indice, destino, antes_de=None,
                              copiar=False):
        """Mueve o copia una foto fijada de un día a otro."""
        nuevo, movido = mover_pin_calendario(
            self._calendario, origen, indice, destino, antes_de=antes_de,
            copiar=copiar,
        )
        if not movido:
            self._pintar_calendario()
            return False
        self._calendario = nuevo
        guardar_calendario(CALENDARIO_FILE, self._calendario)
        self._dia_cal_select = destino
        self._pintar_calendario()
        if origen == destino:
            self.escribir(f"Calendar: pin order changed on {destino}.")
        elif copiar:
            self.escribir(
                f"Calendar: 1 photo(s) copied from {origen} to {destino}."
            )
        else:
            self.escribir(
                f"Calendar: 1 photo(s) moved from {origen} to {destino}."
            )
        return True

    def _soltar_en_calendario(self, evento):
        """Suelta fotos de la lista o un pin sobre un día del calendario."""
        if not getattr(self, "_arrastre_cal", False):
            return
        self._arrastre_cal = False
        pinchado = getattr(self, "_arrastre_pin", None)
        indices = list(getattr(self, "_arrastre_indices", []) or [])
        self._arrastre_pin = None
        self._arrastre_indices = []
        ventana = self._ventana_calendario
        if ventana is None:
            return
        try:
            if not ventana.winfo_exists():
                return
            widget = self.raiz.winfo_containing(evento.x_root, evento.y_root)
        except (tk.TclError, KeyError):
            return
        fecha = ""
        pin_destino = None
        while widget is not None:
            if pin_destino is None:
                pin_destino = getattr(widget, "pin_cal", None)
            fecha = getattr(widget, "fecha_cal", "")
            if fecha:
                break
            widget = getattr(widget, "master", None)
        if not fecha:
            return
        if pinchado:
            origen, indice = pinchado
            antes_de = None
            if pin_destino and pin_destino[0] == fecha:
                antes_de = pin_destino[1]
            try:
                estado = int(getattr(evento, "state", 0) or 0)
            except (TypeError, ValueError):
                estado = 0
            copiar = bool(estado & 0x0004)
            if not origen or origen not in self._calendario:
                return
            self._mover_pin_calendario(
                origen, indice, fecha, antes_de=antes_de, copiar=copiar
            )
            return
        rutas = [self.fotos[i] for i in indices if 0 <= i < len(self.fotos)]
        if not rutas:
            rutas = [self.fotos[i] for i in self._indices_lista()]
        if not rutas:
            return
        self._dia_cal_select = fecha
        if not self._asignar_fotos_a_dia(fecha, rutas):
            self._pintar_calendario()

    def _posicion(self):
        return POSICIONES.get(self.var_posicion.get(), "abajo_derecha")

    def _estilo_firma(self):
        try:
            opacidad = float(self.var_opacidad.get())
        except (tk.TclError, ValueError):
            opacidad = 0.85
        return {
            "tamano": TAMANOS_FIRMA.get(self.var_tamano.get(), 1.0),
            "opacidad": min(max(opacidad, 0.2), 1.0),
            "letra": self.var_letra.get(),
            "logo": self._logo_firma(),
        }

    def _logo_firma(self):
        """La ruta del logo si está activado y el archivo existe; si no, ""."""
        if not self.var_firma_logo.get():
            return ""
        ruta = str(getattr(self, "ruta_logo_firma", "") or "")
        return ruta if ruta and Path(ruta).is_file() else ""

    def _actualizar_etiqueta_logo(self):
        """Muestra el nombre de la imagen elegida, o "No image"."""
        if not hasattr(self, "etiqueta_logo"):
            return
        ruta = str(getattr(self, "ruta_logo_firma", "") or "")
        self.etiqueta_logo.configure(
            text=Path(ruta).name if ruta and Path(ruta).is_file() else "No image"
        )

    def elegir_logo(self):
        """Elige tu propia imagen para usarla como firma en la foto."""
        ruta = filedialog.askopenfilename(
            parent=self.raiz,
            title="Choose your signature image",
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.webp *.bmp"),
                ("All files", "*.*"),
            ],
        )
        if not ruta:
            return
        self._antes_de_editar(None)
        self.ruta_logo_firma = ruta
        self.var_firma.set(True)
        self.var_firma_logo.set(True)
        self._actualizar_etiqueta_logo()
        self._cerrar_historial(None)
        self._guardar_ajustes()
        self._mostrar_vista()
        self.escribir(f"Signature image: {Path(ruta).name}.")

    def _color_borde(self):
        """Color hex del borde: el de la lista o el elegido a mano."""
        nombre = self.var_borde_color.get()
        if nombre in COLORES_BORDE:
            return COLORES_BORDE[nombre]
        return getattr(self, "_borde_hex", "#ffffff") or "#ffffff"

    def _nombre_color_borde(self):
        """Nombre de la lista que corresponde al color actual, o su hex."""
        actual = self._color_borde().lower()
        for nombre, valor in COLORES_BORDE.items():
            if valor.lower() == actual:
                return nombre
        return actual

    def _elegir_color_borde(self, _evento=None):
        """Toma el color del borde de la lista, o lo pide al selector."""
        nombre = self.var_borde_color.get()
        if nombre == "Custom…":
            elegido = colorchooser.askcolor(
                color=self._color_borde(), title="Border colour"
            )
            if elegido and elegido[1]:
                self._borde_hex = elegido[1].lower()
                self.var_borde_color.set(self._borde_hex)
            else:
                self.var_borde_color.set(self._nombre_color_borde())
        elif nombre in COLORES_BORDE:
            self._borde_hex = COLORES_BORDE[nombre]
        self._anotar_look()
        self._guardar_ajustes()
        self._mostrar_vista()

    def _grosor_marco(self):
        """Grosor del marco, de 0 a 100."""
        try:
            valor = float(self.var_borde_grosor.get())
        except (tk.TclError, ValueError):
            valor = 0.0
        return min(max(int(round(valor)), 0), 100)

    def _cambiar_marco(self, _valor=None):
        """Muestra el grosor del marco y refresca la vista previa."""
        if not hasattr(self, "etiqueta_marco"):
            return
        self.etiqueta_marco.configure(text=f"{self._grosor_marco()}%")
        if self._actualizando_controles or getattr(self, "_cargando_ajustes", False):
            return
        if (self._look_antes is None and not self._restaurando_historial
                and not self._sin_historial and self.historial_pos >= 0):
            self._anotar_look()
            self._guardar_ajustes()
        self._programar_vista()

    def _cambiar_opacidad(self, _valor=None):
        try:
            opacidad = float(self.var_opacidad.get())
        except (tk.TclError, ValueError):
            opacidad = 0.85
        self.etiqueta_opacidad.configure(text=f"{int(round(opacidad * 100))}%")

    def _elegir_marco_tipo(self, _evento=None):
        """El combo «Look» eligió un marco: apunta el modo Polaroid viejo."""
        polaroid = self.var_marco_tipo.get() == "Polaroid"
        if bool(self.var_polaroid.get()) != polaroid:
            self.var_polaroid.set(polaroid)

    def _cambiar_marco_usuario(self, *_args):
        """Un control del marco o de la firma cambió: anota, guarda y pinta."""
        if (getattr(self, "_cargando_ajustes", False)
                or self._actualizando_controles
                or self._restaurando_historial):
            return
        if not self._sin_historial and self._look_antes is None:
            self._anotar_look()
            if self.historial_pos >= 0:
                self._guardar_ajustes()
        self._mostrar_vista()

    def _cambiar_opacidad_usuario(self, *_args):
        """La opacidad cambió con el teclado o en un deslizador."""
        if (getattr(self, "_cargando_ajustes", False)
                or self._restaurando_historial or self._sin_historial):
            return
        if self._look_antes is not None:
            return
        self._anotar_look()
        self._guardar_ajustes()

    def _empezar_marco(self, _evento=None):
        """Antes de mover el marco o la opacidad: guarda el estado."""
        if (getattr(self, "_cargando_ajustes", False)
                or self._restaurando_historial or self._sin_historial):
            return
        self._antes_de_editar(None)

    def _terminar_marco(self, _evento=None):
        """Al soltar el marco o la opacidad: anota el cambio y guarda."""
        self._cerrar_historial(None)
        self._guardar_ajustes()
        self._mostrar_vista()

    def _escribir_firma(self, _evento=None):
        """Mientras se escribe la firma: pinta y anota un solo paso."""
        self._mostrar_vista()
        if (getattr(self, "_cargando_ajustes", False)
                or self._restaurando_historial or self._sin_historial):
            return
        if self._anotar_look(fusionar="firma"):
            self._guardar_ajustes()

    def _soltar_firma(self, _evento=None):
        """Al salir de la firma, la próxima escritura abre un paso nuevo."""
        self._historial_fusion = None

    def _actualizar_destino(self):
        if not hasattr(self, "spin_pausa"):
            return
        destino = self.var_destino.get()
        if self._pausa_es_dias_ui():
            self.spin_pausa.configure(state="disabled")
            if not self.fila_pausa_hora.winfo_ismapped():
                self.fila_pausa_hora.pack(
                    fill="x", pady=(4, 0), before=self.casilla_reintentar
                )
        else:
            self.spin_pausa.configure(
                state="disabled"
                if destino in ("historia", "reel") else "normal"
            )
            self.fila_pausa_hora.pack_forget()
        if destino == "separadas":
            self.estado(
                "Each photo is posted alone, with the pause you choose.", "#555"
            )
        elif destino == "feed":
            self.estado(
                "10 photos go in one carousel. More photos go in a new carousel.",
                "#555",
            )
        elif destino == "reel":
            self.estado(
                "The photos go out as one Reel with the music you chose. "
                f"{SEGUNDOS_FOTO_REEL:g} s each.",
                "#555",
            )

    def _minutos_pausa(self):
        try:
            minutos = int(float(str(self.spin_pausa.get()).replace(",", ".")))
        except (ValueError, tk.TclError):
            minutos = 5
        return max(1, min(60, minutos))

    @staticmethod
    def _hora_de_caja(var):
        """Hora de 0 a 23 de una caja de texto; 10 si no se entiende."""
        try:
            hora = int(float(str(var.get()).replace(",", ".")))
        except (ValueError, tk.TclError):
            hora = 10
        return max(0, min(23, hora))

    def _hora_pausa(self):
        return self._hora_de_caja(self.var_pausa_hora)

    def _pausa_es_dias_ui(self):
        return self.var_pausa_unidad.get() == "day(s)"

    def _leer_pausa(self):
        """La pausa elegida en el panel, para el lote."""
        return {
            "unidad": "dias" if self._pausa_es_dias_ui() else "minutos",
            "valor": self._minutos_pausa(),
            "hora": self._hora_pausa(),
        }

    def _cambiar_pausa_unidad(self, _evento=None):
        if self._cargando_ajustes:
            return
        self._actualizar_destino()
        self._guardar_ajustes()

    @staticmethod
    def _pausa_es_dias(pausa):
        return isinstance(pausa, dict) and pausa.get("unidad") == "dias"

    @staticmethod
    def _segundos_hasta_dia(hora, ahora=None):
        """Segundos hasta el dia siguiente a la hora dada."""
        ahora = ahora or datetime.now()
        objetivo = (ahora + timedelta(days=1)).replace(
            hour=max(0, min(23, int(hora))), minute=0, second=0, microsecond=0
        )
        return max(1.0, (objetivo - ahora).total_seconds())

    def _segundos_pausa(self, pausa):
        if self._pausa_es_dias(pausa):
            return self._segundos_hasta_dia(pausa["hora"])
        return float(pausa["valor"]) * 60

    @staticmethod
    def _texto_restante(segundos):
        """Tiempo que falta en palabras: «45 second(s)», «20 minute(s)», «2 h 5 min»."""
        segundos = max(1, int(segundos))
        if segundos < 60:
            return f"{segundos} second(s)"
        minutos = segundos // 60
        if minutos < 120:
            return f"{minutos} minute(s)"
        horas, resto = divmod(minutos, 60)
        return f"{horas} h {resto} min"

    def detener_tanda(self):
        self.detener.set()
        self.escribir("Stopping the batch...")
        self.estado("Stopping the batch...", "#a55")

    def _contar_texto(self, _evento=None):
        cantidad = len(self.texto.get("1.0", "end-1c"))
        self.etiqueta_contador.configure(text=f"{cantidad} / {MAX_TEXTO}")
        if cantidad > MAX_TEXTO:
            self.etiqueta_contador.configure(fg=ERROR)
        else:
            self.etiqueta_contador.configure(fg=TEXTO_SUAVE)
        self._guardar_texto_caja()
        self._refrescar_estado()

    def _texto(self):
        return self.texto.get("1.0", "end-1c").strip()

    def _texto_del_post(self):
        """El texto de las fotos que no tienen uno propio."""
        if (self.var_texto_ia.get() and self.texto_comun
                and self._foto_texto in self.fotos):
            return self.texto_comun
        return self._texto()

    def _guardar_texto_de_foto(self):
        """Guarda en la foto elegida lo que se escribió en la caja."""
        if not self._foto_texto or self._cargando_texto:
            return
        if not self.texto.edit_modified():
            return
        texto = self._texto()
        if texto:
            self.textos_fotos[self._foto_texto] = texto
            self._textos_fallidos.discard(self._foto_texto)
        else:
            self.textos_fotos.pop(self._foto_texto, None)

    def _guardar_texto_caja(self):
        """Lleva la caja a su dueño: la foto elegida o el texto común."""
        if self._cargando_texto:
            return
        if self._foto_texto not in self.fotos:
            self._foto_texto = ""
        if self.var_texto_ia.get() and self._foto_texto:
            self._guardar_texto_de_foto()
            return
        self.texto_comun = self._texto()

    def _mostrar_texto_foto(self, ruta, forzar=False):
        """Pone en la caja el texto de la foto elegida, si la opción está puesta."""
        if not self.var_texto_ia.get():
            self._foto_texto = ""
            return
        if self._foto_texto == ruta and not forzar:
            return
        if self._foto_texto != ruta:
            self._guardar_texto_caja()
        self._cargando_texto = True
        try:
            self._foto_texto = ruta
            self._poner_texto(self.textos_fotos.get(ruta) or self.texto_comun)
            self.texto.edit_modified(False)
        finally:
            self._cargando_texto = False

    # -------------------------------------------------------------- hashtags
    def _lista_hashtags(self):
        """Devuelve la parte de la lista que toca en este post.

        Cada post usa una parte distinta: la siguiente de la lista.
        """
        lista = self.hashtags
        if not lista:
            return []
        cantidad = self._cantidad_hashtags()
        if cantidad >= len(lista):
            return list(lista)
        inicio = self.hashtags_turno % len(lista)
        return [lista[(inicio + paso) % len(lista)] for paso in range(cantidad)]

    def _cantidad_hashtags(self):
        """Cuántos hashtags van en cada post, sin pasar del tamano de la lista."""
        if not self.hashtags:
            return 0
        cantidad = max(1, min(int(self.hashtags_por_post), MAX_HASHTAGS))
        return min(cantidad, len(self.hashtags))

    def _avanzar_turno(self):
        """Deja el turno en el siguiente hashtag de la lista."""
        if not self.hashtags:
            return
        self.hashtags_turno = (
            self.hashtags_turno + self._cantidad_hashtags()
        ) % len(self.hashtags)

    def editar_hashtags(self):
        """Ventana para agregar, quitar y guardar los hashtags."""
        if self._ventana_hashtags is not None:
            try:
                if self._ventana_hashtags.winfo_exists():
                    self._ventana_hashtags.deiconify()
                    self._ventana_hashtags.lift()
                    self._ventana_hashtags.focus_force()
                    return
            except tk.TclError:
                pass

        ventana = tk.Toplevel(self.raiz)
        self._ventana_hashtags = ventana
        ventana.title("Edit photo hashtags")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.resizable(False, False)

        marco = tk.Frame(ventana, bg=TARJETA, padx=20, pady=16)
        marco.pack(padx=14, pady=14, fill="both", expand=True)
        tk.Label(marco, text="EDIT PHOTO HASHTAGS", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        self._linea_degradada(marco).grid(
            row=1, column=0, sticky="ew", pady=(6, 12)
        )

        fila = tk.Frame(marco, bg=TARJETA)
        fila.grid(row=2, column=0, sticky="ew")
        tk.Label(fila, text="Your photographer tag", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 9)).pack(side="left")
        var_nombre = tk.StringVar(value=self.nombre_hashtag)
        entrada = ttk.Entry(fila, textvariable=var_nombre, width=20)
        entrada.pack(side="left", padx=(8, 8))
        boton_nombre = ttk.Button(fila, text="Add to the list")
        boton_nombre.pack(side="left")

        fila_cantidad = tk.Frame(marco, bg=TARJETA)
        fila_cantidad.grid(row=3, column=0, sticky="w", pady=(10, 0))
        tk.Label(fila_cantidad, text="Hashtags in each post", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 9)).pack(side="left")
        var_por_post = tk.StringVar(value=str(self.hashtags_por_post))
        ttk.Spinbox(
            fila_cantidad, from_=1, to=MAX_HASHTAGS, width=4,
            textvariable=var_por_post, style="Pausa.TSpinbox",
        ).pack(side="left", padx=(10, 10))
        etiqueta_por_post = tk.Label(fila_cantidad, text="", bg=TARJETA,
                                     fg=TEXTO_SUAVE, font=(FUENTE, 8))
        etiqueta_por_post.pack(side="left")

        aviso = tk.Label(marco, text="", bg=TARJETA, fg=TEXTO_SUAVE,
                         font=(FUENTE, 8), anchor="w", wraplength=430,
                         justify="left")
        aviso.grid(row=4, column=0, sticky="w", pady=(6, 8))

        area = ScrolledText(
            marco, height=16, width=44, wrap="word", bg=TARJETA_ALT, fg=TEXTO,
            relief="flat", bd=0, font=(FUENTE, 10), padx=8, pady=6,
        )
        area.grid(row=5, column=0, sticky="nsew")
        area.insert("1.0", "\n".join(self.hashtags) + "\n")
        contador = tk.Label(marco, text="", bg=TARJETA, fg=TEXTO_SUAVE,
                            font=(FUENTE, 8), anchor="w")
        contador.grid(row=6, column=0, sticky="w", pady=(6, 0))

        def contar(_evento=None):
            total = len(limpiar_lista(area.get("1.0", "end")))
            contador.configure(
                text=(
                    f"{total} hashtag(s). You can add, change and delete them. "
                    f"The app uses {MAX_HASHTAGS} at most and does not repeat one."
                )
            )
            etiqueta_por_post.configure(
                text=f"of the {total} in the list. Each post uses the next ones."
            )

        area.bind("<KeyRelease>", contar)
        area.bind("<<Paste>>", lambda _e: ventana.after(60, contar))
        contar()

        def agregar_nombre():
            etiqueta = limpiar_etiqueta(var_nombre.get())
            if len(etiqueta) < 3:
                aviso.configure(text="Type your name, for example: ana garcia")
                return
            actuales = limpiar_lista(area.get("1.0", "end"))
            if etiqueta.lower() in (e.lower() for e in actuales):
                aviso.configure(text=f"{etiqueta} is already in the list.")
                return
            if area.get("1.0", "end").strip():
                if not area.get("1.0", "end").endswith("\n"):
                    area.insert("end", "\n")
            area.insert("end", etiqueta + "\n")
            area.see("end")
            contar()
            aviso.configure(text=f"{etiqueta} added at the end of the list.")

        boton_nombre.configure(command=agregar_nombre)
        entrada.bind("<Return>", lambda _e: agregar_nombre())

        def restaurar():
            area.delete("1.0", "end")
            area.insert("1.0", "\n".join(HASHTAGS_FOTOGRAFIA) + "\n")
            contar()
            aviso.configure(text="The default list is back. Press «Save» to keep it.")

        def guardar():
            lista = limpiar_lista(area.get("1.0", "end"))
            if not lista:
                aviso.configure(
                    text="The list is empty. Write at least one hashtag."
                )
                return
            try:
                cuantos = int(float(var_por_post.get().replace(",", ".")))
            except (ValueError, tk.TclError):
                cuantos = self.hashtags_por_post
            self.hashtags = lista
            self.hashtags_por_post = max(1, min(MAX_HASHTAGS, cuantos))
            self.hashtags_turno = self.hashtags_turno % len(lista)
            self.nombre_hashtag = limpiar_etiqueta(var_nombre.get())
            self._guardar_ajustes()
            if self.var_hashtags.get():
                self._quitar_hashtags()
                self._agregar_hashtags()
            self.escribir(f"Photo hashtags saved: {len(lista)}.")
            self.estado("Hashtag list saved.", "#2a7")
            ventana.destroy()
            self._ventana_hashtags = None

        def cerrar():
            ventana.destroy()
            self._ventana_hashtags = None

        botones = tk.Frame(marco, bg=TARJETA)
        botones.grid(row=7, column=0, sticky="e", pady=(12, 0))
        ttk.Button(botones, text="Save", command=guardar,
                   style="Acento.TButton").pack(side="right")
        ttk.Button(botones, text="Cancel", command=cerrar).pack(
            side="right", padx=(0, 8)
        )
        ttk.Button(botones, text="Restore defaults", command=restaurar).pack(
            side="left"
        )
        ventana.protocol("WM_DELETE_WINDOW", cerrar)
        barra_titulo_oscuro(ventana)

    def _poner_texto(self, texto):
        self.texto.delete("1.0", "end")
        self.texto.insert("1.0", texto)
        self._contar_texto()

    def poner_hashtags(self):
        """Pone o quita la lista de hashtags de fotografía en el texto."""
        if self.var_hashtags.get():
            self._agregar_hashtags()
        else:
            self._quitar_hashtags()

    def _agregar_hashtags(self):
        """Agrega la lista de hashtags al final del texto, sin repetir."""
        base = self._texto()
        if not base:
            self.escribir(
                "The photo hashtags go at the end when you press «Publish»."
            )
            return 0
        ya = {etiqueta.lower() for etiqueta in re.findall(r"#[^\s#]+", base)}
        nuevas = [e for e in self._lista_hashtags() if e.lower() not in ya]
        if len(ya) >= MAX_HASHTAGS or not nuevas:
            return 0
        nuevas = nuevas[:MAX_HASHTAGS - len(ya)]
        while nuevas and len(base + "\n\n" + " ".join(nuevas)) > MAX_TEXTO:
            nuevas.pop()
        if not nuevas:
            self.escribir("The text has no room for the photo hashtags.")
            return 0
        self.hashtags_puestos = nuevas
        self._poner_texto(base + "\n\n" + " ".join(nuevas))
        self._avanzar_turno()
        total = len(self.hashtags)
        self.escribir(
            f"{len(nuevas)} of {total} photo hashtags added. The next post "
            "uses the next ones."
        )
        return len(nuevas)

    def _quitar_hashtags(self):
        """Quita del texto los hashtags que puso la app."""
        if not self.hashtags_puestos:
            return
        texto = self._texto()
        for etiqueta in self.hashtags_puestos:
            texto = re.sub(
                r"(?<!\w)" + re.escape(etiqueta) + r"(?!\w)", "", texto
            )
        texto = re.sub(r"[ \t]+\n", "\n", texto)
        texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
        self.hashtags_puestos = []
        self._poner_texto(texto)
        self.escribir("Photo hashtags removed from the text.")

    def _estado_gps(self):
        """La casilla del GPS solo se puede usar con la de cámara."""
        self.casilla_gps.configure(
            state="normal" if self.var_camara.get() else "disabled"
        )

    def poner_camara(self):
        """Pone o quita los datos de la cámara en el texto."""
        self._estado_gps()
        if self.var_camara.get():
            self._agregar_camara()
        else:
            self._quitar_camara()

    def _agregar_camara(self, ruta=None):
        """Agrega la línea de la cámara de la foto elegida, una sola vez."""
        ruta = ruta or self.foto_caption()
        if not ruta:
            self.escribir("Add a photo first.")
            self.camara_puesta = ""
            return
        datos = datos_camara(ruta, self.var_gps.get())
        if not datos:
            self._quitar_camara(sin_aviso=True)
            self.escribir(f"No camera data in {Path(ruta).name}.")
            return
        if datos == self.camara_puesta:
            return
        self._quitar_camara(sin_aviso=True)
        base = self._texto()
        nuevo = f"{base}\n\n{datos}".strip() if base else datos
        if len(nuevo) > MAX_TEXTO:
            self.escribir("The text has no room for the camera info.")
            return
        self.camara_puesta = datos
        self._poner_texto(nuevo)
        self.escribir(f"Camera info added: {datos}")

    def _quitar_camara(self, sin_aviso=False):
        """Saca del texto la línea que puso la app."""
        if not self.camara_puesta:
            return
        texto = self._texto().replace("\n\n" + self.camara_puesta, "")
        texto = texto.replace(self.camara_puesta, "")
        texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
        self.camara_puesta = ""
        self._poner_texto(texto)
        if not sin_aviso:
            self.escribir("Camera info removed from the text.")

    # --------------------------------------------------------------- LightSeeAI
    def foto_caption(self):
        """La foto elegida en la lista, o la primera, o ""."""
        if not self.fotos:
            return ""
        seleccion = self._indices_lista()
        return self.fotos[seleccion[0]] if seleccion else self.fotos[0]

    def abrir_caption(self):
        """Ventana de LightSeeAI: los textos y los ajustes del motor."""
        self._leer_ia()
        import caption_window

        caption_window.abrir_ventana(self)

    def _poner_controles_ia(self, ajustes):
        """Pasa los ajustes del motor a los controles de la ventana."""
        for variable, mapa, valor in (
            (self.var_motor_caption, MOTORES_CAPTION, ajustes.engine),
            (self.var_idioma_caption, IDIOMAS_CAPTION, ajustes.language),
            (self.var_tono_caption, TONOS_CAPTION, ajustes.tone),
        ):
            for etiqueta, codigo in mapa.items():
                if codigo == valor:
                    variable.set(etiqueta)
                    break
        self.var_cantidades_ia.set(str(ajustes.caption_count))
        self.var_etiquetas_ia.set(str(ajustes.hashtag_count))

    def _leer_ia(self):
        """Guarda los controles de IA y devuelve el motor con sus ajustes."""
        motor = motor_caption()
        if motor is None:
            return None
        ajustes = motor["cargar"]()
        ajustes.engine = MOTORES_CAPTION.get(self.var_motor_caption.get(), "auto")
        ajustes.language = IDIOMAS_CAPTION.get(self.var_idioma_caption.get(), "en")
        ajustes.tone = TONOS_CAPTION.get(self.var_tono_caption.get(), "artistic")
        try:
            ajustes.caption_count = max(
                1, min(5, int(self.var_cantidades_ia.get()))
            )
        except (TypeError, ValueError):
            pass
        try:
            ajustes.hashtag_count = max(
                5, min(30, int(self.var_etiquetas_ia.get()))
            )
        except (TypeError, ValueError):
            pass
        motor["guardar"](ajustes)
        ajustes.style_samples = self._texto_voz()
        return motor, ajustes

    def _cambiar_texto_ia(self):
        """Dice qué hace la opción y pone el texto de la foto en la caja."""
        if self.var_texto_ia.get():
            self.escribir(
                "AI text for each photo: on. Each photo gets its own text, "
                "for «One photo per post»."
            )
            self.estado("AI text for each photo is on.", CIAN)
            ruta = self.foto_caption()
            self._foto_texto = ""
            if ruta:
                self._mostrar_texto_foto(ruta)
            self._auto_texto_pendiente()
        else:
            self._guardar_texto_de_foto()
            self._foto_texto = ""
            self._cargando_texto = True
            try:
                self._poner_texto(self.texto_comun)
                self.texto.edit_modified(False)
            finally:
                self._cargando_texto = False
            self.escribir(
                "AI text for each photo: off. The app uses the text of the "
                "main box."
            )

    def escribir_ia_foto(self):
        """Escribe con IA el texto de la foto elegida, sola."""
        ruta = self.foto_caption()
        if not ruta:
            messagebox.showinfo("No photos", "Add photos first.")
            return
        if self._ia_foto_hilo is not None and self._ia_foto_hilo.is_alive():
            return
        motor_ajustes = self._leer_ia()
        if motor_ajustes is None:
            messagebox.showerror(
                "LightSeeAI",
                "The caption engine did not start. The folder «captionai» is "
                "missing or broken.",
            )
            return
        motor, ajustes = motor_ajustes
        servicio = motor["servicio"].CaptionService(
            ajustes, motor["HistoryStore"]()
        )
        self.var_texto_ia.set(True)
        self._guardar_ajustes()
        self.boton_ia_foto.configure(text="Writing…", state="disabled")
        self.etiqueta_ia_lote.configure(
            text=f"Writing the text of {Path(ruta).name}…"
        )
        self.estado(f"AI text: {Path(ruta).name}", "#555")
        self.escribir(f"LightSeeAI: writing the text of {Path(ruta).name}.")

        def trabajo():
            try:
                generado = servicio.generate(ruta, save=True)
                texto = generado.captions[0].strip() if generado.captions else ""
                etiquetas = generado.hashtag_line.strip()
                if texto and etiquetas:
                    texto = f"{texto}\n\n{etiquetas}"
                texto = texto[:MAX_TEXTO]
            except Exception as error:  # noqa: BLE001 - se apunta en el registro
                texto = ""
                self.cola.put(
                    ("log", f"LightSeeAI: {Path(ruta).name}: {error}")
                )
            self.cola.put(("ia_foto", (ruta, texto)))

        self._ia_foto_hilo = threading.Thread(target=trabajo, daemon=True)
        self._ia_foto_hilo.start()

    def escribir_ia_lote(self):
        """Escribe el texto con IA de cada foto, una foto detrás de otra."""
        if self._ia_lote_hilo is not None and self._ia_lote_hilo.is_alive():
            self._ia_lote_parar.set()
            self.boton_ia_lote.configure(text="Stopping…", state="disabled")
            self.etiqueta_ia_lote.configure(text="Stopping after this photo.")
            return
        if not self.fotos:
            messagebox.showinfo("No photos", "Add photos first.")
            return
        motor_ajustes = self._leer_ia()
        if motor_ajustes is None:
            messagebox.showerror(
                "LightSeeAI",
                "The caption engine did not start. The folder «captionai» is "
                "missing or broken.",
            )
            return
        motor, ajustes = motor_ajustes
        servicio = motor["servicio"].CaptionService(
            ajustes, motor["HistoryStore"]()
        )
        fotos = list(self.fotos)
        self._ia_lote_parar.clear()
        self.var_texto_ia.set(True)
        self._guardar_ajustes()
        self.boton_ia_lote.configure(text="Stop AI text")
        self.etiqueta_ia_lote.configure(text="Writing. Keep the app open.")
        self.estado(f"AI text: 0 of {len(fotos)}.", "#555")
        self.escribir(
            f"LightSeeAI: writing the text of {len(fotos)} photo(s), one by one."
        )

        def trabajo():
            hechos = 0
            fallidas = 0
            primera = ""
            fallidas_rutas = []
            for numero, ruta in enumerate(fotos, start=1):
                if self._ia_lote_parar.is_set():
                    break
                self.cola.put((
                    "avance",
                    f"AI text {numero} of {len(fotos)}: {Path(ruta).name}",
                ))
                try:
                    generado = servicio.generate(ruta, save=True)
                    texto = generado.captions[0].strip() if generado.captions else ""
                    etiquetas = generado.hashtag_line.strip()
                    if texto and etiquetas:
                        texto = f"{texto}\n\n{etiquetas}"
                    texto = texto[:MAX_TEXTO]
                except Exception as error:  # noqa: BLE001 - se apunta en el registro
                    texto = ""
                    self.cola.put((
                        "log", f"LightSeeAI: {Path(ruta).name}: {error}",
                    ))
                if texto:
                    self.textos_fotos[ruta] = texto
                    hechos += 1
                    if not primera:
                        primera = texto
                else:
                    fallidas += 1
                    fallidas_rutas.append(ruta)
            self.cola.put((
                "ia_lote",
                (hechos, fallidas, len(fotos), primera, fallidas_rutas),
            ))

        self._ia_lote_hilo = threading.Thread(target=trabajo, daemon=True)
        self._ia_lote_hilo.start()

    def _auto_texto_pendiente(self):
        """Pide el texto con IA de las fotos que todavía no tienen uno."""
        if not self.var_texto_ia.get() or not self.fotos:
            return
        if self._ia_lote_hilo is not None and self._ia_lote_hilo.is_alive():
            return
        pendientes = [
            ruta for ruta in self.fotos
            if ruta not in self.textos_fotos
            and ruta not in self._auto_ia_pendientes
        ]
        if not pendientes or motor_caption() is None:
            return
        self._voz_cache = self._texto_voz()
        for ruta in pendientes:
            self._auto_ia_pendientes.add(ruta)
            self._auto_ia_cola.put(ruta)
        self._auto_texto_hilo_inicio()
        self.escribir(
            f"LightSeeAI: writing the text of {len(pendientes)} photo(s) "
            "in the background."
        )
        self.estado(f"AI text for {len(pendientes)} photo(s)...", "#555")

    def _auto_texto_hilo_inicio(self):
        """Arranca el hilo que escribe el texto de las fotos nuevas."""
        if self._auto_ia_hilo is not None and self._auto_ia_hilo.is_alive():
            return
        self._auto_ia_hilo = threading.Thread(
            target=self._auto_texto_trabajo, daemon=True
        )
        self._auto_ia_hilo.start()

    def _auto_texto_trabajo(self):
        """Escribe el texto de cada foto nueva, una detrás de otra."""
        motor = motor_caption()
        if motor is None:
            return
        try:
            servicio = motor["servicio"].CaptionService(
                motor["cargar"](), motor["HistoryStore"]()
            )
        except Exception:  # noqa: BLE001 - sin motor no hay texto automático
            return
        while True:
            ruta = self._auto_ia_cola.get()
            if ruta is None:
                return
            self._auto_ia_pendientes.discard(ruta)
            if ruta not in self.fotos:
                continue
            self.cola.put(("avance", f"AI text: {Path(ruta).name}"))
            try:
                ajustes_voz = motor["cargar"]()
                ajustes_voz.style_samples = getattr(self, "_voz_cache", "")
                servicio.update_settings(ajustes_voz)
                generado = servicio.generate(ruta, save=True)
                texto = (
                    generado.captions[0].strip() if generado.captions else ""
                )
                etiquetas = generado.hashtag_line.strip()
                if texto and etiquetas:
                    texto = f"{texto}\n\n{etiquetas}"
                texto = texto[:MAX_TEXTO]
            except Exception as error:  # noqa: BLE001 - se apunta y sigue
                texto = ""
                self.cola.put(("log", f"LightSeeAI: {Path(ruta).name}: {error}"))
            if texto:
                self.textos_fotos[ruta] = texto
                self.cola.put(("auto_texto", ruta))
            else:
                self.cola.put(
                    ("log", f"LightSeeAI: no text for {Path(ruta).name}.")
                )
                self.cola.put(("auto_texto_fallo", ruta))
            if self._auto_ia_cola.empty():
                self.cola.put(("auto_fin", ""))

    # ---------------------------------------------------------------- ideas IA
    def _poner_ocupado(self, ocupado, mensaje=""):
        self.ocupado = ocupado
        if ocupado:
            self.boton_conectar.configure(state="disabled")
            self.boton_publicar.configure(state="disabled")
            self.boton_detener.configure(state="disabled")
            self.boton_exportar.configure(state="disabled")
            self.progreso.configure(mode="indeterminate")
            self.progreso.start(12)
            if mensaje:
                self.estado(mensaje, "#555")
        else:
            self.progreso.stop()
            self.progreso.configure(mode="determinate", value=0)
            self.boton_detener.configure(state="disabled")
            self.boton_conectar.configure(
                state="disabled" if self._espera_conectar_restante() else "normal"
            )
            self.boton_exportar.configure(state="normal")
            self._actualizar_boton_publicar()
        self._mostrar_posts()
        if hasattr(self, "lista_auto"):
            self._actualizar_cola_auto()

    def _en_hilo(self, funcion):
        threading.Thread(target=self._ejecutar, args=(funcion,), daemon=True).start()

    def _ejecutar(self, funcion):
        try:
            funcion()
        except Detenido:
            self.cola.put(("log", "Stopped by you. The text and the photos stay in the window."))
            self.cola.put(("estado", "Stopped by you. You can publish again."))
        except TwoFactorRequired:
            self.cola.put(("log", "Instagram asked for the two-step verification code."))
            self.cola.put(("dos_pasos", None))
        except Exception as error:  # noqa: BLE001 - se informa al usuario
            self.cola.put(("log", "ERROR: " + mensaje_claro(error)))
            # El tipo del error ayuda a saber qué falló.
            self.cola.put((
                "log", f"DETAIL: {type(error).__name__}: {error}"
            ))
            self.cola.put(("error", mensaje_claro(error)))
            self.cola.put(("detalle", traceback.format_exc()))
            if isinstance(error, _ERRORES_ESPERA):
                self.cola.put(("espera_conectar", None))
        finally:
            self.cola.put(("libre", None))

    def _avisar(self, tipo, dato):
        self.cola.put((tipo, dato))

    # ----------------------------------------------------------------- fotos
    def _miniatura_de(self, ruta):
        """Miniatura de la foto para la lista, guardada para que no se borre."""
        if ruta not in self._miniaturas:
            imagen = miniatura_foto(ruta)
            self._miniaturas[ruta] = (
                ImageTk.PhotoImage(imagen) if imagen is not None else None
            )
        return self._miniaturas[ruta]

    def _insertar_fila(self, ruta):
        """Agrega una fila a la lista de fotos, con su miniatura."""
        self.lista.insert(
            "", "end", iid=ruta, text=Path(ruta).name,
            image=self._miniatura_de(ruta) or "",
        )

    def _indices_lista(self):
        """Indices de las fotos marcadas en la lista, en orden."""
        marcadas = set(self.lista.selection())
        return [
            indice for indice, ruta in enumerate(self.fotos)
            if ruta in marcadas
        ]

    def _al_seleccionar_lista(self, _evento=None):
        """Actualiza el preview y las marcas de fallo al marcar filas."""
        self._pintar_fallos()
        self._mostrar_vista()

    def _permitir_soltar(self, widget):
        """Acepta fotos arrastradas desde el Explorador de Windows."""
        if DND_FILES is None:
            return
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._soltar_fotos)
        except (tk.TclError, AttributeError):
            pass

    def _fotos_de_carpeta(self, carpeta, subcarpetas=False):
        """Devuelve las fotos de una carpeta, y de sus subcarpetas si pides."""
        encontradas = []
        try:
            raiz = Path(carpeta)
            rutas = raiz.rglob("*") if subcarpetas else raiz.iterdir()
            for ruta in sorted(rutas):
                if ruta.is_file() and ruta.suffix.lower() in SUFIJOS:
                    encontradas.append(str(ruta))
        except OSError:
            pass
        return encontradas

    def _fijar_carpeta(self, carpeta, vigilar=None):
        """Apunta la carpeta de fotos y actualiza la etiqueta."""
        carpeta = str(carpeta or "")
        if carpeta and self.var_carpeta.get() != carpeta:
            self.var_carpeta.set(carpeta)
            self._desde = time.time()
        if vigilar is not None:
            self.var_vigilar.set(bool(vigilar))
        self._mostrar_carpeta()

    @staticmethod
    def _rutas_de_texto(datos):
        """Separa las rutas que llegan al soltar.

        Explorer manda las rutas con llaves si tienen espacios, y sin
        llaves si no. No se puede usar splitlist: se come las barras \\.
        """
        datos = str(datos or "").strip()
        if not datos:
            return []
        partes = re.findall(r"\{([^}]*)\}|([^\s{]+)", datos)
        return [parte for par in partes for parte in par if parte]

    def _soltar_fotos(self, evento):
        """Agrega las fotos que sueltas sobre la ventana."""
        datos = self._rutas_de_texto(getattr(evento, "data", ""))

        rutas = []
        carpeta_soltada = ""
        for dato in datos:
            ruta = Path(str(dato).strip("{}"))
            if ruta.is_dir():
                encontradas = self._fotos_de_carpeta(
                    ruta, self.var_subcarpetas.get()
                )
                if encontradas and not carpeta_soltada:
                    carpeta_soltada = str(ruta)
                rutas.extend(encontradas)
            elif ruta.is_file() and ruta.suffix.lower() in SUFIJOS:
                rutas.append(str(ruta))

        nuevas = self._agregar_rutas(rutas)
        if carpeta_soltada and nuevas:
            self._fijar_carpeta(carpeta_soltada)
        if nuevas:
            self.escribir(f"{nuevas} photo(s) dropped into the list.")
        elif self.rechazadas:
            self.estado(
                "A HEIC photo could not be converted. Export it as JPG.", "#a55"
            )
        else:
            self.estado("No new photos in what you dropped.", "#a55")
        return "break"

    def agregar_fotos(self):
        rutas = filedialog.askopenfilenames(
            title="Choose your photos",
            filetypes=[("Images", " ".join(EXTENSIONES)), ("All files", "*.*")],
        )
        self._agregar_rutas(rutas)

    def agregar_carpeta(self):
        """Agrega a la lista todas las fotos de una carpeta."""
        carpeta = filedialog.askdirectory(
            title="Choose the folder with your photos"
        )
        if not carpeta:
            return
        rutas = self._fotos_de_carpeta(carpeta, self.var_subcarpetas.get())
        if not rutas:
            self.estado("No photos in that folder.", "#a55")
            return
        nuevas = self._agregar_rutas(rutas)
        self.escribir(
            f"{nuevas} photo(s) from the folder: {carpeta}"
        )

    def _clave_ruta(self, ruta):
        """Devuelve una clave para comparar rutas sin importar mayúsculas."""
        try:
            texto = str(Path(str(ruta)).resolve())
        except OSError:
            texto = str(ruta)
        return texto.lower()

    def _agregar_rutas(self, rutas, respetar_ignoradas=False, fijar_carpeta=True):
        """Añade fotos a la lista.

        Con respetar_ignoradas no vuelven las que quitaste a mano; se usa
        al vigilar la carpeta. Al soltarlas o elegirlas tú, sí vuelven.
        Con fijar_carpeta=False la carpeta vigilada no cambia de sitio.
        """
        nuevas = 0
        primera = ""
        repetidas = 0
        rechazo = ""
        self.rechazadas = 0
        inicio = len(self.fotos)
        for ruta in rutas:
            texto = str(ruta)
            if Path(texto).suffix.lower() in NO_SOPORTADAS:
                convertida = convertir_heic(texto)
                if not convertida:
                    clave = self._clave_ruta(texto)
                    if clave not in self.avisadas:
                        self.avisadas.add(clave)
                        self.rechazadas += 1
                        rechazo = rechazo or texto
                    continue
                texto = str(convertida)
            if texto in self.fotos or not Path(texto).is_file():
                continue
            clave = self._clave_ruta(texto)
            if respetar_ignoradas and (
                clave in self.ignoradas or clave in self.publicadas
            ):
                continue
            publicado = clave in self.publicadas
            if not publicado:
                huella = self._huella_de(texto)
                publicado = bool(huella) and huella in self.huellas
            if publicado and not respetar_ignoradas:
                repetidas += 1
            self.ignoradas.discard(clave)
            if not primera:
                primera = texto
            self.fallidas.discard(clave)
            self.fotos.append(texto)
            self._insertar_fila(texto)
            nuevas += 1
        if nuevas:
            self._aplicar_estilo_nuevas(self.fotos[inicio:])
            self.lista.selection_set(())
            self.lista.selection_set(self.fotos[-1])
            self.lista.see(self.fotos[-1])
            self._mostrar_vista()
            if fijar_carpeta:
                self._fijar_carpeta(str(Path(primera).parent))
            self.estado(f"{len(self.fotos)} photo(s) ready.", "#333")
            if getattr(self, "_pagina_actual", "") == "cuenta":
                self._mostrar_pagina("fotos")
            self._auto_texto_pendiente()
            if any(es_video(r) for r in self.fotos[inicio:]) and not disponible():
                self._ofrecer_ffmpeg()
        if self.rechazadas == 1:
            self.escribir(
                f"Not added {Path(rechazo).name}: the HEIC photo could not be "
                "converted to JPG. Export it as JPG."
            )
        elif self.rechazadas > 1:
            self.escribir(
                f"{self.rechazadas} HEIC photos could not be converted to JPG. "
                "Export them as JPG."
            )
        if repetidas == 1:
            self.escribir(
                "1 photo you added was posted before. It is the same photo, "
                "maybe a copy in another folder."
            )
        elif repetidas > 1:
            self.escribir(
                f"{repetidas} photos you added were posted before. They are "
                "the same photos, maybe copies in another folder."
            )
        return nuevas

    def elegir_carpeta(self):
        carpeta = filedialog.askdirectory(
            title="Choose the folder with your photos"
        )
        if not carpeta:
            return
        subcarpetas = self.var_subcarpetas.get()
        self._fijar_carpeta(carpeta, vigilar=True)
        self._desde = time.time()
        self._agregar_rutas(
            self._fotos_de_carpeta(carpeta, subcarpetas), fijar_carpeta=False
        )
        self._guardar_ajustes()
        extra = " and its subfolders" if subcarpetas else ""
        self.escribir(f"Watching the folder{extra}: {carpeta}")
        self.estado("Folder watched. New photos are added by themselves.", "#555")

    def _mostrar_carpeta(self):
        if not hasattr(self, "etiqueta_carpeta"):
            return
        carpeta = self.var_carpeta.get()
        if not carpeta:
            self.etiqueta_carpeta.configure(text="No folder")
            return
        texto = carpeta if len(carpeta) <= 52 else "..." + carpeta[-49:]
        self.etiqueta_carpeta.configure(text=texto)

    def _revisar_entrada(self):
        """Agrega las fotos que deja otra copia de la app."""
        if ENTRADA_FILE.exists():
            lineas = leer_lineas(ENTRADA_FILE)
            ENTRADA_FILE.unlink(missing_ok=True)
            rutas = [linea.strip() for linea in lineas if linea.strip()]
            nuevas = self._agregar_rutas(rutas) if rutas else 0
            if nuevas:
                self.escribir(
                    f"{nuevas} photo(s) came from another copy of the app."
                )
                self.estado(f"{nuevas} photo(s) added from another copy.", "#2a7")

    def _empezar_copia(self, para_actualizar=None, ahora=None):
        """Manda la copia automatica de datos a un hilo."""
        if self._copia_haciendo:
            return False
        ahora = ahora or _ahora()
        self._copia_haciendo = True
        threading.Thread(
            target=self._copiar_en_hilo,
            args=(
                ahora, str(para_actualizar or ""),
                str(self._carpeta_copia_extra or ""),
            ),
            daemon=True,
        ).start()
        return True

    def _copiar_en_hilo(self, ahora, actualizar="", extra=""):
        """Hace la copia en un hilo, sin tocar la interfaz, y avisa por la cola."""
        dato = {
            "fecha": ahora.strftime("%Y-%m-%d"),
            "destino": "",
            "extra": "",
            "aviso": "",
            "error": "",
            "actualizar": bool(actualizar),
            "ruta": actualizar,
        }
        try:
            destino = hacer_copia_automatica(ahora)
            dato["destino"] = str(destino)
            if extra:
                try:
                    dato["extra"] = str(
                        copiar_copia_a_carpeta(destino, extra)
                    )
                except OSError as error:
                    dato["aviso"] = (
                        "the copy to the extra folder could not be saved: "
                        f"{error}"
                    )
        except Exception as error:  # noqa: BLE001 - se avisa por la cola
            dato["error"] = mensaje_claro(error)
        self.cola.put(("copia", dato))

    def _copia_semanal(self, ahora=None):
        """Manda la copia semanal de datos si pasaron 7 dias o mas."""
        if self._copia_haciendo or self._copia_pendiente:
            return False
        ahora = ahora or _ahora()
        if self._copia_auto:
            try:
                ultima = datetime.strptime(self._copia_auto, "%Y-%m-%d")
            except ValueError:
                ultima = None
            if (ultima is not None
                    and (ahora.date() - ultima.date()).days
                    < COPIA_SEMANAL_DIAS):
                return False
        return self._empezar_copia(ahora=ahora)

    def _revisar_copia_automatica(self):
        """Cada unas horas mira si toca la copia semanal de datos."""
        try:
            self._copia_semanal()
        except Exception as error:  # noqa: BLE001 - no corta el reloj
            self.escribir(f"Automatic backup: {mensaje_claro(error)}")
        finally:
            self._id_copia = self.raiz.after(
                COPIA_REVISION_MS, self._revisar_copia_automatica
            )

    def _atender_copia(self, dato):
        """Atiende en la ventana el resultado de la copia automatica."""
        self._copia_haciendo = False
        error = str(dato.get("error") or "")
        destino = str(dato.get("destino") or "")
        actualizar = bool(dato.get("actualizar"))
        ruta = str(dato.get("ruta") or "")
        if not error:
            self._copia_auto = str(dato.get("fecha") or "") or (
                _ahora().strftime("%Y-%m-%d")
            )
            self._guardar_ajustes()
            self.escribir(f"Automatic backup saved: {destino}")
            extra = str(dato.get("extra") or "")
            if extra:
                self.escribir(f"Automatic backup copied to: {extra}")
            aviso = str(dato.get("aviso") or "")
            if aviso:
                self.escribir(f"Automatic backup: {aviso}")
        elif not actualizar:
            self.escribir(f"Automatic backup: {error}")
        if self._copia_pendiente is not None:
            pendiente = self._copia_pendiente
            self._copia_pendiente = None
            self._empezar_copia(para_actualizar=pendiente)
            return
        if not actualizar:
            return
        self._actualizando = False
        try:
            self.boton_actualizar.configure(
                state="normal", text=f"Update to {self._version_nueva}"
            )
        except (tk.TclError, AttributeError):
            pass
        if error:
            self.estado("The update could not be installed.", "#a33")
            self.escribir(
                f"Could not make the backup before the update: {error}"
            )
            messagebox.showerror(
                "Update",
                "LightSeeAI could not make a backup of the datos folder, so "
                "the update was not installed.\n\n"
                f"{error}",
                parent=self.raiz,
            )
            return
        if ruta:
            self._lanzar_instalador(Path(ruta))

    def copiar_seguridad(self):
        """Guarda la carpeta datos en un archivo .zip."""
        destino = filedialog.asksaveasfilename(
            title="Save a backup",
            defaultextension=".zip",
            initialfile="instagram-datos.zip",
            filetypes=[("Zip", "*.zip")],
            parent=self.raiz,
        )
        if not destino:
            return
        try:
            nombres = copiar_datos(destino)
            verificar_copia(destino, nombres)
        except (OSError, zipfile.BadZipFile) as error:
            self.escribir(f"The backup could not be saved: {error}")
            self.estado("The backup could not be saved.", "#a33")
            messagebox.showerror(
                "Save a backup",
                f"The backup could not be saved.\n\n{error}",
                parent=self.raiz,
            )
            return
        self.escribir(
            f"Backup saved: {destino}. Keep the file private: it contains "
            "your session and your password."
        )
        self.estado("Backup saved. Keep the file private.", "#2a7")

    def restaurar_copia(self):
        """Muestra las copias automaticas y deja restaurar una o un archivo."""
        ventana = tk.Toplevel(self.raiz)
        ventana.title("Restore a backup")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.resizable(False, False)
        marco = tk.Frame(ventana, bg=TARJETA, padx=20, pady=16)
        marco.pack(padx=14, pady=14)
        tk.Label(
            marco, text="Restore a backup", bg=TARJETA, fg=TEXTO,
            font=(FUENTE, 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            marco,
            text=(
                "LightSeeAI saves a backup of the current datos folder before "
                "it restores. Backups contain your session: keep them "
                "private."
            ),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 9),
            justify="left", wraplength=430,
        ).pack(anchor="w", pady=(4, 10))
        copias = copias_automaticas()
        if copias:
            tk.Label(
                marco, text="Automatic backups (newest first):", bg=TARJETA,
                fg=TEXTO, font=(FUENTE, 9, "bold"),
            ).pack(anchor="w")
            for ruta, fecha, tamano in copias:
                fila = tk.Frame(marco, bg=TARJETA)
                fila.pack(fill="x", pady=3)
                tk.Label(
                    fila,
                    text=f"{fecha}   {tamano_texto(tamano)}",
                    bg=TARJETA, fg=TEXTO, font=(FUENTE, 9),
                ).pack(side="left")
                ttk.Button(
                    fila, text="Restore", style="Acento.TButton",
                    command=lambda r=ruta: self._restaurar_elegida(r, ventana),
                ).pack(side="right")
        else:
            tk.Label(
                marco, text="There are no automatic backups yet.",
                bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 9),
            ).pack(anchor="w", pady=(0, 8))
        extra = tk.Frame(marco, bg=TARJETA)
        extra.pack(fill="x", pady=(12, 0))
        tk.Label(
            extra, text="Extra folder for automatic backups:", bg=TARJETA,
            fg=TEXTO, font=(FUENTE, 9, "bold"),
        ).pack(anchor="w")
        self._etiqueta_copia_extra = tk.Label(
            extra, text=self._texto_copia_extra(), bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 9), anchor="w", justify="left", wraplength=430,
        )
        self._etiqueta_copia_extra.pack(anchor="w", pady=(2, 4))
        fila_extra = tk.Frame(extra, bg=TARJETA)
        fila_extra.pack(anchor="w")
        ttk.Button(
            fila_extra, text="Choose folder...",
            command=lambda: self._elegir_carpeta_copia_extra(ventana),
        ).pack(side="left")
        ttk.Button(
            fila_extra, text="No extra folder",
            command=lambda: self._elegir_carpeta_copia_extra(ventana, ""),
        ).pack(side="left", padx=(6, 0))
        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(fill="x", pady=(12, 0))
        ttk.Button(
            botones, text="Choose a .zip file...",
            command=lambda: self._restaurar_archivo(ventana),
        ).pack(side="left")
        ttk.Button(
            botones, text="Import from SnaplyAI...",
            command=lambda: self.importar_snaplyai(ventana),
        ).pack(side="left", padx=(8, 0))
        ttk.Button(
            botones, text="Cancel", command=ventana.destroy
        ).pack(side="right")
        ventana.protocol("WM_DELETE_WINDOW", ventana.destroy)
        barra_titulo_oscuro(ventana)
        try:
            ventana.grab_set()
        except tk.TclError:
            pass
        self.raiz.wait_window(ventana)

    def importar_snaplyai(self, ventana=None):
        """Busca los datos de SnaplyAI y los copia a LightSeeAI."""
        base_actual = Path(DATA_DIR).parent
        candidatas = buscar_datos_snaplyai(base_actual)
        origen = candidatas[0] if candidatas else ""
        if not origen:
            elegida = filedialog.askdirectory(
                title=(
                    "Choose the SnaplyAI folder (with the old datos folder)"
                ),
                parent=ventana or self.raiz,
            )
            if not elegida:
                return
            origen = elegida
        if not messagebox.askyesno(
            "Import from SnaplyAI",
            f"Import the SnaplyAI data from:\n{origen}\n\n"
            "LightSeeAI keeps your current session and settings. It adds "
            "the history, hashtags, texts, backups and other files that "
            "you do not have yet. The SnaplyAI folder is not changed. "
            "Continue?",
            parent=ventana or self.raiz,
        ):
            return
        resultado = importar_datos_snaplyai(origen, base_actual)
        self.escribir(resultado["mensaje"] or "Nothing was imported.")
        if resultado["estado"] == "importado":
            self.estado(
                "SnaplyAI data imported. Close and open the app.", "#2a7"
            )
            messagebox.showinfo(
                "Import from SnaplyAI", resultado["mensaje"],
                parent=ventana or self.raiz,
            )
            if ventana is not None:
                try:
                    ventana.destroy()
                except tk.TclError:
                    pass
        else:
            self.estado("The SnaplyAI data could not be imported.", "#a33")
            messagebox.showerror(
                "Import from SnaplyAI",
                resultado["mensaje"] or "There are no SnaplyAI data to import.",
                parent=ventana or self.raiz,
            )

    def _texto_copia_extra(self):
        """Texto de la carpeta extra de copias automaticas."""
        return self._carpeta_copia_extra or "No extra folder"

    def _elegir_carpeta_copia_extra(self, ventana=None, carpeta=None):
        """Elige la carpeta extra de copias automaticas, o la quita."""
        padre = ventana or self.raiz
        if carpeta is None:
            elegida = filedialog.askdirectory(
                title="Choose a folder for the automatic backups",
                parent=padre,
            )
            if not elegida:
                return
            carpeta = elegida
        if carpeta:
            try:
                destino = Path(carpeta).resolve()
                datos = Path(DATA_DIR).resolve()
                copias = Path(BACKUPS_DIR).resolve()
            except OSError:
                destino = Path(carpeta)
                datos = Path(DATA_DIR)
                copias = Path(BACKUPS_DIR)
            if (destino == datos or datos in destino.parents
                    or destino == copias):
                self.escribir(
                    "The extra backup folder must be outside datos and copias."
                )
                messagebox.showinfo(
                    "Extra backup folder",
                    "Choose a folder outside the datos folder and the "
                    "copias folder.",
                    parent=padre,
                )
                return
        self._carpeta_copia_extra = str(carpeta or "")
        self._guardar_ajustes()
        etiqueta = getattr(self, "_etiqueta_copia_extra", None)
        if etiqueta is not None:
            try:
                etiqueta.configure(text=self._texto_copia_extra())
            except tk.TclError:
                pass
        if self._carpeta_copia_extra:
            self.escribir(
                "Automatic backups will also be copied to "
                f"{self._carpeta_copia_extra}"
            )
        else:
            self.escribir(
                "Automatic backups are no longer copied to an extra folder"
            )

    def _restaurar_archivo(self, ventana=None):
        """Deja elegir cualquier .zip y lo restaura."""
        origen = filedialog.askopenfilename(
            title="Choose a backup", filetypes=[("Zip", "*.zip")],
            parent=self.raiz,
        )
        if not origen:
            return
        self._restaurar_elegida(origen, ventana)

    def _restaurar_elegida(self, origen, ventana=None):
        """Pide confirmacion y restaura el .zip elegido."""
        if not messagebox.askyesno(
            "Restore a backup",
            f"Restore {Path(origen).name}?\n\nLightSeeAI first saves a backup "
            "of the current datos folder in copias. The restore replaces "
            "the saved user, the session, the hashtag list and the history "
            "of posted photos. Continue?",
            parent=self.raiz,
        ):
            return
        if ventana is not None:
            try:
                ventana.destroy()
            except tk.TclError:
                pass
        self._restaurar_desde(origen)

    def _restaurar_desde(self, origen):
        """Copia los datos actuales y restaura el .zip elegido."""
        try:
            previa = hacer_copia_automatica(_ahora())
        except Exception as error:  # noqa: BLE001 - sin copia no se restaura
            self.escribir(
                f"The backup before the restore could not be saved: {error}"
            )
            self.estado("Nothing was restored.", "#a33")
            messagebox.showerror(
                "Restore a backup",
                "LightSeeAI could not save a backup of the current datos "
                "folder, so nothing was restored.\n\n"
                f"{error}",
                parent=self.raiz,
            )
            return False
        self.escribir(f"Backup saved before restoring: {previa}")
        try:
            with zipfile.ZipFile(origen) as copia:
                nombres = [
                    nombre for nombre in copia.namelist()
                    if nombre and not nombre.startswith("/")
                    and ".." not in Path(nombre).parts
                ]
                if not nombres:
                    raise zipfile.BadZipFile("the file has no data")
                roto = copia.testzip()
                if roto is not None:
                    raise zipfile.BadZipFile(f"damaged file: {roto}")
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                copia.extractall(DATA_DIR, members=nombres)
                # Una copia de SnaplyAI puede guardar rutas absolutas viejas.
                base_actual = Path(DATA_DIR).parent
                _reescribir_rutas_json(
                    DATA_DIR, _carpetas_anteriores(base_actual), base_actual
                )
        except (OSError, zipfile.BadZipFile) as error:
            self.escribir(f"The backup could not be opened: {error}")
            self.estado("The backup could not be opened.", "#a33")
            messagebox.showerror(
                "Restore a backup",
                f"The backup could not be opened.\n\n{error}",
                parent=self.raiz,
            )
            return False
        self.escribir(
            "Backup restored. Close the app and open it again to use it."
        )
        self.estado("Backup restored. Close and open the app.", "#2a7")
        return True

    def _revisar_carpeta(self):
        if self.var_vigilar.get() and self.var_carpeta.get():
            carpeta = Path(self.var_carpeta.get())
            if carpeta.is_dir():
                nuevas = []
                patron = "**/" if self.var_subcarpetas.get() else ""
                for sufijo in SUFIJOS:
                    for ruta in carpeta.glob(patron + "*" + sufijo):
                        try:
                            if ruta.stat().st_mtime < self._desde:
                                continue
                        except OSError:
                            continue
                        nuevas.append(str(ruta))
                agregadas = 0
                if nuevas:
                    agregadas = self._agregar_rutas(
                        sorted(nuevas), respetar_ignoradas=True, fijar_carpeta=False
                    )
                if agregadas:
                    self.escribir(f"{agregadas} new photo(s) from the folder.")
                    self.estado(
                        f"{len(self.fotos)} photo(s) ready.", "#333"
                    )
        self._revisar_entrada()
        self._id_carpeta = self.raiz.after(2000, self._revisar_carpeta)

    def quitar_foto(self):
        """Quita de la lista las fotos marcadas, una o varias."""
        seleccion = sorted(self._indices_lista(), reverse=True)
        if not seleccion:
            return
        for indice in seleccion:
            ruta = self.fotos[indice]
            self.ignoradas.add(self._clave_ruta(ruta))
            self.lista.delete(ruta)
            self._miniaturas.pop(ruta, None)
            del self.fotos[indice]
            borrar_convertida(ruta)
        self._fila_vista = None
        self.escribir(f"{len(seleccion)} photo(s) removed from the list.")
        self._mostrar_vista()
        self._refrescar_estado()

    def limpiar_fotos(self):
        for ruta in self.fotos:
            self.ignoradas.add(self._clave_ruta(ruta))
            borrar_convertida(ruta)
        self.fotos.clear()
        self._miniaturas.clear()
        hijos = self.lista.get_children()
        if hijos:
            self.lista.delete(*hijos)
        self._fila_vista = None
        self._mostrar_vista()
        self._refrescar_estado()

    def _mover_foto(self, salto):
        """Mueve la foto elegida una posicion arriba o abajo."""
        seleccion = self._indices_lista()
        if not seleccion:
            return
        indice = seleccion[0]
        nuevo = indice + salto
        if nuevo < 0 or nuevo >= len(self.fotos):
            return
        self.fotos[indice], self.fotos[nuevo] = self.fotos[nuevo], self.fotos[indice]
        ruta = self.fotos[nuevo]
        self.lista.move(ruta, "", nuevo)
        self.lista.selection_set(())
        self.lista.selection_set(ruta)
        self.lista.see(ruta)
        self.lista.focus(ruta)
        self._fila_vista = None
        self._mostrar_vista()
        self._pintar_fallos()

    def subir_foto(self):
        self._mover_foto(-1)

    def bajar_foto(self):
        self._mover_foto(1)

    def _cargar_publicadas(self):
        """Lee las fotos que ya se publicaron y su código."""
        self.publicadas = {}
        for linea in leer_lineas(POSTED_FILE):
            partes = linea.split("\t")
            if len(partes) >= 3 and partes[2].strip():
                self.publicadas[self._clave_ruta(partes[2])] = partes[1].strip()

    def _cargar_huellas(self):
        """Lee las huellas de las fotos que ya se publicaron."""
        self.huellas = {
            linea.strip() for linea in leer_lineas(HUELLAS_FILE) if linea.strip()
        }
        self._cache_huellas = {}

    def _cargar_posts(self):
        """Lee el último post y cuántos van hoy, y lo muestra."""
        hoy = time.strftime("%Y-%m-%d")
        posts = self._posts_guardados()
        con_pk = [post for post in posts if post[2] not in ("", "-")]
        self.ultimo_post = con_pk[-1] if con_pk else None
        self.posts_dia = sum(1 for post in posts if post[0].startswith(hoy))
        self._mostrar_posts()

    def _posts_guardados(self):
        """Devuelve los posts apuntados: fecha, código, pk y fotos."""
        posts = []
        for linea in leer_lineas(POSTS_FILE):
            partes = linea.split("\t")
            if len(partes) >= 3:
                fotos = partes[3].strip() if len(partes) > 3 else ""
                posts.append((partes[0].strip(), partes[1].strip(),
                              partes[2].strip(), fotos))
        return posts

    def _registrar_post(self, codigo, pk, cantidad):
        """Apunta un post publicado y vuelve a contar los del día."""
        fecha = time.strftime("%Y-%m-%d %H:%M:%S")
        codigo = str(codigo or "").strip() or "-"
        pk = str(pk or "").strip() or "-"
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with POSTS_FILE.open("a", encoding="utf-8") as archivo:
                archivo.write(f"{fecha}\t{codigo}\t{pk}\t{int(cantidad)}\n")
        except OSError as error:
            self.escribir(f"Could not write {POSTS_FILE.name}: {error}")
        self._cargar_posts()

    def _huella_de(self, ruta):
        """Huella de una foto, con caché por ruta, tamaño y fecha."""
        try:
            datos = Path(ruta).stat()
        except OSError:
            return ""
        clave = (str(ruta), datos.st_size, int(datos.st_mtime))
        if clave not in self._cache_huellas:
            self._cache_huellas[clave] = huella_archivo(ruta)
        return self._cache_huellas[clave]

    def _guardar_huella(self, ruta):
        """Apunta la huella de una foto publicada en la memoria."""
        huella = self._huella_de(ruta)
        if huella:
            self.huellas.add(huella)

    def _guardar_huellas(self):
        """Escribe el archivo de huellas."""
        escribir_lineas(HUELLAS_FILE, sorted(self.huellas))

    def _pintar_fallos(self):
        """Pone «(failed)», marcas de texto o publicado y color en las filas."""
        marcadas = set(self.lista.selection())
        for ruta in self.fotos:
            if not self.lista.exists(ruta):
                continue
            fallo = self._clave_ruta(ruta) in self.fallidas
            marcas = []
            if self._publicada(ruta):
                marcas.append("✓ posted")
            if (self.textos_fotos.get(ruta) or "").strip():
                marcas.append("✓ text")
            elif ruta in getattr(self, "_textos_fallidos", set()):
                marcas.append("✗ text")
            nombre = Path(ruta).name
            if marcas:
                nombre += "  ·  " + " · ".join(marcas)
            texto = PREFIJO_FALLO + nombre if fallo else nombre
            etiquetas = ("fallo",) if fallo and ruta not in marcadas else ()
            self.lista.item(ruta, text=texto, tags=etiquetas)

    def _marcar_fallidas(self, rutas):
        """Marca en la lista las fotos que fallaron al publicar."""
        self.fallidas.update(self._clave_ruta(ruta) for ruta in rutas)
        self._pintar_fallos()

    def _limpiar_fallidas(self):
        """Quita las marcas de fallo antes de otro intento."""
        self.fallidas.clear()
        self._motivo_lote = ""
        self._pintar_fallos()
        self._actualizar_barra_fallos()

    def _cuenta_fallidas(self):
        """Cuántas fotos de la lista fallaron en el último intento."""
        return sum(
            1 for ruta in self.fotos if self._clave_ruta(ruta) in self.fallidas
        )

    def _texto_fallo(self):
        """Frase del fallo pendiente, para la barra y el aviso de Windows."""
        if self._auto_fallido:
            return (
                f"Auto post failed: {Path(self._auto_fallido).name}. "
                f"{self._motivo_auto}"
            )
        fallidas = self._cuenta_fallidas()
        if fallidas:
            return f"{fallidas} photo(s) failed to post. {self._motivo_lote}"
        return ""

    def _actualizar_barra_fallos(self):
        """Muestra u oculta la barra roja según haya fallos pendientes."""
        if not hasattr(self, "barra_fallos"):
            return
        texto = self._texto_fallo()
        self.etiqueta_fallos.configure(text=texto)
        if texto:
            if not self.barra_fallos.winfo_ismapped():
                self.barra_fallos.pack(
                    fill="x", pady=(0, 10), before=self.cuerpo
                )
        else:
            self.barra_fallos.pack_forget()

    @staticmethod
    def _motivo_fallo(error):
        """Motivo corto de un fallo al publicar."""
        if isinstance(error, (LoginRequired, ChallengeRequired, BadPassword)):
            return (
                "Session expired. Press «Connect» with your user and "
                "password, then retry."
            )
        if isinstance(error, ERRORES_RED + _ERROR_CONEXION_IG):
            return "No internet connection. Check the internet, then retry."
        return str(error)

    def _registrar_fallo(self, dato):
        """Anota un fallo: marca en la ventana y avisa en Windows."""
        rutas = [ruta for ruta in (dato.get("rutas") or []) if ruta]
        motivo = str(dato.get("motivo") or "It did not post.")
        if rutas:
            self._anotar_reporte(False, rutas, motivo=motivo)
        repetido = False
        if dato.get("auto"):
            ruta = rutas[0] if rutas else ""
            repetido = bool(ruta) and self._auto_avisado == ruta
            self._auto_fallido = ruta
            self._auto_fallido_slot = ""
            if self._auto_intento and len(self._auto_intento) >= 3:
                self._auto_fallido_slot = str(self._auto_intento[2])
            self._motivo_auto = motivo
            self._auto_reintento = _ahora() + timedelta(
                minutes=AUTO_ESPERA_FALLO
            )
            if ruta:
                self._auto_avisado = ruta
            self._actualizar_etiqueta_auto()
        else:
            self._marcar_fallidas(rutas)
            self._motivo_lote = motivo
        self._actualizar_barra_fallos()
        texto = self._texto_fallo()
        if not texto:
            return
        self.escribir(f"FAILED: {texto}")
        self.estado("A post failed. Press «Retry failed» above.", "#a33")
        if repetido:
            # Ya se aviso de este auto post: el reintento va sin ruido.
            return
        self._avisar_fallo(texto)

    def _avisar_fallo(self, texto):
        """Sonido y notificación de Windows de un fallo al publicar."""
        self._sonar()

        def avisar():
            if self._notificar_windows("LightSeeAI: post failed", texto):
                return
            icono = self._icono_tray
            if icono is not None:
                try:
                    icono.notify(texto, "LightSeeAI: post failed")
                except Exception:  # noqa: BLE001 - el aviso es opcional
                    pass

        threading.Thread(target=avisar, daemon=True).start()

    def reintentar_fallidos(self):
        """Reintenta lo que falló: el auto post o las fotos marcadas."""
        if self.ocupado:
            return
        if self._auto_fallido:
            if self.cliente is None:
                messagebox.showinfo(
                    "No account", "Press «Connect» first.", parent=self.raiz
                )
                return
            if not Path(self._auto_fallido).is_file():
                self.descartar_fallos()
                messagebox.showinfo(
                    "Photo missing",
                    "The photo of the auto post is no longer in the folder.",
                    parent=self.raiz,
                )
                return
            ahora = _ahora()
            clave = self._auto_fallido_slot
            if not clave.startswith(ahora.strftime("%Y-%m-%d")):
                activo = self._slot_activo_auto(ahora)
                if activo is not None:
                    clave = self._clave_slot(activo)
                else:
                    clave = self._clave_slot(
                        self._momentos_auto(ahora.date())[0]
                    )
            fecha = clave.split(" ", 1)[0]
            self._auto_intento = (fecha, self._auto_fallido, clave)
            self._auto_publicar(self._auto_fallido)
            return
        self.publicar(solo_fallidas=True)

    def descartar_fallos(self):
        """Quita la marca roja de fallos de la ventana."""
        self._auto_fallido = ""
        self._motivo_auto = ""
        self._auto_fallido_slot = ""
        self._auto_avisado = ""
        self._auto_intento = None
        self._auto_reintento = None
        self._limpiar_fallidas()
        self._actualizar_etiqueta_auto()

    def _marcar_publicadas(self, rutas, codigo):
        """Saca las fotos publicadas de la lista y anota su código."""
        fecha = time.strftime("%Y-%m-%d %H:%M:%S")
        codigo = str(codigo or "").strip() or "-"
        if rutas:
            self._anotar_reporte(True, list(rutas), codigo)
        lineas = []
        dia_auto = False
        for ruta in rutas:
            self.publicadas[self._clave_ruta(ruta)] = codigo
            self.fallidas.discard(self._clave_ruta(ruta))
            if self._auto_intento and ruta == self._auto_intento[1]:
                # El turno del auto post salio: queda hecho.
                intento = self._auto_intento
                fecha_auto = intento[0]
                clave_auto = intento[2] if len(intento) > 2 else ""
                self._auto_hecho = fecha_auto
                if clave_auto:
                    try:
                        momento = datetime.strptime(
                            clave_auto, "%Y-%m-%d %H:%M"
                        )
                    except ValueError:
                        momento = None
                    if momento is not None:
                        for turno in self._momentos_auto(momento.date()):
                            if (turno < momento
                                    and self._clave_slot(turno)
                                    not in self._auto_hechos):
                                self._auto_saltados.add(
                                    self._clave_slot(turno)
                                )
                        self._auto_hechos.add(clave_auto)
                        self._auto_purgar()
                self._auto_intento = None
                self._auto_reintento = None
                self._auto_fallido_slot = ""
                dia_auto = True
            if ruta == self._auto_fallido or dia_auto:
                self._auto_fallido = ""
                self._motivo_auto = ""
                self._auto_avisado = ""
                self._auto_fallido_slot = ""
            if ruta in self.fotos:
                self.fotos.remove(ruta)
                if self.lista.exists(ruta):
                    self.lista.delete(ruta)
                self._miniaturas.pop(ruta, None)
            lineas.append(f"{fecha}\t{codigo}\t{ruta}\n")
            self._guardar_huella(ruta)
            borrar_convertida(ruta)
        self._fila_vista = None
        self._actualizar_barra_fallos()
        if dia_auto:
            self._guardar_ajustes()
            self._actualizar_etiqueta_auto()
        if not lineas:
            return
        self._guardar_huellas()
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with POSTED_FILE.open("a", encoding="utf-8") as archivo:
                archivo.writelines(lineas)
        except OSError as error:
            self.escribir(f"Could not write {POSTED_FILE.name}: {error}")
            return
        self._mostrar_vista()
        self._pintar_calendario()
        self.estado(f"{len(self.fotos)} photo(s) ready.", "#333")
        if len(lineas) == 1:
            self.escribir(
                f"Posted and logged: {Path(rutas[0]).name} (code {codigo})."
            )
        else:
            self.escribir(
                f"{len(lineas)} posted photos logged (code {codigo})."
            )

    def _recordar_fila(self, evento):
        """Guarda la fila del clic, para ver su foto en el preview."""
        iid = self.lista.identify_row(evento.y)
        try:
            self._fila_vista = self.fotos.index(iid) if iid else None
        except ValueError:
            self._fila_vista = None
        self.raiz.after_idle(self._mostrar_vista)

    def _indice_vista(self):
        """La fila de la foto del preview, o None."""
        seleccion = self._indices_lista()
        indice = self._fila_vista if self._fila_vista in seleccion else None
        if indice is None and seleccion:
            indice = seleccion[0]
        if indice is None and self.fotos:
            indice = 0
        if indice is None or indice >= len(self.fotos):
            return None
        return indice

    def _transformacion(self, ruta):
        """Toda la edición que tiene esta foto (giro, filtro, encuadre, etc.)."""
        return normalizar_edicion(self.transformaciones.get(ruta))

    def gira_la_foto(self):
        """El botón actúa sobre la foto del preview."""
        indice = self._indice_vista()
        if indice is None:
            messagebox.showinfo("No photo", "Choose a photo in the list first.")
            return None
        return self.fotos[indice]

    def girar_foto(self, grados):
        """Gira la foto del preview a la izquierda o a la derecha."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["giro"] = (estado["giro"] + int(grados)) % 360
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"{Path(ruta).name}: rotated to {estado['giro']}°.")

    def voltear_foto(self):
        """Pone la foto del preview al revés, como un espejo."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["voltear"] = not estado["voltear"]
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(
            f"{Path(ruta).name}: "
            + ("flipped, like a mirror." if estado["voltear"] else "not flipped.")
        )

    def enderezar_foto(self):
        """Quita el giro, el espejo y el filtro de la foto del preview."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        self.transformaciones[ruta] = normalizar_edicion({})
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"{Path(ruta).name}: back to the original.")

    def _cambiar_filtro(self, _evento=None):
        """Pone el filtro creativo elegido a la foto del preview."""
        ruta = self.gira_la_foto()
        if ruta is None:
            self.var_filtro.set("None")
            return
        filtro = self.var_filtro.get()
        if filtro not in FILTROS:
            filtro = "None"
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["filtro"] = filtro
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        if filtro == "None":
            self.escribir(f"{Path(ruta).name}: no filter.")
        else:
            self.escribir(f"{Path(ruta).name}: filter {filtro}.")

    def _apretar_antes(self, _evento=None):
        """Mientras se mantiene apretado Before / After, muestra la original."""
        self._mirando_antes = True
        self._mostrar_vista()

    def _soltar_antes(self, _evento=None):
        """Al soltar Before / After, vuelve la foto con su filtro."""
        if self._mirando_antes:
            self._mirando_antes = False
            self._mostrar_vista()

    def _parametros_borde(self):
        """Color, grosor, estilo y fondo del marco (valen para todas las fotos)."""
        fondo = self.var_fondo.get()
        if fondo not in FONDOS_FOTO:
            fondo = FONDOS_FOTO[0]
        tipo = marco_efectivo(
            self.var_marco_tipo.get(), self.var_polaroid.get()
        )
        return {
            "borde_color": self._color_borde(),
            "borde_grosor": self._grosor_marco(),
            "polaroid": tipo == "Polaroid",
            "marco_tipo": tipo,
            "fondo": fondo,
        }

    def _parametros_foto(self, ruta):
        """Todo lo que necesitan ajustar_imagen y preparar_foto para la foto."""
        datos = self._transformacion(ruta)
        datos.update(self._parametros_borde())
        return datos

    def _ruta_en_vista(self):
        """La ruta de la foto del preview, o None si no hay ninguna."""
        indice = self._indice_vista()
        return self.fotos[indice] if indice is not None else None

    def _look_actual(self):
        """Todo lo que Deshacer devuelve: cada foto, el marco y la firma."""
        return {
            "fotos": list(self.fotos),
            "transformaciones": copy.deepcopy(self.transformaciones),
            "marco": self._marco_actual(),
        }

    def _reiniciar_historial(self):
        """Empieza el historial con el estado actual, sin pasos que deshacer."""
        self.historial_pila = [self._look_actual()]
        self.historial_pos = 0
        self._look_antes = None
        self._historial_fusion = None
        self._actualizar_botones_historial()

    def _anotar_look(self, fusionar=None):
        """Guarda el estado actual como un paso nuevo, si cambió."""
        if (self._restaurando_historial or self._sin_historial
                or self.historial_pos < 0 or not self.historial_pila):
            return False
        actual = self._look_actual()
        pila = self.historial_pila
        pos = self.historial_pos
        if pila[pos] == actual:
            return False
        if (fusionar is not None and self._historial_fusion == fusionar
                and pos == len(pila) - 1):
            pila[pos] = actual
        else:
            pila = pila[:pos + 1] + [actual]
            if len(pila) > HISTORIAL_MAX:
                pila = pila[-HISTORIAL_MAX:]
            self.historial_pila = pila
            self.historial_pos = len(pila) - 1
            self._historial_fusion = fusionar
        self._actualizar_botones_historial()
        return True

    def _antes_de_editar(self, ruta=None):
        """Guarda el estado de antes del cambio, para Undo."""
        if self._restaurando_historial or self._sin_historial:
            return
        if self._look_antes is None:
            self._look_antes = self._look_actual()
        self._actualizar_botones_historial()

    def _cerrar_historial(self, ruta=None):
        """Anota el estado final del cambio en el historial."""
        if self._restaurando_historial or self._sin_historial:
            return
        antes = self._look_antes
        self._look_antes = None
        if antes is None:
            self._anotar_look()
            return
        actual = self._look_actual()
        if antes == actual:
            self._actualizar_botones_historial()
            return
        if self.historial_pos < 0 or not self.historial_pila:
            self.historial_pila = [antes, actual]
            self.historial_pos = 1
            self._historial_fusion = None
            self._actualizar_botones_historial()
            return
        pila = self.historial_pila[:self.historial_pos + 1]
        if pila[-1] != antes:
            pila.append(antes)
        pila.append(actual)
        if len(pila) > HISTORIAL_MAX:
            pila = pila[-HISTORIAL_MAX:]
        self.historial_pila = pila
        self.historial_pos = len(pila) - 1
        self._historial_fusion = None
        self._actualizar_botones_historial()

    def _actualizar_botones_historial(self):
        """Prende o apaga Undo y Redo según el historial."""
        if not hasattr(self, "boton_deshacer"):
            return
        deshacer = self.historial_pos > 0
        rehacer = 0 <= self.historial_pos < len(self.historial_pila) - 1
        estado_deshacer = "normal" if deshacer else "disabled"
        estado_rehacer = "normal" if rehacer else "disabled"
        self.boton_deshacer.configure(state=estado_deshacer)
        self.boton_rehacer.configure(state=estado_rehacer)
        botones = getattr(self, "_botones_grande", None)
        if botones:
            try:
                botones["deshacer"].configure(state=estado_deshacer)
                botones["rehacer"].configure(state=estado_rehacer)
            except tk.TclError:
                pass

    def _restaurar_look(self, estado):
        """Devuelve las fotos, el marco y la firma a un estado del historial."""
        self._restaurando_historial = True
        try:
            previas = set(estado.get("fotos") or [])
            nuevas = {
                ruta: copy.deepcopy(datos)
                for ruta, datos in self.transformaciones.items()
                if ruta not in previas
            }
            self.transformaciones = copy.deepcopy(estado["transformaciones"])
            self.transformaciones.update(nuevas)
            self._poner_marco(estado["marco"])
        finally:
            self._restaurando_historial = False
        self._look_antes = None
        self._historial_fusion = None

    def deshacer_foto(self):
        """Vuelve al estado anterior: fotos, borde, marco, firma y estilos."""
        if self._restaurando_historial or self.historial_pos <= 0:
            return
        self.historial_pos -= 1
        self._restaurar_look(self.historial_pila[self.historial_pos])
        self._guardar_ajustes()
        self._guardar_borrador()
        self._mostrar_vista()
        self._actualizar_botones_historial()
        self.escribir("Undo: back one step.")

    def rehacer_foto(self):
        """Adelanta al estado siguiente del historial."""
        if (self._restaurando_historial
                or self.historial_pos >= len(self.historial_pila) - 1):
            return
        self.historial_pos += 1
        self._restaurar_look(self.historial_pila[self.historial_pos])
        self._guardar_ajustes()
        self._guardar_borrador()
        self._mostrar_vista()
        self._actualizar_botones_historial()
        self.escribir("Redo: forward one step.")

    def _sincronizar_controles(self, ruta):
        """Pone los controles de edición con los valores de la foto."""
        datos = self._transformacion(ruta) if ruta else normalizar_edicion({})
        self._actualizando_controles = True
        try:
            self.var_filtro.set(datos["filtro"])
            self.var_zoom.set(datos["zoom"])
            self.etiqueta_zoom.configure(text=f"{datos['zoom']:.2f}×")
            for clave, variable in self.var_ajustes.items():
                variable.set(datos["ajustes"][clave])
            for clave, variable in self.var_efectos.items():
                variable.set(datos["efectos"][clave])
            for clave, variable in self.var_colores_efecto.items():
                variable.set(datos[clave])
            self.var_enderezar.set(datos["enderezar"])
            self.var_perspectiva.set(datos["perspectiva"])
            self.var_relacion.set(datos["relacion"])
            self.var_bokeh.set(datos["bokeh"])
            self.var_suavizar_piel.set(datos["suavizar_piel"])
            self.var_preset.set(datos["preset"] or "None")
            self.var_intensidad_preset.set(datos["intensidad_preset"])
            self._actualizar_favorito_preset()
            clave_mezcla = self._clave_mezcla()
            for campo, _texto in MEZCLA_CAMPOS:
                self.var_mezcla[campo].set(
                    datos["mezclador"][clave_mezcla][campo]
                )
            for zona, _texto, fuerza in ZONAS_GRADACION:
                self.var_gradacion[zona].set(datos["gradacion"][zona])
                self.var_gradacion[fuerza].set(datos["gradacion"][fuerza])
            self.var_punto_color["color"].set(datos["punto_color"]["color"])
            for campo in ("tono", "saturacion", "luminancia", "rango"):
                self.var_punto_color[campo].set(datos["punto_color"][campo])
            for campo in BN_DEFECTO:
                self.var_bn[campo].set(datos["bn_mezcla"][campo])
            # Las etiquetas se escriben en todos los paneles abiertos.
            for panel in self._paneles_vivos():
                panel["etiqueta_intensidad"].configure(
                    text=f"{datos['intensidad_preset']}%"
                )
                for clave, etiqueta in panel["etiquetas_ajustes"].items():
                    valor = datos["ajustes"][clave]
                    etiqueta.configure(text=f"{valor:+d}" if valor else "0")
                for clave, etiqueta in panel["etiquetas_efectos"].items():
                    etiqueta.configure(text=str(datos["efectos"][clave]))
                for clave, boton in panel["botones_colores"].items():
                    color = datos[clave]
                    boton.configure(bg=color, activebackground=color)
                for campo, etiqueta in panel["etiquetas_mezclador"].items():
                    valor = datos["mezclador"][clave_mezcla][campo]
                    etiqueta.configure(text=f"{valor:+d}" if valor else "0")
                for clave, etiqueta in panel["etiquetas_gradacion"].items():
                    etiqueta.configure(text=str(datos["gradacion"][clave]))
                for zona, boton in panel["botones_gradacion"].items():
                    color = datos["gradacion"][zona]
                    boton.configure(bg=color, activebackground=color)
                for campo, etiqueta in panel["etiquetas_bn"].items():
                    valor = datos["bn_mezcla"][campo]
                    etiqueta.configure(text=f"{valor:+d}" if valor else "0")
                for campo, etiqueta in panel["etiquetas_punto"].items():
                    valor = datos["punto_color"][campo]
                    if campo == "rango":
                        etiqueta.configure(text=str(valor))
                    else:
                        etiqueta.configure(
                            text=f"{valor:+d}" if valor else "0"
                        )
                color_punto = datos["punto_color"]["color"]
                fondo_punto = color_punto or "#808080"
                panel["boton_color_punto"].configure(
                    text=color_punto.upper() if color_punto else "None",
                    bg=fondo_punto, activebackground=fondo_punto,
                )
                etiquetas = panel["etiquetas"]
                etiquetas["enderezar"].configure(
                    text=(
                        f"{datos['enderezar']:+d}°"
                        if datos["enderezar"] else "0°"
                    )
                )
                etiquetas["perspectiva"].configure(
                    text=(
                        f"{datos['perspectiva']:+d}"
                        if datos["perspectiva"] else "0"
                    )
                )
                etiquetas["bokeh"].configure(text=str(datos["bokeh"]))
                etiquetas["piel"].configure(text=str(datos["suavizar_piel"]))
        finally:
            self._actualizando_controles = False
        self._refrescar_presets()

    def _programar_vista(self, retraso=50):
        """Pide una vista previa nueva, juntando varios cambios seguidos."""
        if getattr(self, "_id_vista", None):
            return
        self._id_vista = self.raiz.after(retraso, self._vista_diferida)

    def _vista_diferida(self):
        self._id_vista = None
        try:
            if self.raiz.winfo_exists():
                self._mostrar_vista()
        except tk.TclError:
            pass

    def _zoom_caja(self):
        """Valor del zoom de la vista previa, entre 1 y 3."""
        try:
            valor = float(self.var_zoom.get())
        except (tk.TclError, ValueError):
            valor = 1.0
        return round(min(max(valor, 1.0), 3.0), 2)

    def _cambiar_zoom(self, _valor=None):
        """Aplica el zoom de la foto del preview."""
        if self._actualizando_controles:
            return
        zoom = self._zoom_caja()
        self.etiqueta_zoom.configure(text=f"{zoom:.2f}×")
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        estado = self._transformacion(ruta)
        estado["zoom"] = zoom
        self.transformaciones[ruta] = normalizar_edicion(estado)
        if not self._deslizando:
            self._guardar_borrador()
        self._programar_vista()

    def _empezar_deslizador(self, evento=None):
        """Antes de mover un deslizador: guarda el estado para Undo."""
        ruta = self._ruta_en_vista()
        if ruta is not None:
            self._deslizando = True
            self._desliz_widget = getattr(evento, "widget", None)
            self._antes_de_editar(ruta)

    def _terminar_deslizador(self, evento=None):
        """Al soltar un deslizador: anota el cambio y guarda."""
        self._deslizando = False
        ruta = self._ruta_en_vista()
        if ruta is None:
            self._look_antes = None
            return
        antes = self.historial_pos
        self._cerrar_historial(ruta)
        widget = getattr(evento, "widget", None)
        if widget is not None and self.historial_pos == antes + 1:
            # Anota qué deslizador dejó este paso: si justo después llega
            # un doble clic, el paso del primer clic se puede quitar.
            self._cierre_desliz = (ruta, widget, self.historial_pos)
        else:
            self._cierre_desliz = None
        self._guardar_borrador()
        self._mostrar_vista()

    def _cerrar_historial_actual(self, _evento=None):
        self._deslizando = False
        ruta = self._ruta_en_vista()
        if ruta is not None:
            self._cerrar_historial(ruta)

    def _cambiar_en_lista(self, grupo, clave, minimo, maximo, _valor=None):
        """Aplica un ajuste o un efecto de la foto del preview."""
        if self._actualizando_controles:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        variables = self.var_ajustes if grupo == "ajustes" else self.var_efectos
        valor = _numero_ajuste(variables[clave].get(), minimo, maximo)
        estado = self._transformacion(ruta)
        estado[grupo][clave] = valor
        self.transformaciones[ruta] = estado
        for panel in self._paneles_vivos():
            etiquetas = (panel["etiquetas_ajustes"] if grupo == "ajustes"
                         else panel["etiquetas_efectos"])
            if minimo < 0:
                etiquetas[clave].configure(
                    text=f"{valor:+d}" if valor else "0"
                )
            else:
                etiquetas[clave].configure(text=str(valor))
        # Mientras se arrastra el deslizador, el borrador se guarda al soltar.
        if not self._deslizando:
            self._guardar_borrador()
        self._programar_vista()

    def _cambiar_numero(self, clave, variable, etiqueta, minimo, maximo,
                        sufijo="", _valor=None):
        """Aplica un control simple (enderezar, perspectiva) a la foto."""
        if self._actualizando_controles:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        valor = _numero_ajuste(variable.get(), minimo, maximo)
        texto = f"{valor:+d}{sufijo}" if valor else f"0{sufijo}"
        for panel in self._paneles_vivos():
            otra = panel["etiquetas"].get(clave)
            if otra is not None:
                otra.configure(text=texto)
        estado = self._transformacion(ruta)
        estado[clave] = valor
        self.transformaciones[ruta] = estado
        if not self._deslizando:
            self._guardar_borrador()
        self._programar_vista()

    def _lista_presets(self):
        """Nombres de presets que se ven en la lista, segun el grupo elegido."""
        grupo = self.var_grupo_presets.get()
        nombres = []
        for nombre, datos in PRESETS.items():
            if grupo == "Favourites":
                if nombre not in self.preset_favoritos:
                    continue
            elif grupo in PRESETS_GRUPOS:
                if datos.get("grupo") != grupo:
                    continue
            nombres.append(nombre)
        return ["None"] + nombres

    def _valores_presets(self):
        """Valores del combo: los del grupo y, si falta, el preset de la foto."""
        valores = self._lista_presets()
        actual = preset_valido(self.var_preset.get())
        if actual and actual not in valores:
            valores.insert(1, actual)
        return valores

    def _refrescar_presets(self):
        """Actualiza la lista de presets en todos los paneles abiertos."""
        valores = self._valores_presets()
        for panel in self._paneles_vivos():
            combo = panel.get("combo_preset")
            if combo is not None:
                try:
                    combo.configure(values=valores)
                except tk.TclError:
                    pass
        self._actualizar_favorito_preset()

    def _actualizar_favorito_preset(self):
        """Marca la casilla Favourite si el preset elegido es favorito."""
        nombre = preset_valido(self.var_preset.get())
        self.var_favorito_preset.set(nombre in self.preset_favoritos)

    def _cambiar_grupo_presets(self, _evento=None):
        """Filtra la lista de presets por grupo o por favoritos."""
        self._refrescar_presets()

    def _cambiar_preset(self, _evento=None):
        """Pone el look (preset) elegido a la foto de la vista previa."""
        if self._actualizando_controles:
            return
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        nombre = preset_valido(self.var_preset.get())
        estado = self._transformacion(ruta)
        if estado["preset"] == nombre:
            self._actualizar_favorito_preset()
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["preset"] = nombre
        if nombre and estado["intensidad_preset"] <= 0:
            estado["intensidad_preset"] = 100
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        if not nombre:
            self.escribir(f"{Path(ruta).name}: no preset.")
        else:
            self.escribir(
                f"{Path(ruta).name}: preset \u00ab{nombre}\u00bb at "
                f"{estado['intensidad_preset']}%."
            )

    def _cambiar_intensidad_preset(self, _valor=None):
        """Aplica la intensidad del preset (0 a 200 %) a la foto."""
        if self._actualizando_controles:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        valor = _numero_ajuste(self.var_intensidad_preset.get(), 0, 200, 100)
        for panel in self._paneles_vivos():
            panel["etiqueta_intensidad"].configure(text=f"{valor}%")
        estado = self._transformacion(ruta)
        if estado["intensidad_preset"] == valor:
            return
        if not self._deslizando:
            self._antes_de_editar(ruta)
        estado["intensidad_preset"] = valor
        self.transformaciones[ruta] = estado
        if not self._deslizando:
            self._cerrar_historial(ruta)
            self._guardar_borrador()
        self._programar_vista()

    def _cambiar_favorito_preset(self):
        """Marca o desmarca como favorito el preset elegido."""
        nombre = preset_valido(self.var_preset.get())
        if not nombre:
            self._actualizar_favorito_preset()
            self.escribir("Choose a preset first to mark it as a favourite.")
            return
        if self.var_favorito_preset.get():
            if nombre not in self.preset_favoritos:
                self.preset_favoritos.append(nombre)
        else:
            self.preset_favoritos = [
                otro for otro in self.preset_favoritos if otro != nombre
            ]
        self._guardar_ajustes()
        if self.var_grupo_presets.get() == "Favourites":
            self._refrescar_presets()
        self.escribir(
            f"Preset \u00ab{nombre}\u00bb "
            + ("added to favourites."
               if self.var_favorito_preset.get()
               else "removed from favourites.")
        )

    def _clave_mezcla(self):
        """Clave de la banda de color elegida en el mezclador."""
        texto = self.var_mezcla_color.get()
        for clave, etiqueta, _centro in COLORES_MEZCLA:
            if etiqueta == texto:
                return clave
        return COLORES_MEZCLA[0][0]

    def _cambiar_mezcla_color(self, _evento=None):
        """Carga en los deslizadores la banda de color elegida."""
        if self._actualizando_controles:
            return
        ruta = self._ruta_en_vista()
        datos = self._transformacion(ruta) if ruta else normalizar_edicion({})
        clave = self._clave_mezcla()
        self._actualizando_controles = True
        try:
            for campo, _texto in MEZCLA_CAMPOS:
                self.var_mezcla[campo].set(datos["mezclador"][clave][campo])
        finally:
            self._actualizando_controles = False
        for panel in self._paneles_vivos():
            for campo, etiqueta in panel["etiquetas_mezclador"].items():
                valor = datos["mezclador"][clave][campo]
                etiqueta.configure(text=f"{valor:+d}" if valor else "0")

    def _cambiar_nuevo(self, grupo, clave, variable, minimo, maximo,
                       etiquetas, defecto=0, subclave=None):
        """Aplica un deslizador nuevo: mezclador, gradacion, B&W o Point."""
        if self._actualizando_controles:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        valor = _numero_ajuste(variable.get(), minimo, maximo, defecto)
        estado = self._transformacion(ruta)
        destino = estado[grupo]
        if subclave is not None:
            destino = destino[subclave]
        if destino[clave] == valor:
            return
        destino[clave] = valor
        self.transformaciones[ruta] = estado
        texto = f"{valor:+d}" if minimo < 0 and valor else str(valor)
        for panel in self._paneles_vivos():
            etiqueta = panel[etiquetas].get(clave)
            if etiqueta is not None:
                etiqueta.configure(text=texto)
        if not self._deslizando:
            self._guardar_borrador()
        self._programar_vista()

    def _cambiar_mezclador(self, campo, _valor=None):
        """Aplica tono, saturacion o luz de la banda de color elegida."""
        self._cambiar_nuevo(
            "mezclador", campo, self.var_mezcla[campo], -100, 100,
            "etiquetas_mezclador", subclave=self._clave_mezcla(),
        )

    def _elegir_color_gradacion(self, zona):
        """Pide al selector el color de una zona de la graduacion."""
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        estado = self._transformacion(ruta)
        actual = estado["gradacion"][zona]
        elegido = colorchooser.askcolor(
            color=actual, title=TITULOS_GRADACION[zona], parent=self.raiz
        )
        if not elegido or not elegido[1]:
            return
        color = _color_hex(elegido[1], actual)
        if color == actual:
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["gradacion"][zona] = color
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(
            f"{Path(ruta).name}: {TITULOS_GRADACION[zona].lower()} {color}."
        )

    def _cambiar_gradacion(self, clave_fuerza, _valor=None):
        """Aplica la fuerza de una zona de la graduacion de color."""
        self._cambiar_nuevo(
            "gradacion", clave_fuerza, self.var_gradacion[clave_fuerza],
            0, 100, "etiquetas_gradacion",
        )

    def _elegir_color_punto(self):
        """Pide al selector el color que retoca Point colour."""
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        estado = self._transformacion(ruta)
        actual = estado["punto_color"]["color"]
        elegido = colorchooser.askcolor(
            color=actual or "#808080", title="Point colour: colour",
            parent=self.raiz,
        )
        if not elegido or not elegido[1]:
            return
        color = _color_hex(elegido[1], actual)
        if color == actual:
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["punto_color"]["color"] = color
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"{Path(ruta).name}: point colour {color}.")

    def _cambiar_punto(self, campo, _valor=None):
        """Aplica tono, saturacion, luz o rango de Point colour."""
        rango = campo == "rango"
        self._cambiar_nuevo(
            "punto_color", campo, self.var_punto_color[campo],
            0 if rango else -100, 100, "etiquetas_punto",
            defecto=40 if rango else 0,
        )

    def _cambiar_bn(self, campo, _valor=None):
        """Aplica el mezclador de blanco y negro (canal rojo o azul)."""
        self._cambiar_nuevo(
            "bn_mezcla", campo, self.var_bn[campo], -100, 100,
            "etiquetas_bn",
        )

    def _activar_cuentagotas(self, modo="wb"):
        """Arma el cuentagotas: el proximo clic en la foto elige el color."""
        if self._cuentagotas == modo:
            self._cuentagotas = ""
            self._cursor_cuentagotas()
            self.escribir("Eyedropper off.")
            return
        if self._ruta_en_vista() is None:
            messagebox.showinfo(
                "No photo", "Choose a photo in the list first.",
                parent=self.raiz,
            )
            return
        self._cuentagotas = modo
        self._cursor_cuentagotas()
        if modo == "wb":
            self.escribir(
                "Eyedropper: click a grey or neutral area of the photo "
                "to set the white balance."
            )
        else:
            self.escribir(
                "Eyedropper: click the colour of the photo that "
                "Point colour will change."
            )

    def _cursor_cuentagotas(self):
        """Pone el cursor de puntero en las vistas mientras hay cuentagotas."""
        if self._cuentagotas:
            cursor = "crosshair"
        else:
            cursor = ""
        for lienzo in (getattr(self, "lienzo_vista", None),
                       getattr(self, "lienzo_vista_grande", None)):
            if lienzo is None:
                continue
            try:
                lienzo.configure(cursor=cursor)
            except tk.TclError:
                pass

    def _apretar_vista(self, evento=None):
        """Clic en la vista chica: elige color o arrastra la foto con zoom."""
        if self._cuentagotas:
            self._tomar_color(evento)
            return "break"
        return self._empezar_arrastre(evento)

    def _apretar_vista_grande(self, evento=None):
        """Clic en la vista grande: elige color o arrastra al 100 %."""
        if self._cuentagotas:
            self._tomar_color(evento)
            return "break"
        return self._empezar_arrastre_grande(evento)

    def _pixel_de_vista(self, evento):
        """Posicion (0 a 1) de la foto bajo un clic, chica o grande."""
        widget = getattr(evento, "widget", None)
        if widget is getattr(self, "lienzo_vista_grande", None):
            dibujo = getattr(self, "_grande_dibujo", None)
            if not dibujo:
                return None
            x, y, ancho, alto = dibujo
            if ancho < 1 or alto < 1:
                return None
            u = (evento.x - x) / float(ancho)
            v = (evento.y - y) / float(alto)
            if 0 <= u < 1 and 0 <= v < 1:
                return u, v
            return None
        if not self._vista_tam:
            return None
        ancho_img, alto_img = self._vista_tam
        if ancho_img < 1 or alto_img < 1:
            return None
        ancho_caja = self.lienzo_vista.winfo_width()
        alto_caja = self.lienzo_vista.winfo_height()
        if ancho_caja <= 1:
            ancho_caja = self._px(VISTA_ANCHO) - 2
        if alto_caja <= 1:
            alto_caja = (self._alto_vista_actual or self._px(VISTA_ALTO)) - 2
        izq = (ancho_caja - ancho_img) / 2.0
        arriba = (alto_caja - alto_img) / 2.0
        u = (evento.x - izq) / float(ancho_img)
        v = (evento.y - arriba) / float(alto_img)
        if 0 <= u < 1 and 0 <= v < 1:
            return u, v
        return None

    def _tomar_color(self, evento=None):
        """Lee el color del punto de la foto donde se hizo clic."""
        modo = self._cuentagotas
        if not modo or evento is None:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            self._cuentagotas = ""
            self._cursor_cuentagotas()
            return
        punto = self._pixel_de_vista(evento)
        if punto is None:
            return
        try:
            # La muestra sale de la foto con el mismo marco y encuadre que
            # la vista, pero sin color ni efectos: el clic cae en su sitio.
            parametros = self._parametros_foto(ruta)
            base = ajustar_imagen(
                self._foto_para_vista(ruta), self.var_borde.get(),
                **parametros_sin_color(parametros),
            )
        except (OSError, UnidentifiedImageError):
            self._cuentagotas = ""
            self._cursor_cuentagotas()
            return
        x = min(base.width - 1, max(0, int(punto[0] * base.width)))
        y = min(base.height - 1, max(0, int(punto[1] * base.height)))
        zona = base.crop(
            (max(0, x - 2), max(0, y - 2),
             min(base.width, x + 3), min(base.height, y + 3))
        )
        r, g, b = zona.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
        self._cuentagotas = ""
        self._cursor_cuentagotas()
        if modo == "wb":
            temperatura, tinte = _balance_desde_color(r, g, b)
            estado = self._transformacion(ruta)
            if (estado["ajustes"]["temperatura"] == temperatura
                    and estado["ajustes"]["tinte"] == tinte):
                self._mostrar_vista()
                self.escribir(
                    f"{Path(ruta).name}: white balance already set to that grey."
                )
                return
            self._antes_de_editar(ruta)
            estado = self._transformacion(ruta)
            estado["ajustes"]["temperatura"] = temperatura
            estado["ajustes"]["tinte"] = tinte
            self.transformaciones[ruta] = estado
            self._cerrar_historial(ruta)
            self._guardar_borrador()
            self._mostrar_vista()
            self.escribir(
                f"{Path(ruta).name}: white balance from the photo, "
                f"temperature {temperatura:+d}, tint {tinte:+d}."
            )
        else:
            color = "#%02x%02x%02x" % (r, g, b)
            self._antes_de_editar(ruta)
            estado = self._transformacion(ruta)
            estado["punto_color"]["color"] = color
            self.transformaciones[ruta] = estado
            self._cerrar_historial(ruta)
            self._guardar_borrador()
            self._mostrar_vista()
            self.escribir(
                f"{Path(ruta).name}: point colour {color}. "
                "Move its sliders to change it."
            )

    def copiar_ajustes(self):
        """Copia la edicion de la foto (luz, color, efectos) para otra foto."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._portapapeles_edicion = copy.deepcopy(
            self._edicion_para_estilo(ruta)
        )
        self.escribir(
            f"{Path(ruta).name}: adjustments copied. "
            "Choose another photo and press \u00abPaste adjustments\u00bb."
        )

    def pegar_ajustes(self):
        """Pega en la foto de la vista previa los ajustes copiados."""
        if not isinstance(self._portapapeles_edicion, dict):
            messagebox.showinfo(
                "Paste adjustments",
                "Press \u00abCopy adjustments\u00bb first.",
                parent=self.raiz,
            )
            return
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        self._poner_edicion(ruta, self._portapapeles_edicion)
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"{Path(ruta).name}: adjustments pasted.")

    def _elegir_color_efecto(self, clave):
        """Pide al selector el color de un efecto (ver TITULOS_COLOR_EFECTO)."""
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        estado = self._transformacion(ruta)
        actual = estado[clave]
        elegido = colorchooser.askcolor(
            color=actual, title=TITULOS_COLOR_EFECTO[clave]
        )
        if not elegido or not elegido[1]:
            return
        color = _color_hex(elegido[1], actual)
        if color == actual:
            return
        self._antes_de_editar(ruta)
        estado[clave] = color
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(
            f"{Path(ruta).name}: {TITULOS_COLOR_EFECTO[clave].lower()} "
            f"{color}."
        )

    def _cambiar_relacion(self, _evento=None):
        """Cambia la forma de la foto que se publica (ver RELACIONES)."""
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        relacion = self.var_relacion.get()
        if relacion in RELACIONES:
            estado["relacion"] = relacion
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(
            f"{Path(ruta).name}: aspect ratio {estado['relacion']}."
        )

    def auto_luz(self):
        """Pone brillo y contraste mirando el histograma de la foto."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        parametros = dict(self._parametros_foto(ruta))
        ajustes = dict(parametros.get("ajustes") or {})
        ajustes["brillo"] = 0
        ajustes["contraste"] = 0
        parametros["ajustes"] = ajustes
        try:
            original = self._foto_para_vista(ruta)
            # Sin marco: el histograma mira solo la foto.
            imagen = ajustar_imagen(original, False, **parametros)
        except (OSError, UnidentifiedImageError) as error:
            self.escribir(
                f"Auto light: could not open {Path(ruta).name}: {error}"
            )
            return
        brillo, contraste = _auto_luz(imagen)
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["ajustes"]["brillo"] = brillo
        estado["ajustes"]["contraste"] = contraste
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(
            f"{Path(ruta).name}: auto light, brightness {brillo:+d}, "
            f"contrast {contraste:+d}."
        )

    def _aplicar_retoque(self, ruta):
        """Guarda en la foto el bokeh y el suavizar piel elegidos."""
        estado = self._transformacion(ruta)
        estado["bokeh"] = _numero_ajuste(self.var_bokeh.get(), 0, 100)
        estado["suavizar_piel"] = _numero_ajuste(
            self.var_suavizar_piel.get(), 0, 100
        )
        self.transformaciones[ruta] = estado

    def _cambiar_retoque(self, _valor=None):
        """Aplica el retoque local a la foto del preview."""
        if self._actualizando_controles:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        bokeh = _numero_ajuste(self.var_bokeh.get(), 0, 100)
        piel = _numero_ajuste(self.var_suavizar_piel.get(), 0, 100)
        for panel in self._paneles_vivos():
            panel["etiquetas"]["bokeh"].configure(text=str(bokeh))
            panel["etiquetas"]["piel"].configure(text=str(piel))
        if not self._deslizando:
            self._antes_de_editar(ruta)
        self._aplicar_retoque(ruta)
        if not self._deslizando:
            self._cerrar_historial(ruta)
            self._guardar_borrador()
        self._programar_vista()

    def _doble_cero(self, escala, grupo, clave, variable, minimo, maximo,
                    sufijo="", defecto=0):
        """Conecta el doble clic de un deslizador con su valor inicial."""
        escala.bind(
            "<Double-Button-1>",
            lambda evento: self._reiniciar_deslizador(
                grupo, clave, variable, minimo, maximo, sufijo, evento,
                defecto,
            ),
        )

    def _reiniciar_deslizador(self, grupo, clave, variable, minimo, maximo,
                              sufijo="", evento=None, defecto=0):
        """Doble clic en un deslizador de Adjust & effects: valor inicial."""
        if self._actualizando_controles:
            return "break"
        ruta = self._ruta_en_vista()
        if ruta is None:
            return "break"
        inicial = _numero_ajuste(defecto, minimo, maximo)
        if _numero_ajuste(variable.get(), minimo, maximo) == inicial:
            return "break"
        cierre = self._cierre_desliz
        self._antes_de_editar(ruta)
        self._deslizando = True
        variable.set(inicial)
        if grupo in ("ajustes", "efectos"):
            self._cambiar_en_lista(grupo, clave, minimo, maximo)
        elif grupo == "numero":
            self._cambiar_numero(
                clave, variable, None, minimo, maximo, sufijo
            )
        elif grupo == "intensidad":
            self._cambiar_intensidad_preset()
        elif grupo == "mezclador":
            self._cambiar_mezclador(clave)
        elif grupo == "gradacion":
            self._cambiar_gradacion(clave)
        elif grupo == "bn":
            self._cambiar_bn(clave)
        elif grupo == "punto":
            self._cambiar_punto(clave)
        else:
            self._cambiar_retoque()
        self._terminar_deslizador()
        # El primer clic del doble clic pudo mover el deslizador y dejar
        # su propio paso en el historial: se quita para que Undo vuelva
        # directo al valor de antes.
        widget = getattr(evento, "widget", None)
        if (cierre is not None and widget is not None
                and cierre[0] == ruta and cierre[1] is widget):
            pila = self.historial_pila
            pos = self.historial_pos
            if (pos >= 2 and pos == len(pila) - 1
                    and cierre[2] == pos - 1):
                del pila[pos - 1]
                self.historial_pos = pos - 1
                if (self.historial_pos >= 1
                        and pila[self.historial_pos]
                        == pila[self.historial_pos - 1]):
                    # El reinicio deja la foto como antes del clic.
                    del pila[self.historial_pos]
                    self.historial_pos -= 1
                self._historial_fusion = None
                self._actualizar_botones_historial()
        return "break"

    def _crear_panel_efectos(self, padre, empaquetar=True):
        """Crea los controles de Adjust & effects en el marco padre.

        Devuelve el panel con sus etiquetas y botones. Los deslizadores
        comparten las variables de la app, también en la ventana grande.
        """
        marco_panel = tk.Frame(padre, bg=TARJETA)
        if empaquetar:
            marco_panel.pack(fill="x")

        # --- Presets: looks listos, con grupo, favorito e intensidad ---
        tk.Label(marco_panel, text="PRESETS", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(
            fill="x", pady=(8, 0)
        )
        fila_preset = tk.Frame(marco_panel, bg=TARJETA)
        fila_preset.pack(fill="x", pady=(6, 0))
        tk.Label(fila_preset, text="Preset", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        combo_preset = ttk.Combobox(
            fila_preset, textvariable=self.var_preset, state="readonly",
            width=20, values=self._valores_presets(),
        )
        combo_preset.pack(side="left", padx=(6, 0))
        combo_preset.bind("<<ComboboxSelected>>", self._cambiar_preset)

        fila_grupo = tk.Frame(marco_panel, bg=TARJETA)
        fila_grupo.pack(fill="x", pady=(6, 0))
        tk.Label(fila_grupo, text="Group", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        combo_grupo = ttk.Combobox(
            fila_grupo, textvariable=self.var_grupo_presets, state="readonly",
            width=12, values=list(GRUPOS_PRESET),
        )
        combo_grupo.pack(side="left", padx=(6, 0))
        combo_grupo.bind("<<ComboboxSelected>>", self._cambiar_grupo_presets)
        casilla_favorito = self._casilla(
            fila_grupo, "\u2605 Favourite", self.var_favorito_preset
        )
        casilla_favorito.configure(command=self._cambiar_favorito_preset)
        casilla_favorito.pack(side="left", padx=(8, 0))

        fila_intensidad = tk.Frame(marco_panel, bg=TARJETA)
        fila_intensidad.pack(fill="x", pady=(6, 0))
        tk.Label(fila_intensidad, text="Intensity", bg=TARJETA,
                 fg=TEXTO_SUAVE, width=16, anchor="w",
                 font=(FUENTE, 8)).pack(side="left")
        escala_intensidad = tk.Scale(
            fila_intensidad, from_=0, to=200, resolution=5,
            orient="horizontal", variable=self.var_intensidad_preset,
            showvalue=0, length=170, width=12, sliderlength=16,
            sliderrelief="flat", bg=ACENTO_CLARO, fg=TEXTO,
            troughcolor="#060d18", bd=0, highlightthickness=0,
            activebackground=ACENTO_CLARO,
            command=self._cambiar_intensidad_preset,
        )
        escala_intensidad.pack(side="left", padx=(6, 6))
        escala_intensidad.bind("<ButtonPress-1>", self._empezar_deslizador)
        escala_intensidad.bind(
            "<ButtonRelease-1>", self._terminar_deslizador
        )
        self._doble_cero(
            escala_intensidad, "intensidad", "intensidad",
            self.var_intensidad_preset, 0, 200, "%", 100,
        )
        etiqueta_intensidad = tk.Label(
            fila_intensidad, text="100%", bg=TARJETA, fg=TEXTO_SUAVE,
            width=5, anchor="w", font=(FUENTE, 8),
        )
        etiqueta_intensidad.pack(side="left")

        # --- Histograma: luz de la foto y aviso de luces y sombras cortadas ---
        tk.Label(marco_panel, text="HISTOGRAM", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(
            fill="x", pady=(8, 0)
        )
        canvas_hist = tk.Canvas(
            marco_panel, width=self._px(300), height=self._px(64),
            bg="#060d18", highlightthickness=1, highlightbackground=BORDE,
            bd=0,
        )
        canvas_hist.pack(fill="x", pady=(6, 0))
        etiqueta_hist = tk.Label(
            marco_panel, text="No photo", bg=TARJETA, fg=TEXTO_SUAVE,
            anchor="w", justify="left", wraplength=self._px(320),
            font=(FUENTE, 8),
        )
        etiqueta_hist.pack(fill="x", pady=(3, 0))

        fila_end = tk.Frame(marco_panel, bg=TARJETA)
        fila_end.pack(fill="x", pady=(8, 0))
        tk.Label(fila_end, text="Straighten", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        escala_enderezar = tk.Scale(
            fila_end, from_=-15, to=15, resolution=1, orient="horizontal",
            variable=self.var_enderezar, showvalue=0, length=170,
            width=12, sliderlength=16, sliderrelief="flat",
            bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
            highlightthickness=0, activebackground=ACENTO_CLARO,
            command=lambda _v: self._cambiar_numero(
                "enderezar", self.var_enderezar, etiqueta_enderezar,
                -15, 15, "°",
            ),
        )
        escala_enderezar.pack(side="left", padx=(6, 6))
        escala_enderezar.bind("<ButtonPress-1>", self._empezar_deslizador)
        escala_enderezar.bind("<ButtonRelease-1>", self._terminar_deslizador)
        self._doble_cero(
            escala_enderezar, "numero", "enderezar",
            self.var_enderezar, -15, 15, "°",
        )
        etiqueta_enderezar = tk.Label(
            fila_end, text="0°", bg=TARJETA, fg=TEXTO_SUAVE, width=4,
            anchor="w", font=(FUENTE, 8),
        )
        etiqueta_enderezar.pack(side="left")

        fila_persp = tk.Frame(marco_panel, bg=TARJETA)
        fila_persp.pack(fill="x", pady=(6, 0))
        tk.Label(fila_persp, text="Perspective", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        escala_perspectiva = tk.Scale(
            fila_persp, from_=-100, to=100, resolution=1, orient="horizontal",
            variable=self.var_perspectiva, showvalue=0, length=170,
            width=12, sliderlength=16, sliderrelief="flat",
            bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
            highlightthickness=0, activebackground=ACENTO_CLARO,
            command=lambda _v: self._cambiar_numero(
                "perspectiva", self.var_perspectiva,
                etiqueta_perspectiva, -100, 100,
            ),
        )
        escala_perspectiva.pack(side="left", padx=(6, 6))
        escala_perspectiva.bind("<ButtonPress-1>", self._empezar_deslizador)
        escala_perspectiva.bind(
            "<ButtonRelease-1>", self._terminar_deslizador
        )
        self._doble_cero(
            escala_perspectiva, "numero", "perspectiva",
            self.var_perspectiva, -100, 100,
        )
        etiqueta_perspectiva = tk.Label(
            fila_persp, text="0", bg=TARJETA, fg=TEXTO_SUAVE, width=4,
            anchor="w", font=(FUENTE, 8),
        )
        etiqueta_perspectiva.pack(side="left")

        fila_rel = tk.Frame(marco_panel, bg=TARJETA)
        fila_rel.pack(fill="x", pady=(6, 0))
        tk.Label(fila_rel, text="Aspect ratio", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        combo_relacion = ttk.Combobox(
            fila_rel, textvariable=self.var_relacion, state="readonly",
            width=16, values=list(RELACIONES),
        )
        combo_relacion.pack(side="left", padx=(6, 0))
        combo_relacion.bind(
            "<<ComboboxSelected>>", self._cambiar_relacion
        )

        fila_auto_luz = tk.Frame(marco_panel, bg=TARJETA)
        fila_auto_luz.pack(fill="x", pady=(10, 0))
        tk.Label(fila_auto_luz, text="Light and colour", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 8)).pack(side="left")
        ttk.Button(
            fila_auto_luz, text="Auto light", width=16,
            command=self.auto_luz,
        ).pack(side="right")

        etiquetas_ajustes = {}
        for clave, texto in (
            ("exposicion", "Exposure"), ("brillo", "Brightness"),
            ("contraste", "Contrast"), ("luces", "Highlights"),
            ("blancos", "Whites"), ("sombras", "Shadows"),
            ("negros", "Blacks"), ("saturacion", "Saturation"),
            ("vibrance", "Vibrance"), ("temperatura", "Temperature"),
            ("tinte", "Tint"), ("matiz", "Hue"), ("textura", "Texture"),
            ("nitidez", "Sharpness"), ("mascara_enfoque", "Focus mask"),
            ("claridad", "Clarity"), ("dehaze", "Dehaze"),
            ("ruido_color", "Colour noise"), ("ruido", "Noise reduction"),
        ):
            fila = tk.Frame(marco_panel, bg=TARJETA)
            fila.pack(fill="x", pady=(6, 0))
            tk.Label(fila, text=texto, bg=TARJETA, fg=TEXTO_SUAVE, width=16,
                     anchor="w", font=(FUENTE, 8)).pack(side="left")
            escala = tk.Scale(
                fila, from_=-100, to=100, resolution=1, orient="horizontal",
                variable=self.var_ajustes[clave], showvalue=0, length=170,
                width=12, sliderlength=16, sliderrelief="flat",
                bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
                highlightthickness=0, activebackground=ACENTO_CLARO,
                command=lambda _v, c=clave: self._cambiar_en_lista(
                    "ajustes", c, -100, 100
                ),
            )
            escala.pack(side="left", padx=(6, 6))
            escala.bind("<ButtonPress-1>", self._empezar_deslizador)
            escala.bind("<ButtonRelease-1>", self._terminar_deslizador)
            self._doble_cero(
                escala, "ajustes", clave, self.var_ajustes[clave],
                -100, 100,
            )
            etiqueta = tk.Label(fila, text="0", bg=TARJETA, fg=TEXTO_SUAVE,
                                width=4, anchor="w", font=(FUENTE, 8))
            etiqueta.pack(side="left")
            etiquetas_ajustes[clave] = etiqueta

        fila_gris = tk.Frame(marco_panel, bg=TARJETA)
        fila_gris.pack(fill="x", pady=(8, 0))
        tk.Label(fila_gris, text="White balance", bg=TARJETA,
                 fg=TEXTO_SUAVE, width=16, anchor="w",
                 font=(FUENTE, 8)).pack(side="left")
        ttk.Button(
            fila_gris, text="Pick grey on the photo",
            command=lambda: self._activar_cuentagotas("wb"),
        ).pack(side="left", padx=(6, 0))

        etiquetas_efectos = {}
        botones_colores = {}
        colores_por_efecto = {
            "fuga_luz": (("fuga_color", "Colour"),),
            "split_toning": (("tono_sombras", "Shadows"),
                             ("tono_luces", "Lights")),
            "duotono": (("duo_negro", "Dark"), ("duo_claro", "Light")),
            "color_pop": (("pop_color", "Keep"),),
        }
        for clave, texto in (
            ("vineta", "Vignette"), ("grano", "Grain"),
            ("resplandor", "Glow"), ("fuga_luz", "Light leak"),
            ("split_toning", "Split tone"), ("tilt_shift", "Tilt-shift"),
            ("aberracion", "Chromatic"), ("orton", "Soft focus"),
            ("duotono", "Duotone"), ("polvo", "Dust & scratches"),
            ("color_pop", "Color pop"), ("prisma", "Prism"),
            ("vhs", "VHS"),
        ):
            fila = tk.Frame(marco_panel, bg=TARJETA)
            fila.pack(fill="x", pady=(6, 0))
            tk.Label(fila, text=texto, bg=TARJETA, fg=TEXTO_SUAVE, width=16,
                     anchor="w", font=(FUENTE, 8)).pack(side="left")
            escala = tk.Scale(
                fila, from_=0, to=100, resolution=1, orient="horizontal",
                variable=self.var_efectos[clave], showvalue=0, length=170,
                width=12, sliderlength=16, sliderrelief="flat",
                bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
                highlightthickness=0, activebackground=ACENTO_CLARO,
                command=lambda _v, c=clave: self._cambiar_en_lista(
                    "efectos", c, 0, 100
                ),
            )
            escala.pack(side="left", padx=(6, 6))
            escala.bind("<ButtonPress-1>", self._empezar_deslizador)
            escala.bind("<ButtonRelease-1>", self._terminar_deslizador)
            self._doble_cero(
                escala, "efectos", clave, self.var_efectos[clave],
                0, 100,
            )
            etiqueta = tk.Label(fila, text="0", bg=TARJETA, fg=TEXTO_SUAVE,
                                width=4, anchor="w", font=(FUENTE, 8))
            etiqueta.pack(side="left")
            etiquetas_efectos[clave] = etiqueta
            if clave in colores_por_efecto:
                fila_color = tk.Frame(marco_panel, bg=TARJETA)
                fila_color.pack(fill="x", pady=(2, 0))
                tk.Label(
                    fila_color, text="", bg=TARJETA, width=16,
                    font=(FUENTE, 8),
                ).pack(side="left")
                for clave_color, texto_color in colores_por_efecto[clave]:
                    tk.Label(
                        fila_color, text=texto_color, bg=TARJETA,
                        fg=TEXTO_SUAVE, font=(FUENTE, 8),
                    ).pack(side="left", padx=(6, 4))
                    boton = tk.Button(
                        fila_color, text="", width=4, height=1, padx=2,
                        pady=2, font=(FUENTE, 8), bd=0, relief="flat",
                        highlightthickness=1, highlightbackground=BORDE,
                        highlightcolor=ACENTO, cursor="hand2", takefocus=0,
                        bg=COLORES_EFECTO[clave_color],
                        activebackground=COLORES_EFECTO[clave_color],
                        command=lambda c=clave_color:
                        self._elegir_color_efecto(c),
                    )
                    boton.pack(side="left", padx=(0, 10))
                    botones_colores[clave_color] = boton

        # --- Colour mixer: tono, saturacion y luz de cada color ---
        tk.Label(marco_panel, text="COLOUR MIXER", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(
            fill="x", pady=(10, 0)
        )
        fila_mezcla = tk.Frame(marco_panel, bg=TARJETA)
        fila_mezcla.pack(fill="x", pady=(6, 0))
        tk.Label(fila_mezcla, text="Colour", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        combo_mezcla = ttk.Combobox(
            fila_mezcla, textvariable=self.var_mezcla_color, state="readonly",
            width=12,
            values=[texto for _clave, texto, _centro in COLORES_MEZCLA],
        )
        combo_mezcla.pack(side="left", padx=(6, 0))
        combo_mezcla.bind("<<ComboboxSelected>>", self._cambiar_mezcla_color)
        etiquetas_mezclador = {}
        for campo, texto in MEZCLA_CAMPOS:
            fila = tk.Frame(marco_panel, bg=TARJETA)
            fila.pack(fill="x", pady=(6, 0))
            tk.Label(fila, text=texto, bg=TARJETA, fg=TEXTO_SUAVE,
                     width=16, anchor="w",
                     font=(FUENTE, 8)).pack(side="left")
            escala = tk.Scale(
                fila, from_=-100, to=100, resolution=1, orient="horizontal",
                variable=self.var_mezcla[campo], showvalue=0, length=170,
                width=12, sliderlength=16, sliderrelief="flat",
                bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
                highlightthickness=0, activebackground=ACENTO_CLARO,
                command=lambda _v, c=campo: self._cambiar_mezclador(c),
            )
            escala.pack(side="left", padx=(6, 6))
            escala.bind("<ButtonPress-1>", self._empezar_deslizador)
            escala.bind("<ButtonRelease-1>", self._terminar_deslizador)
            self._doble_cero(
                escala, "mezclador", campo, self.var_mezcla[campo],
                -100, 100,
            )
            etiqueta = tk.Label(fila, text="0", bg=TARJETA, fg=TEXTO_SUAVE,
                                width=4, anchor="w", font=(FUENTE, 8))
            etiqueta.pack(side="left")
            etiquetas_mezclador[campo] = etiqueta

        # --- Colour grading: sombras, medios y luces ---
        tk.Label(marco_panel, text="COLOUR GRADING", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(
            fill="x", pady=(10, 0)
        )
        botones_gradacion = {}
        etiquetas_gradacion = {}
        for zona, texto, fuerza in ZONAS_GRADACION:
            fila = tk.Frame(marco_panel, bg=TARJETA)
            fila.pack(fill="x", pady=(6, 0))
            tk.Label(fila, text=texto, bg=TARJETA, fg=TEXTO_SUAVE,
                     width=10, anchor="w",
                     font=(FUENTE, 8)).pack(side="left")
            boton = tk.Button(
                fila, text="", width=3, height=1, padx=2, pady=2,
                font=(FUENTE, 8), bd=0, relief="flat",
                highlightthickness=1, highlightbackground=BORDE,
                highlightcolor=ACENTO, cursor="hand2", takefocus=0,
                bg=GRADACION_COLORES[zona],
                activebackground=GRADACION_COLORES[zona],
                command=lambda z=zona: self._elegir_color_gradacion(z),
            )
            boton.pack(side="left", padx=(4, 6))
            botones_gradacion[zona] = boton
            escala = tk.Scale(
                fila, from_=0, to=100, resolution=1, orient="horizontal",
                variable=self.var_gradacion[fuerza], showvalue=0, length=118,
                width=12, sliderlength=16, sliderrelief="flat",
                bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
                highlightthickness=0, activebackground=ACENTO_CLARO,
                command=lambda _v, f=fuerza: self._cambiar_gradacion(f),
            )
            escala.pack(side="left")
            escala.bind("<ButtonPress-1>", self._empezar_deslizador)
            escala.bind("<ButtonRelease-1>", self._terminar_deslizador)
            self._doble_cero(
                escala, "gradacion", fuerza, self.var_gradacion[fuerza],
                0, 100,
            )
            etiqueta = tk.Label(fila, text="0", bg=TARJETA, fg=TEXTO_SUAVE,
                                width=4, anchor="w", font=(FUENTE, 8))
            etiqueta.pack(side="left", padx=(4, 0))
            etiquetas_gradacion[fuerza] = etiqueta

        # --- Black & white mix: canales rojo y azul ---
        tk.Label(marco_panel, text="BLACK & WHITE MIX", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(
            fill="x", pady=(10, 0)
        )
        etiquetas_bn = {}
        for campo, texto in (("rojo", "Red channel"),
                             ("azul", "Blue channel")):
            fila = tk.Frame(marco_panel, bg=TARJETA)
            fila.pack(fill="x", pady=(6, 0))
            tk.Label(fila, text=texto, bg=TARJETA, fg=TEXTO_SUAVE,
                     width=16, anchor="w",
                     font=(FUENTE, 8)).pack(side="left")
            escala = tk.Scale(
                fila, from_=-100, to=100, resolution=1, orient="horizontal",
                variable=self.var_bn[campo], showvalue=0, length=170,
                width=12, sliderlength=16, sliderrelief="flat",
                bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
                highlightthickness=0, activebackground=ACENTO_CLARO,
                command=lambda _v, c=campo: self._cambiar_bn(c),
            )
            escala.pack(side="left", padx=(6, 6))
            escala.bind("<ButtonPress-1>", self._empezar_deslizador)
            escala.bind("<ButtonRelease-1>", self._terminar_deslizador)
            self._doble_cero(
                escala, "bn", campo, self.var_bn[campo], -100, 100,
            )
            etiqueta = tk.Label(fila, text="0", bg=TARJETA, fg=TEXTO_SUAVE,
                                width=4, anchor="w", font=(FUENTE, 8))
            etiqueta.pack(side="left")
            etiquetas_bn[campo] = etiqueta

        # --- Point colour: retoque de un color elegido en la foto ---
        tk.Label(marco_panel, text="POINT COLOUR", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(
            fill="x", pady=(10, 0)
        )
        fila_punto = tk.Frame(marco_panel, bg=TARJETA)
        fila_punto.pack(fill="x", pady=(6, 0))
        tk.Label(fila_punto, text="Colour", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        boton_color_punto = tk.Button(
            fila_punto, text="None", width=8, height=1, padx=2, pady=2,
            font=(FUENTE, 8), bd=0, relief="flat",
            highlightthickness=1, highlightbackground=BORDE,
            highlightcolor=ACENTO, cursor="hand2", takefocus=0,
            bg="#808080", activebackground="#808080",
            command=self._elegir_color_punto,
        )
        boton_color_punto.pack(side="left", padx=(6, 6))
        ttk.Button(
            fila_punto, text="Pick on the photo",
            command=lambda: self._activar_cuentagotas("point"),
        ).pack(side="left")
        etiquetas_punto = {}
        for campo, texto in (
            ("tono", "Hue"), ("saturacion", "Saturation"),
            ("luminancia", "Luminance"), ("rango", "Range"),
        ):
            fila = tk.Frame(marco_panel, bg=TARJETA)
            fila.pack(fill="x", pady=(6, 0))
            tk.Label(fila, text=texto, bg=TARJETA, fg=TEXTO_SUAVE,
                     width=16, anchor="w",
                     font=(FUENTE, 8)).pack(side="left")
            escala = tk.Scale(
                fila, from_=0 if campo == "rango" else -100, to=100,
                resolution=1, orient="horizontal",
                variable=self.var_punto_color[campo], showvalue=0, length=170,
                width=12, sliderlength=16, sliderrelief="flat",
                bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
                highlightthickness=0, activebackground=ACENTO_CLARO,
                command=lambda _v, c=campo: self._cambiar_punto(c),
            )
            escala.pack(side="left", padx=(6, 6))
            escala.bind("<ButtonPress-1>", self._empezar_deslizador)
            escala.bind("<ButtonRelease-1>", self._terminar_deslizador)
            self._doble_cero(
                escala, "punto", campo, self.var_punto_color[campo],
                0 if campo == "rango" else -100, 100,
            )
            etiqueta = tk.Label(fila, text="0", bg=TARJETA, fg=TEXTO_SUAVE,
                                width=4, anchor="w", font=(FUENTE, 8))
            etiqueta.pack(side="left")
            etiquetas_punto[campo] = etiqueta

        fila_rect = tk.Frame(marco_panel, bg=TARJETA)
        fila_rect.pack(fill="x", pady=(10, 0))
        tk.Label(fila_rect, text="Local retouch", bg=TARJETA,
                 fg=TEXTO_SUAVE, font=(FUENTE, 8)).pack(side="left")
        fila_bokeh = tk.Frame(marco_panel, bg=TARJETA)
        fila_bokeh.pack(fill="x", pady=(6, 0))
        tk.Label(fila_bokeh, text="Bokeh", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        escala_bokeh = tk.Scale(
            fila_bokeh, from_=0, to=100, resolution=1, orient="horizontal",
            variable=self.var_bokeh, showvalue=0, length=170,
            width=12, sliderlength=16, sliderrelief="flat",
            bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
            highlightthickness=0, activebackground=ACENTO_CLARO,
            command=self._cambiar_retoque,
        )
        escala_bokeh.pack(side="left", padx=(6, 6))
        escala_bokeh.bind("<ButtonPress-1>", self._empezar_deslizador)
        escala_bokeh.bind("<ButtonRelease-1>", self._terminar_deslizador)
        self._doble_cero(
            escala_bokeh, "retoque", "bokeh", self.var_bokeh, 0, 100,
        )
        etiqueta_bokeh = tk.Label(fila_bokeh, text="0", bg=TARJETA,
                                       fg=TEXTO_SUAVE, width=4, anchor="w",
                                       font=(FUENTE, 8))
        etiqueta_bokeh.pack(side="left")
        fila_piel = tk.Frame(marco_panel, bg=TARJETA)
        fila_piel.pack(fill="x", pady=(6, 0))
        tk.Label(fila_piel, text="Smooth skin", bg=TARJETA, fg=TEXTO_SUAVE,
                 width=16, anchor="w", font=(FUENTE, 8)).pack(side="left")
        escala_piel = tk.Scale(
            fila_piel, from_=0, to=100, resolution=1, orient="horizontal",
            variable=self.var_suavizar_piel, showvalue=0, length=170,
            width=12, sliderlength=16, sliderrelief="flat",
            bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
            highlightthickness=0, activebackground=ACENTO_CLARO,
            command=self._cambiar_retoque,
        )
        escala_piel.pack(side="left", padx=(6, 6))
        escala_piel.bind("<ButtonPress-1>", self._empezar_deslizador)
        escala_piel.bind("<ButtonRelease-1>", self._terminar_deslizador)
        self._doble_cero(
            escala_piel, "retoque", "piel", self.var_suavizar_piel, 0, 100,
        )
        etiqueta_piel = tk.Label(fila_piel, text="0", bg=TARJETA,
                                      fg=TEXTO_SUAVE, width=4, anchor="w",
                                      font=(FUENTE, 8))
        etiqueta_piel.pack(side="left")

        panel = {
            "frame": marco_panel,
            "histograma": canvas_hist,
            "etiqueta_histograma": etiqueta_hist,
            "combo_preset": combo_preset,
            "etiqueta_intensidad": etiqueta_intensidad,
            "etiquetas_ajustes": etiquetas_ajustes,
            "etiquetas_efectos": etiquetas_efectos,
            "etiquetas_mezclador": etiquetas_mezclador,
            "etiquetas_gradacion": etiquetas_gradacion,
            "botones_gradacion": botones_gradacion,
            "etiquetas_bn": etiquetas_bn,
            "boton_color_punto": boton_color_punto,
            "etiquetas_punto": etiquetas_punto,
            "botones_colores": botones_colores,
            "etiquetas": {
                "enderezar": etiqueta_enderezar,
                "perspectiva": etiqueta_perspectiva,
                "bokeh": etiqueta_bokeh,
                "piel": etiqueta_piel,
            },
        }
        self.paneles_efecto.append(panel)
        canvas_hist.bind(
            "<Configure>",
            lambda _evento, p=panel: self._pintar_histograma(
                p, getattr(self, "_histograma_actual", None)
            ),
        )
        self._pintar_histograma(panel, getattr(self, "_histograma_actual", None))
        return panel

    def _paneles_con_histograma(self, solo_visibles=True):
        """Paneles de Adjust & effects que muestran el histograma."""
        paneles = []
        for panel in self._paneles_vivos():
            if not panel.get("histograma"):
                continue
            if solo_visibles:
                try:
                    if not panel["frame"].winfo_ismapped():
                        continue
                except tk.TclError:
                    continue
            paneles.append(panel)
        return paneles

    def _pintar_histograma(self, panel, datos):
        """Dibuja el histograma de luz y colores en un panel."""
        canvas = panel.get("histograma")
        etiqueta = panel.get("etiqueta_histograma")
        if canvas is None or etiqueta is None:
            return
        try:
            canvas.delete("hist")
            if not datos:
                etiqueta.configure(text="No photo", fg=TEXTO_SUAVE)
                return
            ancho = canvas.winfo_width()
            if ancho <= 1:
                ancho = self._px(300)
            ancho = max(40, ancho - 2)
            alto = max(20, int(float(canvas["height"])))

            def curva(hist):
                maximo = max(hist) or 1
                puntos = []
                for x in range(ancho):
                    inicio = x * 256 // ancho
                    fin = max(inicio + 1, (x + 1) * 256 // ancho)
                    parte = hist[inicio:fin] or [0]
                    valor = sum(parte) / len(parte)
                    y = alto - 2 - (valor / maximo) ** 0.5 * (alto - 5)
                    puntos.extend((x + 1, y))
                return puntos

            luz = curva(datos["luz"])
            if len(luz) >= 4:
                canvas.create_polygon(
                    luz + [ancho, alto - 1, 1, alto - 1],
                    fill="#1d4563", outline="", tags="hist",
                )
            for clave, color in (
                ("rojo", "#ff5d6c"),
                ("verde", "#3ddc97"),
                ("azul", "#5b8cff"),
            ):
                linea = curva(datos[clave])
                if len(linea) >= 4:
                    canvas.create_line(
                        *linea, fill=color, width=1, tags="hist"
                    )
            aviso = (
                datos["luces"] >= HISTOGRAMA_AVISO
                or datos["sombras"] >= HISTOGRAMA_AVISO
            )
            etiqueta.configure(
                text=texto_histograma(datos["luces"], datos["sombras"]),
                fg=AVISO if aviso else TEXTO_SUAVE,
            )
        except tk.TclError:
            pass

    def _pintar_histogramas(self, datos):
        """Guarda el histograma actual y lo dibuja en los paneles visibles."""
        self._histograma_actual = datos
        for panel in self._paneles_con_histograma():
            self._pintar_histograma(panel, datos)

    def _calcular_histograma(self, ruta):
        """Histograma de la foto editada, a 256 px y sin marco ni firma."""
        parametros = self._parametros_foto(ruta)
        estado = self._transformacion(ruta)
        if self._mirando_antes and self._tiene_look(estado):
            parametros = parametros_sin_edicion(parametros)
        try:
            base = self._foto_para_vista_pequena(ruta).copy()
            base.thumbnail((256, 256), Image.Resampling.LANCZOS)
            return datos_histograma(
                ajustar_imagen(base, False, **parametros)
            )
        except (OSError, UnidentifiedImageError):
            return None

    def _actualizar_histograma(self, ruta=None, forzar=False):
        """Calcula y dibuja el histograma de la foto de la vista previa."""
        paneles = self._paneles_con_histograma(not forzar)
        if not paneles:
            return
        if ruta is None:
            ruta = self._ruta_en_vista()
        datos = self._calcular_histograma(ruta) if ruta is not None else None
        self._histograma_actual = datos
        for panel in paneles:
            self._pintar_histograma(panel, datos)

    def _paneles_vivos(self):
        """Paneles de Adjust & effects abiertos: el principal y el grande."""
        vivos = []
        for panel in getattr(self, "paneles_efecto", []):
            try:
                if panel["frame"].winfo_exists():
                    vivos.append(panel)
            except tk.TclError:
                pass
        return vivos

    def abrir_ventana_efectos(self):
        """Abre Adjust & effects en una ventana aparte, con la foto grande."""
        ventana = self._ventana_efectos
        if ventana is not None:
            try:
                if ventana.winfo_exists():
                    ventana.deiconify()
                    ventana.lift()
                    ventana.focus_set()
                    return
            except tk.TclError:
                pass
        # Si la ventana se cerró por fuera, quita su panel de la lista.
        self.paneles_efecto = self._paneles_vivos()
        ventana, marco = self._ventana_secundaria("Adjust & effects")
        self._ventana_efectos = ventana
        self._atajos_edicion(ventana)
        # Cada vez que se abre, la foto empieza ajustada a la caja.
        self._zoom_grande = False
        self._grande_base = None
        self._grande_ruta = None
        self._grande_pan = None
        self._arrastrando_grande = False
        self._arrastre_grande_inicio = None
        ancho_pantalla = ventana.winfo_screenwidth()
        alto_pantalla = ventana.winfo_screenheight()
        # La foto ocupa hasta 900 px de ancho y el alto que deje la pantalla.
        ancho_foto = max(
            round(480 * self._escala),
            min(
                round(900 * self._escala),
                ancho_pantalla - round(560 * self._escala),
            ),
        )
        alto_foto = max(
            round(320 * self._escala),
            min(
                round(880 * self._escala),
                alto_pantalla - round(260 * self._escala),
            ),
        )
        self._tam_foto_grande = (ancho_foto - 4, alto_foto - 4)
        self._tam_caja_grande = (ancho_foto - 2, alto_foto - 2)
        marco.configure(padx=18, pady=12)
        cuerpo = tk.Frame(marco, bg=TARJETA)
        cuerpo.grid(row=2, column=0, sticky="nw")

        caja = tk.Frame(
            cuerpo, bg=TARJETA_ALT, width=ancho_foto, height=alto_foto,
            highlightthickness=1, bd=0,
            highlightbackground=mezclar(CIAN, FONDO, 0.55),
        )
        caja.grid(row=0, column=0, sticky="nw")
        caja.pack_propagate(False)
        self.lienzo_vista_grande = tk.Canvas(
            caja, bg=TARJETA_ALT, highlightthickness=0, bd=0,
            width=ancho_foto, height=alto_foto,
        )
        self.lienzo_vista_grande.pack(fill="both", expand=True)
        self._item_grande = self.lienzo_vista_grande.create_image(
            0, 0, anchor="nw", state="hidden"
        )
        self._texto_grande = self.lienzo_vista_grande.create_text(
            ancho_foto // 2, alto_foto // 2, anchor="center",
            fill=TEXTO_SUAVE, font=(FUENTE, 10), justify="center",
            text="Choose a photo\nto see it here",
        )
        self.lienzo_vista_grande.bind(
            "<Double-Button-1>", self._alternar_zoom_grande
        )
        self.lienzo_vista_grande.bind("<ButtonPress-1>", self._apretar_vista_grande)
        self.lienzo_vista_grande.bind("<B1-Motion>", self._arrastrar_grande)
        self.lienzo_vista_grande.bind(
            "<ButtonRelease-1>", self._soltar_arrastre_grande
        )
        pie_grande = tk.Frame(marco, bg=TARJETA)
        pie_grande.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        self.etiqueta_vista_grande = tk.Label(
            pie_grande, text="", bg=TARJETA, fg=TEXTO_SUAVE,
            font=(FUENTE, 8), anchor="w",
        )
        self.etiqueta_vista_grande.pack(side="left")
        boton_zoom_grande = ttk.Button(
            pie_grande, text="100%", command=self._alternar_zoom_grande,
        )
        boton_zoom_grande.pack(side="right")

        columna = tk.Frame(cuerpo, bg=TARJETA, width=400, height=alto_foto)
        columna.grid(row=0, column=1, sticky="nw", padx=(14, 0))
        columna.pack_propagate(False)
        # Acciones de edición, siempre a la vista encima del panel.
        fila_grande = tk.Frame(columna, bg=TARJETA)
        fila_grande.pack(side="top", fill="x")
        boton_deshacer_grande = ttk.Button(
            fila_grande, text="Undo", width=5, state="disabled",
            command=self.deshacer_foto,
        )
        boton_deshacer_grande.pack(side="left")
        boton_rehacer_grande = ttk.Button(
            fila_grande, text="Redo", width=5, state="disabled",
            command=self.rehacer_foto,
        )
        boton_rehacer_grande.pack(side="left", padx=(4, 0))
        boton_antes_grande = ttk.Button(
            fila_grande, text="Before / After",
        )
        boton_antes_grande.pack(side="left", padx=(4, 0))
        boton_antes_grande.bind("<ButtonPress-1>", self._apretar_antes)
        boton_antes_grande.bind("<ButtonRelease-1>", self._soltar_antes)
        boton_antes_grande.bind("<FocusOut>", self._soltar_antes)
        ttk.Button(
            fila_grande, text="Reset", width=5,
            command=self.enderezar_foto,
        ).pack(side="left", padx=(4, 0))
        ttk.Button(
            fila_grande, text="Apply to all",
            command=self.aplicar_a_todas,
        ).pack(side="left", padx=(4, 0))
        self._botones_grande = {
            "deshacer": boton_deshacer_grande,
            "rehacer": boton_rehacer_grande,
            "zoom": boton_zoom_grande,
        }
        self._fila_grande = fila_grande
        fila_copia_grande = tk.Frame(columna, bg=TARJETA)
        fila_copia_grande.pack(side="top", fill="x", pady=(4, 0))
        ttk.Button(
            fila_copia_grande, text="Copy adjustments",
            command=self.copiar_ajustes,
        ).pack(side="left")
        ttk.Button(
            fila_copia_grande, text="Paste adjustments",
            command=self.pegar_ajustes,
        ).pack(side="left", padx=(4, 0))
        zona = tk.Frame(columna, bg=TARJETA)
        zona.pack(side="top", fill="both", expand=True, pady=(8, 0))
        lienzo = tk.Canvas(
            zona, bg=TARJETA, highlightthickness=0, bd=0,
            width=384, height=alto_foto - 38,
        )
        barra = ttk.Scrollbar(zona, orient="vertical", command=lienzo.yview)
        lienzo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)
        dentro = tk.Frame(lienzo, bg=TARJETA)
        ventana_panel = lienzo.create_window((0, 0), window=dentro, anchor="nw")

        def ajustar(_evento=None):
            try:
                ancho_actual = max(360, lienzo.winfo_width())
                alto = max(dentro.winfo_reqheight(), lienzo.winfo_height())
                lienzo.itemconfigure(
                    ventana_panel, width=ancho_actual, height=alto
                )
                lienzo.configure(scrollregion=(0, 0, ancho_actual, alto))
            except tk.TclError:
                pass

        lienzo.bind("<Configure>", ajustar)
        dentro.bind("<Configure>", ajustar)
        lienzo.configure(yscrollincrement=24)
        self._lienzo_panel_grande = lienzo
        self._dentro_panel_grande = dentro
        self._ajustar_panel_grande = ajustar
        ventana.bind("<MouseWheel>", self._rueda_panel_grande)

        self._panel_grande = self._crear_panel_efectos(dentro)
        self._panel_grande["frame"].bind("<Configure>", ajustar)
        ventana.protocol("WM_DELETE_WINDOW", self._cerrar_ventana_efectos)
        ventana.update_idletasks()
        # El área de desplazamiento se calcula cuando el panel ya tiene
        # su alto real; antes, Tk lo dejaba a la altura de la caja y los
        # últimos efectos quedaban cortados.
        ajustar()
        ancho_ventana = ventana.winfo_reqwidth()
        alto_ventana = ventana.winfo_reqheight()
        x = self.raiz.winfo_rootx() + max(
            0, (self.raiz.winfo_width() - ancho_ventana) // 2
        )
        y = self.raiz.winfo_rooty() + max(
            0, (self.raiz.winfo_height() - alto_ventana) // 2
        )
        x = min(max(0, x), max(0, ancho_pantalla - ancho_ventana))
        y = min(max(0, y), max(0, alto_pantalla - alto_ventana - 40))
        ventana.geometry(f"+{x}+{y}")
        self._sincronizar_controles(self._ruta_en_vista())
        self._actualizar_botones_historial()
        self._mostrar_vista_grande()
        self._actualizar_histograma(forzar=True)
        ventana.focus_set()

    def _cerrar_ventana_efectos(self):
        """Cierra la ventana grande de Adjust & effects."""
        panel = self._panel_grande
        if panel is not None and panel in self.paneles_efecto:
            self.paneles_efecto.remove(panel)
        self._panel_grande = None
        self._foto_vista_grande = None
        self._zoom_grande = False
        self._grande_base = None
        self._grande_ruta = None
        self._grande_tam = (0, 0)
        self._grande_mirando = False
        self._grande_pan = None
        self._grande_dibujo = None
        self._arrastrando_grande = False
        self._arrastre_grande_inicio = None
        self._item_grande = None
        self._texto_grande = None
        self._lienzo_panel_grande = None
        self._dentro_panel_grande = None
        self._ajustar_panel_grande = None
        if self._botones_grande is not None:
            self._botones_grande = None
            self._fila_grande = None
        ventana = self._ventana_efectos
        self._ventana_efectos = None
        if self._mirando_antes:
            # Si se cierra con Before / After apretado, vuelve la foto.
            self._mirando_antes = False
            try:
                self._mostrar_vista()
            except tk.TclError:
                pass
        if ventana is not None:
            try:
                ventana.destroy()
            except tk.TclError:
                pass

    def _desplazar_con_rueda(self, evento, lienzo, dentro):
        """Desplaza con la rueda un panel con barra si el ratón está encima."""
        if lienzo is None or dentro is None:
            return None
        widget = evento.widget
        en_panel = False
        while widget is not None:
            if widget is dentro or widget is lienzo:
                en_panel = True
                break
            widget = getattr(widget, "master", None)
        if not en_panel:
            # Windows manda la rueda al widget con el foco; si el foco no
            # está en el panel, mira si el puntero está encima del panel.
            try:
                x = evento.x_root
                y = evento.y_root
                en_panel = (
                    lienzo.winfo_rootx() <= x
                    < lienzo.winfo_rootx() + lienzo.winfo_width()
                    and lienzo.winfo_rooty() <= y
                    < lienzo.winfo_rooty() + lienzo.winfo_height()
                )
            except tk.TclError:
                return None
        if not en_panel:
            return None
        delta = getattr(evento, "delta", 0)
        if not delta:
            return None
        pasos = -int(delta / 120)
        if pasos == 0:
            pasos = -1 if delta > 0 else 1
        try:
            lienzo.yview_scroll(pasos * 3, "units")
        except tk.TclError:
            pass
        return "break"

    def _rueda_panel_grande(self, evento):
        """Sube o baja el panel de la ventana grande con la rueda del ratón."""
        if self._ventana_efectos is None:
            return None
        return self._desplazar_con_rueda(
            evento,
            getattr(self, "_lienzo_panel_grande", None),
            getattr(self, "_dentro_panel_grande", None),
        )

    def _rueda_columna_derecha(self, evento):
        """Sube o baja la columna de controles con la rueda del ratón."""
        return self._desplazar_con_rueda(
            evento,
            getattr(self, "lienzo_derecha", None),
            getattr(self, "marco_derecha", None),
        )

    def _pintar_vista_grande(self, imagen, ruta, ancho, alto, mirando_antes):
        """Pinta en la ventana grande una copia de la foto ya ajustada."""
        ventana = self._ventana_efectos
        if ventana is None:
            return
        try:
            if not ventana.winfo_exists():
                return
            if ruta != self._grande_ruta:
                # Otra foto: al 100 % se empieza por el centro.
                self._grande_pan = None
            self._grande_base = imagen.copy()
            self._grande_ruta = ruta
            self._grande_tam = (ancho, alto)
            self._grande_mirando = bool(mirando_antes)
            self._dibujar_grande()
        except tk.TclError:
            pass

    def _tam_vista_grande(self):
        """Ancho y alto de la caja de la foto en la ventana grande."""
        lienzo = getattr(self, "lienzo_vista_grande", None)
        if lienzo is not None:
            try:
                ancho, alto = lienzo.winfo_width(), lienzo.winfo_height()
                if ancho > 10 and alto > 10:
                    return ancho, alto
            except tk.TclError:
                pass
        return getattr(self, "_tam_caja_grande", self._tam_foto_grande)

    def _pan_grande(self, tam):
        """Esquina visible al 100 %, sin salirse de la foto ni dejar huecos."""
        grande_w, grande_h = tam
        vista_w, vista_h = self._tam_vista_grande()
        pan = self._grande_pan
        if not pan:
            return (
                max(0, (grande_w - vista_w) // 2),
                max(0, (grande_h - vista_h) // 2),
            )
        return (
            min(max(0, int(pan[0])), max(0, grande_w - vista_w)),
            min(max(0, int(pan[1])), max(0, grande_h - vista_h)),
        )

    def _dibujar_grande(self):
        """Pinta la foto de la ventana grande: ajustada o al 100 %."""
        ventana = self._ventana_efectos
        base = self._grande_base
        if ventana is None or base is None:
            return
        try:
            if not ventana.winfo_exists():
                return
            vista_w, vista_h = self._tam_vista_grande()
            zoom = bool(self._zoom_grande)
            grande = base.copy()
            if zoom:
                # Píxeles reales: la foto a su tamaño, con la firma a escala.
                if self.var_firma.get():
                    grande = dibujar_firma(
                        grande, self.entrada_firma.get(), self._posicion(),
                        self._estilo_firma(),
                    )
                pan_x, pan_y = self._pan_grande(grande.size)
                self._grande_pan = [pan_x, pan_y]
                if grande.width > vista_w:
                    x = -pan_x
                else:
                    x = (vista_w - grande.width) // 2
                if grande.height > vista_h:
                    y = -pan_y
                else:
                    y = (vista_h - grande.height) // 2
            else:
                grande.thumbnail(self._tam_foto_grande, Image.Resampling.LANCZOS)
                if self.var_firma.get():
                    grande = dibujar_firma(
                        grande, self.entrada_firma.get(), self._posicion(),
                        self._estilo_firma(),
                    )
                x = (vista_w - grande.width) // 2
                y = (vista_h - grande.height) // 2
            self._grande_dibujo = (x, y, grande.width, grande.height)
            self._foto_vista_grande = ImageTk.PhotoImage(grande)
            self.lienzo_vista_grande.itemconfigure(
                self._item_grande, image=self._foto_vista_grande,
                state="normal",
            )
            self.lienzo_vista_grande.coords(self._item_grande, x, y)
            self.lienzo_vista_grande.itemconfigure(
                self._texto_grande, state="hidden"
            )
            self.lienzo_vista_grande.configure(
                cursor=(
                    "crosshair" if self._cuentagotas
                    else ("fleur" if zoom else "")
                )
            )
            extra = "  ·  100% · drag to move" if zoom else ""
            self.etiqueta_vista_grande.configure(
                text=(
                    f"{Path(self._grande_ruta).name}  ·  "
                    f"{self._grande_tam[0]} × {self._grande_tam[1]} px"
                    + ("  ·  original" if self._grande_mirando else "")
                    + extra
                )
            )
            boton = (self._botones_grande or {}).get("zoom")
            if boton is not None:
                boton.configure(text="Fit" if zoom else "100%")
        except tk.TclError:
            pass

    def _alternar_zoom_grande(self, _evento=None):
        """Pasa la foto grande de ajustada a 100 % (píxeles reales) y vuelta."""
        if self._ventana_efectos is None or self._grande_base is None:
            return "break"
        self._zoom_grande = not self._zoom_grande
        self._grande_pan = None
        self._arrastrando_grande = False
        self._arrastre_grande_inicio = None
        self._dibujar_grande()
        return "break"

    def _empezar_arrastre_grande(self, evento):
        """Apunta dónde empieza el arrastre de la foto al 100 %."""
        if not self._zoom_grande or self._grande_base is None:
            return None
        self._arrastrando_grande = True
        pan_x, pan_y = self._pan_grande(self._grande_base.size)
        self._arrastre_grande_inicio = (evento.x, evento.y, pan_x, pan_y)
        return None

    def _arrastrar_grande(self, evento):
        """Mueve la foto al 100 % con el ratón, sin salirse de la foto."""
        if not self._arrastrando_grande or not self._zoom_grande:
            return None
        inicio = self._arrastre_grande_inicio
        base = self._grande_base
        if inicio is None or base is None:
            return None
        x0, y0, pan_x, pan_y = inicio
        self._grande_pan = [
            pan_x - (evento.x - x0), pan_y - (evento.y - y0)
        ]
        pan_x, pan_y = self._pan_grande(base.size)
        self._grande_pan = [pan_x, pan_y]
        vista_w, vista_h = self._tam_vista_grande()
        if base.width > vista_w:
            x = -pan_x
        else:
            x = (vista_w - base.width) // 2
        if base.height > vista_h:
            y = -pan_y
        else:
            y = (vista_h - base.height) // 2
        self._grande_dibujo = (x, y, base.width, base.height)
        try:
            self.lienzo_vista_grande.coords(self._item_grande, x, y)
        except tk.TclError:
            pass
        return None

    def _soltar_arrastre_grande(self, _evento=None):
        """Suelta la foto grande después de arrastrarla."""
        self._arrastrando_grande = False
        self._arrastre_grande_inicio = None
        return None

    def _mensaje_vista_grande(self, texto, detalle):
        """Pone un aviso en la ventana grande (sin foto o con error)."""
        ventana = self._ventana_efectos
        if ventana is None:
            return
        try:
            if not ventana.winfo_exists():
                return
            self._grande_base = None
            self._grande_dibujo = None
            self.lienzo_vista_grande.itemconfigure(
                self._item_grande, state="hidden"
            )
            self.lienzo_vista_grande.itemconfigure(
                self._texto_grande, text=texto, state="normal"
            )
            self.etiqueta_vista_grande.configure(text=detalle)
            self._foto_vista_grande = None
        except tk.TclError:
            pass

    def _mostrar_vista_grande(self):
        """Pinta la foto de la ventana grande por su cuenta.

        Se usa al abrir la ventana y cuando no hay foto. Con la ventana
        principal abierta, la foto ya ajustada se comparte.
        """
        ventana = self._ventana_efectos
        if ventana is None:
            return
        try:
            if not ventana.winfo_exists():
                return
        except tk.TclError:
            return
        indice = self._indice_vista()
        if indice is None:
            self._mensaje_vista_grande(
                "Choose a photo\nto see it here", "No photo"
            )
            return
        ruta = self.fotos[indice]
        datos = self._transformacion(ruta)
        mirando_antes = self._mirando_antes and self._tiene_look(datos)
        parametros = self._parametros_foto(ruta)
        if mirando_antes:
            parametros = parametros_sin_edicion(parametros)
        try:
            original = self._foto_para_vista(ruta)
            imagen = ajustar_imagen(
                original, self.var_borde.get(), **parametros
            )
        except (OSError, UnidentifiedImageError) as error:
            self._mensaje_vista_grande(
                "Could not open", "Could not open the photo"
            )
            self.escribir(f"Could not show {Path(ruta).name}: {error}")
            return
        self._pintar_vista_grande(
            imagen, ruta, imagen.width, imagen.height, mirando_antes
        )

    def _plegar_efectos(self):
        """Muestra u oculta los ajustes, los efectos y el retoque local."""
        self._panel_efectos_abierto = not self._panel_efectos_abierto
        if self._panel_efectos_abierto:
            self.panel_efectos.pack(fill="x")
            self.boton_efectos.configure(text="Adjust & effects ▾")
        else:
            self.panel_efectos.pack_forget()
            self.boton_efectos.configure(text="Adjust & effects ▸")
        self.raiz.update_idletasks()
        self._ajustar_derecha()
        if self._panel_efectos_abierto:
            self._actualizar_histograma(forzar=True)

    def _empezar_arrastre(self, evento=None):
        """Agarra la foto ampliada en el punto donde se aprieta el ratón."""
        ruta = self._ruta_en_vista()
        zoom = self._zoom_caja()
        if ruta is None or zoom <= 1.0:
            self._arrastrando_vista = False
            return
        estado = self._transformacion(ruta)
        self._arrastrando_vista = True
        self._arrastre_inicio = (
            getattr(evento, "x", 0), getattr(evento, "y", 0),
            estado["centro_x"], estado["centro_y"], zoom,
        )
        self._antes_de_editar(ruta)

    def _arrastrar_vista(self, evento):
        """Mueve la foto con el ratón, como si se agarrara del papel.

        La foto sigue al cursor: si el ratón va 20 px a la derecha, la foto
        se mueve 20 px a la derecha, sin saltos.
        """
        if not self._arrastrando_vista or not self._vista_tam:
            return
        if not self._arrastre_inicio:
            return
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        x0, y0, centro_x, centro_y, zoom = self._arrastre_inicio
        ancho_img, alto_img = self._vista_tam
        estado = self._transformacion(ruta)
        estado["centro_x"] = centro_x - (evento.x - x0) / max(
            1.0, ancho_img * zoom
        )
        estado["centro_y"] = centro_y - (evento.y - y0) / max(
            1.0, alto_img * zoom
        )
        self.transformaciones[ruta] = normalizar_edicion(estado)
        self._mostrar_vista()

    def _soltar_arrastre(self, _evento=None):
        """Termina el arrastre de la foto y guarda el encuadre."""
        if not self._arrastrando_vista:
            return
        self._arrastrando_vista = False
        self._arrastre_inicio = None
        ruta = self._ruta_en_vista()
        if ruta is None:
            return
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()

    def encajar_foto(self):
        """Saca el zoom y centra la foto del preview."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        estado = self._transformacion(ruta)
        estado["zoom"] = 1.0
        estado["centro_x"] = 0.5
        estado["centro_y"] = 0.5
        self.transformaciones[ruta] = estado
        self._cerrar_historial(ruta)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"{Path(ruta).name}: framed to fit.")

    def _encajar_evento(self, _evento=None):
        """Doble clic sobre la vista previa: quita el zoom y centra."""
        self.encajar_foto()

    def _cargar_estilos(self):
        """Lee los estilos guardados (edición, marco y firma con nombre)."""
        try:
            datos = json.loads(ESTILOS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            datos = {}
        if isinstance(datos, dict):
            for nombre, estilo in datos.items():
                if isinstance(estilo, dict):
                    self.estilos[str(nombre)] = normalizar_estilo(estilo)
        if self.estilo_defecto not in self.estilos:
            self.estilo_defecto = ""
        self._refrescar_estilos(seleccionar=self.estilo_defecto)

    def _guardar_estilos(self):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            ESTILOS_FILE.write_text(
                json.dumps(self.estilos, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _refrescar_estilos(self, seleccionar=None):
        if not hasattr(self, "combo_estilo"):
            return
        self.combo_estilo.configure(values=list(self.estilos))
        if seleccionar is not None:
            self.combo_estilo.set(seleccionar)
        self._actualizar_estilo_defecto()

    def _edicion_para_estilo(self, ruta):
        """Las partes de la edición que viajan a otras fotos y estilos."""
        estado = copy.deepcopy(self._transformacion(ruta))
        for clave in ("giro", "voltear", "enderezar", "perspectiva",
                      "bokeh", "suavizar_piel"):
            estado.pop(clave, None)
        return estado

    def _marco_actual(self):
        """Marco, color de borde, fondo y firma de los controles actuales."""
        return normalizar_marco({
            "borde_blanco": self.var_borde.get(),
            "borde_color": self._color_borde(),
            "borde_grosor": self._grosor_marco(),
            "marco_tipo": marco_efectivo(
                self.var_marco_tipo.get(), self.var_polaroid.get()
            ),
            "polaroid": self.var_polaroid.get(),
            "fondo": self.var_fondo.get(),
            "firma_activa": self.var_firma.get(),
            "firma": self.entrada_firma.get(),
            "posicion": self.var_posicion.get(),
            "firma_tamano": self.var_tamano.get(),
            "firma_letra": self.var_letra.get(),
            "firma_opacidad": self._estilo_firma()["opacidad"],
            "firma_logo_activo": self.var_firma_logo.get(),
            "firma_logo": str(self.ruta_logo_firma or ""),
        })

    def _poner_marco(self, marco):
        """Pone el marco, el color de borde, el fondo y la firma de un estilo."""
        datos = normalizar_marco(marco)
        color = datos["borde_color"]
        self._borde_hex = color
        nombre_color = next(
            (nombre for nombre, valor in COLORES_BORDE.items()
             if valor.lower() == color),
            color,
        )
        self.var_borde_color.set(nombre_color)
        self.var_borde.set(datos["borde_blanco"])
        self.var_borde_grosor.set(float(datos["borde_grosor"]))
        self.var_polaroid.set(datos["polaroid"])
        self.var_marco_tipo.set(datos["marco_tipo"])
        self.var_fondo.set(datos["fondo"])
        self.var_firma.set(datos["firma_activa"])
        self.entrada_firma.delete(0, "end")
        if datos["firma"]:
            self.entrada_firma.insert(0, datos["firma"])
        self.var_posicion.set(datos["posicion"])
        self.var_tamano.set(datos["firma_tamano"])
        self.var_letra.set(datos["firma_letra"])
        self.var_opacidad.set(datos["firma_opacidad"])
        self.var_firma_logo.set(datos["firma_logo_activo"])
        self.ruta_logo_firma = datos["firma_logo"]
        self._actualizar_etiqueta_logo()
        self._cambiar_marco()
        self._cambiar_opacidad()

    def _poner_edicion(self, ruta, edicion):
        """Copia filtro, encuadre, ajustes y efectos a una foto."""
        estado = self._transformacion(ruta)
        datos = normalizar_edicion(edicion)
        for clave, valor in datos.items():
            if clave in ("giro", "voltear", "enderezar", "perspectiva",
                         "bokeh", "suavizar_piel"):
                continue
            estado[clave] = copy.deepcopy(valor)
        self.transformaciones[ruta] = normalizar_edicion(estado)

    def _poner_estilo(self, ruta, estilo):
        """Copia la edición, el marco, el color, el fondo y la firma del estilo."""
        datos = normalizar_estilo(estilo)
        self._poner_edicion(ruta, datos["edicion"])
        if datos["marco"] is not None:
            self._poner_marco(datos["marco"])

    def _aplicar_estilo_nuevas(self, rutas):
        """Da el estilo por defecto a las fotos que se acaban de añadir."""
        estilo = self.estilos.get(self.estilo_defecto)
        if not estilo:
            return
        # Añadir fotos no es un paso de Deshacer.
        self._sin_historial += 1
        try:
            for ruta in rutas:
                if ruta not in self.transformaciones:
                    self._poner_estilo(ruta, estilo)
        finally:
            self._sin_historial -= 1
        self._guardar_ajustes()

    def _actualizar_estilo_defecto(self, _evento=None):
        """Marca la casilla si el estilo elegido es el de las fotos nuevas."""
        if not hasattr(self, "var_estilo_defecto"):
            return
        self._actualizando_estilo = True
        try:
            nombre = ""
            if hasattr(self, "combo_estilo"):
                nombre = self.combo_estilo.get()
            self.var_estilo_defecto.set(
                bool(nombre) and self.estilo_defecto == nombre
            )
        finally:
            self._actualizando_estilo = False

    def _cambiar_estilo_defecto(self):
        """Marca o desmarca el estilo elegido para las fotos nuevas."""
        if getattr(self, "_actualizando_estilo", False):
            return
        nombre = self.combo_estilo.get()
        if not self.var_estilo_defecto.get():
            if nombre and self.estilo_defecto == nombre:
                self.estilo_defecto = ""
                self._guardar_ajustes()
                self.escribir("New photos have no default style.")
            self._actualizar_estilo_defecto()
            return
        if not nombre or nombre not in self.estilos:
            self._actualizar_estilo_defecto()
            messagebox.showinfo(
                "Default style", "Choose a style in the Style list first.",
                parent=self.raiz,
            )
            return
        self.estilo_defecto = nombre
        self._guardar_ajustes()
        self._actualizar_estilo_defecto()
        self.escribir(f"New photos use the style «{nombre}».")

    def guardar_estilo(self):
        """Guarda la edición, el marco y la firma de la foto como estilo."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        nombre = simpledialog.askstring(
            "Save style", "Name for this style:", parent=self.raiz
        )
        if not nombre or not nombre.strip():
            return
        nombre = nombre.strip()[:40]
        if nombre in self.estilos and not messagebox.askyesno(
            "Save style",
            f"A style named «{nombre}» already exists. Replace it?",
            parent=self.raiz,
        ):
            return
        self.estilos[nombre] = {
            "edicion": self._edicion_para_estilo(ruta),
            "marco": self._marco_actual(),
        }
        self._guardar_estilos()
        self._refrescar_estilos(seleccionar=nombre)
        self.escribir(f"Style «{nombre}» saved.")

    def renombrar_estilo(self):
        """Cambia el nombre del estilo elegido en la lista Style."""
        nombre = self.combo_estilo.get()
        if nombre not in self.estilos:
            messagebox.showinfo(
                "Rename style", "Choose a style in the Style list first.",
                parent=self.raiz,
            )
            return
        nuevo = simpledialog.askstring(
            "Rename style", "New name for this style:",
            initialvalue=nombre, parent=self.raiz,
        )
        if nuevo is None:
            return
        nuevo = nuevo.strip()[:40]
        if not nuevo or nuevo == nombre:
            return
        if nuevo in self.estilos:
            messagebox.showinfo(
                "Rename style",
                f"There is a style named «{nuevo}» already. "
                "Choose another name.",
                parent=self.raiz,
            )
            return
        self.estilos = {
            (nuevo if clave == nombre else clave): valor
            for clave, valor in self.estilos.items()
        }
        if self.estilo_defecto == nombre:
            self.estilo_defecto = nuevo
            self._guardar_ajustes()
        self._guardar_estilos()
        self._refrescar_estilos(seleccionar=nuevo)
        self.escribir(f"Style «{nombre}» renamed to «{nuevo}».")

    def borrar_estilo(self):
        """Borra el estilo elegido en la lista Style."""
        nombre = self.combo_estilo.get()
        if nombre not in self.estilos:
            messagebox.showinfo(
                "Delete style", "Choose a style in the Style list first.",
                parent=self.raiz,
            )
            return
        if not messagebox.askyesno(
            "Delete style", f"Delete the style «{nombre}»?",
            parent=self.raiz,
        ):
            return
        self.estilos.pop(nombre, None)
        if self.estilo_defecto == nombre:
            self.estilo_defecto = ""
            self._guardar_ajustes()
        self._guardar_estilos()
        self._refrescar_estilos()
        self.combo_estilo.set("")
        self._actualizar_estilo_defecto()
        self.escribir(f"Style «{nombre}» deleted.")

    def _aplicar_estilo(self, _evento=None):
        """Aplica el estilo elegido a la foto del preview."""
        nombre = self.combo_estilo.get()
        self._actualizar_estilo_defecto()
        if nombre not in self.estilos:
            return
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        self._antes_de_editar(ruta)
        self._poner_estilo(ruta, self.estilos[nombre])
        self._cerrar_historial(ruta)
        self._guardar_ajustes()
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"{Path(ruta).name}: style «{nombre}».")

    def aplicar_a_todas(self):
        """Copia el estilo de la foto actual a todas las fotos de la lista."""
        ruta = self.gira_la_foto()
        if ruta is None:
            return
        estilo = self._edicion_para_estilo(ruta)
        self._antes_de_editar(None)
        for otra in self.fotos:
            self._poner_edicion(otra, estilo)
        self._cerrar_historial(None)
        self._guardar_borrador()
        self._mostrar_vista()
        self.escribir(f"Style applied to {len(self.fotos)} photo(s).")

    @staticmethod
    def _tiene_look(datos):
        """Si la foto tiene filtro, ajustes, efectos o retoque para comparar."""
        return (
            datos["filtro"] != "None"
            or any(datos["ajustes"].values())
            or any(datos["efectos"].values())
            or any(datos["bn_mezcla"].values())
            or (bool(datos["preset"]) and datos["intensidad_preset"] > 0)
            or any(
                valor for banda in datos["mezclador"].values()
                for valor in banda.values()
            )
            or any(
                datos["gradacion"][fuerza]
                for _zona, _texto, fuerza in ZONAS_GRADACION
            )
            or any(
                datos["punto_color"][campo]
                for campo in ("tono", "saturacion", "luminancia")
            )
            or datos["enderezar"] != 0
            or datos["perspectiva"] != 0
            or datos["bokeh"] > 0
            or datos["suavizar_piel"] > 0
        )

    def _alto_vista(self):
        """Alto de la caja de la vista previa, según el alto de la ventana.

        Deja la foto fija arriba y reserva espacio abajo para bajar por
        los controles. Si la ventana es baja, la foto se hace más
        pequeña.
        """
        alto = self._px(VISTA_ALTO_MAX)
        caja = getattr(self, "caja_derecha", None)
        fija = getattr(self, "marco_vista_fija", None)
        caja_vista = getattr(self, "caja_vista", None)
        if caja is not None and fija is not None and caja_vista is not None:
            try:
                total = caja.winfo_height()
                extra = fija.winfo_reqheight() - caja_vista.winfo_reqheight()
            except tk.TclError:
                return alto
            if total > 1:
                libre = total - extra - self._px(VISTA_CONTROLES_MIN)
                alto = min(
                    self._px(VISTA_ALTO_MAX),
                    max(self._px(VISTA_ALTO_MIN), libre),
                )
        return int(alto)

    def _al_redimensionar_vista(self, _evento=None):
        """Espera a que termine el cambio de tamaño y reacomoda la vista."""
        if self._id_ajuste_vista is not None:
            try:
                self.raiz.after_cancel(self._id_ajuste_vista)
            except tk.TclError:
                pass
        self._id_ajuste_vista = self.raiz.after(120, self._reajustar_vista)

    def _reajustar_vista(self):
        """Cambia el alto de la vista previa si cambió el de la ventana."""
        self._id_ajuste_vista = None
        if self._alto_vista() != self._alto_vista_actual:
            self._mostrar_vista()

    def _foto_para_vista(self, ruta):
        """Abre la foto achicada para la vista previa y guarda la última.

        Así no se vuelve a leer y achicar el archivo en cada movimiento de
        un deslizador.
        """
        try:
            sello = Path(ruta).stat().st_mtime_ns
        except OSError:
            sello = 0
        base = self._vista_base
        if base and base[0] == ruta and base[1] == sello:
            return base[2]
        if es_video(ruta):
            cuadro = fotograma(ruta)
            if not cuadro:
                raise OSError(
                    "The video needs ffmpeg to show its preview and to post. "
                    "Install ffmpeg or put ffmpeg.exe on the PATH."
                )
            imagen = abrir_para_vista(cuadro)
        else:
            imagen = abrir_para_vista(ruta)
        self._vista_base = (ruta, sello, imagen)
        return imagen

    def _mostrar_video(self, ruta, alto_vista, indice, seleccion):
        """Vista previa de un video: cuadro del inicio del corte, ya editado."""
        try:
            sello = Path(ruta).stat().st_mtime_ns
        except OSError:
            sello = 0
        cache = getattr(self, "_video_datos", None)
        if cache and cache[0] == ruta and cache[1] == sello:
            datos_v = cache[2]
        else:
            datos_v = datos_video(ruta)
            self._video_datos = (ruta, sello, datos_v)
        try:
            inicio, fin = self._leer_corte_video()
            cuadro = fotograma(ruta, inicio) if inicio > 0 else None
            if not cuadro:
                cuadro = fotograma(ruta)
            if not cuadro:
                raise OSError(
                    "The video needs ffmpeg to show its preview and to post. "
                    "Press «Download ffmpeg» in LightSeeAI, or install ffmpeg "
                    "or put ffmpeg.exe on the PATH."
                )
            original = abrir_para_vista(cuadro)
            parametros = self._parametros_foto(ruta)
            imagen = ajustar_imagen(
                original, self.var_borde.get(), **parametros
            )
            imagen.thumbnail(
                (self._px(VISTA_ANCHO), max(40, alto_vista - 2)),
                Image.Resampling.LANCZOS,
            )
            if self.var_firma.get():
                imagen = dibujar_firma(
                    imagen, self.entrada_firma.get(), self._posicion(),
                    self._estilo_firma(),
                )
            self._vista_tam = imagen.size
            self._foto_vista = ImageTk.PhotoImage(imagen)
            self.lienzo_vista.configure(
                image=self._foto_vista, text="", cursor=""
            )
            self.caja_vista.configure(height=alto_vista)
            largo = float(datos_v.get("duracion") or 0.0)
            minutos, segundos = divmod(int(round(largo)), 60)
            texto = (
                f"Video {indice + 1} of {len(self.fotos)}  ·  "
                f"{Path(ruta).name}"
            )
            if largo:
                texto += f"  ·  {minutos}:{segundos:02d}"
            texto += "  ·  goes out as a Reel or Story · frame preview"
            if inicio > 0 or (fin > 0 and fin > inicio):
                corte = f"cut {inicio:.1f} s"
                if fin > inicio:
                    corte += f"–{fin:.1f} s"
                    largo_corte = fin - inicio
                else:
                    total_v = float(datos_v.get("duracion") or 0.0)
                    largo_corte = (
                        max(0.0, total_v - inicio) if total_v else 0.0
                    )
                if largo_corte:
                    corte += f" ({largo_corte:.1f} s)"
                texto += f"  ·  {corte}"
            if edicion_video_activa(parametros):
                texto += "  ·  edited"
            musica = self._musica_elegida()
            if musica:
                texto += f"  ·  music: {musica}"
            self.etiqueta_vista.configure(text=texto)
            self._pintar_histogramas(None)
        except (OSError, UnidentifiedImageError, ValueError) as error:
            self.lienzo_vista.configure(
                image="", text="Could not open the video"
            )
            self.etiqueta_vista.configure(text="Could not open the video")
            self.escribir(f"Could not show {Path(ruta).name}: {error}")
            self._pintar_histogramas(None)

    def _foto_para_vista_pequena(self, ruta):
        """Abre la foto al tamaño de la caja de la vista previa.

        Se procesa a esta medida porque la caja es mucho más chica que la
        foto final: así los efectos cuestan mucho menos. La foto publicada,
        la exportada y la ventana grande siguen a tamaño completo.
        """
        try:
            sello = Path(ruta).stat().st_mtime_ns
        except OSError:
            sello = 0
        base = self._vista_base_pequena
        if base and base[0] == ruta and base[1] == sello:
            return base[2]
        pequena = self._foto_para_vista(ruta).copy()
        lado = self._px(VISTA_PROCESO)
        pequena.thumbnail((lado, lado), Image.Resampling.LANCZOS)
        self._vista_base_pequena = (ruta, sello, pequena)
        return pequena

    def _ventana_grande_visible(self):
        """Si la ventana de Adjust & effects está abierta."""
        ventana = self._ventana_efectos
        if ventana is None:
            return False
        try:
            return bool(ventana.winfo_exists())
        except tk.TclError:
            return False

    def _mostrar_vista(self, _evento=None):
        if self._id_vista is not None:
            try:
                self.raiz.after_cancel(self._id_vista)
            except tk.TclError:
                pass
            self._id_vista = None
        seleccion = self._indices_lista()
        indice = self._indice_vista()
        alto_vista = self._alto_vista()
        self._alto_vista_actual = alto_vista
        if indice is None:
            self.lienzo_vista.configure(
                image="", text="Choose a photo\nto see it here", cursor=""
            )
            self.caja_vista.configure(height=alto_vista)
            self.etiqueta_vista.configure(text="No photo")
            self._foto_vista = None
            self._vista_tam = None
            self._sincronizar_controles(None)
            self._actualizar_botones_historial()
            self._mostrar_vista_grande()
            self._pintar_histogramas(None)
            return
        ruta = self.fotos[indice]
        self._mostrar_texto_foto(ruta)
        if self.var_camara.get():
            self._agregar_camara(ruta)
        datos = self._transformacion(ruta)
        self._sincronizar_controles(ruta)
        self._actualizar_botones_historial()
        mirando_antes = self._mirando_antes and self._tiene_look(datos)
        parametros = self._parametros_foto(ruta)
        if es_video(ruta):
            self._mostrar_video(ruta, alto_vista, indice, seleccion)
            return
        if mirando_antes:
            parametros = parametros_sin_edicion(parametros)
        try:
            original = self._foto_para_vista(ruta)
            if self._ventana_grande_visible():
                imagen = ajustar_imagen(
                    original, self.var_borde.get(), **parametros
                )
                ancho, alto = imagen.size
                # La ventana grande usa la misma foto ya ajustada, sin repetir.
                self._pintar_vista_grande(
                    imagen, ruta, ancho, alto, mirando_antes
                )
            else:
                # La caja de la vista previa es mucho más chica que la foto:
                # los efectos se aplican a su medida. El tamaño real de la
                # foto se calcula aparte, sin efectos, para la etiqueta.
                medidas = parametros_sin_edicion(parametros)
                ancho, alto = ajustar_imagen(
                    original, self.var_borde.get(), **medidas
                ).size
                imagen = ajustar_imagen(
                    self._foto_para_vista_pequena(ruta),
                    self.var_borde.get(), **parametros,
                )
            imagen.thumbnail(
                (self._px(VISTA_ANCHO), max(40, alto_vista - 2)),
                Image.Resampling.LANCZOS,
            )
            if self.var_firma.get():
                imagen = dibujar_firma(
                    imagen, self.entrada_firma.get(), self._posicion(),
                    self._estilo_firma(),
                )
            self._vista_tam = imagen.size
            self._foto_vista = ImageTk.PhotoImage(imagen)
            self.lienzo_vista.configure(
                image=self._foto_vista, text="",
                cursor=(
                    "crosshair" if self._cuentagotas
                    else ("fleur" if datos["zoom"] > 1.0001 else "")
                ),
            )
            self.caja_vista.configure(height=alto_vista)
            marcadas = len(seleccion)
            notas = []
            if datos["giro"]:
                notas.append(f"rotated {datos['giro']}°")
            if datos["voltear"]:
                notas.append("flipped")
            if datos["enderezar"]:
                notas.append(f"straightened {datos['enderezar']:+d}°")
            if datos["perspectiva"]:
                notas.append(f"perspective {datos['perspectiva']:+d}")
            if datos["relacion"] != "Original":
                notas.append(f"ratio {datos['relacion']}")
            if datos["bokeh"]:
                notas.append("bokeh")
            if datos["suavizar_piel"]:
                notas.append("skin")
            if datos["filtro"] != "None":
                notas.append(f"filter {datos['filtro']}")
            if datos["zoom"] > 1.0001:
                notas.append(f"zoom {datos['zoom']:.1f}×")
            if datos["preset"] and datos["intensidad_preset"] > 0:
                notas.append(
                    f"preset {datos['preset']} {datos['intensidad_preset']}%"
                )
            if (any(datos["ajustes"].values())
                    or any(datos["efectos"].values())
                    or any(datos["bn_mezcla"].values())):
                notas.append("adjusted")
            if mirando_antes:
                notas.append("original")
            self.etiqueta_vista.configure(
                text=(
                    f"Photo {indice + 1} of {len(self.fotos)}  ·  "
                    f"{Path(ruta).name}  ·  {ancho} × {alto} px"
                    + ("  ·  " + ", ".join(notas) if notas else "")
                    + (f"  ·  {marcadas} marked" if marcadas > 1 else "")
                )
            )
            self._actualizar_histograma(ruta)
        except (OSError, UnidentifiedImageError) as error:
            self.lienzo_vista.configure(image="", text="Could not open")
            self.etiqueta_vista.configure(text="Could not open the photo")
            self.escribir(f"Could not show {Path(ruta).name}: {error}")
            self._mensaje_vista_grande(
                "Could not open", "Could not open the photo"
            )
            self._pintar_histogramas(None)

    def abrir_textos(self):
        """Ventana con los textos guardados."""
        if self._ventana_textos is not None:
            try:
                if self._ventana_textos.winfo_exists():
                    self._ventana_textos.deiconify()
                    self._ventana_textos.lift()
                    self._ventana_textos.focus_force()
                    return
            except tk.TclError:
                pass

        ventana, marco = self._ventana_secundaria("My texts")
        self._ventana_textos = ventana

        lista = tk.Listbox(
            marco, height=9, width=50, activestyle="none", bg=TARJETA_ALT,
            fg=TEXTO, selectbackground=ACENTO, selectforeground=ACENTO_TEXTO,
            highlightthickness=0, bd=0, font=(FUENTE, 9), exportselection=False,
        )
        lista.grid(row=2, column=0, sticky="ew")
        vista = tk.Label(
            marco, text="", bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8),
            justify="left", anchor="w", wraplength=380,
        )
        vista.grid(row=3, column=0, sticky="w", pady=(8, 0))

        def refrescar():
            lista.delete(0, "end")
            for item in self.textos_guardados:
                lista.insert("end", item.get("nombre") or "(no name)")

        def mostrar(_evento=None):
            seleccion = lista.curselection()
            if not seleccion:
                vista.configure(text="")
                return
            texto = self.textos_guardados[seleccion[0]].get("texto", "")
            vista.configure(text=texto[:220])

        lista.bind("<<ListboxSelect>>", mostrar)

        def insertar():
            seleccion = lista.curselection()
            if not seleccion:
                vista.configure(text="Choose a text in the list first.")
                return
            texto = self.textos_guardados[seleccion[0]].get("texto", "")
            self._poner_texto(texto)
            self.escribir("Text from «My texts» in the box.")
            cerrar()

        def guardar_actual():
            antes = len(self.textos_guardados)
            self.guardar_texto(ventana)
            if len(self.textos_guardados) > antes:
                refrescar()
                vista.configure(
                    text=f"«{self.textos_guardados[-1]['nombre']}» saved."
                )

        def borrar():
            seleccion = lista.curselection()
            if not seleccion:
                vista.configure(text="Choose a text in the list first.")
                return
            self.textos_guardados.pop(seleccion[0])
            self._guardar_textos()
            refrescar()
            vista.configure(text="Text deleted.")

        def cerrar():
            ventana.destroy()
            self._ventana_textos = None

        botones = tk.Frame(marco, bg=TARJETA)
        botones.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(botones, text="Insert", command=insertar,
                   style="Acento.TButton").pack(side="right")
        ttk.Button(botones, text="Close", command=cerrar).pack(
            side="right", padx=(0, 8)
        )
        ttk.Button(botones, text="Delete", command=borrar).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(botones, text="Save this text",
                   command=guardar_actual).pack(side="left")
        ventana.protocol("WM_DELETE_WINDOW", cerrar)
        refrescar()

    def guardar_texto(self, padre=None):
        """Guarda el texto de la caja con un nombre, para usarlo otra vez."""
        texto = self._texto()
        if not texto:
            messagebox.showinfo("Empty text", "Write the post text first.")
            return
        nombre = simpledialog.askstring(
            "Save the text", "Name for this text:", parent=padre or self.raiz
        )
        if not nombre or not nombre.strip():
            return
        self.textos_guardados.append({"nombre": nombre.strip(), "texto": texto})
        self._guardar_textos()
        self.escribir(f"Text «{nombre.strip()}» saved in My texts.")

    def _cargar_textos(self):
        """Lee los textos guardados."""
        self.textos_guardados = []
        if not TEXTOS_FILE.exists():
            return
        try:
            datos = json.loads(TEXTOS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(datos, list):
            for item in datos:
                if isinstance(item, dict) and item.get("texto"):
                    self.textos_guardados.append(
                        {"nombre": str(item.get("nombre", "")),
                         "texto": str(item["texto"])}
                    )

    def _guardar_textos(self):
        """Guarda los textos en datos/textos.json."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            TEXTOS_FILE.write_text(
                json.dumps(self.textos_guardados, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as error:
            self.escribir(f"Could not save the texts: {error}")

    def abrir_textos_fotos(self):
        """Ventana para escribir un texto distinto a cada foto."""
        if not self.fotos:
            messagebox.showinfo("No photos", "Add photos first.")
            return
        if self._ventana_textos_fotos is not None:
            try:
                if self._ventana_textos_fotos.winfo_exists():
                    self._ventana_textos_fotos.lift()
                    self._ventana_textos_fotos.focus_force()
                    return
            except tk.TclError:
                pass
        ventana = tk.Toplevel(self.raiz)
        self._ventana_textos_fotos = ventana
        ventana.title("Text for each photo")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)

        marco = tk.Frame(ventana, bg=TARJETA, padx=18, pady=14)
        marco.pack(padx=14, pady=14, fill="both", expand=True)
        tk.Label(marco, text="TEXT FOR EACH PHOTO", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        self._linea_degradada(marco).pack(fill="x", pady=(6, 4))
        tk.Label(
            marco,
            text=("It works with «One photo per post». If a photo has no text, "
                  "the app uses the text of the main box."),
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 8), justify="left",
            anchor="w", wraplength=520,
        ).pack(fill="x", pady=(0, 8))

        alto_total = min(420, 60 * len(self.fotos) + 20)
        lienzo = tk.Canvas(marco, bg=TARJETA, highlightthickness=0, bd=0,
                           height=alto_total)
        barra = ttk.Scrollbar(marco, orient="vertical", command=lienzo.yview)
        lienzo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)
        dentro = tk.Frame(lienzo, bg=TARJETA)
        lienzo.create_window((0, 0), window=dentro, anchor="nw")

        cajas = {}
        for ruta in self.fotos:
            tk.Label(
                dentro, text=Path(ruta).name, bg=TARJETA, fg=TEXTO_SUAVE,
                font=(FUENTE, 8), anchor="w",
            ).pack(fill="x", pady=(4, 2))
            caja = tk.Text(
                dentro, height=2, width=56, wrap="word", bg=TARJETA_ALT,
                fg=TEXTO, insertbackground=TEXTO, relief="flat", bd=0,
                font=(FUENTE, 9), padx=6, pady=4,
            )
            caja.pack(fill="x")
            self._menu_de_texto(caja)
            if self.textos_fotos.get(ruta):
                caja.insert("1.0", self.textos_fotos[ruta])
            cajas[ruta] = caja

        def ajustar(_evento=None):
            lienzo.configure(scrollregion=lienzo.bbox("all"))

        dentro.bind("<Configure>", ajustar)

        def guardar():
            nuevos = {}
            for ruta, caja in cajas.items():
                texto = caja.get("1.0", "end-1c").strip()
                if texto:
                    nuevos[ruta] = texto
            self.textos_fotos = nuevos
            self.escribir(f"Own text for {len(nuevos)} photo(s).")
            if self.var_texto_ia.get() and self._foto_texto in self.fotos:
                self._mostrar_texto_foto(self._foto_texto, forzar=True)
            self._ventana_textos_fotos = None
            ventana.destroy()

        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(fill="x", pady=(10, 0))
        ttk.Button(botones, text="Save", command=guardar,
                   style="Acento.TButton").pack(side="right")
        ttk.Button(botones, text="Cancel", command=ventana.destroy).pack(
            side="right", padx=(0, 8)
        )
        barra_titulo_oscuro(ventana)

    # ----------------------------------------------------------------- cuenta
    def _nuevo_cliente(self):
        cliente = Client()
        cliente.delay_range = [1, 3]
        # La app compilada no tiene consola: el input() de instagrapi falla con
        # «lost sys.stdin». Los retos piden el codigo en la ventana.
        cliente.challenge_code_handler = self._codigo_de_reto
        cliente.change_password_handler = self._sin_cambio_de_clave
        perfil = self._leer_dispositivo()
        if perfil:
            self._aplicar_dispositivo(cliente, perfil)
        if SESSION_FILE.exists():
            try:
                cliente.load_settings(SESSION_FILE)
            except Exception as error:  # noqa: BLE001 - sesión dañada
                self._avisar("log", f"Warning: the saved session could not be read ({error}).")
        self._guardar_dispositivo(cliente)
        if self._transporte_simple:
            # El transporte con curl de instagrapi falla en algunos equipos
            # dentro de la app compilada. El simple usa requests.
            cliente.private_transport = "requests"
            cliente.settings["private_transport"] = "requests"
            cliente.settings["public_transport"] = "requests"
            try:
                cliente._configure_private_session_retry("requests")
            except Exception:  # noqa: BLE001 - sigue con el de reserva
                pass
        return cliente

    def _leer_dispositivo(self):
        """Lee la identidad del telefono guardada, o {} si no hay."""
        try:
            datos = json.loads(DEVICE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return datos if isinstance(datos, dict) else {}

    def _aplicar_dispositivo(self, cliente, perfil):
        """Pone en el cliente la identidad del telefono guardada."""
        try:
            if perfil.get("device_settings"):
                cliente.set_device(
                    perfil["device_settings"], hydrate_app_profile=True
                )
            if perfil.get("uuids"):
                cliente.set_uuids(perfil["uuids"])
            if perfil.get("user_agent"):
                cliente.set_user_agent(perfil["user_agent"])
            for campo in ("locale", "country", "country_code", "mid"):
                if perfil.get(campo):
                    setattr(cliente, campo, perfil[campo])
            if perfil.get("timezone_offset") is not None:
                cliente.set_timezone_offset(
                    int(perfil["timezone_offset"]),
                    timezone_name=perfil.get("timezone_name") or None,
                )
        except Exception:  # noqa: BLE001 - sin perfil sigue con uno nuevo
            pass

    def _guardar_dispositivo(self, cliente):
        """Guarda la identidad del telefono aparte de la sesion."""
        try:
            datos = {
                "device_settings": getattr(cliente, "device_settings", None),
                "uuids": {
                    "phone_id": cliente.phone_id,
                    "uuid": cliente.uuid,
                    "client_session_id": cliente.client_session_id,
                    "advertising_id": cliente.advertising_id,
                    "android_device_id": cliente.android_device_id,
                    "request_id": cliente.request_id,
                    "tray_session_id": cliente.tray_session_id,
                },
                "user_agent": getattr(cliente, "user_agent", ""),
                "locale": getattr(cliente, "locale", ""),
                "country": getattr(cliente, "country", ""),
                "country_code": getattr(cliente, "country_code", None),
                "timezone_offset": getattr(cliente, "timezone_offset", None),
                "timezone_name": getattr(cliente, "timezone_name", ""),
                "mid": getattr(cliente, "mid", ""),
            }
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            DEVICE_FILE.write_text(
                json.dumps(datos, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:  # noqa: BLE001 - el perfil es opcional
            pass

    def _codigo_de_reto(self, usuario="", eleccion=None):
        """Pide en la ventana el codigo de un reto de Instagram.

        instagrapi la llama desde su hilo. Pide el dialogo a la ventana,
        espera el codigo y lo devuelve. Si se cancela, devuelve "".
        """
        self._avisar("log", "Instagram asked for a verification code.")
        espera = {"evento": threading.Event(), "valor": ""}
        self._reto_espera = espera
        self._avisar("dos_pasos", None)
        espera["evento"].wait(600)
        self._reto_espera = None
        return espera["valor"]

    def _sin_cambio_de_clave(self, usuario=""):
        """No pide una contrasena nueva por consola: avisa en la ventana."""
        raise ChallengeRequired(
            "Instagram asked to change the password. Change it on the "
            "Instagram app or website, then try again."
        )

    def _plegar_cuenta(self, usuario):
        """Deja la seccion de cuenta en una linea si ya hay sesion."""
        self.formulario_cuenta.pack_forget()
        self.etiqueta_conectada.configure(text=f"Connected as @{usuario}")
        self.fila_cuenta_conectada.pack(fill="x")

    def _cambiar_cuenta(self):
        """Vuelve a mostrar el usuario y la contrasena."""
        self.fila_cuenta_conectada.pack_forget()
        self.formulario_cuenta.pack(fill="x")
        self.entrada_usuario.focus_set()

    def _espera_conectar_restante(self):
        """Segundos que faltan para poder pulsar «Connect» otra vez."""
        hasta = getattr(self, "_conectar_espera_hasta", 0.0)
        return max(0, math.ceil(hasta - time.monotonic()))

    def _iniciar_espera_conectar(self):
        """Espera tras un error de verificacion para proteger la cuenta."""
        self._conectar_espera_hasta = time.monotonic() + ESPERA_VERIFICACION
        self.escribir(
            f"Wait {ESPERA_VERIFICACION} s before you press «Connect» "
            "again. This protects your account."
        )
        try:
            self.boton_conectar.configure(state="disabled")
        except tk.TclError:
            pass
        self.estado(
            f"Wait {ESPERA_VERIFICACION} s before you press «Connect» again.",
            AVISO,
        )
        self._actualizar_espera_conectar()

    def _actualizar_espera_conectar(self):
        """Baja la cuenta y vuelve a activar «Connect» al terminar."""
        identificador = getattr(self, "_id_espera_conectar", None)
        self._id_espera_conectar = None
        if identificador is not None:
            try:
                self.raiz.after_cancel(identificador)
            except tk.TclError:
                pass
        restante = self._espera_conectar_restante()
        if restante > 0:
            if not self.ocupado:
                try:
                    self.boton_conectar.configure(state="disabled")
                    self.estado(
                        f"Wait {restante} s before you press «Connect» "
                        "again.",
                        AVISO,
                    )
                except tk.TclError:
                    return
            try:
                self._id_espera_conectar = self.raiz.after(
                    1000, self._actualizar_espera_conectar
                )
            except tk.TclError:
                self._id_espera_conectar = None
            return
        if not self.ocupado:
            try:
                self.boton_conectar.configure(state="normal")
                self.estado("You can press «Connect» again.", AVISO)
            except tk.TclError:
                pass
        self.escribir("You can press «Connect» again.")

    def conectar(self, codigo="", solo_sesion=False):
        if self.ocupado:
            # Ya hay una conexion en curso: no se abre otra a la vez.
            return
        restante = self._espera_conectar_restante()
        if restante > 0:
            # Error de verificacion reciente: espera antes de probar otra vez.
            try:
                self.estado(
                    f"Wait {restante} s before you press «Connect» again.",
                    AVISO,
                )
            except tk.TclError:
                pass
            return
        usuario = self.entrada_usuario.get().strip()
        clave = self.entrada_clave.get()
        if solo_sesion and not SESSION_FILE.exists():
            solo_sesion = False
        if not usuario and not SESSION_FILE.exists():
            messagebox.showinfo(
                "Missing account", "Type your Instagram username and password."
            )
            return
        if not usuario and SESSION_FILE.exists():
            usuario = ""
        if (not solo_sesion and usuario and not clave
                and usuario != self.cuenta_activa):
            messagebox.showinfo(
                "Missing password",
                f"Type the password of @{usuario} to connect that account.",
                parent=self.raiz,
            )
            return
        if (usuario and self.cuenta_activa and usuario != self.cuenta_activa
                and (solo_sesion or clave)):
            # Otra cuenta: guarda la actual antes de tocar sus archivos.
            self._guardar_cuenta_actual()

        self._poner_ocupado(True, "Connecting to Instagram...")
        self._en_hilo(
            lambda: self._tarea_conectar(usuario, clave, codigo, solo_sesion)
        )

    def _tarea_conectar(self, usuario, clave, codigo, solo_sesion=False):
        try:
            self._conectar_con(usuario, clave, codigo, solo_sesion)
        except _ERROR_CONEXION_IG as error:
            if self._transporte_simple:
                raise error
            self._transporte_simple = True
            self._avisar("log", "Retrying the connection the simple way...")
            self._conectar_con(usuario, clave, codigo, solo_sesion)

    def _conectar_con(self, usuario, clave, codigo, solo_sesion=False):
        cliente = self._nuevo_cliente()
        nombre = usuario
        if solo_sesion and SESSION_FILE.exists():
            # Al abrir la app se usa la sesion guardada: no se inicia sesion
            # otra vez con la contrasena.
            self._avisar("log", "Checking the saved session...")
            try:
                nombre = cliente.account_info().username
            except LoginRequired:
                # La sesion guardada ya no sirve. La app no prueba la
                # contrasena sola: la persona pulsa «Connect» una vez.
                self._avisar("sesion_vencida", None)
                return
        elif usuario and clave:
            self._avisar("log", f"Signing in as @{usuario}...")
            cliente.login(usuario, clave, verification_code=codigo)
            self._avisar(
                "log",
                "Instagram can email you about a new session on a Pixel 8 "
                "Pro phone. That phone is LightSeeAI, not another person.",
            )
        else:
            self._avisar("log", "Checking the saved session...")
            nombre = cliente.account_info().username

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        cliente.dump_settings(SESSION_FILE)
        guardada = nombre if solo_sesion else usuario
        if guardada and self.var_recordar.get():
            USER_FILE.write_text(guardada, encoding="utf-8")
        elif guardada:
            USER_FILE.unlink(missing_ok=True)

        if usuario and not solo_sesion:
            if clave and self.var_recordar.get() and self.var_recordar_clave.get():
                self._guardar_clave(clave)
            else:
                PASSWORD_FILE.unlink(missing_ok=True)

        if guardada and guardada != self.cuenta_activa:
            # Cuenta nueva o ya guardada: sus fotos, textos y cola mandan.
            self._materializar_cuenta(guardada, conservar_sesion=True)
        self.cliente = cliente
        self.cuenta = getattr(cliente, "username", "") or nombre
        self._avisar("conectado", self.cuenta)

    def _preguntar_exportacion(self, marcadas):
        """Pide la calidad del JPG y si exporta solo las fotos marcadas.

        Devuelve (calidad, solo_marcadas), o None si se cancela.
        """
        ventana = tk.Toplevel(self.raiz)
        ventana.title("Export JPG")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.resizable(False, False)
        marco = tk.Frame(ventana, bg=TARJETA, padx=20, pady=16)
        marco.pack(padx=14, pady=14)
        tk.Label(marco, text="Export JPG", bg=TARJETA, fg=TEXTO,
                 font=(FUENTE, 12, "bold")).pack(anchor="w")
        tk.Label(
            marco,
            text="Choose the quality of the JPG files and which photos to save.",
            bg=TARJETA, fg=TEXTO_SUAVE, font=(FUENTE, 9), justify="left",
            wraplength=380,
        ).pack(anchor="w", pady=(4, 0))
        fila_calidad = tk.Frame(marco, bg=TARJETA)
        fila_calidad.pack(fill="x", pady=(12, 0))
        tk.Label(fila_calidad, text="JPG quality", bg=TARJETA, fg=TEXTO,
                 font=(FUENTE, 9)).pack(side="left")
        var_calidad = tk.DoubleVar(value=float(self.export_calidad))
        etiqueta_calidad = tk.Label(
            fila_calidad, text=str(self.export_calidad), bg=TARJETA, fg=TEXTO,
            width=4, anchor="e", font=(FUENTE, 9),
        )

        def cambiar_calidad(_valor=None):
            valor = _numero_ajuste(var_calidad.get(), 50, 100, 92)
            etiqueta_calidad.configure(text=str(valor))

        escala = tk.Scale(
            fila_calidad, from_=50, to=100, resolution=1,
            orient="horizontal", variable=var_calidad, showvalue=0,
            length=190, width=12, sliderlength=16, sliderrelief="flat",
            bg=ACENTO_CLARO, fg=TEXTO, troughcolor="#060d18", bd=0,
            highlightthickness=0, activebackground=ACENTO_CLARO,
            command=cambiar_calidad,
        )
        escala.pack(side="left", padx=(10, 6))
        etiqueta_calidad.pack(side="left")
        var_marcadas = tk.BooleanVar(value=False)
        casilla = self._casilla(
            marco,
            f"Only the marked photos ({marcadas} of {len(self.fotos)})",
            var_marcadas,
        )
        casilla.pack(anchor="w", pady=(10, 0))
        if not marcadas:
            casilla.configure(state="disabled")
        botones = tk.Frame(marco, bg=TARJETA)
        botones.pack(fill="x", pady=(14, 0))
        resultado = {"valor": None}

        def aceptar():
            resultado["valor"] = (
                _numero_ajuste(var_calidad.get(), 50, 100, 92),
                bool(var_marcadas.get()) if marcadas else False,
            )
            ventana.destroy()

        ttk.Button(
            botones, text="Cancel", command=ventana.destroy
        ).pack(side="right")
        ttk.Button(
            botones, text="Export…", command=aceptar, style="Acento.TButton"
        ).pack(side="right", padx=(0, 8))
        ventana.protocol("WM_DELETE_WINDOW", ventana.destroy)
        barra_titulo_oscuro(ventana)
        ventana.update_idletasks()
        ancho = ventana.winfo_reqwidth()
        alto = ventana.winfo_reqheight()
        x = self.raiz.winfo_rootx() + max(
            0, (self.raiz.winfo_width() - ancho) // 2
        )
        y = self.raiz.winfo_rooty() + max(
            0, (self.raiz.winfo_height() - alto) // 3
        )
        x = min(max(0, x), max(0, self.raiz.winfo_screenwidth() - ancho))
        y = min(max(0, y), max(0, self.raiz.winfo_screenheight() - alto - 40))
        ventana.geometry(f"+{x}+{y}")
        try:
            ventana.grab_set()
        except tk.TclError:
            pass
        ventana.focus_set()
        self.raiz.wait_window(ventana)
        return resultado["valor"]

    # --------------------------------------------------------------- publicar
    def exportar_fotos(self):
        """Guarda las fotos terminadas de la lista como JPG en una carpeta.

        Usa el mismo marco, la misma firma y la misma edición que la
        publicación: lo que guarda es la foto que se subiría.
        """
        if self.ocupado:
            messagebox.showinfo(
                "Export",
                "A post is running. Wait for it to finish, then export.",
                parent=self.raiz,
            )
            return
        if not self.fotos:
            messagebox.showinfo("No photos", "Add photos first.")
            return
        firma = self.entrada_firma.get().strip() if self.var_firma.get() else ""
        if self.var_firma.get() and not firma and not self._logo_firma():
            messagebox.showinfo(
                "Missing signature",
                "Type the signature text, choose a logo image or uncheck the box.",
            )
            return
        seleccion = self._indices_lista()
        opciones = self._preguntar_exportacion(len(seleccion))
        if opciones is None:
            return
        calidad, solo_marcadas = opciones
        self.export_calidad = calidad
        self._guardar_ajustes()
        if solo_marcadas:
            rutas = [
                self.fotos[indice] for indice in seleccion
                if 0 <= indice < len(self.fotos)
            ]
        else:
            rutas = list(self.fotos)
        if not rutas:
            messagebox.showinfo(
                "Export", "Mark at least one photo in the list first.",
                parent=self.raiz,
            )
            return
        carpeta = filedialog.askdirectory(
            parent=self.raiz, title="Export photos to a folder"
        )
        if not carpeta:
            return
        borde = self.var_borde.get()
        posicion = self._posicion()
        estilo = self._estilo_firma()
        # Los controles de Tk se leen aquí; el hilo solo recibe copias.
        trabajos = [
            (ruta, dict(self._parametros_foto(ruta))) for ruta in rutas
        ]
        self._poner_ocupado(
            True, f"Exporting {len(trabajos)} photo(s) to {carpeta}..."
        )

        def tarea():
            total = len(trabajos)
            hechas = 0
            fallidas = 0
            for numero, (ruta, parametros) in enumerate(trabajos, start=1):
                nombre = Path(ruta).name
                self._avisar(
                    "avance", f"Exporting photo {numero} of {total}: {nombre}"
                )
                try:
                    destino = preparar_foto(
                        ruta, carpeta, borde, firma, posicion, estilo,
                        calidad=calidad, **parametros,
                    )
                    hechas += 1
                    self._avisar("log", f"Exported {Path(destino).name}.")
                except Exception as error:  # noqa: BLE001 - sigue con la siguiente
                    fallidas += 1
                    self._avisar(
                        "log", f"Could not export {nombre}: {error}"
                    )
            self._avisar("exportado", (carpeta, hechas, fallidas))

        self._en_hilo(tarea)

    def publicar(self, solo_fallidas=False):
        if self.cliente is None:
            messagebox.showinfo("No account", "Press «Connect» first.")
            return
        if not self.fotos:
            messagebox.showinfo("No photos", "Add at least one photo.")
            return
        if self.var_hashtags.get() and not self.var_hashtags_comentario.get():
            self._agregar_hashtags()
        if self.var_camara.get():
            self._agregar_camara()
        self._guardar_texto_caja()
        texto = self._texto_del_post()
        if len(texto) > MAX_TEXTO:
            messagebox.showinfo(
                "Text too long",
                f"Instagram accepts up to {MAX_TEXTO} characters in the text.",
            )
            return
        destino = self.var_destino.get()
        fotos = list(self.fotos)
        if solo_fallidas:
            fotos = [
                ruta for ruta in fotos
                if self._clave_ruta(ruta) in self.fallidas
            ]
            if not fotos:
                self.descartar_fallos()
                return
        borde = self.var_borde.get()
        firma = self.entrada_firma.get().strip() if self.var_firma.get() else ""
        if self.var_firma.get() and not firma and not self._logo_firma():
            messagebox.showinfo(
                "Missing signature",
                "Type the signature text, choose a logo image or uncheck the box.",
            )
            return
        if destino == "reel":
            if any(es_video(r) for r in fotos):
                messagebox.showinfo(
                    "Photo reel",
                    "The photo reel only works with photos. Remove the videos "
                    "or choose another destination.",
                )
                return
            max_fotos = int(90 // SEGUNDOS_FOTO_REEL)
            if len(fotos) > max_fotos:
                messagebox.showinfo(
                    "Photo reel",
                    "Instagram Reels take up to 90 seconds. With "
                    f"{SEGUNDOS_FOTO_REEL:g} seconds each, choose "
                    f"{max_fotos} photos or less, or another destination.",
                )
                return
        posicion = self._posicion()
        estilo = self._estilo_firma()
        pausa = self._leer_pausa()
        dias = self._pausa_es_dias(pausa)
        if destino == "historia" and len(fotos) > 1:
            if dias:
                self.escribir(
                    f"{len(fotos)} stories: one each day at "
                    f"{pausa['hora']:02d}:00."
                )
            else:
                self.escribir("Only the first photo goes to the story.")
        if destino == "separadas" and len(fotos) < 2:
            self.escribir("With one photo there is no pause: it goes to the profile.")
        if destino == "separadas" and self.textos_fotos:
            self.escribir(
                f"{len(self.textos_fotos)} photo(s) have their own text."
            )
        if destino == "feed" and len(fotos) > MAX_CARRUSEL:
            grupos = (len(fotos) + MAX_CARRUSEL - 1) // MAX_CARRUSEL
            cola = (
                f"one each day at {pausa['hora']:02d}:00"
                if dias else f"{pausa['valor']} minute(s) between them"
            )
            self.escribir(
                f"{len(fotos)} photos: {grupos} carousels of {MAX_CARRUSEL} "
                f"photos or less, {cola}."
            )

        self._mostrar_revision(
            destino, fotos, texto, borde, firma, posicion, estilo, pausa
        )

    def _resumen_destino(self, destino, fotos, pausa):
        """Frase que dice qué va a salir."""
        dias = self._pausa_es_dias(pausa)
        cada_dia = f"one each day at {pausa['hora']:02d}:00"
        minutos = pausa["valor"]
        if destino == "reel":
            musica = self._musica_elegida()
            cual = f"Music: {musica}." if musica else "No music."
            return (
                f"Reel: {len(fotos)} photo(s) in one video, "
                f"{SEGUNDOS_FOTO_REEL:g} s each. {cual}"
            )
        if destino == "historia":
            if dias and len(fotos) > 1:
                return f"Story: {len(fotos)} stories, {cada_dia}."
            extra = "" if len(fotos) == 1 else " The first photo only."
            return f"Story: 1 photo.{extra}"
        if destino == "separadas" and len(fotos) > 1:
            cola = cada_dia if dias else f"{minutos} minute(s) between them"
            return f"One photo per post: {len(fotos)} posts, {cola}."
        if destino == "feed" and len(fotos) > MAX_CARRUSEL:
            grupos = (len(fotos) + MAX_CARRUSEL - 1) // MAX_CARRUSEL
            cola = cada_dia if dias else f"{minutos} minute(s) between them"
            return (
                f"Carousel: {len(fotos)} photos in {grupos} carousels of "
                f"{MAX_CARRUSEL} or less, {cola}."
            )
        if len(fotos) == 1:
            return "One photo in one post."
        return f"Carousel: {len(fotos)} photos in one post."

    def _mostrar_revision(self, destino, fotos, texto, borde, firma, posicion,
                          estilo, pausa):
        """Ventana con el texto final y la primera foto, antes de enviar."""
        if self._ventana_revision is not None:
            try:
                if self._ventana_revision.winfo_exists():
                    self._ventana_revision.deiconify()
                    self._ventana_revision.lift()
                    self._ventana_revision.focus_force()
                    return
            except tk.TclError:
                pass

        ventana = tk.Toplevel(self.raiz)
        self._ventana_revision = ventana
        ventana.title("Review before posting")
        ventana.configure(bg=FONDO)
        ventana.transient(self.raiz)
        ventana.resizable(False, False)

        marco = tk.Frame(ventana, bg=TARJETA, padx=20, pady=16)
        marco.pack(padx=14, pady=14, fill="both", expand=True)
        tk.Label(marco, text="REVIEW BEFORE POSTING", bg=TARJETA, fg=CIAN,
                 font=(FUENTE, 8, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        self._linea_degradada(marco).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(6, 12)
        )

        caja = tk.Frame(
            marco, bg=TARJETA_ALT, width=300, height=360,
            highlightthickness=1, bd=0,
            highlightbackground=mezclar(CIAN, FONDO, 0.55),
        )
        caja.grid(row=2, column=0, sticky="n")
        caja.pack_propagate(False)
        lienzo = tk.Label(
            caja, bg=TARJETA_ALT, fg=TEXTO_SUAVE, justify="center",
            text="Could not open\nthe first photo", font=(FUENTE, 10),
        )
        lienzo.pack(fill="both", expand=True)
        try:
            parametros = self._parametros_foto(fotos[0])
            with Image.open(fotos[0]) as original:
                imagen = ajustar_imagen(
                    original, borde, **parametros
                )
            imagen.thumbnail((296, 356), Image.Resampling.LANCZOS)
            imagen = dibujar_firma(imagen, firma, posicion, estilo)
            ventana.foto_revision = ImageTk.PhotoImage(imagen)
            lienzo.configure(image=ventana.foto_revision, text="")
        except (OSError, UnidentifiedImageError, ValueError):
            pass
        tk.Label(
            marco, text=f"First photo: {Path(fotos[0]).name}", bg=TARJETA,
            fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
        ).grid(row=3, column=0, sticky="w", pady=(8, 0))

        derecho = tk.Frame(marco, bg=TARJETA)
        derecho.grid(row=2, column=1, rowspan=2, sticky="nsew", padx=(16, 0))
        tk.Label(
            derecho, text=self._resumen_destino(destino, fotos, pausa),
            bg=TARJETA, fg=TEXTO, font=(FUENTE, 9), justify="left",
            anchor="w", wraplength=380,
        ).pack(fill="x")
        tk.Label(
            derecho, text=f"Text: {len(texto)} / {MAX_TEXTO}", bg=TARJETA,
            fg=TEXTO_SUAVE, font=(FUENTE, 8), anchor="w",
        ).pack(fill="x", pady=(6, 4))
        caja_texto = ScrolledText(
            derecho, height=13, width=46, wrap="word", bg=TARJETA_ALT,
            fg=TEXTO, relief="flat", bd=0, font=(FUENTE, 10), padx=8, pady=6,
        )
        caja_texto.pack(fill="both", expand=True)
        caja_texto.insert("1.0", texto or "(no text)")
        caja_texto.configure(state="disabled")

        def cerrar(aviso=True):
            try:
                ventana.grab_release()
            except tk.TclError:
                pass
            self._ventana_revision = None
            ventana.destroy()
            if aviso:
                self.escribir("Review closed. Nothing was posted.")
                self.estado(
                    "Review closed. Change what you want and press «Publish» again.",
                    "#555",
                )

        def enviar():
            cerrar(aviso=False)
            self._enviar(destino, fotos, texto, borde, firma, posicion,
                         estilo, pausa)

        botones = tk.Frame(marco, bg=TARJETA)
        botones.grid(row=4, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(botones, text="Post", command=enviar,
                   style="Acento.TButton").pack(side="right")
        ttk.Button(botones, text="Back", command=cerrar).pack(
            side="right", padx=(0, 8)
        )
        ventana.protocol("WM_DELETE_WINDOW", cerrar)
        barra_titulo_oscuro(ventana)
        try:
            ventana.grab_set()
        except tk.TclError:
            pass

    def _enviar(self, destino, fotos, texto, borde, firma, posicion, estilo,
                pausa, auto=False):
        """Manda el post, después de la revisión."""
        self.detener.clear()
        self._destino_tanda = destino
        self._comentario_tanda = self._comentario_post()
        self._video_corte = self._leer_corte_video()
        self._video_marco = {
            "tipo": marco_efectivo(
                self.var_marco_tipo.get(), self.var_polaroid.get()
            ),
            "grosor": self._grosor_marco(),
            "color": self._color_borde(),
        }
        self._video_edicion = {
            ruta: self._transformacion(ruta)
            for ruta in fotos if es_video(ruta)
        }
        self._video_musica = self._musica_elegida()
        self._video_vol_musica = self._volumen_musica()
        self._video_vol_original = self._volumen_original()
        if destino == "reel":
            self._reel_parametros = {
                ruta: dict(self._parametros_foto(ruta))
                for ruta in fotos if not es_video(ruta)
            }
            self._reel_fondo = self._fondo_reel(borde)
        if not auto:
            self._limpiar_fallidas()
        self._guardar_ajustes()
        self._poner_ocupado(True, "Publishing...")
        self.boton_detener.configure(state="normal")
        dias = self._pausa_es_dias(pausa)
        if len(fotos) > 1 and (
            destino == "separadas"
            or (destino == "historia" and dias)
        ):
            if dias:
                self.escribir(
                    f"Batch: {len(fotos)} posts, one each day at "
                    f"{pausa['hora']:02d}:00. Keep the app open."
                )
            else:
                self.escribir(
                    f"Batch: {len(fotos)} photos, one by one, with "
                    f"{pausa['valor']} minute(s) between them."
                )
        def tarea():
            try:
                self._tarea_publicar(
                    fotos, texto, destino, borde, firma, posicion, pausa,
                    estilo,
                )
            except Detenido:
                raise
            except TwoFactorRequired:
                raise
            except Exception as error:  # noqa: BLE001 - se avisa como fallo
                self._avisar("log", "ERROR: " + mensaje_claro(error))
                self._avisar("detalle", traceback.format_exc())
                self._avisar(
                    "fallo",
                    {
                        "rutas": list(fotos),
                        "motivo": self._motivo_fallo(error),
                        "auto": auto,
                    },
                )

        self._en_hilo(tarea)

    def _comprobar_sesion(self):
        """Pregunta a Instagram si la sesión sigue viva.

        Devuelve «bien», «caducada» o «sin_red».
        """
        if self.cliente is None:
            return "caducada"
        try:
            self.cliente.get_timeline_feed()
        except (LoginRequired, ChallengeRequired, BadPassword):
            return "caducada"
        except Exception:  # noqa: BLE001 - red caída u otro fallo
            return "sin_red"
        return "bien"

    def _tarea_publicar(self, fotos, texto, destino, borde, firma, posicion,
                        pausa, estilo=None):
        carpeta = tempfile.mkdtemp(prefix="ig_fotos_")
        try:
            if firma:
                texto_posicion = POSICION_TEXTO.get(posicion, posicion)
                self._avisar("log", f"Signature on the photos: «{firma}» ({texto_posicion}).")
            else:
                self._avisar("log", "No signature on the photos.")
            if not borde:
                self._avisar("log", "White border off: photos are cropped at the center.")

            if destino == "reel":
                self._publicar_reel_fotos(
                    fotos, texto, borde, firma, posicion, pausa, carpeta, estilo
                )
                return

            videos = [r for r in fotos if es_video(r)]
            if videos and destino in ("feed", "separadas"):
                hechas_v, total_v, fallidas_v = self._publicar_videos(
                    videos, texto, borde, firma, posicion, pausa, carpeta, estilo
                )
                fotos = [r for r in fotos if not es_video(r)]
                if not fotos:
                    resumen = f"{hechas_v} of {total_v} reel(s) posted."
                    if fallidas_v:
                        resumen += f" {fallidas_v} failed."
                    self._avisar("publicado", "")
                    self._avisar("resumen", resumen)
                    return

            dias = self._pausa_es_dias(pausa)
            largo = (
                (destino == "separadas" and len(fotos) > 1)
                or (destino == "feed" and len(fotos) > MAX_CARRUSEL)
                or (destino == "historia" and dias and len(fotos) > 1)
            )
            if largo:
                self._avisar(
                    "estado",
                    "Checking the Instagram session before the batch...",
                )
                estado_sesion = self._comprobar_sesion()
                if estado_sesion != "bien":
                    self._avisar("sesion", (estado_sesion, list(fotos)))
                    return
                self._avisar(
                    "log", "The session is still good: the batch starts."
                )

            if destino == "separadas" and len(fotos) > 1:
                self._publicar_una_por_una(
                    fotos, texto, borde, firma, posicion, pausa, carpeta, estilo
                )
                return

            if destino == "historia" and dias and len(fotos) > 1:
                self._publicar_una_por_una(
                    fotos, texto, borde, firma, posicion, pausa, carpeta, estilo,
                    historias=True,
                )
                return

            if destino == "feed" and len(fotos) > MAX_CARRUSEL:
                self._publicar_carruseles(
                    fotos, texto, borde, firma, posicion, pausa, carpeta, estilo
                )
                return

            if not self._esperar_tope():
                raise Detenido()
            if destino == "historia" and es_video(fotos[0]):
                self._publicar_una_por_una(
                    fotos[:1], texto, borde, firma, posicion, pausa, carpeta,
                    estilo, historias=True,
                )
                return
            listas = []
            for ruta in (fotos[:1] if destino == "historia" else fotos):
                self._avisar("log", f"Preparing {Path(ruta).name}...")
                listas.append(
                    preparar_foto(
                        ruta, carpeta, borde, firma, posicion, estilo,
                        **self._parametros_foto(ruta),
                    )
                )

            if destino == "historia":
                self._avisar("log", "Posting to the story...")
                resultado = self._intentar(
                    lambda: self.cliente.photo_upload_to_story(listas[0], texto),
                    "Story upload",
                )
                enlace = str(getattr(resultado, "pk", "") or "")
                self._avisar("publicadas", (fotos[:1], enlace))
                self._avisar("posthecho", (enlace, enlace, 1))
                self._avisar("log", "Story posted.")
            elif len(listas) == 1:
                self._avisar("log", "Posting the photo to the profile...")
                resultado = self._intentar(
                    lambda: self.cliente.photo_upload(listas[0], texto),
                    "Photo upload",
                )
                codigo = str(getattr(resultado, "code", "") or "")
                pk = str(getattr(resultado, "pk", "") or "")
                enlace = codigo or pk
                self._avisar("publicadas", (fotos, enlace))
                self._avisar("posthecho", (codigo, pk, 1))
                self._avisar("log", f"Photo posted. Code: {enlace}")
                self._comentar_post(resultado)
                self._guardar_ejemplo_voz(texto)
            else:
                self._avisar("log", f"Posting {len(listas)} photos to the profile...")
                resultado = self._intentar(
                    lambda: self.cliente.album_upload(listas, texto),
                    "Carousel upload",
                )
                codigo = str(getattr(resultado, "code", "") or "")
                pk = str(getattr(resultado, "pk", "") or "")
                enlace = codigo or pk
                self._avisar("publicadas", (fotos, enlace))
                self._avisar("posthecho", (codigo, pk, len(fotos)))
                self._avisar("log", f"Carousel posted. Code: {enlace}")
                self._comentar_post(resultado)
                self._guardar_ejemplo_voz(texto)

            self._avisar("publicado", str(enlace))
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)

    def _publicar_una_por_una(self, fotos, texto, borde, firma, posicion, pausa,
                              carpeta, estilo=None, historias=False):
        """Publica cada foto (o historia) aparte, con la pausa elegida."""
        total = len(fotos)
        hechas = 0
        fallidas = 0
        rutas_fallidas = []
        motivo = ""
        segundos_post = 0.0
        que = "Story" if historias else "Photo"
        for numero, ruta in enumerate(fotos, start=1):
            if self.detener.is_set():
                self._avisar("log", "Batch stopped by you.")
                break
            if not self._esperar_tope():
                self._avisar("log", "Batch stopped by you.")
                break

            nombre = Path(ruta).name
            propia = self.textos_fotos.get(ruta)
            texto_foto = propia if propia is not None else texto
            if self.var_camara.get():
                datos = datos_camara(ruta, self.var_gps.get())
                if datos and datos not in (texto_foto or ""):
                    texto_foto = f"{texto_foto}\n\n{datos}".strip()[:MAX_TEXTO]
            promedio = segundos_post / (numero - 1) if numero > 1 else 0.0
            self._aviso_avance(
                f"Photo {numero} of {total}: {nombre}",
                pausa, total - numero, promedio,
            )
            antes = time.time()
            try:
                if historias and es_video(ruta):
                    archivo = self._preparar_video_archivo(
                        ruta, carpeta, borde, firma, posicion, estilo
                    )
                else:
                    archivo = preparar_foto(
                        ruta, carpeta, borde, firma, posicion, estilo,
                        **self._parametros_foto(ruta),
                    )
                self._avisar("log", f"Posting {nombre}...")
                if historias and es_video(ruta):
                    subir = lambda: self.cliente.video_upload_to_story(
                        archivo, texto_foto
                    )
                elif historias:
                    subir = lambda: self.cliente.photo_upload_to_story(
                        archivo, texto_foto
                    )
                else:
                    subir = lambda: self.cliente.photo_upload(
                        archivo, texto_foto
                    )
                resultado = self._intentar(subir, f"{que} {numero} of {total}")
                codigo = str(getattr(resultado, "code", "") or "")
                pk = str(getattr(resultado, "pk", "") or "")
                hechas += 1
                self._avisar(
                    "log", f"{que} {numero} posted. Code: {codigo or pk}"
                )
                self._avisar("publicada", (ruta, codigo or pk))
                self._avisar("posthecho", (codigo, pk, 1))
                if not historias:
                    self._comentar_post(resultado)
                    self._guardar_ejemplo_voz(texto_foto)
                archivo.unlink(missing_ok=True)
            except Detenido:
                self._avisar("log", "Batch stopped by you.")
                break
            except Exception as error:  # noqa: BLE001 - sigue con la siguiente
                fallidas += 1
                rutas_fallidas.append(ruta)
                motivo = self._motivo_fallo(error)
                self._avisar(
                    "log", f"Could not post {nombre}: {mensaje_claro(error)}"
                )
            segundos_post += time.time() - antes

            if numero >= total:
                break
            if self.detener.is_set():
                self._avisar("log", "Batch stopped by you.")
                break

            if not self._pausa_entre(
                que.lower(), numero, total, pausa, total - numero,
                segundos_post / numero,
            ):
                break

        if rutas_fallidas:
            self._avisar(
                "fallo", {"rutas": rutas_fallidas, "motivo": motivo}
            )
        unidad = "stories" if historias else "photos"
        resumen = f"{hechas} of {total} {unidad} posted."
        if fallidas:
            resumen += f" {fallidas} failed."
        if self.detener.is_set():
            resumen += " Batch stopped before the end."
        self._avisar("publicado", "")
        self._avisar("resumen", resumen)

    def _publicar_carruseles(self, fotos, texto, borde, firma, posicion, pausa,
                             carpeta, estilo=None):
        """Publica la lista en carruseles de 10 fotos como mucho.

        Las fotos que sobran van en un carrusel nuevo, en el orden de la lista.
        """
        grupos = [
            fotos[inicio:inicio + MAX_CARRUSEL]
            for inicio in range(0, len(fotos), MAX_CARRUSEL)
        ]
        total = len(grupos)
        hechas = 0
        fallidas = 0
        fotos_hechas = 0
        rutas_fallidas = []
        motivo = ""
        segundos_post = 0.0
        for numero, grupo in enumerate(grupos, start=1):
            if self.detener.is_set():
                self._avisar("log", "Batch stopped by you.")
                break

            if not self._esperar_tope():
                self._avisar("log", "Batch stopped by you.")
                break

            promedio = segundos_post / (numero - 1) if numero > 1 else 0.0
            self._aviso_avance(
                f"Carousel {numero} of {total}: {len(grupo)} photo(s)",
                pausa, total - numero, promedio,
            )
            archivos = []
            antes = time.time()
            try:
                for ruta in grupo:
                    self._avisar("log", f"Preparing {Path(ruta).name}...")
                    archivos.append(
                        preparar_foto(
                            ruta, carpeta, borde, firma, posicion, estilo,
                            **self._parametros_foto(ruta),
                        )
                    )
                self._avisar(
                    "log",
                    f"Posting carousel {numero} of {total} with "
                    f"{len(archivos)} photos...",
                )
                resultado = self._intentar(
                    lambda: self.cliente.album_upload(archivos, texto),
                    f"Carousel {numero} of {total}",
                )
                codigo = str(getattr(resultado, "code", "") or "")
                pk = str(getattr(resultado, "pk", "") or "")
                hechas += 1
                fotos_hechas += len(grupo)
                self._avisar(
                    "log", f"Carousel {numero} posted. Code: {codigo or pk}"
                )
                self._avisar("publicadas", (grupo, codigo or pk))
                self._avisar("posthecho", (codigo, pk, len(grupo)))
                self._comentar_post(resultado)
                self._guardar_ejemplo_voz(texto)
                for archivo in archivos:
                    archivo.unlink(missing_ok=True)
            except Detenido:
                self._avisar("log", "Batch stopped by you.")
                break
            except Exception as error:  # noqa: BLE001 - sigue con el siguiente
                fallidas += 1
                rutas_fallidas.extend(grupo)
                motivo = self._motivo_fallo(error)
                self._avisar(
                    "log",
                    f"Could not post carousel {numero}: {mensaje_claro(error)}",
                )
            segundos_post += time.time() - antes

            if numero >= total:
                break
            if self.detener.is_set():
                self._avisar("log", "Batch stopped by you.")
                break

            if not self._pausa_entre(
                "carousel", numero, total, pausa, total - numero,
                segundos_post / numero,
            ):
                break

        if rutas_fallidas:
            self._avisar(
                "fallo", {"rutas": rutas_fallidas, "motivo": motivo}
            )
        resumen = f"{fotos_hechas} photos in {hechas} carousel(s) posted."
        if fallidas:
            resumen += f" {fallidas} carousel(s) failed."
        if self.detener.is_set():
            resumen += " Batch stopped before the end."
        self._avisar("publicado", "")
        self._avisar("resumen", resumen)

    @staticmethod
    def _texto_tiempo(segundos):
        """Duración en palabras cortas: «about 35 min»."""
        minutos = int(round(segundos / 60.0))
        if minutos < 1:
            return "less than 1 min"
        if minutos < 60:
            return f"about {minutos} min"
        horas, resto = divmod(minutos, 60)
        if not resto:
            return f"about {horas} h"
        return f"about {horas} h {resto} min"

    def _pausa_entre(self, que, numero, total, pausa, pausas, promedio):
        """Espera lo que toca entre un post y el siguiente. False si Stop."""
        segundos = self._segundos_pausa(pausa)
        if self._pausa_es_dias(pausa):
            self._avisar(
                "log",
                f"Next {que} tomorrow at {pausa['hora']:02d}:00 "
                f"(in {self._texto_restante(segundos)})."
            )
        else:
            self._avisar(
                "log",
                f"Pause of {pausa['valor']} minute(s) before "
                f"{que} {numero + 1}..."
            )
        extra = self._aviso_pausa(
            que, numero, total, pausa, pausas, promedio, segundos
        )
        if self._pausa(segundos, extra):
            return True
        self._avisar("log", "Batch stopped by you.")
        return False

    def _restante(self, pausa, pausas, promedio):
        """Segundos que faltan en el lote: pausas y fotos que quedan."""
        return pausas * (self._segundos_pausa(pausa) + promedio)

    def _texto_lote(self, corriendo, pausa, pausas, promedio):
        """Texto del tiempo del lote, con la pausa que corre ahora."""
        falta = corriendo + self._restante(pausa, pausas, promedio)
        return f" · batch: {self._texto_tiempo(falta)} left"

    def _aviso_avance(self, etiqueta, pausa, pausas, promedio):
        """Dice qué va ahora y cuánto falta del lote."""
        falta = self._restante(pausa, pausas, promedio)
        self._avisar("avance", f"{etiqueta}  ·  {self._texto_tiempo(falta)} left")

    def _aviso_pausa(self, que, numero, total, pausa, pausas, promedio,
                     segundos):
        """Dice la pausa y devuelve el tiempo que falta mientras corre."""
        def extra(corriendo):
            return self._texto_lote(corriendo, pausa, pausas - 1, promedio)

        self._avisar(
            "estado",
            f"Pause before {que} {numero + 1} of {total}"
            f"{extra(float(segundos))}",
        )
        return extra

    def _pausa(self, segundos, extra=""):
        """Espera. Devuelve False si pulsas «Detener»."""
        if self.detener.is_set():
            return False
        restante = float(segundos)
        aviso = int(restante // 60) + (1 if restante % 60 else 0)
        while restante > 0:
            if self.detener.wait(timeout=min(5, restante)):
                return False
            restante = max(0.0, restante - 5)
            minutos = int(restante // 60) + (1 if restante % 60 else 0)
            if restante > 0 and minutos < aviso:
                aviso = minutos
                resto = extra(restante) if callable(extra) else extra
                self._avisar(
                    "estado",
                    f"Paused. {self._texto_restante(restante)} left{resto}",
                )
        return True

    def _esperar(self, minutos, extra=""):
        """Espera la pausa entre fotos."""
        return self._pausa(float(minutos) * 60, extra)

    def _esperar_tope(self):
        """Espera al día siguiente si ya van los posts del día.

        Vuelve True cuando se puede publicar. Devuelve False si pulsas «Stop».
        """
        tope = max(1, self.tope_dia)
        if self.posts_dia < tope:
            return True
        while self.posts_dia >= tope:
            segundos = segundos_hasta_manana()
            espera = self._texto_restante(segundos)
            self._avisar(
                "log",
                f"Daily limit reached ({tope} posts). The app waits {espera} "
                "and goes on by itself.",
            )
            self._avisar(
                "estado",
                f"Daily limit reached. Next post in {espera}. "
                "Press «Stop» to cancel.",
            )
            if not self._pausa(segundos):
                self._avisar("log", "Batch stopped by you.")
                return False
            self._cargar_posts()
        self._avisar("log", "A new day started: the batch goes on.")
        return True

    def borrar_ultimo(self):
        """Borra de Instagram el último post que subió la app."""
        if self.cliente is None:
            messagebox.showinfo("No account", "Press «Connect» first.")
            return
        if not self.ultimo_post:
            messagebox.showinfo(
                "No post",
                "The app did not post anything yet, so there is nothing to "
                "delete.",
            )
            return
        fecha, codigo, pk = self.ultimo_post[:3]
        if not messagebox.askyesno(
            "Delete last post",
            "Delete the last post from Instagram?\n\n"
            f"Code: {codigo}\nDate: {fecha}\n\n"
            "The photos go back to the list, so you can post them again.",
        ):
            return
        self._poner_ocupado(True, "Deleting the last post...")
        self._en_hilo(lambda: self._tarea_borrar(pk, codigo))

    def _tarea_borrar(self, pk, codigo):
        """Borra el post en Instagram. Corre fuera de la ventana."""
        self._avisar("log", "Deleting the last post from Instagram...")
        try:
            self.cliente.media_delete(str(pk), media_pk=int(str(pk)))
        except (TypeError, ValueError):
            self._avisar("borrado_error", "The app has no number for that post.")
            return
        except Exception as error:  # noqa: BLE001 - se informa al usuario
            self._avisar("borrado_error", mensaje_claro(error))
            return
        self._avisar("borrado", (pk, codigo))

    def _despues_de_borrar(self, pk, codigo):
        """Quita el post de los archivos y devuelve las fotos a la lista."""
        codigo = str(codigo or "").strip()
        fotos = []
        quedan = []
        for linea in leer_lineas(POSTED_FILE):
            partes = linea.split("\t")
            if len(partes) >= 3 and partes[1].strip() == codigo:
                fotos.append(partes[2].strip())
            else:
                quedan.append(linea)
        escribir_lineas(POSTED_FILE, quedan)

        restantes = []
        for linea in leer_lineas(POSTS_FILE):
            partes = linea.split("\t")
            if len(partes) >= 3 and partes[2].strip() == str(pk).strip():
                continue
            restantes.append(linea)
        escribir_lineas(POSTS_FILE, restantes)

        for ruta in fotos:
            huella = self._huella_de(ruta)
            if huella:
                self.huellas.discard(huella)
        self._guardar_huellas()
        self._cargar_publicadas()
        self._cargar_posts()
        if fotos:
            self._agregar_rutas(fotos)
            self.escribir(
                f"Post deleted. {len(fotos)} photo(s) are back in the list."
            )
        else:
            self.escribir("Post deleted.")
        self.estado("Last post deleted from Instagram.", "#2a7")

    def _intentar(self, accion, descripcion):
        """Ejecuta la acción y reintenta si falla la red o Instagram pide esperar."""
        reintentos_red = 0
        reintentos_bloqueo = 0
        while True:
            try:
                return accion()
            except ERRORES_BLOQUEO as error:
                self._avisar("log", f"{descripcion}: {mensaje_claro(error)}")
                if not self.var_reintentar.get() or reintentos_bloqueo >= len(ESPERAS_BLOQUEO):
                    raise
                segundos = ESPERAS_BLOQUEO[reintentos_bloqueo]
                reintentos_bloqueo += 1
            except ERRORES_RED as error:
                self._avisar(
                    "log", f"{descripcion}: connection failed ({error.__class__.__name__})."
                )
                if not self.var_reintentar.get() or reintentos_red >= len(ESPERAS_RED):
                    raise
                segundos = ESPERAS_RED[reintentos_red]
                reintentos_red += 1

            espera = self._texto_restante(segundos)
            self._avisar("log", f"{descripcion}: retry in {espera}.")
            self._avisar("estado", f"{descripcion}: retry in {espera}. Press «Stop» to cancel.")
            if not self._pausa(segundos):
                raise Detenido()

    # ------------------------------------------------------------------ cola
    def _revisar_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                self._atender(tipo, dato)
        except queue.Empty:
            pass
        self._id_cola = self.raiz.after(150, self._revisar_cola)

    @staticmethod
    def _version_numero(texto):
        """Convierte "1.2.3" en (1, 2, 3), para comparar versiones."""
        numeros = []
        for trozo in re.split(r"[.\-+]", str(texto or "").strip().lstrip("vV"))[:3]:
            cifra = re.match(r"\d+", trozo)
            numeros.append(int(cifra.group()) if cifra else 0)
        while len(numeros) < 3:
            numeros.append(0)
        return tuple(numeros)

    def _avisar_version(self, dato):
        """Muestra la versión nueva y el botón para instalarla."""
        self._version_nueva = str(dato.get("version") or "")
        self._url_version = str(dato.get("url") or URL_RELEASES)
        self._url_instalador = str(dato.get("instalador") or "")
        self._tamano_instalador = int(dato.get("tamano") or 0)
        self._hash_instalador = limpiar_hash(dato.get("hash"))
        if not self._version_nueva:
            return
        self.escribir(
            f"LightSeeAI {self._version_nueva} is available: {self._url_version}"
        )
        try:
            self.etiqueta_version.configure(
                text=f"v{VERSION}  \u2192  {self._version_nueva}", fg=ACENTO
            )
            self.boton_actualizar.configure(
                text=f"Update to {self._version_nueva}"
            )
            if not self.boton_actualizar.winfo_manager():
                self.boton_actualizar.pack(side="left", padx=(8, 0))
        except (tk.TclError, AttributeError):
            pass

    def instalar_actualizacion(self):
        """Baja e instala la versión nueva de LightSeeAI de GitHub."""
        version = self._version_nueva
        if not version or self._actualizando:
            return
        if self.ocupado:
            messagebox.showinfo(
                "Update",
                "A post is running. Wait for it to finish, then update.",
                parent=self.raiz,
            )
            return
        if not self._url_instalador:
            self.escribir(
                "The release has no installer. Download it here: "
                f"{self._url_version}"
            )
            messagebox.showinfo(
                "Update",
                "The release has no installer file.\n\n"
                f"Open {self._url_version} and download it.",
                parent=self.raiz,
            )
            try:
                os.startfile(self._url_version)
            except OSError:
                pass
            return
        if not self._hash_instalador:
            self.escribir(
                "The release does not publish the SHA256 of the installer. "
                f"Download it here: {self._url_version}"
            )
            messagebox.showinfo(
                "Update",
                "The release does not publish the SHA256 of the installer, "
                "so LightSeeAI did not download it.\n\n"
                f"Download it from the release page:\n{self._url_version}",
                parent=self.raiz,
            )
            try:
                os.startfile(self._url_version)
            except OSError:
                pass
            return
        megabytes = self._tamano_instalador // (1024 * 1024)
        tamano = f" ({megabytes} MB)" if megabytes else ""
        if not messagebox.askyesno(
            "Update",
            f"Download LightSeeAI {version}{tamano} and install it?\n\n"
            "LightSeeAI closes when the download ends, installs the new "
            "version and opens again.",
            parent=self.raiz,
        ):
            return
        self._actualizando = True
        self.boton_actualizar.configure(
            state="disabled", text="Downloading..."
        )
        self.estado(f"Downloading LightSeeAI {version}...", "#555")
        destino = Path(tempfile.gettempdir()) / f"LightSeeAI-Setup-{version}.exe"
        threading.Thread(
            target=self._bajar_actualizacion,
            args=(
                self._url_instalador, destino, self._tamano_instalador,
                self._hash_instalador,
            ),
            daemon=True,
        ).start()

    def _bajar_actualizacion(self, url, destino, tamano, esperado=""):
        """Baja el instalador, lo comprueba con su SHA256 y avisa por la cola."""
        try:
            with requests.get(
                url, stream=True, timeout=30,
                headers={"User-Agent": f"LightSeeAI/{VERSION}"},
            ) as respuesta:
                respuesta.raise_for_status()
                total = int(respuesta.headers.get("Content-Length") or tamano or 0)
                bajado = 0
                ultimo = -1
                with open(destino, "wb") as archivo:
                    for parte in respuesta.iter_content(chunk_size=262144):
                        if not parte:
                            continue
                        archivo.write(parte)
                        bajado += len(parte)
                        if total:
                            pct = bajado * 100 // total
                            if pct != ultimo:
                                ultimo = pct
                                self.cola.put(
                                    ("actualizacion", ("progreso", pct))
                                )
            if tamano and destino.stat().st_size != tamano:
                raise OSError("The downloaded file is not complete.")
            calculado = sha256_archivo(destino) if esperado else ""
        except (OSError, requests.exceptions.RequestException) as error:
            self._borrar_descarga(destino)
            self.cola.put(("actualizacion", ("error", str(error))))
            return
        if not esperado or calculado != esperado:
            self._borrar_descarga(destino)
            self.cola.put(("actualizacion", ("hash", "")))
            return
        self.cola.put(("actualizacion", ("listo", str(destino))))

    @staticmethod
    def _borrar_descarga(destino):
        """Borra el instalador que no se pudo comprobar."""
        try:
            Path(destino).unlink(missing_ok=True)
        except OSError:
            pass

    def _atender_actualizacion(self, dato):
        """Progreso y resultado de bajar el instalador de la versión nueva."""
        clase, valor = dato
        if clase == "progreso":
            self.estado(
                f"Downloading LightSeeAI {self._version_nueva}... {valor}%", "#555"
            )
            return
        self._actualizando = False
        self.boton_actualizar.configure(
            state="normal", text=f"Update to {self._version_nueva}"
        )
        if clase == "hash":
            self._error_hash(True)
            return
        if clase == "error":
            self.estado("The update could not be downloaded.", "#a33")
            self.escribir(f"The update could not be downloaded: {valor}")
            messagebox.showerror(
                "Update",
                "The update could not be downloaded.\n\n"
                f"{valor}\n\nCheck the internet and try again.",
                parent=self.raiz,
            )
            return
        ruta = Path(valor)
        if not ruta.is_file():
            self.estado("The update could not be installed.", "#a33")
            return
        self._instalar_descargado(ruta)

    def _error_hash(self, borrado):
        """Avisa de que el instalador no coincide con el SHA256 publicado."""
        self.estado("The update did not pass the SHA256 check.", "#a33")
        self.escribir(
            "The installer does not match the SHA256 hash published in the "
            "release. It was not installed."
        )
        extra = "The file was deleted. " if borrado else ""
        messagebox.showerror(
            "Update",
            "The installer does not match the SHA256 hash published in the "
            "release. LightSeeAI did not install it.\n\n"
            f"{extra}Download it again from the release page:\n"
            f"{self._url_version}",
            parent=self.raiz,
        )

    def _instalar_descargado(self, ruta):
        """Comprueba el SHA256 y hace la copia antes de abrir el instalador."""
        try:
            calculado = sha256_archivo(ruta)
        except OSError as error:
            self.estado("The update could not be installed.", "#a33")
            self.escribir(f"The installer could not be read: {error}")
            return
        if not self._hash_instalador or calculado != self._hash_instalador:
            self._error_hash(False)
            return
        self._actualizando = True
        try:
            self.boton_actualizar.configure(
                state="disabled", text="Backing up..."
            )
        except (tk.TclError, AttributeError):
            pass
        self.estado("Saving a backup of datos...", "#555")
        if self._copia_haciendo:
            self._copia_pendiente = Path(ruta)
            return
        self._empezar_copia(para_actualizar=ruta)

    def _lanzar_instalador(self, ruta):
        """Abre el instalador descargado y cierra la app."""
        carpeta = (
            Path(sys.executable).resolve().parent
            if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent
        )
        try:
            subprocess.Popen(
                [str(ruta), "--update", "--dest", str(carpeta)],
                cwd=str(ruta.parent),
            )
        except OSError as error:
            self.estado("The update could not be installed.", "#a33")
            self.escribir(f"The installer could not be opened: {error}")
            messagebox.showerror(
                "Update",
                f"The installer could not be opened.\n\n{error}",
                parent=self.raiz,
            )
            return
        self.escribir(
            f"LightSeeAI {self._version_nueva} downloaded. Installing it now."
        )
        self.estado(f"Installing LightSeeAI {self._version_nueva}...", "#555")
        self._saliendo = True
        self.raiz.after(150, self._cerrar)

    def _ofrecer_ffmpeg(self):
        """Offers to download ffmpeg when a video needs it."""
        if disponible() or getattr(self, "_ffmpeg_bajando", False):
            return
        if not messagebox.askyesno(
            "Videos",
            "Videos need a free tool called ffmpeg to show the preview and "
            "post as Reels.\n\nLightSeeAI can download it now (about 120 MB) "
            "and keep it in its data folder.\n\nDownload ffmpeg now?",
            parent=self.raiz,
        ):
            self.escribir(
                "Videos need ffmpeg. Press «Download ffmpeg» at the top of "
                "the window to get it."
            )
            return
        self._descargar_ffmpeg()

    def _descargar_ffmpeg(self):
        """Downloads ffmpeg.exe into the data folder, with progress."""
        if getattr(self, "_ffmpeg_bajando", False) or disponible():
            return
        self._ffmpeg_bajando = True
        try:
            self.boton_ffmpeg.configure(
                state="disabled", text="Downloading ffmpeg..."
            )
        except (tk.TclError, AttributeError):
            pass
        self.estado("Downloading ffmpeg... 0%", "#555")
        self.escribir(
            "Downloading ffmpeg (a free video tool) from gyan.dev..."
        )

        def tarea():
            try:
                ruta = instalar_ffmpeg(
                    progreso=lambda pct: self.cola.put(
                        ("ffmpeg", ("progreso", pct))
                    )
                )
                self.cola.put(("ffmpeg", ("listo", ruta)))
            except Exception as error:  # noqa: BLE001 - se avisa en ventana
                self.cola.put(("ffmpeg", ("error", str(error))))

        threading.Thread(target=tarea, daemon=True).start()

    def _atender_ffmpeg(self, dato):
        """Progress and result of the ffmpeg download."""
        clase, valor = dato
        if clase == "progreso":
            self.estado(f"Downloading ffmpeg... {valor}%", "#555")
            return
        self._ffmpeg_bajando = False
        try:
            self.boton_ffmpeg.configure(
                state="normal", text="Download ffmpeg"
            )
        except (tk.TclError, AttributeError):
            pass
        if clase == "error":
            self.estado("ffmpeg could not be downloaded.", "#a33")
            self.escribir(f"ffmpeg could not be downloaded: {valor}")
            messagebox.showerror(
                "Videos",
                "ffmpeg could not be downloaded.\n\n"
                f"{valor}\n\nCheck the internet and try again.",
                parent=self.raiz,
            )
            return
        ruta = Path(str(valor))
        if not ruta.is_file() or not disponible():
            self.estado("ffmpeg could not be installed.", "#a33")
            self.escribir("ffmpeg could not be installed.")
            return
        try:
            self.boton_ffmpeg.pack_forget()
        except (tk.TclError, AttributeError):
            pass
        self.escribir(
            "ffmpeg is ready. Videos now show their preview and post as "
            "Reels."
        )
        self.estado("ffmpeg ready.", "#2a7")
        self._vista_base = None
        self._video_datos = None
        self._mostrar_vista()
        self._refrescar_estado()

    def _revisar_version(self):
        """Mira en GitHub si hay una versión nueva. Sin red, no hace nada."""
        def consultar():
            try:
                respuesta = requests.get(URL_ULTIMA_VERSION, timeout=8)
                if respuesta.status_code != 200:
                    return
                datos = respuesta.json()
            except (requests.exceptions.RequestException, ValueError):
                return
            nombre = str(datos.get("tag_name") or "").strip()
            if not nombre:
                return
            if self._version_numero(nombre) <= self._version_numero(VERSION):
                return
            instalador, tamano = "", 0
            nombre_instalador, sumas, digest = "", "", ""
            for asset in datos.get("assets") or []:
                nombre_asset = str(asset.get("name") or "")
                minusculas = nombre_asset.lower()
                if (minusculas.endswith(".exe")
                        and "setup" in minusculas):
                    instalador = str(asset.get("browser_download_url") or "")
                    nombre_instalador = nombre_asset
                    try:
                        tamano = int(asset.get("size") or 0)
                    except (TypeError, ValueError):
                        tamano = 0
                    digest = limpiar_hash(asset.get("digest"))
                elif minusculas == "sumas.txt":
                    sumas = str(asset.get("browser_download_url") or "")
            publicado = sha256_publicado(
                datos.get("body"), nombre_instalador
            )
            if not publicado:
                publicado = digest
            if not publicado and sumas and instalador:
                try:
                    respuesta = requests.get(sumas, timeout=8)
                    if respuesta.status_code == 200:
                        publicado = sha256_publicado(
                            respuesta.text, nombre_instalador
                        )
                except requests.exceptions.RequestException:
                    pass
            self.cola.put(("version", {
                "version": nombre.lstrip("vV"),
                "url": datos.get("html_url") or URL_RELEASES,
                "instalador": instalador,
                "tamano": tamano,
                "hash": publicado,
            }))

        threading.Thread(target=consultar, daemon=True).start()

    def _atender(self, tipo, dato):
        if tipo == "log":
            self.escribir(dato)
        elif tipo == "detalle":
            self.escribir(dato.strip().splitlines()[-1])
        elif tipo == "conectado":
            self._reconexion_pendiente = False
            anterior = self.cuenta_activa
            cliente = self.cliente
            self.etiqueta_cuenta.configure(text=f"@{dato}", fg=EXITO, bg="#0f2a22")
            self._plegar_cuenta(dato)
            self._registrar_cuenta(str(dato))
            if anterior and anterior != str(dato):
                # Otra cuenta conectada desde el formulario: carga sus datos.
                self._recargar_cuenta()
                self.cliente = cliente
                self.cuenta = str(dato)
                self.etiqueta_cuenta.configure(
                    text=f"@{dato}", fg=EXITO, bg="#0f2a22"
                )
                self._plegar_cuenta(dato)
            self.escribir(f"Session ready: @{dato}")
            self.estado("Connected. Choose your photos and publish.", "#2a7")
            self._refrescar_estado()
        elif tipo == "avance":
            self.estado(dato, "#555")
        elif tipo == "estado":
            self.estado(dato, "#555")
        elif tipo == "ia_lote":
            hechos, fallidas, total, primera, *resto = dato
            rutas_fallidas = resto[0] if resto else []
            self.boton_ia_lote.configure(
                text="Write all with AI", state="normal"
            )
            self.etiqueta_ia_lote.configure(
                text="Ready for «One photo per post». Press once for all."
            )
            for ruta in self.fotos:
                if (self.textos_fotos.get(ruta) or "").strip():
                    self._textos_fallidos.discard(ruta)
            self._textos_fallidos.update(
                ruta for ruta in rutas_fallidas if ruta in self.fotos
            )
            aviso = f"{hechos} of {total} photo(s) have a text."
            if fallidas:
                aviso += f" {fallidas} failed."
            self.escribir(f"LightSeeAI: {aviso}")
            self.estado(aviso, "#2a7" if hechos else "#a33")
            if hechos and self.var_texto_ia.get():
                ruta = self.foto_caption()
                if ruta:
                    self._mostrar_texto_foto(ruta, forzar=True)
                    self.escribir(
                        f"The post text shows the text of {Path(ruta).name}."
                    )
            elif (hechos and self.var_destino.get() != "separadas"
                  and not self._texto()):
                self._poner_texto(primera)
                self.escribir(
                    "The first caption is in the main box, for the carousel."
                )
        elif tipo == "auto_texto":
            self._textos_fallidos.discard(dato)
            if self.var_texto_ia.get() and self._foto_texto == dato:
                if not self.texto.edit_modified():
                    self._mostrar_texto_foto(dato, forzar=True)
            self._refrescar_estado()
        elif tipo == "auto_texto_fallo":
            self._textos_fallidos.add(dato)
            self._refrescar_estado()
        elif tipo == "ia_foto":
            ruta, texto = dato
            self.boton_ia_foto.configure(text="Write with AI", state="normal")
            self.etiqueta_ia_lote.configure(
                text="Ready for «One photo per post». Press once for all."
            )
            if texto:
                self.textos_fotos[ruta] = texto
                self._textos_fallidos.discard(ruta)
                self.escribir(
                    f"LightSeeAI: the text of {Path(ruta).name} is ready."
                )
                self.estado(f"AI text ready: {Path(ruta).name}.", "#2a7")
                if self.var_texto_ia.get() and (
                    self._foto_texto in ("", ruta)
                ):
                    self._mostrar_texto_foto(ruta, forzar=True)
            else:
                self._textos_fallidos.add(ruta)
                self.escribir(
                    f"LightSeeAI: no text for {Path(ruta).name}."
                )
                self.estado(
                    f"AI text failed: {Path(ruta).name}.", "#a33"
                )
            self._refrescar_estado()
        elif tipo == "auto_fin":
            self.escribir(
                "LightSeeAI: the AI text of the new photos is ready."
            )
        elif tipo == "auto_conexion":
            self._auto_avisar("conexion", str(dato))
        elif tipo == "version":
            self._avisar_version(dato)
        elif tipo == "actualizacion":
            self._atender_actualizacion(dato)
        elif tipo == "ffmpeg":
            self._atender_ffmpeg(dato)
        elif tipo == "tarea_auto":
            self.escribir(str(dato))
        elif tipo == "copia":
            self._atender_copia(dato)
        elif tipo == "publicada":
            ruta, codigo = dato
            self._marcar_publicadas([ruta], codigo)
            self._actualizar_etiqueta_voz()
        elif tipo == "publicadas":
            rutas, codigo = dato
            self._marcar_publicadas(list(rutas), codigo)
            self._actualizar_etiqueta_voz()
        elif tipo == "publicado":
            self.estado("Post finished.", "#2a7")
            if dato:
                self._aviso_fin(f"The post is published.\n{dato}")
        elif tipo == "resumen":
            self.escribir("Summary: " + dato)
            self.estado("Post finished. " + dato, "#2a7")
            aviso = f"The work is finished.\n{dato}"
            fallidas = self._cuenta_fallidas()
            if fallidas:
                self.escribir(
                    f"{fallidas} photo(s) failed. They stay in the list, with "
                    "«(failed)» in front. Press «Publish» to try them again."
                )
                self.estado(
                    f"{fallidas} photo(s) failed. Press «Publish» to try again.",
                    "#a33",
                )
                aviso += (
                    f"\n{fallidas} photo(s) failed. Press «Publish» to try again."
                )
            self._aviso_fin(aviso)
        elif tipo == "fallo":
            self._registrar_fallo(dato)
        elif tipo == "fallas":
            self._marcar_fallidas(dato)
        elif tipo == "sesion":
            valor, fotos = dato if isinstance(dato, tuple) else (dato, [])
            if valor == "caducada":
                texto = (
                    "Instagram closed the session. Nothing was posted. Press "
                    "«Connect» with your user and password, and then press "
                    "«Publish» again."
                )
                motivo = (
                    "Session expired. Press «Connect» with your user and "
                    "password, then retry."
                )
            else:
                texto = (
                    "The app could not check the session with Instagram. "
                    "Nothing was posted. Check the internet and press "
                    "«Publish» again."
                )
                motivo = "No internet connection. Check the internet, then retry."
            self.escribir(texto)
            self._registrar_fallo({"rutas": list(fotos), "motivo": motivo})
            self._cambiar_cuenta()
            self._mostrar_pagina("cuenta")
            try:
                oculta = self.raiz.state() in ("withdrawn", "iconic")
            except tk.TclError:
                oculta = False
            if valor == "caducada":
                self._reconexion_pendiente = True
                self._notificar_windows(
                    "LightSeeAI",
                    "The session expired. Open LightSeeAI and press Connect "
                    "again. Auto post waits for you.",
                )
                if oculta:
                    self.escribir(
                        "LightSeeAI needs you: open the window and press "
                        "«Connect» again."
                    )
            if not (oculta and valor == "caducada"):
                messagebox.showwarning("Session", texto)
        elif tipo == "espera_conectar":
            self._iniciar_espera_conectar()
        elif tipo == "sesion_vencida":
            self._cambiar_cuenta()
            try:
                if self.entrada_clave.get():
                    self.entrada_clave.focus_set()
            except tk.TclError:
                pass
            self.escribir(
                "The saved session is no longer valid. Press «Connect» once "
                "to sign in again."
            )
            self.estado(
                "Not connected. Press «Connect» once with your password.",
                AVISO,
            )
        elif tipo == "error":
            self.estado("The action could not be completed.", "#a33")
            messagebox.showerror("Error", dato)
        elif tipo == "posthecho":
            codigo, pk, cantidad = dato
            self._registrar_post(codigo, pk, cantidad)
        elif tipo == "borrado":
            self._despues_de_borrar(*dato)
        elif tipo == "borrado_error":
            self.escribir("Could not delete the last post: " + dato)
            self.estado("The post was not deleted.", "#a33")
        elif tipo == "dos_pasos":
            self.raiz.after(120, self._pedir_codigo)
        elif tipo == "tray":
            if dato == "abrir":
                self._mostrar_ventana()
            else:
                self._salir_desde_tray()
        elif tipo == "mostrar":
            self._mostrar_ventana()
        elif tipo == "exportado":
            carpeta, hechas, fallidas = dato
            aviso = f"{hechas} photo(s) exported to {carpeta}."
            if fallidas:
                aviso += f" {fallidas} failed."
            self.escribir(aviso)
            if fallidas:
                self.estado(aviso, "#a33")
            else:
                self.estado(aviso, "#2a7")
            messagebox.showinfo("Export", aviso, parent=self.raiz)
        elif tipo == "libre":
            self._poner_ocupado(False)

    def _registrar_identidad(self):
        """Pone el nombre y el icono de la app en sus notificaciones.

        Windows toma los dos de la clave del AppUserModelID, en el usuario.
        """
        try:
            import winreg
            clave = winreg.CreateKey(
                winreg.HKEY_CURRENT_USER,
                f"Software\\Classes\\AppUserModelId\\{AUMID}",
            )
            try:
                winreg.SetValueEx(
                    clave, "DisplayName", 0, winreg.REG_EXPAND_SZ,
                    "LightSeeAI",
                )
                icono = icono_fijo()
                if icono.exists():
                    winreg.SetValueEx(
                        clave, "IconUri", 0, winreg.REG_EXPAND_SZ, str(icono)
                    )
                winreg.SetValueEx(
                    clave, "IconBackgroundColor", 0, winreg.REG_SZ, "FF0A0F24"
                )
            finally:
                winreg.CloseKey(clave)
        except OSError:
            pass

    def _sonar(self):
        """Hace sonar el aviso de Windows."""
        try:
            import winsound
            winsound.PlaySound(
                "SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC
            )
        except Exception:  # noqa: BLE001 - sin sonido, la app sigue igual
            pass

    def _notificar_windows(self, titulo, texto):
        """Muestra una notificación de Windows. Devuelve False si no sale."""
        def limpiar(valor):
            return (
                str(valor).replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace("\n", " ")
            )

        aviso = (
            '<toast><visual><binding template="ToastGeneric">'
            f"<text>{limpiar(titulo)}</text><text>{limpiar(texto)}</text>"
            '</binding></visual><audio silent="true"/></toast>'
        ).replace("'", "''")
        guion = (
            "[Windows.UI.Notifications.ToastNotificationManager, "
            "Windows.UI.Notifications, ContentType = WindowsRuntime] > $null\n"
            "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, "
            "ContentType = WindowsRuntime] > $null\n"
            f"$texto = '{aviso}'\n"
            "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
            "$xml.LoadXml($texto)\n"
            "$aviso = [Windows.UI.Notifications.ToastNotification]::new($xml)\n"
            "[Windows.UI.Notifications.ToastNotificationManager]"
            f"::CreateToastNotifier('{AUMID}').Show($aviso)\n"
        )
        try:
            proceso = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive",
                 "-WindowStyle", "Hidden", "-Command", guion],
                capture_output=True, timeout=20, creationflags=0x08000000,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return proceso.returncode == 0

    def _aviso_fin(self, texto):
        """Avisa de que el trabajo terminó: sonido, notificación y mensaje."""
        self._sonar()
        if not self._notificar_windows("Finished", texto):
            self.escribir(
                "Windows did not show the notification. The app shows the "
                "message in its window."
            )
        try:
            self.raiz.deiconify()
            self.raiz.lift()
            self.raiz.attributes("-topmost", True)
            self.raiz.update_idletasks()
            self.raiz.attributes("-topmost", False)
        except tk.TclError:
            pass
        messagebox.showinfo("Finished", texto, parent=self.raiz)

    def _pedir_codigo(self):
        codigo = simpledialog.askstring(
            "Verification",
            "Instagram sent a code. Type it here:",
            parent=self.raiz,
        )
        if self._reto_espera is not None:
            self._reto_espera["valor"] = (codigo or "").strip()
            self._reto_espera["evento"].set()
            return
        if codigo:
            self.conectar(codigo.strip())


def barra_titulo_oscuro(raiz):
    """Pone la barra de título en oscuro (Windows 10 y 11)."""
    try:
        raiz.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(raiz.winfo_id())
        valor = ctypes.c_int(1)
        for atributo in (20, 19):
            resultado = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor)
            )
            if resultado == 0:
                break
    except Exception:  # noqa: BLE001 - solo es un adorno
        pass


CANDADO = None
EVENTO = None
EVENTO_MOSTRAR = "Local\\LightSeeAI_mostrar"


def tomar_turno():
    """Crea un candado de Windows para una sola copia.

    Devuelve el candado si esta es la primera copia, False si ya hay otra
    abierta, y True si Windows no deja usar el candado (la app sigue).
    """
    global CANDADO
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p
        ]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        candado = kernel32.CreateMutexW(None, 1, "Local\\LightSeeAI")
        error = ctypes.get_last_error()
    except (OSError, AttributeError):
        return True
    if not candado:
        return True
    if error == 183:  # ERROR_ALREADY_EXISTS: otra copia tiene el candado
        kernel32.CloseHandle(candado)
        return False
    CANDADO = candado
    return candado


def crear_evento_mostrar():
    """Evento que despierta a la copia abierta cuando se abre otra."""
    global EVENTO
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateEventW.restype = ctypes.c_void_p
        kernel32.CreateEventW.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p
        ]
        EVENTO = kernel32.CreateEventW(None, 0, 0, EVENTO_MOSTRAR)
    except (OSError, AttributeError):
        EVENTO = None


def avisar_mostrar():
    """Pide a la copia abierta que muestre su ventana."""
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenEventW.restype = ctypes.c_void_p
        kernel32.OpenEventW.argtypes = [
            ctypes.c_uint, ctypes.c_int, ctypes.c_wchar_p
        ]
        kernel32.SetEvent.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        evento = kernel32.OpenEventW(0x0002, 0, EVENTO_MOSTRAR)
    except (OSError, AttributeError):
        return False
    if not evento:
        return False
    try:
        kernel32.SetEvent(evento)
    finally:
        kernel32.CloseHandle(evento)
    return True


def traer_al_frente():
    """Sube al frente la ventana de la copia abierta, si no responde."""
    try:
        user32 = ctypes.windll.user32
        user32.FindWindowW.restype = ctypes.c_void_p
        user32.FindWindowW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        user32.BringWindowToTop.argtypes = [ctypes.c_void_p]
        ventana = user32.FindWindowW(None, "LightSeeAI")
        if not ventana:
            return False
        user32.ShowWindow(ventana, 9)  # SW_RESTORE: la muestra y la sube
        user32.BringWindowToTop(ventana)
        user32.SetForegroundWindow(ventana)
    except (OSError, AttributeError):
        return False
    return True


def entregar_a_la_abierta(rutas):
    """Deja las fotos para la copia de la app que ya está abierta."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with ENTRADA_FILE.open("a", encoding="utf-8") as archivo:
            for ruta in rutas:
                archivo.write(str(ruta) + "\n")
    except OSError:
        return False
    return True


def main():
    activar_dpi()
    if tomar_turno() is False:
        iniciales = [
            argumento for argumento in sys.argv[1:]
            if Path(argumento).suffix.lower() in SUFIJOS
        ]
        if iniciales:
            entregar_a_la_abierta(iniciales)
        if not avisar_mostrar():
            traer_al_frente()
        return 0
    resultado_migracion = None
    if _migracion_automatica():
        resultado_migracion = migrar_datos_legado()
        _aplicar_migracion(resultado_migracion)
        migrar_inicio_windows()
    raiz = None
    try:
        crear_evento_mostrar()
        if TkinterDnD is not None:
            try:
                raiz = TkinterDnD.Tk()
            except Exception:  # noqa: BLE001 - sin arrastrar y soltar, pero con ventana
                raiz = None
        if raiz is None:
            raiz = tk.Tk()
        raiz.configure(bg=FONDO)
        instalar_registro_errores(raiz)
        iniciales = [
            argumento for argumento in sys.argv[1:]
            if Path(argumento).suffix.lower() in SUFIJOS
        ]
        app = App(raiz, iniciales)
        barra_titulo_oscuro(raiz)
        if resultado_migracion and resultado_migracion.get("estado") == "error":
            mensaje_migracion = resultado_migracion.get("mensaje", "")
            raiz.after(
                600, lambda: messagebox.showwarning(
                    "LightSeeAI", mensaje_migracion, parent=raiz
                )
            )
        if not app._asistente_visto:
            raiz.after(900, app._abrir_asistente_primera_vez)
        if pedir_bandeja(sys.argv[1:]):
            raiz.after(300, app._a_tray)
        raiz.mainloop()
    except Exception as error:  # noqa: BLE001 - arranque: se apunta y se avisa
        ruta = registrar_error("inicio", error)
        _avisar_error(
            "LightSeeAI",
            "LightSeeAI could not start.\n\n"
            f"{error}\n\n"
            f"The details are in:\n{ruta or 'datos/error.log'}",
            raiz,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
