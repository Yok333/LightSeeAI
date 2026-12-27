# -*- coding: utf-8 -*-
"""Genera las pistas de música libre de LightSeeAI.

Las pistas son originales, hechas con este script, y se pueden usar gratis
en los posts. Usa ffmpeg para dejar todas al mismo volumen (EBU R128,
-14 LUFS) y pasar de WAV a M4A (AAC 96 kbps).

Uso: python generar_musica.py
Crea assets/musica/*.m4a
"""
import json
import math
import random
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

from reels import ffmpeg as hallar_ffmpeg

SR = 44100
LUFS = -14.0
PICO_DB = -1.5
RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "assets" / "musica"
TABLA = 4096
MASCARA = TABLA - 1


def _tabla(armonicos):
    datos = []
    for i in range(TABLA):
        x = 2.0 * math.pi * i / TABLA
        valor = sum(p * math.sin(k * x) for k, p in armonicos)
        datos.append(valor)
    pico = max(abs(v) for v in datos) or 1.0
    return [v / pico for v in datos]


ONDAS = {
    "suave": _tabla(((1, 1.0), (2, 0.28), (3, 0.10), (4, 0.04))),
    "campana": _tabla(((1, 1.0), (2, 0.45), (3, 0.22), (4, 0.12), (5, 0.06))),
    "bajo": _tabla(((1, 1.0), (2, 0.32), (3, 0.08))),
    "marimba": _tabla(((1, 1.0), (3, 0.16), (4, 0.30))),
}

ACORDES = {
    "maj": (0, 4, 7), "min": (0, 3, 7), "maj7": (0, 4, 7, 11),
    "min7": (0, 3, 7, 10), "sus4": (0, 5, 7),
}


def freq(midi):
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)


class Pista:
    def __init__(self, bpm, compases, semilla=1):
        self.beat = 60.0 / float(bpm)
        self.compases = compases
        self.segundos = compases * 4 * self.beat
        self.n = int(round(self.segundos * SR))
        self.izq = [0.0] * self.n
        self.der = [0.0] * self.n
        self.rng = random.Random(semilla)
        self.ruido = [self.rng.uniform(-1.0, 1.0) for _ in range(SR + 10)]

    def tono(self, t0, dur, midi, amp, onda="suave", pan=0.5,
             caida=5.0, ataque=0.01, sostener=False):
        tabla = ONDAS[onda]
        i0 = int(round(t0 * SR))
        n = int(round(dur * SR))
        if i0 >= self.n or n <= 0:
            return
        if i0 < 0:
            n += i0
            i0 = 0
        n = min(n, self.n - i0)
        if n <= 0:
            return
        gl = amp * math.cos(pan * math.pi / 2.0)
        gr = amp * math.sin(pan * math.pi / 2.0)
        paso = freq(midi) * TABLA / SR
        izq = self.izq
        der = self.der
        T = tabla
        M = MASCARA
        p = 0.0
        if sostener:
            at_n = max(1, int(ataque * SR))
            rel_n = max(1, int(min(0.7, dur * 0.4) * SR))
            for k in range(n):
                i = int(p)
                frac = p - i
                a = T[i & M]
                b = T[(i + 1) & M]
                s = a + (b - a) * frac
                if k < at_n:
                    env = k / at_n
                elif k > n - rel_n:
                    env = (n - k) / rel_n
                else:
                    env = 1.0
                izq[i0 + k] += s * env * gl
                der[i0 + k] += s * env * gr
                p += paso
        else:
            at_n = max(1, int(ataque * SR))
            dec = math.exp(-caida / SR)
            e = 1.0
            for k in range(n):
                i = int(p)
                frac = p - i
                a = T[i & M]
                b = T[(i + 1) & M]
                s = a + (b - a) * frac
                if k < at_n:
                    rampa = (k + 1) / at_n
                else:
                    rampa = 1.0
                izq[i0 + k] += s * e * rampa * gl
                der[i0 + k] += s * e * rampa * gr
                e *= dec
                p += paso

    def bombo(self, t0, amp=0.4):
        i0 = int(round(t0 * SR))
        n = min(int(0.30 * SR), self.n - i0)
        if n <= 0 or i0 < 0:
            return
        izq = self.izq
        der = self.der
        dec = math.exp(-9.0 / SR)
        e = 1.0
        fase = 0.0
        for k in range(n):
            t = k / SR
            f = 46.0 + 95.0 * math.exp(-28.0 * t)
            fase += 2.0 * math.pi * f / SR
            s = math.sin(fase) * e * amp
            izq[i0 + k] += s
            der[i0 + k] += s
            e *= dec

    def platillo(self, t0, amp=0.05, dur=0.07):
        i0 = int(round(t0 * SR))
        n = min(int(dur * SR), self.n - i0)
        if n <= 0 or i0 < 0:
            return
        izq = self.izq
        der = self.der
        ruido = self.ruido
        r0 = self.rng.randrange(10, SR - n - 2)
        dec = math.exp(-48.0 / SR)
        e = 1.0
        prev = 0.0
        for k in range(n):
            x = ruido[r0 + k]
            s = (x - prev) * 0.5
            prev = x
            izq[i0 + k] += s * e * amp
            der[i0 + k] += s * e * amp * 0.8
            e *= dec

    def caja(self, t0, amp=0.12):
        i0 = int(round(t0 * SR))
        n = min(int(0.18 * SR), self.n - i0)
        if n <= 0 or i0 < 0:
            return
        izq = self.izq
        der = self.der
        ruido = self.ruido
        r0 = self.rng.randrange(10, SR - n - 2)
        dec = math.exp(-20.0 / SR)
        e = 1.0
        fase = 0.0
        for k in range(n):
            x = ruido[r0 + k]
            fase += 2.0 * math.pi * 190.0 / SR
            s = (x * 0.75 + math.sin(fase) * 0.4) * e * amp
            izq[i0 + k] += s
            der[i0 + k] += s * 0.95
            e *= dec


def hacer_pista(nombre, bpm, acordes, semilla=1, voz_pad="suave",
                pad_amp=0.085, arpegio=None, bajo=None, bombo=None,
                caja=None, platillo=None, pad_cada=1):
    """Crea una pista y devuelve el WAV en un archivo temporal."""
    lista = acordes
    pista = Pista(bpm, len(lista), semilla)
    beat = pista.beat
    rng = pista.rng
    for numero, (raiz, tipo) in enumerate(lista):
        inicio = numero * 4 * beat
        intervalos = ACORDES[tipo]
        notas = [raiz + 12 + i for i in intervalos] + [raiz + 24]
        # Pad sostenido
        if voz_pad and numero % max(1, pad_cada) == 0:
            dur = 4 * beat * max(1, pad_cada) + 0.35
            for j, midi in enumerate(notas):
                pan = 0.32 + 0.36 * ((j % 2) + (0.5 if j >= 2 else 0.0)) / 1.5
                pista.tono(inicio, dur, midi, pad_amp, voz_pad, pan,
                           ataque=min(0.5, 4 * beat * 0.22), sostener=True)
        # Bajo
        if bajo:
            ritmo, dur_b, amp_b, caida_b = bajo
            for b in ritmo:
                pista.tono(inicio + b * beat, dur_b * beat, raiz, amp_b,
                           "bajo", 0.5, caida=caida_b, ataque=0.012)
        # Arpegio
        if arpegio:
            patron, paso, onda, amp_a, caida_a = arpegio
            total = int(round(4 / paso))
            for k in range(total):
                grado = patron[k % len(patron)]
                midi = notas[grado % len(notas)]
                if grado >= len(notas):
                    midi += 12 * (grado // len(notas))
                t = inicio + k * paso * beat
                if t >= pista.segundos - 0.05:
                    continue
                pan = 0.38 if k % 2 == 0 else 0.62
                vel = amp_a * (0.85 + 0.3 * rng.random())
                pista.tono(t, min(1.8, paso * beat * 3.0), midi, vel, onda,
                           pan, caida=caida_a, ataque=0.006)
        # Batería
        if bombo:
            for b in bombo[0]:
                pista.bombo(inicio + b * beat, bombo[1])
        if caja:
            for b in caja[0]:
                pista.caja(inicio + b * beat, caja[1])
        if platillo:
            paso_p, amp_p, saltos = platillo
            total = int(round(4 / paso_p))
            for k in range(total):
                if k in saltos:
                    continue
                t = inicio + k * paso_p * beat
                if t >= pista.segundos - 0.03:
                    continue
                pista.platillo(
                    t, amp_p * (0.7 + 0.5 * rng.random())
                )
    return pista


def _medir_loudnorm(wav, ffmpeg):
    """Datos de sonoridad y pico que mide ffmpeg sobre el WAV."""
    orden = [
        ffmpeg, "-hide_banner", "-nostats", "-i", str(wav),
        "-af", "loudnorm=print_format=json", "-f", "null", "-",
    ]
    salida = subprocess.run(
        orden, capture_output=True, text=True, check=True
    ).stderr
    return json.loads(salida[salida.rindex("{"):salida.rindex("}") + 1])


def guardar_m4a(pista, destino, ffmpeg):
    pico = max(
        max(abs(v) for v in pista.izq), max(abs(v) for v in pista.der), 0.001
    )
    escala = 0.88 / pico
    n = pista.n
    # 25 ms de subida: el AAC no chilla al empezar y el bucle no chasquea.
    fundido_ini = int(0.025 * SR)
    fundido_fin = int(0.02 * SR)
    datos = array("h")
    for k in range(n):
        g = escala
        if k < fundido_ini:
            g *= k / fundido_ini
        elif k > n - fundido_fin:
            g *= max(0.0, (n - k) / fundido_fin)
        l = int(max(-1.0, min(1.0, pista.izq[k] * g)) * 32767)
        r = int(max(-1.0, min(1.0, pista.der[k] * g)) * 32767)
        datos.append(l)
        datos.append(r)
    temporal = Path(tempfile.gettempdir()) / f"lightseeai_musica_{destino.stem}.wav"
    with wave.open(str(temporal), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        wav.writeframes(datos.tobytes())
    try:
        datos = _medir_loudnorm(temporal, ffmpeg)
        filtro = (
            f"loudnorm=I={LUFS}:TP={PICO_DB}:LRA=7:"
            f"measured_I={datos['input_i']}:"
            f"measured_TP={datos['input_tp']}:"
            f"measured_LRA={datos['input_lra']}:"
            f"measured_thresh={datos['input_thresh']}:"
            f"offset={datos['target_offset']}:linear=true"
        )
        orden = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i",
            str(temporal), "-af", filtro, "-ar", "44100",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(destino),
        ]
        subprocess.run(orden, check=True)
    finally:
        temporal.unlink(missing_ok=True)


def main():
    ffmpeg = hallar_ffmpeg()
    if not ffmpeg:
        print("Falta ffmpeg para pasar las pistas a M4A.")
        return 1
    SALIDA.mkdir(parents=True, exist_ok=True)
    # Acordes: (nota raíz en MIDI, tipo). C3 = 48.
    pistas = [
        (
            "sunny_walk.m4a", "Sunny Walk",
            lambda: hacer_pista(
                "Sunny Walk", 104,
                [(48, "maj"), (43, "maj"), (45, "min"), (41, "maj")] * 3,
                semilla=11, voz_pad="suave", pad_amp=0.08,
                arpegio=([0, 1, 2, 3, 2, 1, 2, 1], 0.5, "campana", 0.13, 6.0),
                bajo=((0, 2.5), 0.8, 0.34, 2.8),
                bombo=((0, 2), 0.34), caja=((1, 3), 0.09),
                platillo=(0.5, 0.045, (1, 5)),
            ),
        ),
        (
            "calm_sea.m4a", "Calm Sea",
            lambda: hacer_pista(
                "Calm Sea", 72,
                [(45, "min7"), (45, "min7"), (41, "maj7"), (41, "maj7"),
                 (48, "maj7"), (48, "maj7"), (43, "maj"), (43, "maj")],
                semilla=22, voz_pad="suave", pad_amp=0.1,
                arpegio=([0, 2, 1, 3, 2, 1, 0, 2], 1.0, "campana", 0.1, 2.6),
                bajo=((0,), 2.2, 0.26, 1.4),
            ),
        ),
        (
            "city_lights.m4a", "City Lights",
            lambda: hacer_pista(
                "City Lights", 92,
                [(50, "min"), (46, "maj"), (41, "maj"), (48, "maj")] * 3,
                semilla=33, voz_pad="suave", pad_amp=0.075,
                arpegio=([0, 1, 2, 1, 3, 1, 2, 1], 0.5, "suave", 0.12, 5.0),
                bajo=((0, 1, 2, 3), 0.45, 0.3, 4.0),
                bombo=((0, 1, 2, 3), 0.26), caja=((1, 3), 0.1),
                platillo=(0.5, 0.04, (0, 2, 4, 6)),
            ),
        ),
        (
            "golden_hour.m4a", "Golden Hour",
            lambda: hacer_pista(
                "Golden Hour", 80,
                [(43, "maj"), (40, "min7"), (36, "maj"), (38, "maj")] * 3,
                semilla=44, voz_pad="suave", pad_amp=0.09,
                arpegio=([0, 2, 1, 3, 0, 2, 3, 1], 0.75, "campana", 0.12, 4.0),
                bajo=((0, 2.5), 1.2, 0.3, 2.0),
                platillo=(0.75, 0.035, (2, 5)),
            ),
        ),
        (
            "tiny_steps.m4a", "Tiny Steps",
            lambda: hacer_pista(
                "Tiny Steps", 112,
                [(53, "maj"), (48, "maj"), (50, "min"), (46, "maj")] * 3,
                semilla=55, voz_pad="suave", pad_amp=0.06,
                arpegio=([0, 1, 2, 1, 0, 2, 1, 2], 0.5, "marimba", 0.15, 8.0),
                bajo=((0, 1.5, 2), 0.7, 0.34, 3.5),
                bombo=((0, 2), 0.32), caja=((1, 3), 0.1),
                platillo=(0.25, 0.035, (1, 3, 5, 7, 9, 11, 13, 15)),
            ),
        ),
    ]
    for archivo, nombre, crear in pistas:
        print(f"Generando {nombre}...")
        pista = crear()
        destino = SALIDA / archivo
        guardar_m4a(pista, destino, ffmpeg)
        print(f"  {destino.name}: {pista.segundos:.1f} s, "
              f"{destino.stat().st_size // 1024} KB")
    print("Listo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
