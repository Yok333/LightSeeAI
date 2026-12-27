# -*- coding: utf-8 -*-
"""Reels and short videos for LightSeeAI.

Small helpers around ffmpeg: read the video data, take one frame for the
preview and make the reel with the border, the signature and the cut.
The app still works without ffmpeg: videos are only skipped with a message.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

EXTENSIONES_VIDEO = (".mp4", ".mov", ".m4v", ".webm")
ANCHO_REEL = 1080
ALTO_REEL = 1920
BANDERA = 0x08000000 if os.name == "nt" else 0
URL_FFMPEG_ZIP = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
URL_FFMPEG_SHA = URL_FFMPEG_ZIP + ".sha256"


def es_video(ruta):
    """True if the path has a video extension."""
    return Path(str(ruta or "")).suffix.lower() in EXTENSIONES_VIDEO


def carpeta_bin():
    """Folder where LightSeeAI keeps its own ffmpeg.exe."""
    ruta = os.environ.get("LIGHTSEEAI_BIN", "").strip()
    if ruta:
        return Path(ruta)
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent
    return base / "datos" / "bin"


def ffmpeg():
    """Path of ffmpeg, or "" if it is not installed."""
    ruta = os.environ.get("LIGHTSEEAI_FFMPEG", "").strip()
    if ruta and Path(ruta).is_file():
        return ruta
    propio = carpeta_bin() / "ffmpeg.exe"
    if propio.is_file():
        return str(propio)
    return shutil.which("ffmpeg") or ""


def disponible():
    return bool(ffmpeg())


def _sha256_archivo(ruta):
    resumen = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for trozo in iter(lambda: archivo.read(1024 * 1024), b""):
            resumen.update(trozo)
    return resumen.hexdigest()


def instalar_ffmpeg(carpeta=None, url_zip=URL_FFMPEG_ZIP, url_sha=None,
                    progreso=None, timeout=60):
    """Download ffmpeg.exe from gyan.dev, check its SHA256 and keep it.

    ``progreso`` is called with the percent downloaded. Returns the path of
    ffmpeg.exe. Raises RuntimeError with a clear message when it fails.
    """
    carpeta = Path(carpeta) if carpeta else carpeta_bin()
    url_sha = url_sha or (url_zip + ".sha256")
    cabeceras = {"User-Agent": "LightSeeAI-ffmpeg"}
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url_sha, headers=cabeceras), timeout=20
        ) as respuesta:
            texto = respuesta.read().decode("utf-8", "replace")
    except (OSError, urllib.error.URLError, ValueError) as error:
        raise RuntimeError(f"Could not get the ffmpeg SHA256: {error}") from error
    cifra = re.search(r"\b[0-9a-fA-F]{64}\b", texto)
    if not cifra:
        raise RuntimeError("The ffmpeg SHA256 file is not valid.")
    esperado = cifra.group().lower()
    temporal = Path(tempfile.gettempdir()) / f"lightseeai_ffmpeg_{os.getpid()}.zip"
    resumen = hashlib.sha256()
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url_zip, headers=cabeceras), timeout=timeout
        ) as respuesta, open(temporal, "wb") as salida:
            total = int(respuesta.headers.get("Content-Length") or 0)
            bajado = 0
            ultimo = -1
            while True:
                parte = respuesta.read(262144)
                if not parte:
                    break
                salida.write(parte)
                resumen.update(parte)
                bajado += len(parte)
                if total and progreso:
                    pct = bajado * 100 // total
                    if pct != ultimo:
                        ultimo = pct
                        progreso(pct)
        if resumen.hexdigest() != esperado:
            raise RuntimeError(
                "The ffmpeg download did not match its SHA256. It was not installed."
            )
        carpeta.mkdir(parents=True, exist_ok=True)
        destino = carpeta / "ffmpeg.exe"
        parcial = carpeta / "ffmpeg.exe.tmp"
        try:
            with zipfile.ZipFile(temporal) as paquete:
                miembro = ""
                for nombre in paquete.namelist():
                    if nombre.replace("\\", "/").lower().endswith("/bin/ffmpeg.exe"):
                        miembro = nombre
                        break
                if not miembro:
                    raise RuntimeError("The ffmpeg download has no ffmpeg.exe.")
                with paquete.open(miembro) as origen, open(parcial, "wb") as salida:
                    shutil.copyfileobj(origen, salida)
            if parcial.stat().st_size == 0:
                raise RuntimeError("The ffmpeg.exe from the download is empty.")
            os.replace(parcial, destino)
        finally:
            try:
                parcial.unlink(missing_ok=True)
            except OSError:
                pass
        return str(destino)
    except (OSError, urllib.error.URLError, zipfile.BadZipFile) as error:
        raise RuntimeError(f"Could not download ffmpeg: {error}") from error
    finally:
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass


def _correr(orden, timeout=120):
    try:
        return subprocess.run(
            orden, capture_output=True, text=True, timeout=timeout,
            creationflags=BANDERA if os.name == "nt" else 0,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def datos_video(ruta):
    """Duration in seconds, width and height of a video. Empty dict if unknown."""
    programa = ffmpeg()
    if not programa:
        return {}
    salida = _correr([programa, "-hide_banner", "-i", str(ruta)], timeout=30)
    if salida is None:
        return {}
    texto = (salida.stderr or "") + "\n" + (salida.stdout or "")
    datos = {}
    largo = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", texto)
    if largo:
        horas, minutos, segundos = largo.groups()
        datos["duracion"] = int(horas) * 3600 + int(minutos) * 60 + float(segundos)
    medidas = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", texto)
    if medidas:
        datos["ancho"] = int(medidas.group(1))
        datos["alto"] = int(medidas.group(2))
    ritmo = re.search(r"(\d+(?:\.\d+)?)\s*fps", texto)
    if ritmo:
        datos["fps"] = float(ritmo.group(1))
    giro = re.search(r"rotation of\s*(-?\d+)", texto)
    if giro:
        datos["rotacion"] = int(giro.group(1)) % 360
    if not datos.get("duracion"):
        return {}
    return datos


def fotograma(ruta, segundo=0.0):
    """Save one frame of a video (at ``segundo``, 0 = first) as a JPG.

    Returns the JPG path or None.
    """
    programa = ffmpeg()
    if not programa:
        return None
    try:
        segundo = max(0.0, float(segundo or 0.0))
    except (TypeError, ValueError):
        segundo = 0.0
    origen = Path(str(ruta or ""))
    try:
        sello = origen.stat().st_mtime_ns
    except OSError:
        sello = 0
    clave = hashlib.sha1(
        f"{origen.resolve()}|{sello}|{segundo:.3f}".encode("utf-8")
    ).hexdigest()[:20]
    carpeta = Path(tempfile.gettempdir()) / "LightSeeAI_fotogramas"
    destino = carpeta / f"f_{clave}.jpg"
    if destino.is_file() and destino.stat().st_size > 0:
        return destino
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    orden = [programa, "-hide_banner", "-loglevel", "error", "-y"]
    if segundo > 0:
        orden += ["-ss", f"{segundo:.3f}"]
    orden += [
        "-i", str(origen), "-frames:v", "1", "-q:v", "3", str(destino),
    ]
    salida = _correr(orden, timeout=60)
    if salida is None or not destino.is_file() or destino.stat().st_size == 0:
        return None
    return destino


def _leer_todo(flujo, tamano):
    """Read up to ``tamano`` bytes from a pipe, even in small chunks."""
    partes = []
    restante = tamano
    while restante > 0:
        parte = flujo.read(restante)
        if not parte:
            break
        partes.append(parte)
        restante -= len(parte)
    return b"".join(partes)


def _preparar_cuadros(origen, destino, overlay, color, inicio, largo, cuadro,
                      programa, giro):
    """Make the reel frame by frame with ``cuadro`` (the Edit panel look).

    ffmpeg reads the frames (cut and scaled to fit a vertical reel); Pillow
    edits each frame with ``cuadro``; ffmpeg joins them again, fits them in
    1080x1920, keeps the audio and draws the frame overlay.
    """
    from PIL import Image

    datos = datos_video(origen)
    ancho = int(datos.get("ancho") or 0)
    alto = int(datos.get("alto") or 0)
    if ancho <= 0 or alto <= 0:
        raise RuntimeError("The video size could not be read.")
    rotacion = int(datos.get("rotacion") or 0) % 360
    if rotacion in (90, 270):
        ancho, alto = alto, ancho
    if giro in (90, 270):
        caja_w, caja_h = ALTO_REEL, ANCHO_REEL
    else:
        caja_w, caja_h = ANCHO_REEL, ALTO_REEL
    escala = min(caja_w / float(ancho), caja_h / float(alto), 1.0)
    dec_w = max(2, int(round(ancho * escala / 2.0)) * 2)
    dec_h = max(2, int(round(alto * escala / 2.0)) * 2)
    try:
        fps = float(datos.get("fps") or 30.0)
    except (TypeError, ValueError):
        fps = 30.0
    fps = min(max(fps, 1.0), 120.0)
    errores = tempfile.TemporaryFile()
    p_lee = None
    p_escribe = None
    bandera = BANDERA if os.name == "nt" else 0
    try:
        lector = [programa, "-hide_banner", "-loglevel", "error", "-nostats"]
        if inicio > 0:
            lector += ["-ss", f"{inicio:.3f}"]
        lector += ["-i", str(origen)]
        if largo > 0:
            lector += ["-t", f"{largo:.3f}"]
        lector += [
            "-vf", f"scale={dec_w}:{dec_h}:flags=lanczos",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
        p_lee = subprocess.Popen(
            lector, stdout=subprocess.PIPE, stderr=errores,
            creationflags=bandera,
        )
        tamano = dec_w * dec_h * 3
        crudo = _leer_todo(p_lee.stdout, tamano)
        if len(crudo) < tamano:
            raise RuntimeError("The video could not be read.")
        editado = cuadro(Image.frombytes("RGB", (dec_w, dec_h), crudo))
        w, h = editado.size
        orden = [
            programa, "-hide_banner", "-loglevel", "error", "-nostats",
            "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
            "-r", f"{fps:g}", "-i", "-",
        ]
        if inicio > 0:
            orden += ["-ss", f"{inicio:.3f}"]
        if largo > 0:
            orden += ["-t", f"{largo:.3f}"]
        orden += ["-i", str(origen)]
        filtro = (
            f"[0:v]scale={ANCHO_REEL}:{ALTO_REEL}:"
            "force_original_aspect_ratio=decrease,"
            f"pad={ANCHO_REEL}:{ALTO_REEL}:(ow-iw)/2:(oh-ih)/2:"
            f"color=0x{color}[base]"
        )
        if overlay:
            orden += ["-i", str(overlay)]
            filtro += ";[base][2:v]overlay=0:0:format=auto,format=yuv420p[v]"
        else:
            filtro += ";[base]format=yuv420p[v]"
        orden += [
            "-filter_complex", filtro, "-map", "[v]", "-map", "1:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            "-pix_fmt", "yuv420p", "-shortest", str(destino),
        ]
        p_escribe = subprocess.Popen(
            orden, stdin=subprocess.PIPE, stderr=errores, creationflags=bandera,
        )
        try:
            p_escribe.stdin.write(editado.tobytes())
            while True:
                crudo = _leer_todo(p_lee.stdout, tamano)
                if len(crudo) < tamano:
                    break
                editado = cuadro(
                    Image.frombytes("RGB", (dec_w, dec_h), crudo)
                )
                p_escribe.stdin.write(editado.tobytes())
            p_escribe.stdin.close()
        except (BrokenPipeError, OSError):
            try:
                p_escribe.stdin.close()
            except OSError:
                pass
        p_lee.stdout.close()
        codigo_lee = p_lee.wait(timeout=120)
        codigo_escribe = p_escribe.wait(timeout=900)
        if (
            codigo_lee != 0
            or codigo_escribe != 0
            or not destino.is_file()
            or destino.stat().st_size == 0
        ):
            errores.seek(0)
            detalle = errores.read().decode("utf-8", "replace")
            detalle = detalle.strip().splitlines()
            detalle = detalle[-1] if detalle else ""
            raise RuntimeError(
                "The video could not be prepared." + (f" {detalle}" if detalle else "")
            )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f"The video could not be prepared: {error}") from error
    finally:
        for proceso in (p_lee, p_escribe):
            if proceso is not None and proceso.poll() is None:
                try:
                    proceso.kill()
                    proceso.wait(timeout=10)
                except (OSError, subprocess.SubprocessError):
                    pass
        try:
            errores.close()
        except OSError:
            pass


def preparar_video(origen, carpeta, overlay=None, fondo="#ffffff", desde=0.0,
                   hasta=0.0, cuadro=None, giro=0):
    """Cut the video, fit it in a vertical reel and draw the frame overlay.

    ``overlay`` is a PNG of the same size with the frame and the signature;
    its centre is transparent. ``desde`` and ``hasta`` are seconds; 0 or less
    in ``hasta`` means «to the end». When ``cuadro`` is given (a function
    that takes a PIL image and returns the edited one), every frame gets the
    Edit panel look; ``giro`` (0/90/180/270) is the rotation of that look.
    Returns the path of the MP4.
    """
    programa = ffmpeg()
    if not programa:
        raise RuntimeError(
            "Video needs ffmpeg. Press «Download ffmpeg» in LightSeeAI, or "
            "install ffmpeg or put ffmpeg.exe on the PATH."
        )
    origen = Path(str(origen))
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / (origen.stem + ".mp4")
    numero = 1
    while destino.exists():
        destino = carpeta / (origen.stem + f"_{numero}.mp4")
        numero += 1
    color = str(fondo or "#000000").strip().lstrip("#")
    if len(color) != 6:
        color = "000000"
    try:
        inicio = max(0.0, float(desde or 0.0))
    except (TypeError, ValueError):
        inicio = 0.0
    try:
        fin = max(0.0, float(hasta or 0.0))
    except (TypeError, ValueError):
        fin = 0.0
    largo = fin - inicio if fin > inicio else 0.0
    if cuadro is not None:
        _preparar_cuadros(
            origen, destino, overlay, color, inicio, largo, cuadro, programa,
            giro,
        )
        return destino
    filtro = (
        f"[0:v]scale={ANCHO_REEL}:{ALTO_REEL}:"
        "force_original_aspect_ratio=decrease,"
        f"pad={ANCHO_REEL}:{ALTO_REEL}:(ow-iw)/2:(oh-ih)/2:"
        f"color=0x{color}[base]"
    )
    orden = [programa, "-hide_banner", "-loglevel", "error", "-y"]
    if inicio > 0:
        orden += ["-ss", f"{inicio:.2f}"]
    orden += ["-i", str(origen)]
    if overlay:
        orden += ["-i", str(overlay)]
        filtro += ";[base][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
    else:
        filtro += ";[base]format=yuv420p[v]"
    orden += ["-filter_complex", filtro, "-map", "[v]", "-map", "0:a?"]
    if largo > 0:
        orden += ["-t", f"{largo:.2f}"]
    orden += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        "-pix_fmt", "yuv420p", str(destino),
    ]
    salida = _correr(orden, timeout=900)
    if salida is None or not destino.is_file() or destino.stat().st_size == 0:
        detalle = ""
        if salida is not None:
            detalle = (salida.stderr or "").strip().splitlines()
            detalle = detalle[-1] if detalle else ""
        raise RuntimeError(
            "The video could not be prepared." + (f" {detalle}" if detalle else "")
        )
    return destino
