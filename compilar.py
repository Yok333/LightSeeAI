"""Compila LightSeeAI, el instalador y actualiza la app instalada.

Uso:
    python compilar.py
    python compilar.py --sin-pruebas

Hace, en orden: pruebas fijas, LightSeeAI.exe, LightSeeAI Setup.exe, el ZIP
de Lightroom, SUMAS.txt y la copia a la app instalada. No reinicia explorer.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "salida"
PRODUCTOS = (
    "LightSeeAI.exe", "LightSeeAI-Setup.exe", "LightSeeAI-Lightroom.zip",
)


def correr(orden, registro):
    """Ejecuta una orden y guarda la salida; si falla, muestra el final."""
    with open(registro, "a", encoding="utf-8", errors="replace") as archivo:
        archivo.write("\n$ " + " ".join(str(p) for p in orden) + "\n")
        proceso = subprocess.run(
            [str(p) for p in orden], cwd=RAIZ, stdout=archivo,
            stderr=subprocess.STDOUT,
        )
    if proceso.returncode != 0:
        lineas = Path(registro).read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()[-25:]
        raise RuntimeError(
            f"Fallo: {' '.join(str(p) for p in orden)}\n"
            + "\n".join(lineas)
        )


def sha256(ruta):
    """SHA256 en hexadecimal minuscula."""
    resumen = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for trozo in iter(lambda: archivo.read(1024 * 1024), b""):
            resumen.update(trozo)
    return resumen.hexdigest()


def main():
    argumentos = set(sys.argv[1:])
    registro = Path(tempfile.gettempdir()) / "lightseeai_compilar.log"
    registro.write_text("", encoding="utf-8")
    python = sys.executable
    print("LightSeeAI - compilar todo")
    if "--sin-pruebas" not in argumentos:
        print("[1/6] Pruebas fijas")
        resultado = subprocess.run([python, "pruebas.py"], cwd=RAIZ)
        if resultado.returncode != 0:
            print("Las pruebas fallaron. No se compilo nada.")
            return 1
    else:
        print("[1/6] Pruebas fijas (omitidas)")
    print("[2/6] Cerrar LightSeeAI.exe si esta abierto")
    subprocess.run(
        ["taskkill", "/f", "/im", "LightSeeAI.exe"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(1)
    print("[3/6] Compilar LightSeeAI.exe")
    correr([
        python, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
        "--windowed", "--name", "LightSeeAI", "--icon", "icono.ico",
        "--add-data", "icono.ico;.", "--add-data", "logo.png;.",
        "--add-data", "assets/local_ai;assets/local_ai",
        "--add-data", "assets/musica;assets/musica",
        "--hidden-import", "caption_window", "--hidden-import", "captionai",
        "--collect-all", "tkinterdnd2", "--collect-all", "pillow_heif",
        "--collect-all", "pystray", "publicar_instagram.py",
    ], registro)
    shutil.copy2(RAIZ / "dist" / "LightSeeAI.exe", RAIZ / "LightSeeAI.exe")
    print("[4/6] Compilar LightSeeAI Setup.exe")
    correr([
        python, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
        "--windowed", "--name", "LightSeeAI Setup", "--icon", "icono.ico",
        "--add-data", "LightSeeAI.exe;.", "--add-data", "icono.ico;.",
        "--add-data", "logo.png;.", "--add-data", "README.txt;.",
        "instalador.py",
    ], registro)
    shutil.copy2(
        RAIZ / "dist" / "LightSeeAI Setup.exe", RAIZ / "LightSeeAI Setup.exe"
    )
    print("[5/6] Carpeta salida, ZIP de Lightroom y SUMAS.txt")
    SALIDA.mkdir(exist_ok=True)
    shutil.copy2(RAIZ / "LightSeeAI.exe", SALIDA / "LightSeeAI.exe")
    shutil.copy2(
        RAIZ / "LightSeeAI Setup.exe", SALIDA / "LightSeeAI-Setup.exe"
    )
    correr(
        [
            python, "empaquetar_lightroom.py",
            str(SALIDA / "LightSeeAI-Lightroom.zip"),
        ],
        registro,
    )
    sumas = "".join(
        f"{sha256(SALIDA / nombre)}  {nombre}\n" for nombre in PRODUCTOS
    )
    (RAIZ / "SUMAS.txt").write_text(sumas, encoding="utf-8")
    print(sumas.rstrip())
    print("[6/6] Copiar a la app instalada")
    instalada = (
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "LightSeeAI"
    )
    if (instalada / "LightSeeAI.exe").is_file():
        shutil.copy2(RAIZ / "LightSeeAI.exe", instalada / "LightSeeAI.exe")
        shutil.copy2(RAIZ / "README.txt", instalada / "README.txt")
        shutil.copy2(
            RAIZ / "LightSeeAI Setup.exe",
            instalada / "Uninstall LightSeeAI.exe",
        )
        datos = instalada / "datos"
        if datos.is_dir():
            shutil.copy2(RAIZ / "icono.ico", datos / "icono.ico")
        for nombre, destino in (
            ("LightSeeAI.exe", "LightSeeAI.exe"),
            ("README.txt", "README.txt"),
            ("LightSeeAI Setup.exe", "Uninstall LightSeeAI.exe"),
        ):
            if sha256(RAIZ / nombre) != sha256(instalada / destino):
                print(f"La copia no coincide: {destino}")
                return 1
        print(f"App instalada actualizada en {instalada}")
    else:
        print("No hay app instalada en Programs/LightSeeAI; no se copio.")
    print("Listo. No se reinicio explorer.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as error:
        print(error)
        sys.exit(1)
