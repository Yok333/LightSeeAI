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
import tempfile
from pathlib import Path

EXTENSIONES_VIDEO = (".mp4", ".mov", ".m4v", ".webm")
ANCHO_REEL = 1080
ALTO_REEL = 1920
BANDERA = 0x08000000 if os.name == "nt" else 0


def es_video(ruta):
    """True if the path has a video extension."""
    return Path(str(ruta or "")).suffix.lower() in EXTENSIONES_VIDEO


def ffmpeg():
    """Path of ffmpeg, or "" if it is not installed."""
    ruta = os.environ.get("LIGHTSEEAI_FFMPEG", "").strip()
    if ruta and Path(ruta).is_file():
        return ruta
    return shutil.which("ffmpeg") or ""


def disponible():
    return bool(ffmpeg())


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
    if not datos.get("duracion"):
        return {}
    return datos


def fotograma(ruta):
    """Save the first frame of a video as a JPG. Returns its path or None."""
    programa = ffmpeg()
    if not programa:
        return None
    origen = Path(str(ruta or ""))
    try:
        sello = origen.stat().st_mtime_ns
    except OSError:
        sello = 0
    clave = hashlib.sha1(
        f"{origen.resolve()}|{sello}".encode("utf-8")
    ).hexdigest()[:20]
    carpeta = Path(tempfile.gettempdir()) / "LightSeeAI_fotogramas"
    destino = carpeta / f"f_{clave}.jpg"
    if destino.is_file() and destino.stat().st_size > 0:
        return destino
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    orden = [
        programa, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(origen), "-frames:v", "1", "-q:v", "3", str(destino),
    ]
    salida = _correr(orden, timeout=60)
    if salida is None or not destino.is_file() or destino.stat().st_size == 0:
        return None
    return destino


def preparar_video(origen, carpeta, overlay=None, fondo="#ffffff", desde=0.0,
                   hasta=0.0):
    """Cut the video, fit it in a vertical reel and draw the frame overlay.

    ``overlay`` is a PNG of the same size with the frame and the signature;
    its centre is transparent. ``desde`` and ``hasta`` are seconds; 0 or less
    in ``hasta`` means «to the end». Returns the path of the MP4.
    """
    programa = ffmpeg()
    if not programa:
        raise RuntimeError(
            "Video needs ffmpeg. Install ffmpeg or put ffmpeg.exe on the PATH."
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
