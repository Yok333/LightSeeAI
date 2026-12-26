"""Local engine: writes from measured light, colour, framing and EXIF. No network."""

from __future__ import annotations

import re
from collections import Counter

from ..captions import demo_captions, photographer_note
from ..config import Settings
from ..hashtags import build_hashtags
from ..image_meta import PhotoInfo
from .base import AIResult


def _con_voz(captions: list[str], samples: str) -> list[str]:
    """Match the length and the emoji habit of the user's past captions."""
    lineas = [l.strip(" -") for l in str(samples or "").splitlines() if l.strip()]
    if not lineas or not captions:
        return captions
    largos = [len(l.split()) for l in lineas if l.split()]
    if not largos:
        return captions
    promedio = sum(largos) / len(largos)
    emojis = Counter()
    for linea in lineas:
        for signo in re.findall(r"[^\w\s.,;:!?¡¿()\"'«»—–-]", linea):
            if ord(signo) > 0x2100:
                emojis[signo] += 1
    salida = []
    for text in captions:
        palabras = text.split()
        limite = max(6, int(round(promedio * 1.6)))
        if promedio >= 4 and len(palabras) > limite:
            palabras = palabras[:max(4, int(round(promedio)))]
            text = " ".join(palabras).rstrip(",;:") + "."
        if emojis:
            comun = emojis.most_common(1)[0][0]
            if comun not in text:
                text = text.rstrip() + " " + comun
        salida.append(text)
    return salida


class DemoProvider:
    """Works with no API key. Good enough to use the app on day one."""

    def generate(self, info: PhotoInfo, settings: Settings) -> AIResult:
        captions = demo_captions(
            info,
            tone=settings.tone,
            language=settings.language,
            count=settings.caption_count,
            seed=info.path,
        )
        captions = _con_voz(captions, getattr(settings, "style_samples", ""))
        note = photographer_note(info, settings.language) if settings.photographer_mode else ""
        hashtags = build_hashtags(
            info,
            tone=settings.tone,
            language=settings.language,
            limit=settings.hashtag_count,
            seed=info.path,
        )
        return AIResult(captions=captions, hashtags=hashtags, note=note, engine="demo")
