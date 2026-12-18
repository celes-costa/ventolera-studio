"""Precios de los modelos que usa la aplicación.

Salen de la lista de precios pública de AWS (Price List API, región us-west-2),
consultada el 18/12/2026. Son precios sin impuestos. Si AWS los cambia, solo
hay que tocar este archivo.
"""

FECHA_PRECIOS = "18/12/2026"

# Modelos de imagen: precio por imagen en USD.
# Core y SD 3.5 Large pasaron a Legacy el 09/11/2026 y una cuenta nueva no
# puede usarlos (ver I10 y D18). Usamos los servicios de imagen de Stability,
# que siguen activos y se invocan con el perfil "us." (Oregón, Ohio y Virginia).
MODELOS_IMAGEN = {
    "us.stability.stable-image-control-structure-v1:0": {
        "nombre": "Stability Control Structure",
        "corto": "Solo texto",
        "precio_imagen": 0.07,
        "descripcion": "Genera a partir de la descripción. Modo por defecto.",
        "necesita_referencia": False,
    },
    "us.stability.stable-image-style-guide-v1:0": {
        "nombre": "Stability Style Guide",
        "corto": "Con imagen de referencia",
        "precio_imagen": 0.07,
        "descripcion": "Copia el estilo y los colores de una imagen que subes "
                       "(un moodboard o una pieza de la campaña).",
        "necesita_referencia": True,
    },
}

MODELO_IMAGEN_DEFECTO = "us.stability.stable-image-control-structure-v1:0"
MODELO_SIMULADO = "simulado"


def coste_imagen(model_id):
    """Coste estimado de una imagen. Una imagen simulada no cuesta nada."""
    if model_id == MODELO_SIMULADO:
        return 0.0
    return MODELOS_IMAGEN[model_id]["precio_imagen"]


def formato_usd(cantidad):
    """0.04 -> '0,04 USD' (coma decimal, como en la memoria)."""
    texto = f"{cantidad:.4f}".rstrip("0")
    if texto.endswith("."):
        texto += "00"
    elif len(texto.split(".")[1]) < 2:
        texto += "0"
    return texto.replace(".", ",") + " USD"


def formato_segundos(segundos):
    return f"{segundos:.1f}".replace(".", ",") + " s"
