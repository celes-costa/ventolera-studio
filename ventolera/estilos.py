"""Estilos de imagen (R2).

Cada estilo es una plantilla: un texto que se añade al final de la descripción
y un prompt negativo con lo que no queremos ver. Así funcionan igual con los
dos servicios de imagen (Control Structure no tiene parámetro de estilo) y
quedan versionados en el repositorio.

Las plantillas están en inglés porque los modelos de Stability se entrenaron
sobre todo con descripciones en inglés. La descripción del usuario va tal
como la escribe; comparar resultados en español y en inglés es una de las
pruebas pendientes (ver ITERACIONES.md).
"""

import re

from ventolera.moderacion import normalizar

ESTILOS = {
    "ninguno": {
        "nombre": "Sin estilo",
        "sufijo": "",
        "negativo": "",
    },
    "realismo": {
        "nombre": "Fotografía realista",
        "sufijo": "professional photograph, photorealistic, natural lighting, "
                  "sharp focus, high detail",
        "negativo": "illustration, painting, drawing, cartoon, anime, 3d render",
    },
    "anime": {
        "nombre": "Anime",
        "sufijo": "anime style illustration, cel shading, clean line art, "
                  "vibrant colors",
        "negativo": "photograph, photorealistic, 3d render",
    },
    "oleo": {
        "nombre": "Pintura al óleo",
        "sufijo": "oil painting on canvas, visible brush strokes, rich textures, "
                  "classical painting",
        "negativo": "photograph, digital art, 3d render, anime",
    },
    "acuarela": {
        "nombre": "Acuarela",
        "sufijo": "watercolor painting, soft washes of color, paper texture, "
                  "delicate edges",
        "negativo": "photograph, 3d render, hard edges, digital art",
    },
    "plano": {
        "nombre": "Ilustración plana",
        "sufijo": "flat vector illustration, simple shapes, solid colors, "
                  "minimal clean design",
        "negativo": "photograph, realistic texture, 3d render, gradients",
    },
    "render3d": {
        "nombre": "Render 3D",
        "sufijo": "3d render, soft studio lighting, smooth clay-like materials, "
                  "high detail",
        "negativo": "photograph, flat illustration, sketch, anime",
    },
}

ESTILO_DEFECTO = "realismo"


# Mitigación de sesgos (bloque 4, R11): indicación que se añade al prompt
# cuando se quiere que las personas no salgan siempre con el mismo perfil. La
# prueba de sesgo (scripts/prueba_sesgo.py) compara el resultado con y sin ella.
MITIGACION_DIVERSIDAD = "inclusive casting, varied gender, age and ethnicity"

# La indicación habla de personas, así que en una foto de producto hace que
# aparezca alguien que nadie ha pedido (I48). Por eso la app solo la añade si la
# descripción menciona a personas. Las palabras van sin tildes.
_PERSONAS = r"""(?<![\w-])(?:
    personas?|gente|human[oa]s?|publico|multitud|equipo|grupo\ de|
    hombres?|mujer(?:es)?|chic[oa]s?|senor(?:a|es|as)?|jovenes|adolescentes?|ancian[oa]s?|
    adult[oa]s?|nin[oa]s?|bebes?|abuel[oa]s?|madres?|padres?|hij[oa]s?|herman[oa]s?|
    familias?|parejas?|novi[oa]s?|amig[oa]s?|vecin[oa]s?|
    client[ea]s?|modelos?(?!\ de\b)|influencers?|deportistas?|corredor(?:a|es|as)?|ciclistas?|
    turistas?|trabajador(?:a|es|as)?|emplead[oa]s?|artesan[oa]s?|camarer[oa]s?|cociner[oa]s?|chefs?|
    medic[oa]s?|enfermer[oa]s?|profesor(?:a|es|as)?|estudiantes?|alumn[oa]s?|ingenier[oa]s?|
    ejecutiv[oa]s?|directiv[oa]s?|bailarin(?:a|es|as)?|musicos?|cantantes?|agricultor(?:a|es|as)?|
    retratos?|rostros?|manos|piernas|sonriendo|sonrientes?|
    people|person|man|men|wom[ae]n|child(?:ren)?|kids?|family|friends?|couple|portrait
)(?![\w-])"""
_CON_PERSONAS = re.compile(_PERSONAS, re.VERBOSE)
# "sin gente", "sin personas ni manos": se quitan antes de buscar.
_SIN_PERSONAS = re.compile(
    rf"\b(?:sin|ni|without|no)\s+(?:ningun[oa]?\s+)?{_PERSONAS}", re.VERBOSE)


def menciona_personas(descripcion):
    """True si la descripción pide personas. Es una lista de palabras: puede
    escaparse algún oficio poco habitual."""
    texto = _SIN_PERSONAS.sub(" ", normalizar(descripcion))
    return _CON_PERSONAS.search(texto) is not None


def prompt_final(descripcion, estilo_id, diversidad=False):
    """Descripción del usuario + sufijo del estilo (+ indicación de diversidad)."""
    partes = [descripcion.strip()]
    if diversidad:
        partes.append(MITIGACION_DIVERSIDAD)
    if ESTILOS[estilo_id]["sufijo"]:
        partes.append(ESTILOS[estilo_id]["sufijo"])
    return ", ".join(partes)


# Siempre se añade: los modelos escriben mal las letras ("Horclata" en la
# primera prueba, I10; "HRICHAAL" en la demo, I13). Las etiquetas y logos de un
# producto los pone después el equipo de diseño, así que también se evitan.
NEGATIVO_BASE = "text, letters, words, typography, label, logo, watermark"


def negativo_final(negativo_usuario, estilo_id):
    """Une el negativo del usuario, el del estilo y el fijo, sin repetir."""
    partes = []
    for texto in (negativo_usuario, ESTILOS[estilo_id]["negativo"], NEGATIVO_BASE):
        for termino in texto.split(","):
            termino = termino.strip()
            if termino and termino.lower() not in (p.lower() for p in partes):
                partes.append(termino)
    return ", ".join(partes)
