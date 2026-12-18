"""Estilos de imagen (R2).

La API de Stable Image Core en Bedrock no documenta el parámetro style_preset,
así que cada estilo es una plantilla: un texto que se añade al final de la
descripción y un prompt negativo con lo que no queremos ver. Así funcionan
igual con los dos modelos y quedan versionados en el repositorio.

Las plantillas están en inglés porque los modelos de Stability se entrenaron
sobre todo con descripciones en inglés. La descripción del usuario va tal
como la escribe; comparar resultados en español y en inglés es una de las
pruebas pendientes (ver ITERACIONES.md).
"""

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


def prompt_final(descripcion, estilo_id):
    """Descripción del usuario + sufijo del estilo."""
    sufijo = ESTILOS[estilo_id]["sufijo"]
    descripcion = descripcion.strip()
    return f"{descripcion}, {sufijo}" if sufijo else descripcion


def negativo_final(negativo_usuario, estilo_id):
    """Une el prompt negativo del usuario con el del estilo, sin repetir."""
    partes = []
    for texto in (negativo_usuario, ESTILOS[estilo_id]["negativo"]):
        for termino in texto.split(","):
            termino = termino.strip()
            if termino and termino.lower() not in (p.lower() for p in partes):
                partes.append(termino)
    return ", ".join(partes)
