# -*- coding: utf-8 -*-
"""Free extras of LightSeeAI.

Plain helpers with no windows: collage, post report, "my voice" texts and
the post calendar. They read and write small files in the data folder.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageColor, ImageOps, UnidentifiedImageError

from reels import es_video


# ------------------------------------------------------------------ collage
def crear_collage(rutas, destino, columnas=2, tamano=1080, margen=16,
                  fondo="#ffffff", calidad=92):
    """Join two or more photos in one JPG grid and return its path.

    ``columnas`` is 1, 2, 3 or 4. Each cell is square and keeps the centre of
    the photo. The last row with fewer photos is centred.
    """
    rutas = [str(r) for r in rutas]
    if len(rutas) < 2:
        raise ValueError("Choose at least two photos for the collage.")
    columnas = max(1, min(4, int(columnas or 2)))
    filas = (len(rutas) + columnas - 1) // columnas
    margen = max(0, min(200, int(margen)))
    lado = max(120, int(tamano or 1080))
    celda = max(40, (lado - margen * (columnas + 1)) // columnas)
    ancho = columnas * celda + margen * (columnas + 1)
    alto = filas * celda + margen * (filas + 1)
    try:
        color = ImageColor.getrgb(str(fondo or "#ffffff"))[:3]
    except (ValueError, AttributeError, TypeError):
        color = (255, 255, 255)
    lienzo = Image.new("RGB", (ancho, alto), color)
    puestas = 0
    resto = len(rutas) % columnas
    for indice, ruta in enumerate(rutas):
        try:
            with Image.open(ruta) as abierta:
                imagen = ImageOps.exif_transpose(abierta).convert("RGB")
        except (OSError, ValueError, UnidentifiedImageError):
            continue
        imagen = ImageOps.fit(imagen, (celda, celda), Image.Resampling.LANCZOS)
        fila, columna = divmod(indice, columnas)
        x = margen + columna * (celda + margen)
        if resto and fila == filas - 1:
            x += (columnas - resto) * (celda + margen) // 2
        y = margen + fila * (celda + margen)
        lienzo.paste(imagen, (x, y))
        puestas += 1
    if puestas < 2:
        raise ValueError("The collage needs two photos that open well.")
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    calidad = max(10, min(100, int(calidad or 92)))
    lienzo.save(destino, "JPEG", quality=calidad)
    return destino


# ------------------------------------------------------------- post report
def _leer_json(ruta, reserva):
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return reserva
    return datos if isinstance(datos, type(reserva)) else reserva


def _escribir_json(ruta, datos):
    try:
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True
    except OSError:
        return False


def anotar_post(archivo, datos):
    """Add one line to the post history file (JSON Lines)."""
    try:
        archivo = Path(archivo)
        archivo.parent.mkdir(parents=True, exist_ok=True)
        with archivo.open("a", encoding="utf-8") as salida:
            salida.write(json.dumps(datos, ensure_ascii=False) + "\n")
        return True
    except (OSError, TypeError, ValueError):
        return False


def leer_posts(archivo, limite=500):
    """Read the post history, oldest first. Bad lines are skipped."""
    posts = []
    try:
        lineas = Path(archivo).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return posts
    for linea in lineas:
        linea = linea.strip()
        if not linea:
            continue
        try:
            dato = json.loads(linea)
        except ValueError:
            continue
        if isinstance(dato, dict):
            posts.append(dato)
    if limite and len(posts) > limite:
        posts = posts[-int(limite):]
    return posts


def resumen_posts(posts, hoy=None):
    """Counts for the report window."""
    hoy = hoy or datetime.now().strftime("%Y-%m-%d")
    buenas = sum(1 for p in posts if p.get("ok"))
    fallidas = sum(1 for p in posts if not p.get("ok"))
    semana = 0
    try:
        desde = datetime.strptime(hoy, "%Y-%m-%d").date() - timedelta(days=6)
        for p in posts:
            fecha = str(p.get("fecha") or "")
            try:
                dia = datetime.strptime(fecha, "%Y-%m-%d %H:%M:%S").date()
            except ValueError:
                continue
            if dia >= desde:
                semana += 1
    except ValueError:
        semana = 0
    return {
        "total": len(posts),
        "ok": buenas,
        "fallidas": fallidas,
        "semana": semana,
        "ultima": str(posts[-1].get("fecha") or "") if posts else "",
    }


# --------------------------------------------------------------- "my voice"
def _cuerpo_sin_etiquetas(texto):
    """Text without lines that are only hashtags, for the voice examples."""
    lineas = []
    for linea in str(texto or "").replace("\r", "\n").split("\n"):
        limpia = linea.strip()
        if not limpia:
            continue
        palabras = limpia.split()
        if all(p.startswith("#") for p in palabras):
            continue
        lineas.append(limpia)
    return "\n".join(lineas).strip()


def leer_voz(archivo, limite=30):
    """Return the captions the user published, oldest first."""
    ejemplos = []
    try:
        for linea in Path(archivo).read_text(encoding="utf-8").splitlines():
            texto = _cuerpo_sin_etiquetas(linea)
            if len(texto) >= 12 and texto not in ejemplos:
                ejemplos.append(texto)
    except (OSError, UnicodeDecodeError):
        return []
    if limite and len(ejemplos) > int(limite):
        ejemplos = ejemplos[-int(limite):]
    return ejemplos


def guardar_voz(archivo, texto, limite=30):
    """Remember a published caption as an example of the user's voice.

    The examples stay in one text file, one caption per line, without the
    hashtags. Old examples are dropped after ``limite``.
    """
    ejemplo = " ".join(_cuerpo_sin_etiquetas(texto).split())
    if len(ejemplo) < 12:
        return leer_voz(archivo, limite)
    # Text that already has hashtags added: keep the body only.
    ejemplo = re.sub(r"(?:\s+#[^\s#]+)+\s*$", "", ejemplo).strip()
    ejemplos = [e for e in leer_voz(archivo, limite=0) if e != ejemplo]
    ejemplos.append(ejemplo)
    if limite and len(ejemplos) > int(limite):
        ejemplos = ejemplos[-int(limite):]
    try:
        archivo = Path(archivo)
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(
            "".join(e + "\n" for e in ejemplos), encoding="utf-8"
        )
    except OSError:
        pass
    return ejemplos


def borrar_voz(archivo):
    try:
        Path(archivo).unlink(missing_ok=True)
        return True
    except OSError:
        return False


# ----------------------------------------------------------------- calendar
def leer_calendario(archivo):
    """Return {«YYYY-MM-DD»: [photo paths]} from the calendar file."""
    datos = _leer_json(archivo, {})
    salida = {}
    for fecha, rutas in datos.items():
        if not isinstance(fecha, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", fecha):
            continue
        if isinstance(rutas, list):
            limpias = [str(r) for r in rutas if isinstance(r, str) and r]
            if limpias:
                salida[fecha] = limpias
    return salida


def guardar_calendario(archivo, datos):
    limpio = {
        fecha: list(rutas) for fecha, rutas in (datos or {}).items()
        if isinstance(rutas, list) and rutas
    }
    return _escribir_json(archivo, limpio)


def asignar_calendario(datos, fecha, rutas, carpeta=None):
    """Pin photos on a day. Returns a new dict; the given dict is not changed."""
    nuevo = {k: list(v) for k, v in (datos or {}).items()}
    lista = nuevo.get(fecha, [])
    anadidas = 0
    for ruta in rutas or []:
        texto = str(ruta or "").strip()
        if not texto:
            continue
        if es_video(texto):
            continue  # videos are not pinned photos
        if carpeta is not None:
            try:
                texto = str(Path(texto).relative_to(carpeta))
            except ValueError:
                pass
        if texto not in lista:
            lista.append(texto)
            anadidas += 1
    if lista:
        nuevo[fecha] = lista
    return nuevo, anadidas


def quitar_calendario(datos, fecha):
    nuevo = {k: list(v) for k, v in (datos or {}).items() if k != fecha}
    return nuevo


def mover_pin_calendario(datos, origen, indice, destino, antes_de=None,
                         copiar=False):
    """Move (or copy) one pinned photo to a day, before another pin.

    ``antes_de`` is the position on the target day, or None to add it at the
    end. Returns (new_dict, changed). The given dict is not changed.
    """
    nuevo = {k: list(v) for k, v in (datos or {}).items()}
    origen, destino = str(origen or ""), str(destino or "")
    lista_o = nuevo.get(origen, [])
    try:
        indice = int(indice)
    except (TypeError, ValueError):
        return nuevo, False
    if not origen or not destino or indice < 0 or indice >= len(lista_o):
        return nuevo, False
    foto = lista_o[indice]
    if antes_de is not None:
        try:
            antes_de = int(antes_de)
        except (TypeError, ValueError):
            antes_de = None
    if copiar:
        if origen == destino:
            return nuevo, False
        lista_d = nuevo.setdefault(destino, [])
        if foto in lista_d:
            return nuevo, False
        pos = len(lista_d) if antes_de is None else max(0, min(len(lista_d), antes_de))
        lista_d.insert(pos, foto)
        return nuevo, True
    if origen == destino:
        if antes_de is None:
            return nuevo, False
        lista_o.pop(indice)
        pos = antes_de - 1 if antes_de > indice else antes_de
        pos = max(0, min(len(lista_o), pos))
        if pos == indice:
            return nuevo, False
        lista_o.insert(pos, foto)
        return nuevo, True
    lista_o.pop(indice)
    if not lista_o:
        nuevo.pop(origen, None)
    lista_d = nuevo.setdefault(destino, [])
    if foto in lista_d:
        lista_d.remove(foto)
    pos = len(lista_d) if antes_de is None else max(0, min(len(lista_d), antes_de))
    lista_d.insert(pos, foto)
    return nuevo, True


def estado_posts_por_dia(posts):
    """Map «YYYY-MM-DD» to «ok» or «fallo» from the post history.

    A good post on a day wins over a failed one.
    """
    salida = {}
    for post in posts or []:
        if not isinstance(post, dict):
            continue
        fecha = str(post.get("fecha") or "")[:10]
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", fecha):
            continue
        if post.get("ok"):
            salida[fecha] = "ok"
        elif salida.get(fecha) != "ok":
            salida[fecha] = "fallo"
    return salida


def fotos_calendario(datos, fecha, carpeta=None):
    """Photo paths pinned for a day. Relative paths use ``carpeta``."""
    salida = []
    for ruta in (datos or {}).get(fecha, []) or []:
        ruta = Path(str(ruta))
        if not ruta.is_absolute() and carpeta:
            ruta = Path(carpeta) / ruta
        salida.append(str(ruta))
    return salida


# ----------------------------------------------------------------- accounts
def leer_cuentas(archivo):
    """Read the accounts file: {'activa': name, 'cuentas': [names]}."""
    datos = _leer_json(archivo, {})
    cuentas = []
    for nombre in datos.get("cuentas", []) or []:
        if isinstance(nombre, str) and nombre.strip():
            nombre = nombre.strip()
            if nombre not in cuentas:
                cuentas.append(nombre)
    activa = str(datos.get("activa") or "").strip()
    if activa not in cuentas:
        activa = cuentas[0] if cuentas else ""
    return {"activa": activa, "cuentas": cuentas}


def guardar_cuentas(archivo, datos):
    cuentas = []
    for nombre in datos.get("cuentas", []) or []:
        if isinstance(nombre, str) and nombre.strip() and nombre.strip() not in cuentas:
            cuentas.append(nombre.strip())
    activa = str(datos.get("activa") or "").strip()
    if activa not in cuentas:
        activa = ""
    return _escribir_json(archivo, {"activa": activa, "cuentas": cuentas})


def nombre_carpeta_cuenta(usuario):
    """Safe folder name for an account."""
    return re.sub(r"[^\w.-]", "_", str(usuario or "").strip()) or "cuenta"
