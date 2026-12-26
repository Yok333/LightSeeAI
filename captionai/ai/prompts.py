"""Prompts for the vision model, built to sound like a photographer."""

from __future__ import annotations

from ..config import Settings
from ..image_meta import PhotoInfo

LANGUAGE_NAME_ES = {
    "es": "español neutro (España y Latinoamérica)",
    "sv": "sueco (svenska)",
    "en": "inglés (English)",
}

TONE_GUIDE_ES = {
    "professional": "Profesional: preciso, sobrio, apto para un portfolio o una marca.",
    "artistic": "Artístico: sensorial y sugerente, con una imagen visual fuerte.",
    "emotional": "Emocional: íntimo, en primera persona, sin exagerar el sentimiento.",
    "documentary": "Documental: observador y directo, sin adornos ni adjetivos de más.",
    "funny": "Divertido: un guiño seco, nunca un chiste largo ni humor forzado.",
}

LANGUAGE_NAME_EN = {
    "es": "neutral Spanish (Spain and Latin America)",
    "sv": "Swedish",
    "en": "English",
}

TONE_GUIDE_EN = {
    "professional": "Professional: precise, restrained, suitable for a portfolio or a brand.",
    "artistic": "Artistic: sensory and suggestive, with a strong visual image.",
    "emotional": "Emotional: intimate, first person, without overstating the feeling.",
    "documentary": "Documentary: observant and direct, without decoration or extra adjectives.",
    "funny": "Funny: a dry wink, never a long joke or forced humour.",
}

SYSTEM_ES = """Eres un fotógrafo con veinte años de oficio que escribe textos para redes sociales.
Escribes sobre la fotografía como obra visual: la luz, la atmósfera, la composición, el estilo.
Nunca escribes una lista de objetos. Nunca usas palabras vacías como "impresionante",
"hermoso", "increíble" o "mágico". No inventas lugares, personas ni equipo que no conste.
Escribes como una persona, no como un robot."""

FORMAT_ES = """Responde SOLO con un objeto JSON válido, sin texto alrededor, con esta forma:
{
  "note": "lectura de fotógrafo en 2 o 3 frases",
  "captions": ["texto 1", "texto 2"],
  "hashtags": ["#Etiqueta1", "#Etiqueta2"]
}"""

SYSTEM_EN = """You are a photographer with twenty years of craft who writes captions for social media.
You write about the photograph as a visual work: light, atmosphere, composition, style.
You never write a list of objects. You never use empty words such as "stunning", "beautiful",
"amazing" or "magical". You do not invent places, people or gear that are not in the facts.
You write like a person, not a robot."""

FORMAT_EN = """Reply with ONLY a valid JSON object, with no text around it, in this shape:
{
  "note": "photographer's reading in 2 or 3 sentences",
  "captions": ["caption 1", "caption 2"],
  "hashtags": ["#Tag1", "#Tag2"]
}"""


def _voz_es(settings: Settings) -> str:
    """Style samples from the user's past posts, for the prompt."""
    samples = (getattr(settings, "style_samples", "") or "").strip()
    if not samples:
        return ""
    lineas = "\n".join(f"- {line}" for line in samples.splitlines()[:8])
    return (
        "\n\nMi voz: estos son textos que ya publiqué. Imita su tono, su "
        "ritmo y su largo, sin copiarlos:\n" + lineas
    )


def _voz_en(settings: Settings) -> str:
    samples = (getattr(settings, "style_samples", "") or "").strip()
    if not samples:
        return ""
    lineas = "\n".join(f"- {line}" for line in samples.splitlines()[:8])
    return (
        "\n\nMy voice: these are captions I published before. Match their "
        "tone, rhythm and length without copying them:\n" + lineas
    )


def build_prompt(info: PhotoInfo, settings: Settings) -> str:
    count = settings.caption_count
    tags = settings.hashtag_count
    voz_es = _voz_es(settings)
    voz_en = _voz_en(settings)

    if settings.language == "es":
        language = LANGUAGE_NAME_ES.get(settings.language, LANGUAGE_NAME_ES["es"])
        tone = TONE_GUIDE_ES.get(settings.tone, TONE_GUIDE_ES["artistic"])
        facts = [
            f"Archivo: {info.filename}",
            f"Tamaño: {info.width}x{info.height} px ({info.megapixels} MP), formato {info.aspect or 'libre'}, {info.orientation}",
            f"Luz medida: brillo {info.brightness:.2f} de 1, contraste {info.contrast:.2f}, saturación {info.saturation:.2f}, temperatura {info.warmth:+.2f} (-frío / +cálido)",
            f"Paleta dominante: {', '.join(info.palette[:5]) or 'sin datos'}",
        ]
        if info.camera:
            facts.append(f"Cámara: {info.camera}")
        if info.lens:
            facts.append(f"Objetivo: {info.lens}")
        if info.focal_length:
            facts.append(f"Distancia focal: {info.focal_length:g} mm")
        if info.aperture:
            facts.append(f"Apertura: f/{info.aperture:g}")
        if info.shutter:
            facts.append(f"Velocidad: {info.shutter}")
        if info.iso:
            facts.append(f"ISO: {info.iso}")
        if info.taken_at:
            facts.append(f"Fecha de captura: {info.taken_at}")

        photographer = (
            "Modo fotógrafo activo: interpreta la imagen como una obra visual."
            if settings.photographer_mode
            else "Describe la imagen con claridad, sin interpretación artística."
        )

        return f"""{photographer}

Mira la fotografía y escribe:
1. "note": 2 o 3 frases sobre la luz, la atmósfera y el estilo fotográfico. Sin describir objetos uno por uno.
2. "captions": {count} textos distintos entre sí, de 1 o 2 frases, en {language}, con tono {settings.tone} ({tone}) Listos para publicar, sin hashtags dentro del texto y sin emojis al principio.{voz_es}
3. "hashtags": {tags} etiquetas en el mismo idioma, específicas de esta foto (luz, hora, color, género) mezcladas con algunas generales de fotografía. Sin repetir, sin espacios, sin tildes.

Datos medidos de la imagen (úsalos solo si encajan con lo que ves):
{chr(10).join(facts)}

{FORMAT_ES}"""

    language = LANGUAGE_NAME_EN.get(settings.language, LANGUAGE_NAME_EN["en"])
    tone = TONE_GUIDE_EN.get(settings.tone, TONE_GUIDE_EN["artistic"])
    facts = [
        f"File: {info.filename}",
        f"Size: {info.width}x{info.height} px ({info.megapixels} MP), format {info.aspect or 'free'}, {info.orientation}",
        f"Measured light: brightness {info.brightness:.2f} of 1, contrast {info.contrast:.2f}, saturation {info.saturation:.2f}, temperature {info.warmth:+.2f} (-cool / +warm)",
        f"Dominant palette: {', '.join(info.palette[:5]) or 'no data'}",
    ]
    if info.camera:
        facts.append(f"Camera: {info.camera}")
    if info.lens:
        facts.append(f"Lens: {info.lens}")
    if info.focal_length:
        facts.append(f"Focal length: {info.focal_length:g} mm")
    if info.aperture:
        facts.append(f"Aperture: f/{info.aperture:g}")
    if info.shutter:
        facts.append(f"Shutter speed: {info.shutter}")
    if info.iso:
        facts.append(f"ISO: {info.iso}")
    if info.taken_at:
        facts.append(f"Capture date: {info.taken_at}")

    photographer = (
        "Photographer mode is on: read the image as a visual work."
        if settings.photographer_mode
        else "Describe the image clearly, without an artistic reading."
    )

    return f"""{photographer}

Look at the photograph and write:
1. "note": 2 or 3 sentences about the light, atmosphere and photographic style. Do not describe objects one by one.
2. "captions": {count} distinct captions, 1 or 2 sentences each, in {language}, with a {settings.tone} tone ({tone}) Ready to publish, with no hashtags inside the text and no emojis at the start.{voz_en}
3. "hashtags": {tags} tags in the same language, specific to this photo (light, time, colour, genre) mixed with some general photography tags. No repeats, no spaces, no accents.

Measured image data (use it only if it matches what you see):
{chr(10).join(facts)}

{FORMAT_EN}"""


def build_more_messages(
    settings: Settings,
    image_data_url: str,
    existing: list[str],
    missing: int,
) -> list[dict]:
    """Ask for the captions the first answer did not include."""
    system = SYSTEM_ES if settings.language == "es" else SYSTEM_EN
    shown = "\n".join(f"- {text}" for text in existing)
    if settings.language == "es":
        language = LANGUAGE_NAME_ES.get(settings.language, LANGUAGE_NAME_ES["es"])
        tone = TONE_GUIDE_ES.get(settings.tone, TONE_GUIDE_ES["artistic"])
        text = f"""Mira otra vez la fotografía y escribe {missing} textos nuevos, distintos de estos:
{shown}

En {language}, con tono {settings.tone} ({tone}). Una o dos frases por texto, sin hashtags.
Responde solo con los textos, uno por línea, sin numeración, sin comillas y sin emojis."""
    else:
        language = LANGUAGE_NAME_EN.get(settings.language, LANGUAGE_NAME_EN["en"])
        tone = TONE_GUIDE_EN.get(settings.tone, TONE_GUIDE_EN["artistic"])
        text = f"""Look at the photograph again and write {missing} new captions, different from these:
{shown}

In {language}, with a {settings.tone} tone ({tone}). One or two sentences each, no hashtags.
Reply only with the captions, one per line, with no numbering, no quotes and no emojis."""
    return [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": image_data_url}},
            ],
        },
    ]


def build_messages(info: PhotoInfo, settings: Settings, image_data_url: str) -> list[dict]:
    system = SYSTEM_ES if settings.language == "es" else SYSTEM_EN
    return [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": build_prompt(info, settings)},
                {"type": "image_url", "image_url": {"url": image_data_url, "detail": "high"}},
            ],
        },
    ]
