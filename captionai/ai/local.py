"""Offline engine: a compact vision model writes the captions on this PC.

The 450M model gives short, factual lines, so the app asks it once per
caption and keeps the measured light for the photographer's read.
"""

from __future__ import annotations

import re

from ..captions import photographer_note
from ..config import Settings
from ..hashtags import build_hashtags
from ..image_meta import PhotoInfo
from ..languages import t
from ..local_ai import LOCAL_LANGUAGES, MODEL_NAME, LocalAIError, local_ai
from .base import AIError, AIResult
from .openai_provider import OpenAIProvider, encode_image
from .prompts import TONE_GUIDE_EN, TONE_GUIDE_ES

# Small image for the local model: fewer pixels is much faster and still
# enough to read the light and the scene.
LOCAL_MAX_SIDE = 512


def _sentence(text: str) -> str:
    text = " ".join(str(text or "").strip().split())
    text = text.strip('"“”\'`')
    if not text:
        return ""
    if not text.endswith((".", "!", "?")):
        text += "."
    return text


SPANISH_HINTS = {
    "un", "una", "el", "la", "los", "las", "de", "del", "en", "con", "y",
    "al", "por", "para", "que", "sobre", "bajo", "luz", "agua", "barca",
    "barco", "madera", "atardecer", "reflejo", "cielo", "mar", "foto", "imagen",
    "escena", "tranquila", "tranquilo", "calida", "calido", "dorada", "dorado",
    "sombra", "sombras", "fondo", "playa", "montana", "ciudad", "calle", "persona",
    "personas", "flota", "flotando", "sobre", "cerca", "lejos",
}
ENGLISH_HINTS = {
    "the", "a", "an", "and", "with", "on", "in", "at", "of", "is", "are",
    "boat", "water", "sunset", "wooden", "reflection", "sky", "sea", "photo",
    "image", "light", "calm", "warm", "golden", "shadow", "shadows", "background",
    "foreground", "person", "people", "street", "mountain", "beach", "floats", "unfocused",
}


def _language_mismatch(text: str, language: str) -> bool:
    words = set(re.findall(r"[a-záéíóúñü]+", text.lower()))
    spanish = len(words & SPANISH_HINTS)
    english = len(words & ENGLISH_HINTS)
    if language == "es":
        return english > 0 and spanish == 0
    return spanish > 0 and english == 0


def _voz_local(settings: Settings, espanol: bool) -> str:
    """Style samples from the user's past posts, for the small model."""
    samples = (getattr(settings, "style_samples", "") or "").strip()
    if not samples:
        return ""
    lineas = "\n".join(f"- {line}" for line in samples.splitlines()[:6])
    if espanol:
        return (
            "\n\nMi voz: imita el tono y el largo de estos textos que ya "
            "publiqué, sin copiarlos:\n" + lineas
        )
    return (
        "\n\nMy voice: match the tone and length of these captions I "
        "published before, without copying them:\n" + lineas
    )


def build_local_captions_messages(
    settings: Settings, image_data_url: str, count: int
) -> list[dict]:
    """Ask the small model for every caption in one answer."""
    count = max(1, int(count))
    if settings.language == "es":
        system = (
            "Eres un fotógrafo. Escribes siempre en español. "
            "Nunca respondas en inglés."
        )
        tone = TONE_GUIDE_ES.get(settings.tone, TONE_GUIDE_ES["artistic"])
        prompt = (
            f"Escribe {count} textos distintos para esta fotografía, uno por línea. "
            f"Sobre la luz, la atmósfera o la composición. Tono {settings.tone} ({tone}). "
            "Una sola frase en cada línea, sin hashtags, sin emojis y sin numeración. "
            "Escribe en español."
        )
        prompt += _voz_local(settings, True)
    else:
        system = (
            "You are a photographer. You always write in English. "
            "Never answer in Spanish."
        )
        tone = TONE_GUIDE_EN.get(settings.tone, TONE_GUIDE_EN["artistic"])
        prompt = (
            f"Write {count} different captions for this photograph, one per line. "
            f"About the light, the atmosphere or the composition. {settings.tone} tone ({tone}). "
            "One sentence on each line, with no hashtags, no emojis and no numbering. "
            "Write in English."
        )
        prompt += _voz_local(settings, False)
    return [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": image_data_url}},
            ],
        },
    ]


_NUMBERING = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def build_local_caption_messages(
    settings: Settings,
    image_data_url: str,
    existing: list[str] | None = None,
) -> list[dict]:
    """Ask the small model for one caption. One line is all it writes well."""
    avoided = ""
    if existing:
        avoided = "\n".join(f"- {text}" for text in existing)
    if settings.language == "es":
        system = (
            "Eres un fotógrafo. Escribes siempre en español. "
            "Nunca respondas en inglés. Usa una sola frase."
        )
        tone = TONE_GUIDE_ES.get(settings.tone, TONE_GUIDE_ES["artistic"])
        prompt = (
            "Escribe un solo texto para esta fotografía. "
            f"Sobre la luz, la atmósfera o la composición. Tono {settings.tone} ({tone}). "
            "Una sola frase, sin hashtags, sin emojis y sin numeración."
        )
        if avoided:
            prompt += f" No repitas estos textos:\n{avoided}"
        prompt += _voz_local(settings, True)
    else:
        system = (
            "You are a photographer. You always write in English. "
            "Never answer in Spanish. Use one sentence only."
        )
        tone = TONE_GUIDE_EN.get(settings.tone, TONE_GUIDE_EN["artistic"])
        prompt = (
            "Write one caption for this photograph. "
            f"About the light, the atmosphere or the composition. {settings.tone} tone ({tone}). "
            "One sentence only, with no hashtags, no emojis and no numbering."
        )
        if avoided:
            prompt += f" Do not repeat these captions:\n{avoided}"
        prompt += _voz_local(settings, False)
    return [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": image_data_url}},
            ],
        },
    ]


def _sin_repetir(textos: list[str]) -> list[str]:
    """Quita los textos repetidos, sin cambiar el orden."""
    vistos = set()
    limpios = []
    for texto in textos:
        clave = texto.lower()
        if clave not in vistos:
            vistos.add(clave)
            limpios.append(texto)
    return limpios


def _split_captions(text: str) -> list[str]:
    """Read one caption per line, with or without bullets or numbers."""
    captions: list[str] = []
    for raw in str(text or "").splitlines():
        line = _sentence(_NUMBERING.sub("", raw.strip()))
        if len(line) > 12:
            captions.append(line)
    return captions


class LocalProvider:
    """Ask the bundled small model for the photo description and the captions."""

    def generate(self, info: PhotoInfo, settings: Settings) -> AIResult:
        if settings.language not in LOCAL_LANGUAGES:
            raise AIError(t(settings.language, "local_language_warning"))
        if not local_ai.is_ready():
            raise AIError(t(settings.language, "local_not_ready"))

        try:
            base_url, api_key = local_ai.start(settings.language)
        except LocalAIError as exc:
            raise AIError(str(exc)) from exc
        image = encode_image(
            info.path, max_side=LOCAL_MAX_SIDE, rotation=info.rotation,
            flip=info.flip,
        )
        client = OpenAIProvider(base_url, api_key, MODEL_NAME, timeout=120)

        # One answer with every caption is much faster than one call per caption.
        captions: list[str] = []
        try:
            raw = client.complete(
                build_local_captions_messages(
                    settings, image, settings.caption_count
                ),
                max_tokens=60 + 50 * settings.caption_count,
                temperature=0.6,
            )
            captions = _sin_repetir([
                text
                for text in _split_captions(raw)
                if not _language_mismatch(text, settings.language)
            ])
        except AIError:
            captions = []

        # If the model wrote fewer lines, ask again, one caption at a time.
        for _ in range(2):
            if len(captions) >= settings.caption_count:
                break
            try:
                raw = client.complete(
                    build_local_caption_messages(settings, image, captions),
                    max_tokens=70,
                    temperature=0.7,
                )
            except AIError:
                break
            seen = {text.lower() for text in captions}
            fresh = [
                text
                for text in _split_captions(raw)
                if text.lower() not in seen
                and not _language_mismatch(text, settings.language)
            ]
            if not fresh:
                break
            captions.append(fresh[0])

        if not captions:
            raise AIError(t(settings.language, "local_no_captions"))
        captions = captions[: settings.caption_count]

        description = captions[0]
        note = description
        if settings.photographer_mode:
            note = f"{description} {photographer_note(info, settings.language)}"
        hashtags = build_hashtags(
            info,
            tone=settings.tone,
            language=settings.language,
            limit=settings.hashtag_count,
            seed=info.path + "|local",
        )
        return AIResult(
            captions=captions,
            hashtags=hashtags,
            note=note.strip(),
            engine="local",
        )
