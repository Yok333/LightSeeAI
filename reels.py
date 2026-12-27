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

# Música libre que viene con la app: pistas originales hechas con
# generar_musica.py. El nombre es el que se ve en la ventana.
MUSICAS = (
    ("Sunny Walk", "sunny_walk.m4a"),
    ("Calm Sea", "calm_sea.m4a"),
    ("City Lights", "city_lights.m4a"),
    ("Golden Hour", "golden_hour.m4a"),
    ("Tiny Steps", "tiny_steps.m4a"),
)
SEGUNDOS_FOTO_REEL = 3.0
# Music and video sound levels in the mix. The limiter keeps their sum
# below 0 dBFS when the video already has sound.
VOLUMEN_MUSICA = 1.0
VOLUMEN_ORIGINAL = 0.5
LIMITE_MEZCLA = 0.84


def es_video(ruta):
    """True if the path has a video extension."""
    return Path(str(ruta or "")).suffix.lower() in EXTENSIONES_VIDEO


def carpeta_musica():
    """Folder with the free music tracks that come with LightSeeAI."""
    ruta = os.environ.get("LIGHTSEEAI_MUSICA", "").strip()
    if ruta:
        return Path(ruta)
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent
    return base / "assets" / "musica"


def pistas_musica():
    """List of (name, path) of the free music tracks found on disk."""
    carpeta = carpeta_musica()
    return [
        (nombre, str(carpeta / archivo))
        for nombre, archivo in MUSICAS
        if (carpeta / archivo).is_file()
    ]


def ruta_musica(nombre):
    """Path of a free track (by name or file name), or of an audio file.

    Returns "" when there is no such track or the name is "None".
    """
    texto = str(nombre or "").strip()
    if not texto or texto.lower() in ("none", "ninguna"):
        return ""
    try:
        archivo = Path(texto)
        if archivo.is_file():
            return str(archivo)
    except OSError:
        pass
    for clave, archivo in MUSICAS:
        if texto.lower() in (clave.lower(), Path(archivo).stem.lower()):
            ruta = carpeta_musica() / archivo
            if ruta.is_file():
                return str(ruta)
    return ""


def _fondo_rgb(fondo):
    """Frame colour as (hex without #, (r, g, b)); black if not valid."""
    color = str(fondo or "#000000").strip().lstrip("#")
    try:
        if len(color) != 6:
            raise ValueError
        rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return "000000", (0, 0, 0)
    return color, rgb


def _fades(total):
    """Fade in the music (avoids AAC start peaks) and out at the end."""
    filtro = "afade=t=in:st=0:d=0.03"
    if total and total > 2.0:
        filtro += f",afade=t=out:st={max(0.0, total - 1.5):.3f}:d=1.5"
    return filtro


def _nuevo_mp4(carpeta, base):
    """Free path ``carpeta/base.mp4``; adds _1, _2... if it already exists."""
    destino = carpeta / (base + ".mp4")
    numero = 1
    while destino.exists():
        destino = carpeta / (base + f"_{numero}.mp4")
        numero += 1
    return destino


def _tamano_reel(tamano):
    """Even output size for the reel; 1080x1920 if ``tamano`` is not valid."""
    try:
        ancho, alto = int(tamano[0]), int(tamano[1])
    except (TypeError, ValueError, IndexError, KeyError):
        return ANCHO_REEL, ALTO_REEL
    ancho = max(16, min(ANCHO_REEL, ancho)) & ~1
    alto = max(16, min(ALTO_REEL, alto)) & ~1
    return ancho, alto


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


def ffplay():
    """Path of ffplay (sound preview), or "" if it is not installed."""
    ruta = os.environ.get("LIGHTSEEAI_FFMPEG", "").strip()
    if ruta:
        junto = Path(ruta).with_name(
            "ffplay.exe" if os.name == "nt" else "ffplay"
        )
        if junto.is_file():
            return str(junto)
    propio = carpeta_bin() / "ffplay.exe"
    if propio.is_file():
        return str(propio)
    return shutil.which("ffplay") or ""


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
    """Download ffmpeg.exe and ffplay.exe from gyan.dev, check its SHA256.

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
        with zipfile.ZipFile(temporal) as paquete:
            nombres = paquete.namelist()
            for archivo, obligatorio in (
                ("ffmpeg.exe", True), ("ffplay.exe", False),
            ):
                miembro = ""
                for nombre in nombres:
                    if nombre.replace("\\", "/").lower().endswith(
                        "/bin/" + archivo
                    ):
                        miembro = nombre
                        break
                if not miembro:
                    if obligatorio:
                        raise RuntimeError(
                            "The ffmpeg download has no ffmpeg.exe."
                        )
                    continue
                destino = carpeta / archivo
                parcial = carpeta / (archivo + ".tmp")
                try:
                    with paquete.open(miembro) as origen, open(
                        parcial, "wb"
                    ) as salida:
                        shutil.copyfileobj(origen, salida)
                    if parcial.stat().st_size == 0:
                        raise RuntimeError(
                            f"The {archivo} from the download is empty."
                        )
                    os.replace(parcial, destino)
                finally:
                    try:
                        parcial.unlink(missing_ok=True)
                    except OSError:
                        pass
        return str(carpeta / "ffmpeg.exe")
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
    datos["audio"] = bool(re.search(r"Audio:", texto))
    if not datos.get("duracion"):
        return {}
    return datos


def tira_fotogramas(ruta, cantidad=12, alto=72, ancho=64):
    """PNG strip with ``cantidad`` frames across the video; None if it fails.

    Every frame is centred in a box of ``ancho`` x ``alto`` pixels, so the
    strip is ``ancho * cantidad`` pixels wide.
    """
    from PIL import Image

    programa = ffmpeg()
    origen = Path(str(ruta or ""))
    if not programa or not origen.is_file():
        return None
    datos = datos_video(origen)
    duracion = float(datos.get("duracion") or 0.0)
    if duracion <= 0:
        return None
    cantidad = max(1, min(24, int(cantidad)))
    alto = max(16, int(alto))
    ancho = max(16, int(ancho))
    try:
        sello = origen.stat().st_mtime_ns
    except OSError:
        sello = 0
    clave = hashlib.sha1(
        f"tira|{origen.resolve()}|{sello}|{cantidad}|{alto}|{ancho}".encode("utf-8")
    ).hexdigest()[:20]
    carpeta = Path(tempfile.gettempdir()) / "LightSeeAI_fotogramas"
    destino = carpeta / f"tira_{clave}.png"
    if destino.is_file() and destino.stat().st_size > 0:
        return destino
    temporal = Path(tempfile.mkdtemp(prefix="lightseeai_tira_"))
    try:
        ritmo = cantidad / duracion
        orden = [
            programa, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(origen), "-vf",
            f"fps={ritmo:.6f},"
            f"scale={ancho}:{alto}:force_original_aspect_ratio=decrease,"
            f"pad={ancho}:{alto}:(ow-iw)/2:(oh-ih)/2:black,setsar=1",
            "-frames:v", str(cantidad), "-q:v", "4",
            str(temporal / "c_%03d.jpg"),
        ]
        salida = _correr(orden, timeout=120)
        if salida is None:
            return None
        cuadros = sorted(temporal.glob("c_*.jpg"))
        if not cuadros:
            return None
        tira = Image.new("RGB", (ancho * cantidad, alto), (0, 0, 0))
        for indice in range(cantidad):
            cuadro = cuadros[min(indice, len(cuadros) - 1)]
            with Image.open(cuadro) as abierto:
                tira.paste(
                    abierto.convert("RGB").resize((ancho, alto)),
                    (indice * ancho, 0),
                )
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            tira.save(destino, "PNG")
        except OSError:
            return None
        return destino
    except (OSError, ValueError):
        return None
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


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


def _volumen(valor, defecto):
    """Volume factor 0..2; ``defecto`` if it is not a number."""
    if valor is None:
        return defecto
    try:
        return max(0.0, min(2.0, float(valor)))
    except (TypeError, ValueError):
        return defecto


def _filtro_musica(volumen_musica, total):
    """Volume and fades of the music track."""
    valor = _volumen(volumen_musica, VOLUMEN_MUSICA)
    return f"volume={valor:g},{_fades(total)}"


def _filtro_audio(con_audio, idx_video, idx_musica, total=0.0,
                  volumen_musica=None, volumen_original=None):
    """Audio filter: free music, mixed with the video sound if it has one."""
    musica = _filtro_musica(volumen_musica, total)
    if con_audio:
        original = _volumen(volumen_original, VOLUMEN_ORIGINAL)
        return (
            f"[{idx_video}:a]volume={original:g}[orig];"
            f"[{idx_musica}:a]{musica}[mus];"
            "[orig][mus]amix=inputs=2:duration=longest:"
            "dropout_transition=0:normalize=0,"
            f"alimiter=limit={LIMITE_MEZCLA:g}:level=false[a]"
        )
    return f"[{idx_musica}:a]{musica}[a]"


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
                      programa, giro, musica="", total=0.0,
                      salida_ancho=ANCHO_REEL, salida_alto=ALTO_REEL,
                      volumen_musica=None, volumen_original=None, fps=None):
    """Make the reel frame by frame with ``cuadro`` (the Edit panel look).

    ffmpeg reads the frames (cut and scaled to fit a vertical reel); Pillow
    edits each frame with ``cuadro``; ffmpeg joins them again, fits them in
    ``ancho`` x ``alto`` (1080x1920 by default), keeps the audio and draws
    the frame overlay.
    """
    from PIL import Image

    datos = datos_video(origen)
    ancho = int(datos.get("ancho") or 0)
    alto = int(datos.get("alto") or 0)
    if ancho <= 0 or alto <= 0:
        raise RuntimeError("The video size could not be read.")
    tiene_audio = bool(datos.get("audio"))
    rotacion = int(datos.get("rotacion") or 0) % 360
    if rotacion in (90, 270):
        ancho, alto = alto, ancho
    if giro in (90, 270):
        caja_w, caja_h = salida_alto, salida_ancho
    else:
        caja_w, caja_h = salida_ancho, salida_alto
    escala = min(caja_w / float(ancho), caja_h / float(alto), 1.0)
    dec_w = max(2, int(round(ancho * escala / 2.0)) * 2)
    dec_h = max(2, int(round(alto * escala / 2.0)) * 2)
    if fps is None:
        try:
            fps = float(datos.get("fps") or 30.0)
        except (TypeError, ValueError):
            fps = 30.0
    fps = min(max(float(fps), 1.0), 120.0)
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
            f"[0:v]scale={salida_ancho}:{salida_alto}:"
            "force_original_aspect_ratio=decrease,"
            f"pad={salida_ancho}:{salida_alto}:(ow-iw)/2:(oh-ih)/2:"
            f"color=0x{color}[base]"
        )
        if overlay:
            orden += ["-i", str(overlay)]
            if (salida_ancho, salida_alto) == (ANCHO_REEL, ALTO_REEL):
                filtro += (
                    ";[base][2:v]overlay=0:0:format=auto,format=yuv420p[v]"
                )
            else:
                filtro += (
                    f";[2:v]scale={salida_ancho}:{salida_alto}[ov];"
                    "[base][ov]overlay=0:0:format=auto,format=yuv420p[v]"
                )
        else:
            filtro += ";[base]format=yuv420p[v]"
        if musica:
            orden += ["-stream_loop", "-1", "-i", str(musica)]
            filtro += ";" + _filtro_audio(
                tiene_audio, 1, 3 if overlay else 2, total,
                volumen_musica, volumen_original,
            )
        orden += ["-filter_complex", filtro, "-map", "[v]"]
        if musica:
            orden += ["-map", "[a]"]
        else:
            orden += ["-map", "1:a?"]
        if total > 0:
            orden += ["-t", f"{total:.3f}"]
        else:
            orden += ["-shortest"]
        orden += [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            "-pix_fmt", "yuv420p", str(destino),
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
                   hasta=0.0, cuadro=None, giro=0, musica="",
                   volumen_musica=None, volumen_original=None, tamano=None,
                   fps=None):
    """Cut the video, fit it in a vertical reel and draw the frame overlay.

    ``overlay`` is a PNG of the same size with the frame and the signature;
    its centre is transparent. ``desde`` and ``hasta`` are seconds; 0 or less
    in ``hasta`` means «to the end». When ``cuadro`` is given (a function
    that takes a PIL image and returns the edited one), every frame gets the
    Edit panel look; ``giro`` (0/90/180/270) is the rotation of that look.
    ``musica`` is a free track name or an audio file: it becomes the sound
    of the reel (mixed with the video sound when the video has one).
    ``volumen_musica`` and ``volumen_original`` are 0..1 factors (0.5 is
    50 %). ``tamano`` and ``fps`` change the output size and frame rate: they
    are for the small preview of the video editor. Returns the path of the
    MP4.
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
    destino = _nuevo_mp4(carpeta, origen.stem)
    color, _rgb = _fondo_rgb(fondo)
    ancho, alto = _tamano_reel(tamano)
    try:
        inicio = max(0.0, float(desde or 0.0))
    except (TypeError, ValueError):
        inicio = 0.0
    try:
        fin = max(0.0, float(hasta or 0.0))
    except (TypeError, ValueError):
        fin = 0.0
    largo = fin - inicio if fin > inicio else 0.0
    ruta_mus = ruta_musica(musica)
    total = largo
    datos_mus = {}
    if ruta_mus:
        datos_mus = datos_video(origen)
        if total <= 0:
            duracion = float(datos_mus.get("duracion") or 0.0)
            total = max(0.0, duracion - inicio)
    if cuadro is not None:
        _preparar_cuadros(
            origen, destino, overlay, color, inicio, largo, cuadro, programa,
            giro, musica=ruta_mus, total=total,
            salida_ancho=ancho, salida_alto=alto,
            volumen_musica=volumen_musica,
            volumen_original=volumen_original, fps=fps,
        )
        return destino
    filtro = (
        f"[0:v]scale={ancho}:{alto}:"
        "force_original_aspect_ratio=decrease,"
        f"pad={ancho}:{alto}:(ow-iw)/2:(oh-ih)/2:"
        f"color=0x{color}[base]"
    )
    orden = [programa, "-hide_banner", "-loglevel", "error", "-y"]
    if inicio > 0:
        orden += ["-ss", f"{inicio:.2f}"]
    orden += ["-i", str(origen)]
    indice = 1
    idx_overlay = None
    idx_musica = None
    if overlay:
        idx_overlay = indice
        indice += 1
        orden += ["-i", str(overlay)]
    if ruta_mus:
        idx_musica = indice
        orden += ["-stream_loop", "-1", "-i", ruta_mus]
    if overlay:
        if (ancho, alto) == (ANCHO_REEL, ALTO_REEL):
            filtro += (
                f";[base][{idx_overlay}:v]overlay=0:0:format=auto,"
                "format=yuv420p[v]"
            )
        else:
            filtro += (
                f";[{idx_overlay}:v]scale={ancho}:{alto}[ov];"
                "[base][ov]overlay=0:0:format=auto,format=yuv420p[v]"
            )
    else:
        filtro += ";[base]format=yuv420p[v]"
    if ruta_mus:
        filtro += ";" + _filtro_audio(
            bool(datos_mus.get("audio")), 0, idx_musica, total,
            volumen_musica, volumen_original,
        )
    orden += ["-filter_complex", filtro, "-map", "[v]"]
    if ruta_mus:
        orden += ["-map", "[a]"]
    else:
        orden += ["-map", "0:a?"]
    if total > 0:
        orden += ["-t", f"{total:.2f}"]
    elif ruta_mus:
        orden += ["-shortest"]
    if fps:
        try:
            ritmo = min(max(float(fps), 1.0), 120.0)
        except (TypeError, ValueError):
            ritmo = 0.0
        if ritmo:
            orden += ["-r", f"{ritmo:g}"]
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


def preparar_reel_fotos(imagenes, carpeta, musica="", fondo="#000000",
                        segundos=SEGUNDOS_FOTO_REEL, fps=30,
                        volumen_musica=None):
    """Join ready photos into a vertical Reel with the free music.

    Every photo stays ``segundos`` seconds on a 1080x1920 canvas with the
    ``fondo`` colour. ``musica`` is a free track name or an audio file; the
    track loops if it is shorter than the reel. ``volumen_musica`` is a
    0..1 factor. Returns the path of the MP4.
    """
    from PIL import Image, ImageOps

    programa = ffmpeg()
    if not programa:
        raise RuntimeError(
            "Video needs ffmpeg. Press «Download ffmpeg» in LightSeeAI, or "
            "install ffmpeg or put ffmpeg.exe on the PATH."
        )
    fotos = [Path(str(r)) for r in (imagenes or []) if Path(str(r)).is_file()]
    if not fotos:
        raise RuntimeError("The photo reel needs at least one photo.")
    try:
        segundos = max(0.5, min(15.0, float(segundos or 3.0)))
    except (TypeError, ValueError):
        segundos = SEGUNDOS_FOTO_REEL
    ruta_mus = ruta_musica(musica)
    color, rgb = _fondo_rgb(fondo)
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = _nuevo_mp4(carpeta, "reel_fotos")
    temporal = Path(tempfile.mkdtemp(prefix="lightseeai_reel_"))
    try:
        lineas = []
        for indice, foto in enumerate(fotos):
            with Image.open(foto) as original:
                imagen = ImageOps.exif_transpose(original).convert("RGB")
            imagen.thumbnail((ANCHO_REEL, ALTO_REEL), Image.Resampling.LANCZOS)
            lienzo = Image.new("RGB", (ANCHO_REEL, ALTO_REEL), rgb)
            x = (ANCHO_REEL - imagen.width) // 2
            y = (ALTO_REEL - imagen.height) // 2
            lienzo.paste(imagen, (x, y))
            cuadro = temporal / f"cuadro_{indice:03d}.jpg"
            lienzo.save(cuadro, "JPEG", quality=93)
            ruta_txt = str(cuadro).replace("\\", "/").replace("'", "'\\''")
            lineas.append(f"file '{ruta_txt}'")
            lineas.append(f"duration {segundos:.3f}")
        # The concat demuxer needs the last file again to keep its duration.
        lineas.append(lineas[-2])
        lista = temporal / "lista.txt"
        lista.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        total = segundos * len(fotos)
        orden = [
            programa, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "concat", "-safe", "0", "-i", str(lista),
        ]
        if ruta_mus:
            orden += ["-stream_loop", "-1", "-i", ruta_mus]
        orden += [
            "-vf", f"fps={fps:g},format=yuv420p,setsar=1",
            "-map", "0:v",
        ]
        if ruta_mus:
            orden += [
                "-map", "1:a", "-af", _filtro_musica(volumen_musica, total),
                "-c:a", "aac", "-b:a", "128k",
            ]
        orden += [
            "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destino),
        ]
        salida = _correr(orden, timeout=900)
        if salida is None or not destino.is_file() or destino.stat().st_size == 0:
            detalle = ""
            if salida is not None:
                detalle = (salida.stderr or "").strip().splitlines()
                detalle = detalle[-1] if detalle else ""
            raise RuntimeError(
                "The photo reel could not be prepared."
                + (f" {detalle}" if detalle else "")
            )
        return destino
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(
            f"The photo reel could not be prepared: {error}"
        ) from error
    finally:
        shutil.rmtree(temporal, ignore_errors=True)
